"""REST endpoints for paired single-seed and multi-seed BFO vs GA benchmarking."""

import asyncio

from fastapi import APIRouter, HTTPException, status

from app.experiments.benchmark import (
    resolve_scenario,
    run_batch_benchmark,
    run_single_comparison,
)
from app.schemas.responses import (
    BatchComparisonRequest,
    BatchComparisonResponse,
    SingleComparisonRequest,
    SingleComparisonResponse,
)

router = APIRouter(prefix="/compare", tags=["comparison"])


@router.post("/single", response_model=SingleComparisonResponse)
async def compare_single(payload: SingleComparisonRequest) -> SingleComparisonResponse:
    """Run BFO and GA independently on identical scenario, seed, and evaluation budget."""
    try:
        scenario = resolve_scenario(payload.scenario_id, payload.custom_scenario)
        return await asyncio.to_thread(
            run_single_comparison,
            scenario,
            payload.seed,
            payload.max_evaluations,
            payload.bfo_config,
            payload.ga_config,
        )
    except (KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc


@router.post("/batch", response_model=BatchComparisonResponse)
async def compare_batch(payload: BatchComparisonRequest) -> BatchComparisonResponse:
    """Execute paired multi-seed experiments in a worker thread without blocking FastAPI."""
    try:
        scenario = resolve_scenario(payload.scenario_id, payload.custom_scenario)
        return await asyncio.to_thread(
            run_batch_benchmark,
            scenario,
            payload.num_seeds,
            payload.base_seed,
            payload.max_evaluations,
            payload.bfo_config,
            payload.ga_config,
        )
    except (KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
