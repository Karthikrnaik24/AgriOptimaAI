"""WebSocket simulation session manager for live BFO, GA, and Dual streaming."""

from __future__ import annotations

import asyncio
import contextlib
import json
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.algorithms.bfo import BacterialForagingOptimizer
from app.algorithms.ga import GeneticAlgorithmOptimizer
from app.config import settings
from app.core.objective import compare_candidates
from app.experiments.benchmark import (
    build_convergence_curve,
    build_paired_configs,
    resolve_scenario,
)
from app.schemas.algorithms import (
    BfoConfig,
    GaConfig,
    GaStepEvent,
    OptimizationStepEvent,
)
from app.schemas.farm import FarmScenario
from app.schemas.responses import (
    SimulationMode,
    WsAlgorithmState,
    WsClientCommand,
    WsPopulationMember,
    WsSimulationFrame,
)

router = APIRouter(tags=["websocket"])


def _bfo_event_to_ws_state(
    event: OptimizationStepEvent,
    optimizer: BacterialForagingOptimizer,
) -> WsAlgorithmState:
    """Convert a BFO OptimizationStepEvent into a unified WsAlgorithmState."""
    members = [
        WsPopulationMember(
            id=b.id,
            vector=b.position,
            projection_u=b.projection_u,
            projection_v=b.projection_v,
            normalized_u=b.normalized_u,
            normalized_v=b.normalized_v,
            cost=b.cost,
            display_fitness=b.display_fitness,
            is_feasible=b.is_feasible,
            constraint_violation=b.evaluation.total_normalized_violation,
            water_consumption_m3=b.evaluation.total_water_m3,
            moisture_satisfaction_pct=b.evaluation.moisture_satisfaction_pct,
            status_tag=b.status_tag,
            is_elite=False,
            parent_ids=None,
            swim_steps_taken=b.swim_steps_taken,
            last_direction=b.last_direction,
            cumulative_health=b.cumulative_health,
        )
        for b in event.population
    ]

    return WsAlgorithmState(
        algorithm="bfo",
        phase=event.phase.value,
        iteration_or_generation=event.chemotaxis_index,
        iteration_label="chemotaxis_steps",
        chemotaxis_index=event.chemotaxis_index,
        reproduction_index=event.reproduction_index,
        elimination_dispersal_index=event.elimination_dispersal_index,
        generation=None,
        evaluations_used=event.evaluations_used,
        max_evaluations=event.max_evaluations,
        remaining_evaluations=event.remaining_evaluations,
        population_size=event.population_size,
        population=members,
        best_candidate=event.best_candidate,
        best_cost=event.best_candidate.objective_cost,
        water_consumption_m3=event.best_candidate.total_water_m3,
        moisture_satisfaction_pct=event.best_candidate.moisture_satisfaction_pct,
        mean_cost=event.mean_cost,
        worst_cost=max((b.cost for b in event.population), default=event.mean_cost),
        diversity_std=None,
        feasible_count=event.feasible_count,
        convergence_history=build_convergence_curve(optimizer.evaluator.trace, max_points=180),
        event_description=event.event_description,
        is_completed=event.is_terminal,
        elapsed_compute_ms=event.elapsed_compute_ms,
    )


def _ga_event_to_ws_state(
    event: GaStepEvent,
    optimizer: GeneticAlgorithmOptimizer,
) -> WsAlgorithmState:
    """Convert a GA GaStepEvent into a unified WsAlgorithmState."""
    members = [
        WsPopulationMember(
            id=c.id,
            vector=c.genes,
            projection_u=c.projection_u,
            projection_v=c.projection_v,
            normalized_u=c.normalized_u,
            normalized_v=c.normalized_v,
            cost=c.objective_cost,
            display_fitness=c.display_fitness,
            is_feasible=c.is_feasible,
            constraint_violation=c.constraint_violation,
            water_consumption_m3=c.water_consumption_m3,
            moisture_satisfaction_pct=c.moisture_satisfaction_pct,
            status_tag=c.status_tag,
            is_elite=c.is_elite,
            parent_ids=c.parent_ids,
            swim_steps_taken=0,
            last_direction=None,
            cumulative_health=None,
        )
        for c in event.population
    ]

    return WsAlgorithmState(
        algorithm="ga",
        phase=event.phase.value,
        iteration_or_generation=event.generation,
        iteration_label="generations",
        chemotaxis_index=None,
        reproduction_index=None,
        elimination_dispersal_index=None,
        generation=event.generation,
        evaluations_used=event.evaluations_used,
        max_evaluations=event.max_evaluations,
        remaining_evaluations=event.remaining_evaluations,
        population_size=event.population_size,
        population=members,
        offspring_preview=event.offspring_preview,
        selected_parent_ids=event.selected_parent_ids,
        elite_ids=event.elite_ids,
        best_candidate=event.best_candidate,
        best_cost=event.best_candidate.objective_cost,
        water_consumption_m3=event.best_candidate.total_water_m3,
        moisture_satisfaction_pct=event.best_candidate.moisture_satisfaction_pct,
        mean_cost=event.mean_cost,
        worst_cost=event.worst_cost,
        diversity_std=event.diversity_std,
        feasible_count=event.feasible_count,
        convergence_history=build_convergence_curve(optimizer.evaluator.trace, max_points=180),
        event_description=event.event_description,
        is_completed=event.is_terminal,
        elapsed_compute_ms=event.elapsed_compute_ms,
    )


class SimulationSession:
    """Isolated per-connection simulation controller with lock-protected step execution."""

    def __init__(self, websocket: WebSocket) -> None:
        self.websocket = websocket
        self._lock = asyncio.Lock()
        self._playback_task: asyncio.Task[None] | None = None
        self._playing: bool = False
        self._closed: bool = False

        self.mode: SimulationMode = "bfo"
        self.interval_ms: int = 120
        self.scenario: FarmScenario | None = None
        self.bfo_config: BfoConfig | None = None
        self.ga_config: GaConfig | None = None

        self.bfo_optimizer: BacterialForagingOptimizer | None = None
        self.ga_optimizer: GeneticAlgorithmOptimizer | None = None
        self.last_bfo_event: OptimizationStepEvent | None = None
        self.last_ga_event: GaStepEvent | None = None

    def _is_initialized(self) -> bool:
        if self.mode == "bfo":
            return self.bfo_optimizer is not None and self.last_bfo_event is not None
        if self.mode == "ga":
            return self.ga_optimizer is not None and self.last_ga_event is not None
        return (
            self.bfo_optimizer is not None
            and self.ga_optimizer is not None
            and self.last_bfo_event is not None
            and self.last_ga_event is not None
        )

    def _is_completed(self) -> bool:
        if self.mode == "bfo":
            return self.bfo_optimizer is not None and self.bfo_optimizer.is_completed
        if self.mode == "ga":
            return self.ga_optimizer is not None and self.ga_optimizer.is_completed
        return (
            self.bfo_optimizer is not None
            and self.ga_optimizer is not None
            and self.bfo_optimizer.is_completed
            and self.ga_optimizer.is_completed
        )

    async def _cancel_playback_task(self) -> None:
        """Stop any running playback task cleanly without leaving orphan tasks."""
        self._playing = False
        task = self._playback_task
        self._playback_task = None
        if task is not None and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    def _init_sync(self, cmd: WsClientCommand) -> WsSimulationFrame:
        """Instantiate and initialize fresh isolated optimizer(s) synchronously."""
        self.mode = cmd.mode
        self.interval_ms = cmd.interval_ms
        self.scenario = resolve_scenario(cmd.scenario_id, cmd.custom_scenario)

        self.bfo_optimizer = None
        self.ga_optimizer = None
        self.last_bfo_event = None
        self.last_ga_event = None

        if self.mode == "bfo":
            bfo_cfg = (cmd.bfo_config or BfoConfig()).model_copy(
                update={"seed": cmd.seed, "max_evaluations": cmd.max_evaluations}
            )
            self.bfo_config = BfoConfig.model_validate(bfo_cfg.model_dump())
            self.bfo_optimizer = BacterialForagingOptimizer(self.scenario, self.bfo_config)
            self.last_bfo_event = self.bfo_optimizer.initialize()

        elif self.mode == "ga":
            ga_cfg = (cmd.ga_config or GaConfig()).model_copy(
                update={"seed": cmd.seed, "max_evaluations": cmd.max_evaluations}
            )
            self.ga_config = GaConfig.model_validate(ga_cfg.model_dump())
            self.ga_optimizer = GeneticAlgorithmOptimizer(self.scenario, self.ga_config)
            self.last_ga_event = self.ga_optimizer.initialize()

        else:  # dual mode: independent optimizers & evaluators, identical scenario/seed/budget
            paired_bfo, paired_ga = build_paired_configs(
                seed=cmd.seed,
                max_evaluations=cmd.max_evaluations,
                bfo_config=cmd.bfo_config,
                ga_config=cmd.ga_config,
            )
            self.bfo_config = paired_bfo
            self.ga_config = paired_ga
            self.bfo_optimizer = BacterialForagingOptimizer(self.scenario, paired_bfo)
            self.ga_optimizer = GeneticAlgorithmOptimizer(self.scenario, paired_ga)
            self.last_bfo_event = self.bfo_optimizer.initialize()
            self.last_ga_event = self.ga_optimizer.initialize()

        return self._build_frame(session_status="initialized")

    def _reset_sync(self) -> WsSimulationFrame:
        """Reset optimizer(s) back to INITIALIZATION with the exact original config & seed."""
        if self.bfo_optimizer is not None:
            self.last_bfo_event = self.bfo_optimizer.initialize()
        if self.ga_optimizer is not None:
            self.last_ga_event = self.ga_optimizer.initialize()
        return self._build_frame(session_status="reset")

    def _advance_step_sync(self) -> WsSimulationFrame:
        """Advance active optimizer(s) by one atomic step cleanly."""
        if self.bfo_optimizer is not None and not self.bfo_optimizer.is_completed:
            self.last_bfo_event = self.bfo_optimizer.step()
        if self.ga_optimizer is not None and not self.ga_optimizer.is_completed:
            self.last_ga_event = self.ga_optimizer.step()

        completed = self._is_completed()
        status = "completed" if completed else ("playing" if self._playing else "paused")
        return self._build_frame(session_status=status)

    def _build_frame(
        self,
        session_status: str,
        frame_type: str = "frame",
        message: str | None = None,
    ) -> WsSimulationFrame:
        """Build a JSON-safe WsSimulationFrame from actual optimizer state."""
        bfo_state = (
            _bfo_event_to_ws_state(self.last_bfo_event, self.bfo_optimizer)
            if self.bfo_optimizer is not None and self.last_bfo_event is not None
            else None
        )
        ga_state = (
            _ga_event_to_ws_state(self.last_ga_event, self.ga_optimizer)
            if self.ga_optimizer is not None and self.last_ga_event is not None
            else None
        )

        winner: str | None = None
        if self.mode == "dual" and bfo_state is not None and ga_state is not None:
            cmp_res = compare_candidates(bfo_state.best_candidate, ga_state.best_candidate)
            winner = "bfo" if cmp_res < 0 else ("ga" if cmp_res > 0 else "tie")

        primary = bfo_state if self.mode == "bfo" else (ga_state if self.mode == "ga" else None)
        completed = self._is_completed()

        if primary is not None:
            phase = primary.phase
            iter_or_gen = primary.iteration_or_generation
            evals_used = primary.evaluations_used
            max_evals = primary.max_evaluations
            desc = primary.event_description
            compute_ms = primary.elapsed_compute_ms
        elif bfo_state is not None and ga_state is not None:
            phase = f"BFO:{bfo_state.phase} | GA:{ga_state.phase}"
            iter_or_gen = max(bfo_state.iteration_or_generation, ga_state.iteration_or_generation)
            evals_used = max(bfo_state.evaluations_used, ga_state.evaluations_used)
            max_evals = bfo_state.max_evaluations
            desc = f"BFO: {bfo_state.event_description} || GA: {ga_state.event_description}"
            compute_ms = bfo_state.elapsed_compute_ms + ga_state.elapsed_compute_ms
        else:
            phase = None
            iter_or_gen = None
            evals_used = None
            max_evals = None
            desc = message
            compute_ms = 0.0

        return WsSimulationFrame(
            type=frame_type,  # type: ignore[arg-type]
            mode=self.mode,
            algorithm=self.mode,
            session_status=session_status,  # type: ignore[arg-type]
            interval_ms=self.interval_ms,
            phase=phase,
            iteration_or_generation=iter_or_gen,
            evaluations_used=evals_used,
            max_evaluations=max_evals,
            event_description=desc,
            is_completed=completed,
            elapsed_compute_ms=compute_ms,
            bfo=bfo_state,
            ga=ga_state,
            comparison_winner=winner,  # type: ignore[arg-type]
            message=message,
        )

    async def _send_json_safe(self, payload: dict[str, Any]) -> None:
        """Send JSON over WebSocket if session is still open."""
        if not self._closed:
            await self.websocket.send_json(payload)

    async def _send_error(self, message: str) -> None:
        """Send a structured error frame without crashing the WebSocket loop."""
        err_frame = WsSimulationFrame(
            type="error",
            mode=self.mode,
            algorithm=self.mode,
            session_status="error",
            interval_ms=self.interval_ms,
            message=message,
            event_description=message,
        )
        await self._send_json_safe(err_frame.model_dump())

    async def _playback_loop(self) -> None:
        """Background playback loop respecting interval_ms and session lock."""
        try:
            while True:
                await asyncio.sleep(self.interval_ms / 1000.0)
                async with self._lock:
                    if not self._playing or self._closed:
                        break
                    if self._is_completed():
                        self._playing = False
                        frame = self._build_frame(session_status="completed")
                        await self._send_json_safe(frame.model_dump())
                        break

                    frame = await asyncio.to_thread(self._advance_step_sync)
                    if frame.is_completed:
                        self._playing = False
                    await self._send_json_safe(frame.model_dump())
                    if frame.is_completed:
                        break
        except asyncio.CancelledError:
            return

    async def handle_command(self, raw_data: str) -> bool:
        """Parse and execute one client command. Returns False if session should disconnect."""
        try:
            parsed = json.loads(raw_data)
            cmd = WsClientCommand.model_validate(parsed)
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            await self._send_error(f"Invalid command payload: {exc}")
            return True

        if cmd.action == "PING":
            await self._send_json_safe({"type": "pong"})
            return True

        if cmd.action == "INIT":
            await self._cancel_playback_task()
            async with self._lock:
                try:
                    frame = await asyncio.to_thread(self._init_sync, cmd)
                except (KeyError, ValueError) as exc:
                    await self._send_error(f"Initialization failed: {exc}")
                    return True
                await self._send_json_safe(frame.model_dump())
            return True

        if cmd.action == "DISCONNECT":
            await self._cancel_playback_task()
            async with self._lock:
                frame = self._build_frame(
                    session_status="disconnected",
                    frame_type="ack",
                    message="Simulation session disconnected.",
                )
                await self._send_json_safe(frame.model_dump())
                self._closed = True
            return False

        if not self._is_initialized():
            await self._send_error("Simulation is not initialized. Send INIT first.")
            return True

        if cmd.action == "PLAY":
            await self._cancel_playback_task()
            async with self._lock:
                if self._is_completed():
                    frame = self._build_frame(session_status="completed")
                    await self._send_json_safe(frame.model_dump())
                    return True
                self._playing = True
                frame = self._build_frame(
                    session_status="playing",
                    frame_type="ack",
                    message="Playback started.",
                )
                await self._send_json_safe(frame.model_dump())
                self._playback_task = asyncio.create_task(self._playback_loop())
            return True

        if cmd.action == "PAUSE":
            await self._cancel_playback_task()
            async with self._lock:
                status = "completed" if self._is_completed() else "paused"
                frame = self._build_frame(
                    session_status=status,
                    frame_type="ack",
                    message="Playback paused.",
                )
                await self._send_json_safe(frame.model_dump())
            return True

        if cmd.action == "STEP":
            await self._cancel_playback_task()
            async with self._lock:
                frame = await asyncio.to_thread(self._advance_step_sync)
                await self._send_json_safe(frame.model_dump())
            return True

        if cmd.action == "RESET":
            await self._cancel_playback_task()
            async with self._lock:
                frame = await asyncio.to_thread(self._reset_sync)
                await self._send_json_safe(frame.model_dump())
            return True

        if cmd.action == "UPDATE_SPEED":
            async with self._lock:
                self.interval_ms = cmd.interval_ms
                status = (
                    "completed"
                    if self._is_completed()
                    else ("playing" if self._playing else "paused")
                )
                frame = self._build_frame(
                    session_status=status,
                    frame_type="ack",
                    message=f"Playback interval updated to {self.interval_ms} ms.",
                )
                await self._send_json_safe(frame.model_dump())
            return True

        await self._send_error(f"Unhandled action: {cmd.action}")
        return True

    async def cleanup(self) -> None:
        """Release playback tasks and mark session closed on disconnect."""
        self._closed = True
        await self._cancel_playback_task()


@router.websocket("/ws/simulate")
async def simulate_websocket(websocket: WebSocket) -> None:
    """Interactive WebSocket endpoint for live BFO, GA, and Dual optimization streaming."""
    await websocket.accept()
    session = SimulationSession(websocket)
    heartbeat_timeout = max(5, settings.ws_heartbeat_seconds)
    try:
        while True:
            try:
                raw_text = await asyncio.wait_for(
                    websocket.receive_text(), timeout=heartbeat_timeout
                )
            except asyncio.TimeoutError:
                # Send lightweight server keepalive so reverse proxies do not drop idle sockets
                await session._send_json_safe({"type": "heartbeat"})
                continue

            keep_open = await session.handle_command(raw_text)
            if not keep_open:
                with contextlib.suppress(RuntimeError):
                    await websocket.close()
                break
    except WebSocketDisconnect:
        pass
    finally:
        await session.cleanup()
