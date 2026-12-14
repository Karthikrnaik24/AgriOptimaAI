"""Abstract base interface for step-iterable optimization engines."""

from abc import ABC, abstractmethod
from typing import Any

from app.core.objective import ObjectiveEvaluator
from app.core.projection import DeterministicProjection
from app.schemas.algorithms import GaStepEvent, OptimizationStepEvent
from app.schemas.farm import FarmScenario


class BaseOptimizer(ABC):
    """Shared contract for step-by-step nature-inspired optimizers."""

    def __init__(self, scenario: FarmScenario, max_evaluations: int) -> None:
        self.scenario = scenario
        self.evaluator = ObjectiveEvaluator(scenario, max_evaluations=max_evaluations)
        self.projection = DeterministicProjection(scenario)

    @abstractmethod
    def initialize(self) -> OptimizationStepEvent | GaStepEvent:
        """Initialize the population and return the INITIALIZATION event."""

    @abstractmethod
    def step(self) -> OptimizationStepEvent | GaStepEvent:
        """Advance the optimizer by one atomic phase and return a step snapshot."""

    @abstractmethod
    def run(self) -> Any:
        """Execute the optimization to termination and return the full run summary."""

    @abstractmethod
    def reset(self) -> None:
        """Reset all optimizer state, RNG, and evaluation counters to initial defaults."""
