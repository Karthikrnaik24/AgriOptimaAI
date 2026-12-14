"""REST endpoints for listing, inspecting, and validating 5-zone farm scenarios."""

from fastapi import APIRouter, HTTPException, status

from app.core.domain import (
    AgriculturalDomain,
    get_scenario_preset,
    list_scenario_presets,
)
from app.schemas.farm import FarmScenario
from app.schemas.responses import ScenarioValidationRequest, ScenarioValidationResponse

router = APIRouter(prefix="/scenarios", tags=["scenarios"])


@router.get("", response_model=list[FarmScenario])
async def get_scenarios() -> list[FarmScenario]:
    """Return all built-in synthetic educational 5-zone farm scenarios."""
    return list_scenario_presets()


@router.get("/{scenario_id}", response_model=FarmScenario)
async def get_scenario_detail(scenario_id: str) -> FarmScenario:
    """Return detailed configuration for one built-in farm scenario."""
    try:
        return get_scenario_preset(scenario_id)  # type: ignore[arg-type]
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown scenario_id '{scenario_id}'.",
        ) from exc


@router.post("/validate", response_model=ScenarioValidationResponse)
async def validate_scenario(payload: ScenarioValidationRequest) -> ScenarioValidationResponse:
    """Validate a custom 5-zone farm configuration and compute analytical target demand."""
    domain = AgriculturalDomain(payload.scenario)
    target_depths = domain.compute_target_irrigation_depths()
    target_total_water = domain.compute_total_water_m3(target_depths)
    in_bounds = bool(
        (target_depths >= domain.min_irrigation_mm).all()
        and (target_depths <= domain.max_irrigation_mm).all()
    )
    target_is_feasible = in_bounds and (target_total_water <= domain.reservoir_capacity_m3)

    return ScenarioValidationResponse(
        valid=True,
        scenario=payload.scenario,
        target_irrigation_mm=[float(v) for v in target_depths],
        target_total_water_m3=float(target_total_water),
        target_is_feasible=target_is_feasible,
    )
