"""Pydantic schemas for BFO configuration, population snapshots, and step events."""

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.farm import EvaluationResult


class AlgorithmPhase(str, Enum):
    """Atomic execution phases emitted by step-iterable optimization engines."""

    INITIALIZATION = "INITIALIZATION"
    CHEMOTAXIS_TUMBLE = "CHEMOTAXIS_TUMBLE"
    CHEMOTAXIS_SWIM = "CHEMOTAXIS_SWIM"
    REPRODUCTION = "REPRODUCTION"
    ELIMINATION_DISPERSAL = "ELIMINATION_DISPERSAL"
    SELECTION = "SELECTION"
    CROSSOVER = "CROSSOVER"
    MUTATION = "MUTATION"
    GENERATION_REPLACEMENT = "GENERATION_REPLACEMENT"
    COMPLETED = "COMPLETED"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"


class BfoConfig(BaseModel):
    """Validated configuration for Bacterial Foraging Optimization (BFO)."""

    population_size: int = Field(
        default=20,
        ge=2,
        le=200,
        description="Number of bacteria S (must be an even integer >= 2).",
    )
    chemotactic_steps: int = Field(
        default=10,
        ge=1,
        le=200,
        description="Number of chemotactic steps Nc per reproduction cycle.",
    )
    swim_length: int = Field(
        default=4,
        ge=0,
        le=50,
        description="Maximum additional swimming steps Ns after an accepted tumble.",
    )
    reproduction_steps: int = Field(
        default=4,
        ge=1,
        le=100,
        description="Number of reproduction steps Nre per elimination-dispersal event.",
    )
    elimination_dispersal_steps: int = Field(
        default=2,
        ge=1,
        le=50,
        description="Number of elimination-dispersal events Ned.",
    )
    elimination_dispersal_prob: float = Field(
        default=0.15,
        ge=0.0,
        le=1.0,
        description="Probability Ped of eliminating and dispersing each bacterium.",
    )
    step_size: float = Field(
        default=0.08,
        gt=0.0,
        le=1.0,
        description="Normalized chemotactic step size C as a fraction of each zone's irrigation range.",
    )
    seed: int = Field(
        default=42,
        ge=0,
        le=2_147_483_647,
        description="Reproducible random seed for NumPy Generator.",
    )
    max_evaluations: int = Field(
        default=2000,
        ge=2,
        le=100_000,
        description="Strict maximum objective function evaluation budget.",
    )

    @model_validator(mode="after")
    def validate_bfo_constraints(self) -> "BfoConfig":
        """Enforce even population size and sufficient budget to initialize population."""
        if self.population_size % 2 != 0:
            raise ValueError(
                f"population_size (S) must be an even integer, got {self.population_size}."
            )
        if self.max_evaluations < self.population_size:
            raise ValueError(
                f"max_evaluations ({self.max_evaluations}) must be at least "
                f"population_size ({self.population_size}) to initialize the population."
            )
        return self


class BacteriumSnapshot(BaseModel):
    """Serializable state of a single bacterium at an atomic simulation step."""

    id: int = Field(..., ge=1)
    position: list[float] = Field(..., min_length=5, max_length=5)
    evaluation: EvaluationResult
    cost: float
    display_fitness: float
    cumulative_health: float
    cumulative_violation: float
    infeasible_visits: int = Field(..., ge=0)
    is_feasible: bool
    projection_u: float
    projection_v: float
    normalized_u: float
    normalized_v: float
    last_direction: list[float] | None = None
    swim_steps_taken: int = Field(default=0, ge=0)
    status_tag: str = Field(default="initialized")


class OptimizationStepEvent(BaseModel):
    """Structured snapshot emitted at each atomic phase of an optimization run."""

    algorithm: Literal["bfo"]
    phase: AlgorithmPhase
    chemotaxis_index: int = Field(..., ge=0)
    reproduction_index: int = Field(..., ge=0)
    elimination_dispersal_index: int = Field(..., ge=0)
    global_step: int = Field(..., ge=0)
    population_size: int = Field(..., ge=1)
    population: list[BacteriumSnapshot]
    best_candidate: EvaluationResult
    evaluations_used: int = Field(..., ge=0)
    max_evaluations: int = Field(..., ge=1)
    remaining_evaluations: int = Field(..., ge=0)
    mean_cost: float
    feasible_count: int = Field(..., ge=0)
    event_description: str
    elapsed_compute_ms: float = Field(..., ge=0.0)
    is_terminal: bool = False


class BfoRunResult(BaseModel):
    """Summary returned by a completed BFO run."""

    config: BfoConfig
    final_event: OptimizationStepEvent
    best_candidate: EvaluationResult
    evaluations_used: int
    max_evaluations: int
    first_target_evaluation: int | None
    elapsed_compute_ms: float
    total_steps: int
    events_summary: list[dict[str, int | float | str | bool]]


class GaConfig(BaseModel):
    """Validated configuration for real-coded continuous Genetic Algorithm (GA)."""

    population_size: int = Field(
        default=20,
        ge=2,
        le=200,
        description="Number of chromosomes in each generation (>= 2).",
    )
    max_evaluations: int = Field(
        default=2000,
        ge=2,
        le=100_000,
        description="Strict maximum objective function evaluation budget.",
    )
    max_generations: int | None = Field(
        default=None,
        ge=1,
        le=10_000,
        description="Optional generation limit; when None, runs until FE budget is exhausted.",
    )
    crossover_probability: float = Field(
        default=0.85,
        ge=0.0,
        le=1.0,
        description="Probability of applying Simulated Binary Crossover (SBX) to a parent pair.",
    )
    mutation_probability: float = Field(
        default=0.10,
        ge=0.0,
        le=1.0,
        description="Per-gene probability of applying Gaussian mutation.",
    )
    mutation_scale: float = Field(
        default=0.08,
        gt=0.0,
        le=1.0,
        description="Gaussian mutation std dev as a fraction of each zone's irrigation range.",
    )
    tournament_size: int = Field(
        default=3,
        ge=2,
        le=200,
        description="Number of chromosomes competing in each tournament selection.",
    )
    elitism_count: int = Field(
        default=2,
        ge=0,
        le=199,
        description="Number of top chromosomes carried unchanged into the next generation.",
    )
    eta_c: float = Field(
        default=15.0,
        gt=0.0,
        le=100.0,
        description="SBX distribution index (higher values produce offspring closer to parents).",
    )
    seed: int = Field(
        default=42,
        ge=0,
        le=2_147_483_647,
        description="Reproducible random seed for NumPy Generator.",
    )

    @model_validator(mode="after")
    def validate_ga_constraints(self) -> "GaConfig":
        """Enforce elitism, tournament size, and initial population budget rules."""
        if self.elitism_count >= self.population_size:
            raise ValueError(
                f"elitism_count ({self.elitism_count}) must be between 0 and "
                f"population_size - 1 ({self.population_size - 1})."
            )
        if self.tournament_size > self.population_size:
            raise ValueError(
                f"tournament_size ({self.tournament_size}) cannot exceed "
                f"population_size ({self.population_size})."
            )
        if self.max_evaluations < self.population_size:
            raise ValueError(
                f"max_evaluations ({self.max_evaluations}) must be at least "
                f"population_size ({self.population_size}) to initialize the population."
            )
        return self


class ChromosomeSnapshot(BaseModel):
    """Serializable state of a single evaluated chromosome in the 5D irrigation space."""

    id: int = Field(..., ge=1)
    genes: list[float] = Field(..., min_length=5, max_length=5)
    evaluation: EvaluationResult
    objective_cost: float
    display_fitness: float
    is_feasible: bool
    constraint_violation: float
    water_consumption_m3: float
    moisture_satisfaction_pct: float
    projection_u: float
    projection_v: float
    normalized_u: float
    normalized_v: float
    is_elite: bool = False
    parent_ids: list[int] | None = None
    status_tag: str = Field(default="initialized")


class OffspringPreview(BaseModel):
    """Unevaluated offspring state emitted during CROSSOVER and MUTATION visualization phases."""

    genes: list[float] = Field(..., min_length=5, max_length=5)
    parent_ids: list[int] = Field(..., min_length=2, max_length=2)
    crossed: bool = False
    mutated_gene_indices: list[int] = Field(default_factory=list)
    projection_u: float
    projection_v: float
    normalized_u: float
    normalized_v: float


class GaStepEvent(BaseModel):
    """Structured snapshot emitted at each atomic phase of a GA run."""

    algorithm: Literal["ga"] = "ga"
    phase: AlgorithmPhase
    generation: int = Field(..., ge=0)
    global_step: int = Field(..., ge=0)
    population_size: int = Field(..., ge=1)
    population: list[ChromosomeSnapshot]
    offspring_preview: list[OffspringPreview] = Field(default_factory=list)
    selected_parent_ids: list[int] = Field(default_factory=list)
    elite_ids: list[int] = Field(default_factory=list)
    best_candidate: EvaluationResult
    evaluations_used: int = Field(..., ge=0)
    max_evaluations: int = Field(..., ge=1)
    remaining_evaluations: int = Field(..., ge=0)
    mean_cost: float
    worst_cost: float
    diversity_std: float = Field(..., ge=0.0)
    feasible_count: int = Field(..., ge=0)
    event_description: str
    elapsed_compute_ms: float = Field(..., ge=0.0)
    is_terminal: bool = False


class GaRunResult(BaseModel):
    """Summary returned by a completed GA run."""

    config: GaConfig
    final_event: GaStepEvent
    best_candidate: EvaluationResult
    evaluations_used: int
    max_evaluations: int
    generations_completed: int
    first_target_evaluation: int | None
    elapsed_compute_ms: float
    total_steps: int
    events_summary: list[dict[str, int | float | str | bool]]
