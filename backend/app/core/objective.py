"""Shared objective function, feasibility-first comparison, and FE budget enforcement."""

from dataclasses import dataclass

import numpy as np

from app.core.domain import AgriculturalDomain
from app.schemas.farm import EvaluationResult, FarmScenario, ObjectiveComponents

FEASIBILITY_TOLERANCE = 1e-9
COMPARISON_EPSILON = 1e-12


class EvaluationBudgetExhaustedError(RuntimeError):
    """Raised when an optimizer attempts an evaluation after exhausting its FE budget."""


def compare_candidates(a: EvaluationResult, b: EvaluationResult) -> int:
    """Compare two candidate evaluations using feasibility-first ranking.

    Returns:
        -1 if candidate `a` is strictly preferred over `b`,
        +1 if candidate `b` is strictly preferred over `a`,
         0 if they are equivalent under tolerance.
    """
    if a.is_feasible and not b.is_feasible:
        return -1
    if b.is_feasible and not a.is_feasible:
        return 1

    if a.is_feasible and b.is_feasible:
        if a.objective_cost < b.objective_cost - COMPARISON_EPSILON:
            return -1
        if a.objective_cost > b.objective_cost + COMPARISON_EPSILON:
            return 1
        return 0

    # Both infeasible: compare normalized total constraint violation first, then objective cost.
    if a.total_normalized_violation < b.total_normalized_violation - COMPARISON_EPSILON:
        return -1
    if a.total_normalized_violation > b.total_normalized_violation + COMPARISON_EPSILON:
        return 1
    if a.objective_cost < b.objective_cost - COMPARISON_EPSILON:
        return -1
    if a.objective_cost > b.objective_cost + COMPARISON_EPSILON:
        return 1
    return 0


def is_better_candidate(
    candidate: EvaluationResult, incumbent: EvaluationResult | None
) -> bool:
    """Return True iff `candidate` strictly outranks `incumbent` via feasibility-first rules."""
    if incumbent is None:
        return True
    return compare_candidates(candidate, incumbent) < 0


@dataclass(frozen=True)
class EvaluationTracePoint:
    """Best-so-far snapshot recorded at a specific cumulative function evaluation."""

    evaluation: int
    best_objective_cost: float
    best_display_fitness: float
    best_is_feasible: bool
    best_total_water_m3: float
    best_moisture_satisfaction_pct: float
    best_total_violation: float


class ObjectiveEvaluator:
    """Shared objective evaluator with exact FE counting and strict budget enforcement.

    Each optimization algorithm instance must receive its own independent ObjectiveEvaluator
    built from the identical FarmScenario and max_evaluations budget so FE counters remain
    isolated while mathematical evaluation and ranking remain 100% identical.
    """

    def __init__(self, scenario: FarmScenario, max_evaluations: int = 2000) -> None:
        if max_evaluations <= 0:
            raise ValueError("max_evaluations must be a positive integer.")

        self.scenario = scenario
        self.domain = AgriculturalDomain(scenario)
        self.weights = scenario.objective_weights
        self.max_evaluations = int(max_evaluations)
        self.evaluations_used: int = 0
        self.feasible_evaluations: int = 0
        self.best_result: EvaluationResult | None = None
        self.first_target_evaluation: int | None = None
        self.trace: list[EvaluationTracePoint] = []

    @property
    def remaining_evaluations(self) -> int:
        """Number of remaining function evaluations in the budget."""
        return max(0, self.max_evaluations - self.evaluations_used)

    @property
    def is_budget_exhausted(self) -> bool:
        """Return True when no further evaluations are permitted."""
        return self.evaluations_used >= self.max_evaluations

    def can_evaluate(self, count: int = 1) -> bool:
        """Return True if at least `count` evaluations remain within budget."""
        return self.evaluations_used + count <= self.max_evaluations

    def evaluate(self, decision_vector: np.ndarray | list[float]) -> EvaluationResult:
        """Evaluate a 5D irrigation depth vector X without clipping invalid values.

        Raises:
            EvaluationBudgetExhaustedError: If the evaluation budget is already exhausted.
            ValueError: If `decision_vector` does not have shape (5,) or contains non-finite values.
        """
        if self.is_budget_exhausted:
            raise EvaluationBudgetExhaustedError(
                f"Evaluation budget exhausted ({self.evaluations_used}/{self.max_evaluations})."
            )

        x = np.asarray(decision_vector, dtype=np.float64)
        if x.shape != (self.domain.num_zones,):
            raise ValueError(
                f"Decision vector must have shape ({self.domain.num_zones},), got {x.shape}."
            )
        if not np.all(np.isfinite(x)):
            raise ValueError("Decision vector must contain only finite numerical values.")

        # Count the genuine evaluation before computing result.
        self.evaluations_used += 1

        final_moisture = self.domain.compute_final_moisture(x)
        half_band = self.domain.comfort_half_band_pct
        norm_error = (final_moisture - self.domain.target_moisture_pct) / half_band

        under_excess = np.maximum(0.0, (self.domain.lower_moisture_pct - final_moisture) / half_band)
        over_excess = np.maximum(0.0, (final_moisture - self.domain.upper_moisture_pct) / half_band)

        under_penalties = self.weights.under_moisture_penalty * (under_excess ** 2)
        over_penalties = self.weights.over_moisture_penalty * (over_excess ** 2)

        sens = self.domain.sensitivity_weights
        sens_sum = float(np.sum(sens))
        per_zone_moisture_cost = (norm_error ** 2) + under_penalties + over_penalties

        j_moisture = float(np.sum(sens * per_zone_moisture_cost) / sens_sum)
        under_penalty_total = float(np.sum(sens * under_penalties) / sens_sum)
        over_penalty_total = float(np.sum(sens * over_penalties) / sens_sum)

        zone_water = self.domain.compute_zone_water_m3(x)
        total_water = float(np.sum(zone_water))
        j_water = total_water / self.domain.reservoir_capacity_m3

        j_balance = float(np.var(norm_error))

        weighted_moisture = self.weights.w_moisture * j_moisture
        weighted_water = self.weights.w_water * j_water
        weighted_balance = self.weights.w_balance * j_balance

        objective_cost = float(weighted_moisture + weighted_water + weighted_balance)
        display_fitness = float(1.0 / (1.0 + objective_cost))

        # Constraint violations (computed directly on unclipped X).
        low_viol = np.maximum(0.0, self.domain.min_irrigation_mm - x)
        high_viol = np.maximum(0.0, x - self.domain.max_irrigation_mm)
        per_zone_bounds_viol = low_viol + high_viol
        bounds_violation_mm = float(np.sum(per_zone_bounds_viol))
        normalized_bounds_violation = float(
            np.mean(per_zone_bounds_viol / self.domain.irrigation_span_mm)
        )

        water_violation_m3 = float(max(0.0, total_water - self.domain.reservoir_capacity_m3))
        normalized_water_violation = water_violation_m3 / self.domain.reservoir_capacity_m3
        total_normalized_violation = float(normalized_water_violation + normalized_bounds_violation)

        is_feasible = bool(
            water_violation_m3 <= FEASIBILITY_TOLERANCE
            and bounds_violation_mm <= FEASIBILITY_TOLERANCE
        )
        if is_feasible:
            self.feasible_evaluations += 1

        abs_err = np.abs(norm_error)
        zone_sat = 100.0 * np.maximum(
            0.0, 1.0 - 0.25 * abs_err - 0.50 * np.maximum(0.0, abs_err - 1.0)
        )
        moisture_satisfaction_pct = float(np.mean(zone_sat))

        result = EvaluationResult(
            decision_vector=[float(v) for v in x],
            objective_cost=objective_cost,
            display_fitness=display_fitness,
            final_moisture_pct=[float(v) for v in final_moisture],
            zone_water_m3=[float(v) for v in zone_water],
            total_water_m3=total_water,
            water_violation_m3=water_violation_m3,
            bounds_violation_mm=bounds_violation_mm,
            normalized_water_violation=normalized_water_violation,
            normalized_bounds_violation=normalized_bounds_violation,
            total_normalized_violation=total_normalized_violation,
            is_feasible=is_feasible,
            moisture_satisfaction_pct=moisture_satisfaction_pct,
            zone_satisfaction_pct=[float(v) for v in zone_sat],
            components=ObjectiveComponents(
                j_moisture=j_moisture,
                j_water=j_water,
                j_balance=j_balance,
                weighted_moisture=weighted_moisture,
                weighted_water=weighted_water,
                weighted_balance=weighted_balance,
                under_penalty_total=under_penalty_total,
                over_penalty_total=over_penalty_total,
            ),
        )

        if is_better_candidate(result, self.best_result):
            self.best_result = result

        if (
            self.first_target_evaluation is None
            and self.best_result is not None
            and self.best_result.is_feasible
            and self.best_result.objective_cost <= self.scenario.target_benchmark_cost
        ):
            self.first_target_evaluation = self.evaluations_used

        assert self.best_result is not None
        self.trace.append(
            EvaluationTracePoint(
                evaluation=self.evaluations_used,
                best_objective_cost=self.best_result.objective_cost,
                best_display_fitness=self.best_result.display_fitness,
                best_is_feasible=self.best_result.is_feasible,
                best_total_water_m3=self.best_result.total_water_m3,
                best_moisture_satisfaction_pct=self.best_result.moisture_satisfaction_pct,
                best_total_violation=self.best_result.total_normalized_violation,
            )
        )

        return result
