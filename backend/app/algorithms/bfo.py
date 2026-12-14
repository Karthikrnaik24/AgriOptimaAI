"""Genuine Bacterial Foraging Optimization (BFO) engine for 5-zone smart irrigation."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Iterator

import numpy as np

from app.algorithms.base import BaseOptimizer
from app.core.objective import ObjectiveEvaluator, is_better_candidate
from app.schemas.algorithms import (
    AlgorithmPhase,
    BacteriumSnapshot,
    BfoConfig,
    BfoRunResult,
    OptimizationStepEvent,
)
from app.schemas.farm import EvaluationResult, FarmScenario


@dataclass
class _BacteriumState:
    """Internal mutable state for a single bacterium in the 5D irrigation space."""

    id: int
    position: np.ndarray
    evaluation: EvaluationResult
    cumulative_health: float = 0.0
    cumulative_violation: float = 0.0
    infeasible_visits: int = 0
    last_direction: np.ndarray | None = None
    can_swim: bool = False
    swim_steps_taken: int = 0
    status_tag: str = "initialized"


class BacterialForagingOptimizer(BaseOptimizer):
    """Canonical Bacterial Foraging Optimization adapted for constrained 5D irrigation.

    Implements genuine chemotaxis (random Gaussian unit-vector tumble and directional swim),
    feasibility-aware accumulated-health reproduction, and stochastic elimination-dispersal
    using an isolated Phase 2 ObjectiveEvaluator and seeded NumPy Generator.
    """

    def __init__(self, scenario: FarmScenario, config: BfoConfig | None = None) -> None:
        self.config = config or BfoConfig()
        if self.config.max_evaluations < self.config.population_size:
            raise ValueError(
                f"Evaluation budget ({self.config.max_evaluations}) is too small to initialize "
                f"population of size {self.config.population_size}."
            )

        super().__init__(scenario=scenario, max_evaluations=self.config.max_evaluations)
        self.domain = self.evaluator.domain
        self.lower_bounds = self.domain.min_irrigation_mm.copy()
        self.upper_bounds = self.domain.max_irrigation_mm.copy()
        self.c_vector = self.config.step_size * (self.upper_bounds - self.lower_bounds)

        self._rng: np.random.Generator = np.random.default_rng(self.config.seed)
        self._population: list[_BacteriumState] = []
        self._next_bacterium_id: int = 1
        self._global_step: int = 0
        self._chemotaxis_idx: int = 0
        self._reproduction_idx: int = 0
        self._ed_idx: int = 0
        self._compute_seconds: float = 0.0
        self._initialized: bool = False
        self._terminal_event: OptimizationStepEvent | None = None
        self._step_generator: Iterator[OptimizationStepEvent] | None = None

    @property
    def population(self) -> list[_BacteriumState]:
        """Read-only access to current internal bacteria states (for inspection/testing)."""
        return list(self._population)

    @property
    def is_initialized(self) -> bool:
        """Return True after population initialization has executed."""
        return self._initialized

    @property
    def is_completed(self) -> bool:
        """Return True once the optimizer has emitted a terminal event."""
        return self._terminal_event is not None

    def reset(self) -> None:
        """Reset RNG, evaluator, counters, and population state cleanly."""
        self.evaluator = ObjectiveEvaluator(
            self.scenario, max_evaluations=self.config.max_evaluations
        )
        self._rng = np.random.default_rng(self.config.seed)
        self._population = []
        self._next_bacterium_id = 1
        self._global_step = 0
        self._chemotaxis_idx = 0
        self._reproduction_idx = 0
        self._ed_idx = 0
        self._compute_seconds = 0.0
        self._initialized = False
        self._terminal_event = None
        self._step_generator = None

    def initialize(self) -> OptimizationStepEvent:
        """Sample S bacteria uniformly in domain bounds and evaluate every bacterium."""
        self.reset()
        t_start = time.perf_counter()

        for _ in range(self.config.population_size):
            pos = self._rng.uniform(self.lower_bounds, self.upper_bounds)
            evaluation = self.evaluator.evaluate(pos)
            self._population.append(
                _BacteriumState(
                    id=self._next_bacterium_id,
                    position=pos,
                    evaluation=evaluation,
                    status_tag="initialized",
                )
            )
            self._next_bacterium_id += 1

        self._initialized = True
        self._step_generator = self._lifecycle_generator()
        self._compute_seconds += time.perf_counter() - t_start

        return self._build_event(
            phase=AlgorithmPhase.INITIALIZATION,
            description=(
                f"Initialized {self.config.population_size} bacteria uniformly across "
                f"5-zone irrigation bounds (seed={self.config.seed})."
            ),
            is_terminal=False,
        )

    def step(self) -> OptimizationStepEvent:
        """Advance BFO by exactly one atomic phase and return its snapshot event."""
        if self._terminal_event is not None:
            return self._terminal_event

        if not self._initialized or self._step_generator is None:
            return self.initialize()

        t_start = time.perf_counter()
        try:
            event = next(self._step_generator)
        except StopIteration:
            assert self._terminal_event is not None
            return self._terminal_event
        finally:
            self._compute_seconds += time.perf_counter() - t_start

        if event.is_terminal:
            self._terminal_event = event
        return event

    def iter_steps(self) -> Iterator[OptimizationStepEvent]:
        """Yield INITIALIZATION followed by all atomic BFO phases through termination."""
        yield self.initialize()
        while not self.is_completed:
            yield self.step()

    def run(self) -> BfoRunResult:
        """Execute the full BFO optimization loop and return a structured run summary."""
        events: list[OptimizationStepEvent] = list(self.iter_steps())
        final_event = events[-1]
        assert self.evaluator.best_result is not None

        events_summary = [
            {
                "global_step": ev.global_step,
                "phase": ev.phase.value,
                "chemotaxis_index": ev.chemotaxis_index,
                "reproduction_index": ev.reproduction_index,
                "elimination_dispersal_index": ev.elimination_dispersal_index,
                "evaluations_used": ev.evaluations_used,
                "best_cost": ev.best_candidate.objective_cost,
                "best_is_feasible": ev.best_candidate.is_feasible,
                "mean_cost": ev.mean_cost,
                "feasible_count": ev.feasible_count,
            }
            for ev in events
        ]

        return BfoRunResult(
            config=self.config,
            final_event=final_event,
            best_candidate=self.evaluator.best_result,
            evaluations_used=self.evaluator.evaluations_used,
            max_evaluations=self.evaluator.max_evaluations,
            first_target_evaluation=self.evaluator.first_target_evaluation,
            elapsed_compute_ms=final_event.elapsed_compute_ms,
            total_steps=len(events),
            events_summary=events_summary,
        )

    def _lifecycle_generator(self) -> Iterator[OptimizationStepEvent]:
        """Generator driving nested Elimination-Dispersal -> Reproduction -> Chemotaxis loops."""
        for ed_idx in range(1, self.config.elimination_dispersal_steps + 1):
            self._ed_idx = ed_idx

            for rep_idx in range(1, self.config.reproduction_steps + 1):
                self._reproduction_idx = rep_idx

                for chem_idx in range(1, self.config.chemotactic_steps + 1):
                    self._chemotaxis_idx = chem_idx

                    # 1. Chemotaxis: Tumble
                    tumble_accepted_count, exhausted = self._perform_tumble()
                    if exhausted:
                        yield self._build_budget_exhausted_event(
                            "Evaluation budget exhausted during chemotactic tumble."
                        )
                        return

                    yield self._build_event(
                        phase=AlgorithmPhase.CHEMOTAXIS_TUMBLE,
                        description=(
                            f"E&D {ed_idx}/{self.config.elimination_dispersal_steps}, "
                            f"Rep {rep_idx}/{self.config.reproduction_steps}, "
                            f"Chem {chem_idx}/{self.config.chemotactic_steps}: "
                            f"Tumble accepted by {tumble_accepted_count}/{self.config.population_size} bacteria."
                        ),
                    )

                    # 2. Chemotaxis: Swim rounds (only for bacteria whose tumble improved)
                    for swim_round in range(1, self.config.swim_length + 1):
                        active_swimmers = [b for b in self._population if b.can_swim]
                        if not active_swimmers:
                            break

                        swim_improved, exhausted = self._perform_swim_round(active_swimmers)
                        if exhausted:
                            yield self._build_budget_exhausted_event(
                                f"Evaluation budget exhausted during swim round {swim_round}."
                            )
                            return

                        yield self._build_event(
                            phase=AlgorithmPhase.CHEMOTAXIS_SWIM,
                            description=(
                                f"Chem {chem_idx}/{self.config.chemotactic_steps} Swim Round {swim_round}: "
                                f"{swim_improved}/{len(active_swimmers)} swimming bacteria improved."
                            ),
                        )

                        if swim_improved == 0:
                            break

                    # Accumulate chemotactic health once per chemotactic step j.
                    # Summing once per chemotactic step (rather than per inner swim evaluation)
                    # preserves canonical BFO health comparison across varying swim lengths.
                    self._accumulate_chemotactic_health()

                # 3. Reproduction after Nc chemotactic steps
                retained_ids, daughter_ids = self._perform_reproduction()
                yield self._build_event(
                    phase=AlgorithmPhase.REPRODUCTION,
                    description=(
                        f"Reproduction {rep_idx}/{self.config.reproduction_steps}: "
                        f"retained healthiest {len(retained_ids)} bacteria, "
                        f"spawned {len(daughter_ids)} daughters without extra FEs."
                    ),
                )

            # 4. Elimination and Dispersal after Nre reproduction cycles
            dispersed_count, exhausted = self._perform_elimination_dispersal()
            if exhausted:
                yield self._build_budget_exhausted_event(
                    "Evaluation budget exhausted during elimination and dispersal."
                )
                return

            yield self._build_event(
                phase=AlgorithmPhase.ELIMINATION_DISPERSAL,
                description=(
                    f"Elimination & Dispersal {ed_idx}/{self.config.elimination_dispersal_steps}: "
                    f"dispersed {dispersed_count}/{self.config.population_size} bacteria "
                    f"(Ped={self.config.elimination_dispersal_prob:.2f})."
                ),
            )

        yield self._build_event(
            phase=AlgorithmPhase.COMPLETED,
            description=(
                f"BFO completed all {self.config.elimination_dispersal_steps}x"
                f"{self.config.reproduction_steps}x{self.config.chemotactic_steps} cycles "
                f"using {self.evaluator.evaluations_used}/{self.evaluator.max_evaluations} evaluations."
            ),
            is_terminal=True,
        )

    def _sample_unit_direction(self) -> np.ndarray:
        """Sample Delta ~ N(0, I_5) and return normalized unit vector u = Delta / ||Delta||."""
        while True:
            delta = self._rng.standard_normal(self.domain.num_zones)
            norm = float(np.linalg.norm(delta))
            if norm > 1e-12:
                return delta / norm

    def _perform_tumble(self) -> tuple[int, bool]:
        """Execute one Gaussian tumble step for all bacteria; returns (accepted_count, exhausted)."""
        accepted_count = 0
        for bact in self._population:
            if not self.evaluator.can_evaluate(1):
                return accepted_count, True

            u_i = self._sample_unit_direction()
            x_new = np.clip(
                bact.position + self.c_vector * u_i,
                self.lower_bounds,
                self.upper_bounds,
            )
            new_eval = self.evaluator.evaluate(x_new)
            bact.last_direction = u_i
            bact.swim_steps_taken = 0

            if is_better_candidate(new_eval, bact.evaluation):
                bact.position = x_new
                bact.evaluation = new_eval
                bact.can_swim = True
                bact.status_tag = "tumbled"
                accepted_count += 1
            else:
                bact.can_swim = False
                bact.status_tag = "stayed"

        return accepted_count, False

    def _perform_swim_round(
        self, active_swimmers: list[_BacteriumState]
    ) -> tuple[int, bool]:
        """Advance each active swimmer by one step along its fixed tumble direction u_i."""
        improved_count = 0
        for bact in active_swimmers:
            if not self.evaluator.can_evaluate(1):
                return improved_count, True

            assert bact.last_direction is not None
            x_new = np.clip(
                bact.position + self.c_vector * bact.last_direction,
                self.lower_bounds,
                self.upper_bounds,
            )
            new_eval = self.evaluator.evaluate(x_new)

            if is_better_candidate(new_eval, bact.evaluation):
                bact.position = x_new
                bact.evaluation = new_eval
                bact.swim_steps_taken += 1
                bact.status_tag = "swam"
                improved_count += 1
            else:
                bact.can_swim = False

        return improved_count, False

    def _accumulate_chemotactic_health(self) -> None:
        """Accumulate feasibility-aware health statistics at the end of chemotactic step j."""
        for bact in self._population:
            if not bact.evaluation.is_feasible:
                bact.infeasible_visits += 1
            bact.cumulative_violation += bact.evaluation.total_normalized_violation
            bact.cumulative_health += bact.evaluation.objective_cost

    @staticmethod
    def health_sort_key(bact: _BacteriumState) -> tuple[int, float, float, int]:
        """Feasibility-aware bacterial health ranking key (ascending = healthier).

        Ordering priority:
            1. Fewer infeasible chemotactic visits.
            2. Lower cumulative normalized constraint violation.
            3. Lower cumulative objective cost.
            4. Bacterium ID for deterministic tie-breaking.
        """
        return (
            bact.infeasible_visits,
            bact.cumulative_violation,
            bact.cumulative_health,
            bact.id,
        )

    def _perform_reproduction(self) -> tuple[list[int], list[int]]:
        """Retain healthiest S/2 bacteria, clone identical daughters, and reset health stats."""
        ranked = sorted(self._population, key=self.health_sort_key)
        half = self.config.population_size // 2
        survivors = ranked[:half]

        new_population: list[_BacteriumState] = []
        retained_ids: list[int] = []
        daughter_ids: list[int] = []

        for parent in survivors:
            parent.cumulative_health = 0.0
            parent.cumulative_violation = 0.0
            parent.infeasible_visits = 0
            parent.can_swim = False
            parent.swim_steps_taken = 0
            parent.last_direction = None
            parent.status_tag = "retained"
            new_population.append(parent)
            retained_ids.append(parent.id)

            daughter_id = self._next_bacterium_id
            self._next_bacterium_id += 1
            daughter = _BacteriumState(
                id=daughter_id,
                position=parent.position.copy(),
                evaluation=parent.evaluation.model_copy(deep=True),
                cumulative_health=0.0,
                cumulative_violation=0.0,
                infeasible_visits=0,
                last_direction=None,
                can_swim=False,
                swim_steps_taken=0,
                status_tag="reproduced",
            )
            new_population.append(daughter)
            daughter_ids.append(daughter_id)

        self._population = new_population
        return retained_ids, daughter_ids

    def _perform_elimination_dispersal(self) -> tuple[int, bool]:
        """Stochastically relocate bacteria with probability Ped within domain bounds."""
        dispersed_count = 0
        for bact in self._population:
            if float(self._rng.random()) < self.config.elimination_dispersal_prob:
                if not self.evaluator.can_evaluate(1):
                    return dispersed_count, True

                new_pos = self._rng.uniform(self.lower_bounds, self.upper_bounds)
                new_eval = self.evaluator.evaluate(new_pos)
                bact.id = self._next_bacterium_id
                self._next_bacterium_id += 1
                bact.position = new_pos
                bact.evaluation = new_eval
                bact.cumulative_health = 0.0
                bact.cumulative_violation = 0.0
                bact.infeasible_visits = 0
                bact.last_direction = None
                bact.can_swim = False
                bact.swim_steps_taken = 0
                bact.status_tag = "dispersed"
                dispersed_count += 1
            else:
                bact.status_tag = "retained"

        return dispersed_count, False

    def _build_budget_exhausted_event(self, description: str) -> OptimizationStepEvent:
        """Create the terminal BUDGET_EXHAUSTED event."""
        return self._build_event(
            phase=AlgorithmPhase.BUDGET_EXHAUSTED,
            description=description,
            is_terminal=True,
        )

    def _build_event(
        self,
        phase: AlgorithmPhase,
        description: str,
        is_terminal: bool = False,
    ) -> OptimizationStepEvent:
        """Assemble a serializable OptimizationStepEvent with 2D visualization coordinates."""
        self._global_step += 1
        assert self.evaluator.best_result is not None

        snapshots: list[BacteriumSnapshot] = []
        costs: list[float] = []
        feasible_count = 0

        for bact in self._population:
            proj = self.projection.project(bact.position)
            ev = bact.evaluation
            costs.append(ev.objective_cost)
            if ev.is_feasible:
                feasible_count += 1

            snapshots.append(
                BacteriumSnapshot(
                    id=bact.id,
                    position=[float(v) for v in bact.position],
                    evaluation=ev,
                    cost=ev.objective_cost,
                    display_fitness=ev.display_fitness,
                    cumulative_health=bact.cumulative_health,
                    cumulative_violation=bact.cumulative_violation,
                    infeasible_visits=bact.infeasible_visits,
                    is_feasible=ev.is_feasible,
                    projection_u=proj.u,
                    projection_v=proj.v,
                    normalized_u=proj.normalized_u,
                    normalized_v=proj.normalized_v,
                    last_direction=(
                        [float(v) for v in bact.last_direction]
                        if bact.last_direction is not None
                        else None
                    ),
                    swim_steps_taken=bact.swim_steps_taken,
                    status_tag=bact.status_tag,
                )
            )

        return OptimizationStepEvent(
            algorithm="bfo",
            phase=phase,
            chemotaxis_index=self._chemotaxis_idx,
            reproduction_index=self._reproduction_idx,
            elimination_dispersal_index=self._ed_idx,
            global_step=self._global_step,
            population_size=len(self._population),
            population=snapshots,
            best_candidate=self.evaluator.best_result,
            evaluations_used=self.evaluator.evaluations_used,
            max_evaluations=self.evaluator.max_evaluations,
            remaining_evaluations=self.evaluator.remaining_evaluations,
            mean_cost=float(np.mean(costs)) if costs else 0.0,
            feasible_count=feasible_count,
            event_description=description,
            elapsed_compute_ms=self._compute_seconds * 1000.0,
            is_terminal=is_terminal,
        )
