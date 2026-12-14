"""Validated Pydantic request, response, and WebSocket schemas for AgriOptima AI."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.algorithms import (
    BfoConfig,
    BfoRunResult,
    GaConfig,
    GaRunResult,
    OffspringPreview,
)
from app.schemas.farm import EvaluationResult, FarmScenario, ScenarioPresetId


class ScenarioResolveMixin(BaseModel):
    """Shared scenario selection fields accepting either a preset ID or custom scenario."""

    scenario_id: ScenarioPresetId = Field(
        default="balanced_farm",
        description="Built-in preset identifier (ignored when custom_scenario is provided).",
    )
    custom_scenario: FarmScenario | None = Field(
        default=None,
        description="Optional validated custom 5-zone farm configuration.",
    )


class ScenarioValidationRequest(BaseModel):
    """Payload to validate a custom 5-zone farm configuration and inspect analytical metrics."""

    scenario: FarmScenario


class ScenarioValidationResponse(BaseModel):
    """Validation result with analytical target water demand for educational reference."""

    valid: bool = True
    scenario: FarmScenario
    target_irrigation_mm: list[float]
    target_total_water_m3: float
    target_is_feasible: bool


class BfoSimulationRequest(ScenarioResolveMixin):
    """Request payload to run a synchronous BFO optimization."""

    config: BfoConfig = Field(default_factory=BfoConfig)


class GaSimulationRequest(ScenarioResolveMixin):
    """Request payload to run a synchronous GA optimization."""

    config: GaConfig = Field(default_factory=GaConfig)


class ConvergencePoint(BaseModel):
    """Single point on a convergence curve indexed by function evaluations."""

    evaluation: int = Field(..., ge=1)
    best_cost: float
    display_fitness: float
    is_feasible: bool
    total_water_m3: float
    moisture_satisfaction_pct: float


class AlgorithmSummaryMetrics(BaseModel):
    """Normalized performance metrics for one completed optimization run."""

    algorithm: Literal["bfo", "ga"]
    evaluations_used: int = Field(..., ge=0)
    max_evaluations: int = Field(..., ge=1)
    iterations_or_generations: int = Field(..., ge=0)
    iteration_label: Literal["chemotactic_steps", "generations"]
    elapsed_compute_ms: float = Field(..., ge=0.0)
    first_target_evaluation: int | None = None
    best_candidate: EvaluationResult
    convergence_curve: list[ConvergencePoint]


class BfoSimulationResponse(BaseModel):
    """Complete synchronous BFO simulation response."""

    scenario: FarmScenario
    summary: AlgorithmSummaryMetrics
    run_result: BfoRunResult


class GaSimulationResponse(BaseModel):
    """Complete synchronous GA simulation response."""

    scenario: FarmScenario
    summary: AlgorithmSummaryMetrics
    run_result: GaRunResult


class SingleComparisonRequest(ScenarioResolveMixin):
    """Paired single-seed comparison request enforcing identical scenario, seed, and FE budget."""

    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    max_evaluations: int = Field(default=2000, ge=2, le=100_000)
    bfo_config: BfoConfig | None = None
    ga_config: GaConfig | None = None


class SingleComparisonResponse(BaseModel):
    """Paired BFO vs GA single-seed comparison output."""

    scenario: FarmScenario
    seed: int
    max_evaluations: int
    bfo: AlgorithmSummaryMetrics
    ga: AlgorithmSummaryMetrics
    winner: Literal["bfo", "ga", "tie"]
    academic_note: str


class BatchComparisonRequest(ScenarioResolveMixin):
    """Multi-seed statistical benchmark request across paired seeds."""

    num_seeds: int = Field(default=20, ge=2, le=100)
    base_seed: int = Field(default=1, ge=0, le=1_000_000)
    max_evaluations: int = Field(default=2000, ge=2, le=100_000)
    bfo_config: BfoConfig | None = None
    ga_config: GaConfig | None = None


class SeedTrialResult(BaseModel):
    """Paired results for a single random seed inside a multi-seed batch benchmark."""

    seed: int
    bfo_cost: float
    bfo_feasible: bool
    bfo_water_m3: float
    bfo_satisfaction_pct: float
    bfo_time_ms: float
    bfo_evals: int
    bfo_target_fe: int | None
    ga_cost: float
    ga_feasible: bool
    ga_water_m3: float
    ga_satisfaction_pct: float
    ga_time_ms: float
    ga_evals: int
    ga_target_fe: int | None
    winner: Literal["bfo", "ga", "tie"]


class AlgorithmAggregateStats(BaseModel):
    """Aggregate statistical performance across multi-seed experimental runs."""

    algorithm: Literal["bfo", "ga"]
    mean_cost: float
    std_cost: float
    median_cost: float
    best_cost: float
    worst_cost: float
    mean_execution_time_ms: float
    mean_water_m3: float
    mean_satisfaction_pct: float
    feasibility_rate_pct: float
    target_attainment_rate_pct: float
    mean_evaluations_to_target: float | None
    win_count: int
    win_rate_pct: float


class MeanConvergencePoint(BaseModel):
    """Mean and standard deviation of best-so-far cost at a given FE checkpoint."""

    evaluation: int
    mean_cost: float
    std_cost: float


class BatchComparisonResponse(BaseModel):
    """Complete multi-seed benchmark response with per-seed and aggregate statistics."""

    scenario: FarmScenario
    num_seeds: int
    seeds: list[int]
    max_evaluations: int
    bfo_stats: AlgorithmAggregateStats
    ga_stats: AlgorithmAggregateStats
    tie_count: int
    overall_winner: Literal["bfo", "ga", "tie"]
    mean_convergence_bfo: list[MeanConvergencePoint]
    mean_convergence_ga: list[MeanConvergencePoint]
    seed_results: list[SeedTrialResult]
    academic_summary: str


# ---------------------------------------------------------------------------
# WebSocket command and frame schemas
# ---------------------------------------------------------------------------

SimulationMode = Literal["bfo", "ga", "dual"]
WsAction = Literal[
    "INIT", "PLAY", "PAUSE", "STEP", "RESET", "UPDATE_SPEED", "DISCONNECT", "PING"
]


class WsClientCommand(BaseModel):
    """Validated WebSocket command sent from frontend client to server."""

    action: WsAction
    mode: SimulationMode = "bfo"
    scenario_id: ScenarioPresetId = "balanced_farm"
    custom_scenario: FarmScenario | None = None
    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    max_evaluations: int = Field(default=2000, ge=2, le=100_000)
    bfo_config: BfoConfig | None = None
    ga_config: GaConfig | None = None
    interval_ms: int = Field(default=120, ge=10, le=5000)

    @field_validator("action", mode="before")
    @classmethod
    def normalize_action(cls, value: object) -> object:
        """Accept case-insensitive command names and normalize to uppercase."""
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @model_validator(mode="after")
    def validate_init_mode(self) -> "WsClientCommand":
        """Ensure mode is valid when initializing a simulation."""
        if self.mode not in ("bfo", "ga", "dual"):
            raise ValueError(f"Unsupported simulation mode: {self.mode}")
        return self


class WsPopulationMember(BaseModel):
    """Unified JSON-serializable bacterium or chromosome state for Canvas rendering."""

    id: int
    vector: list[float] = Field(..., min_length=5, max_length=5)
    projection_u: float
    projection_v: float
    normalized_u: float
    normalized_v: float
    cost: float
    display_fitness: float
    is_feasible: bool
    constraint_violation: float
    water_consumption_m3: float
    moisture_satisfaction_pct: float
    status_tag: str
    is_elite: bool = False
    parent_ids: list[int] | None = None
    swim_steps_taken: int = 0
    last_direction: list[float] | None = None
    cumulative_health: float | None = None


class WsAlgorithmState(BaseModel):
    """Real-time state slice for one optimizer inside a WebSocket frame."""

    algorithm: Literal["bfo", "ga"]
    phase: str
    iteration_or_generation: int
    iteration_label: Literal["chemotaxis_steps", "generations"]
    chemotaxis_index: int | None = None
    reproduction_index: int | None = None
    elimination_dispersal_index: int | None = None
    generation: int | None = None
    evaluations_used: int
    max_evaluations: int
    remaining_evaluations: int
    population_size: int
    population: list[WsPopulationMember]
    offspring_preview: list[OffspringPreview] = Field(default_factory=list)
    selected_parent_ids: list[int] = Field(default_factory=list)
    elite_ids: list[int] = Field(default_factory=list)
    best_candidate: EvaluationResult
    best_cost: float
    water_consumption_m3: float
    moisture_satisfaction_pct: float
    mean_cost: float
    worst_cost: float | None = None
    diversity_std: float | None = None
    feasible_count: int
    convergence_history: list[ConvergencePoint]
    event_description: str
    is_completed: bool
    elapsed_compute_ms: float


class WsSimulationFrame(BaseModel):
    """Structured WebSocket server frame for bfo, ga, and dual simulation modes."""

    type: Literal["frame", "ack", "error"] = "frame"
    mode: SimulationMode
    algorithm: Literal["bfo", "ga", "dual"]
    session_status: Literal[
        "initialized", "playing", "paused", "completed", "reset", "disconnected", "error"
    ]
    interval_ms: int
    # Top-level summary fields (populated for single mode, or primary status for dual mode)
    phase: str | None = None
    iteration_or_generation: int | None = None
    evaluations_used: int | None = None
    max_evaluations: int | None = None
    event_description: str | None = None
    is_completed: bool = False
    elapsed_compute_ms: float = 0.0
    # Separate full algorithm payloads
    bfo: WsAlgorithmState | None = None
    ga: WsAlgorithmState | None = None
    comparison_winner: Literal["bfo", "ga", "tie"] | None = None
    message: str | None = None
