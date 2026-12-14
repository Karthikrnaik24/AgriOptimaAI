"""REST endpoints for synchronous BFO and GA optimization runs."""

import asyncio

from fastapi import APIRouter, HTTPException, status

from app.experiments.benchmark import resolve_scenario, run_bfo_experiment, run_ga_experiment
from app.schemas.responses import (
    BfoSimulationRequest,
    BfoSimulationResponse,
    GaSimulationRequest,
    GaSimulationResponse,
)

router = APIRouter(prefix="/simulate", tags=["simulation"])


@router.post("/bfo", response_model=BfoSimulationResponse)
async def simulate_bfo(payload: BfoSimulationRequest) -> BfoSimulationResponse:
    """Run Bacterial Foraging Optimization in a worker thread and return real results."""
    try:
        scenario = resolve_scenario(payload.scenario_id, payload.custom_scenario)
        run_result, summary = await asyncio.to_thread(
            run_bfo_experiment, scenario, payload.config
        )
    except (KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    return BfoSimulationResponse(
        scenario=scenario,
        summary=summary,
        run_result=run_result,
    )


@router.post("/ga", response_model=GaSimulationResponse)
async def simulate_ga(payload: GaSimulationRequest) -> GaSimulationResponse:
    """Run Genetic Algorithm optimization in a worker thread and return real results."""
    try:
        scenario = resolve_scenario(payload.scenario_id, payload.custom_scenario)
        run_result, summary = await asyncio.to_thread(
            run_ga_experiment, scenario, payload.config
        )
    except (KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    return GaSimulationResponse(
        scenario=scenario,
        summary=summary,
        run_result=run_result,
    )
