"""Pydantic schemas for the 5-zone agricultural irrigation domain and evaluations."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ZoneConfig(BaseModel):
    """Configuration for a single agricultural irrigation zone."""

    name: str = Field(..., min_length=1, description="Zone identifier label.")
    crop_name: str = Field(..., min_length=1, description="Crop grown in this zone.")
    area_m2: float = Field(..., gt=0.0, description="Irrigated zone area in square metres.")
    initial_moisture_pct: float = Field(
        ..., ge=0.0, le=100.0, description="Initial volumetric soil moisture (%)."
    )
    target_moisture_pct: float = Field(
        ..., ge=0.0, le=100.0, description="Optimal target soil moisture (%)."
    )
    lower_moisture_pct: float = Field(
        ..., ge=0.0, le=100.0, description="Lower comfort soil moisture threshold (%)."
    )
    upper_moisture_pct: float = Field(
        ..., ge=0.0, le=100.0, description="Upper comfort soil moisture threshold (%)."
    )
    root_depth_mm: float = Field(..., gt=0.0, description="Effective crop root depth (mm).")
    evapotranspiration_mm: float = Field(
        ..., ge=0.0, description="Expected evapotranspiration loss over cycle (mm)."
    )
    irrigation_efficiency: float = Field(
        ..., gt=0.0, le=1.0, description="Application efficiency ratio in (0, 1]."
    )
    min_irrigation_mm: float = Field(
        ..., ge=0.0, description="Minimum allowed irrigation depth (mm)."
    )
    max_irrigation_mm: float = Field(
        ..., gt=0.0, description="Maximum allowed irrigation depth (mm)."
    )
    sensitivity_weight: float = Field(
        ..., gt=0.0, description="Crop yield sensitivity weight to moisture stress."
    )

    @model_validator(mode="after")
    def validate_thresholds(self) -> "ZoneConfig":
        """Ensure moisture comfort bands and irrigation bounds are logically ordered."""
        if not (self.lower_moisture_pct < self.upper_moisture_pct):
            raise ValueError(
                f"Zone '{self.crop_name}': lower_moisture_pct must be strictly less than upper_moisture_pct."
            )
        if not (self.lower_moisture_pct <= self.target_moisture_pct <= self.upper_moisture_pct):
            raise ValueError(
                f"Zone '{self.crop_name}': target_moisture_pct must lie within [lower_moisture_pct, upper_moisture_pct]."
            )
        if self.max_irrigation_mm < self.min_irrigation_mm:
            raise ValueError(
                f"Zone '{self.crop_name}': max_irrigation_mm must be >= min_irrigation_mm."
            )
        return self


class ObjectiveWeights(BaseModel):
    """Configurable weights and penalty coefficients for the shared objective function."""

    w_moisture: float = Field(default=0.75, ge=0.0, description="Weight on J_moisture.")
    w_water: float = Field(default=0.20, ge=0.0, description="Weight on J_water.")
    w_balance: float = Field(default=0.05, ge=0.0, description="Weight on J_balance.")
    under_moisture_penalty: float = Field(
        default=4.0,
        ge=0.0,
        description="Additional penalty multiplier when final moisture falls below lower_moisture_pct.",
    )
    over_moisture_penalty: float = Field(
        default=2.5,
        ge=0.0,
        description="Additional penalty multiplier when final moisture exceeds upper_moisture_pct.",
    )

    @model_validator(mode="after")
    def validate_weight_sum(self) -> "ObjectiveWeights":
        """Ensure at least one objective term has positive weight."""
        total = self.w_moisture + self.w_water + self.w_balance
        if total <= 0.0:
            raise ValueError("Sum of objective weights (w_moisture + w_water + w_balance) must be positive.")
        return self


ScenarioPresetId = Literal["balanced_farm", "drought_stress", "strict_water_cap", "custom"]


class FarmScenario(BaseModel):
    """Complete 5-zone smart irrigation scenario definition."""

    id: ScenarioPresetId = Field(..., description="Preset or custom scenario identifier.")
    name: str = Field(..., min_length=1, description="Human-readable scenario name.")
    description: str = Field(..., min_length=1, description="Educational scenario summary.")
    data_disclaimer: str = Field(
        default=(
            "Synthetic educational simulation data created for Nature-Inspired "
            "Computation study; not real farm sensor measurements."
        ),
        description="Explicit notice identifying data as synthetic educational simulation data.",
    )
    is_synthetic_educational: bool = Field(
        default=True,
        description="Confirms scenario parameters are synthetic educational simulation data.",
    )
    reservoir_capacity_m3: float = Field(
        ..., gt=0.0, description="Total available irrigation water capacity (m^3)."
    )
    target_benchmark_cost: float = Field(
        ..., gt=0.0, description="Predefined target objective cost for time-to-target benchmarking."
    )
    zones: list[ZoneConfig] = Field(
        ..., min_length=5, max_length=5, description="Exactly five agricultural zones."
    )
    objective_weights: ObjectiveWeights = Field(
        default_factory=ObjectiveWeights,
        description="Shared weights and penalties for objective evaluation.",
    )


class ObjectiveComponents(BaseModel):
    """Breakdown of individual objective components before and after weighting."""

    j_moisture: float
    j_water: float
    j_balance: float
    weighted_moisture: float
    weighted_water: float
    weighted_balance: float
    under_penalty_total: float
    over_penalty_total: float


class EvaluationResult(BaseModel):
    """Complete metrics produced by ObjectiveEvaluator for one candidate vector X."""

    decision_vector: list[float] = Field(..., min_length=5, max_length=5)
    objective_cost: float
    display_fitness: float
    final_moisture_pct: list[float] = Field(..., min_length=5, max_length=5)
    zone_water_m3: list[float] = Field(..., min_length=5, max_length=5)
    total_water_m3: float
    water_violation_m3: float
    bounds_violation_mm: float
    normalized_water_violation: float
    normalized_bounds_violation: float
    total_normalized_violation: float
    is_feasible: bool
    moisture_satisfaction_pct: float
    zone_satisfaction_pct: list[float] = Field(..., min_length=5, max_length=5)
    components: ObjectiveComponents
