"""Comprehensive unit tests for Phase 2 shared mathematical domain and objective engine."""

import numpy as np
import pytest
from pydantic import ValidationError

from app.core.domain import (
    AgriculturalDomain,
    get_scenario_preset,
    list_scenario_presets,
)
from app.core.objective import (
    EvaluationBudgetExhaustedError,
    ObjectiveEvaluator,
    compare_candidates,
    is_better_candidate,
)
from app.core.projection import DeterministicProjection
from app.schemas.farm import FarmScenario, ObjectiveWeights


def test_soil_moisture_formula() -> None:
    """Verify theta_final = theta_initial + 100 * (efficiency * irrigation - ET) / root_depth."""
    scenario = get_scenario_preset("balanced_farm")
    domain = AgriculturalDomain(scenario)

    irrigation = np.array([40.0, 50.0, 30.0, 25.0, 60.0], dtype=np.float64)
    final_moisture = domain.compute_final_moisture(irrigation)

    expected = np.array(
        [
            20.0 + 100.0 * (0.85 * 40.0 - 3.0) / 600.0,  # 25.166666...
            19.0 + 100.0 * (0.90 * 50.0 - 4.0) / 700.0,  # 24.857142...
            18.0 + 100.0 * (0.85 * 30.0 - 3.5) / 500.0,  # 22.40
            22.0 + 100.0 * (0.88 * 25.0 - 3.0) / 650.0,  # 24.923076...
            20.0 + 100.0 * (0.90 * 60.0 - 4.0) / 800.0,  # 26.25
        ]
    )
    np.testing.assert_allclose(final_moisture, expected, rtol=1e-12, atol=1e-12)


def test_water_consumption_calculation() -> None:
    """Verify V_i = area_i * irrigation_depth_i / 1000 and V_total = sum(V_i)."""
    scenario = get_scenario_preset("balanced_farm")
    domain = AgriculturalDomain(scenario)

    irrigation = np.array([10.0, 20.0, 30.0, 40.0, 50.0], dtype=np.float64)
    zone_water = domain.compute_zone_water_m3(irrigation)
    expected_zones = np.array(
        [
            1000.0 * 10.0 / 1000.0,  # 10.0
            1200.0 * 20.0 / 1000.0,  # 24.0
            800.0 * 30.0 / 1000.0,   # 24.0
            900.0 * 40.0 / 1000.0,   # 36.0
            1500.0 * 50.0 / 1000.0,  # 75.0
        ]
    )
    np.testing.assert_allclose(zone_water, expected_zones, rtol=1e-12)
    assert domain.compute_total_water_m3(irrigation) == pytest.approx(169.0, rel=1e-12)


def test_target_moisture_irrigation_consumes_approx_305_07_m3() -> None:
    """Confirm analytical irrigation depths for target moisture consume ~305.07 m^3 (<= 340 m^3)."""
    scenario = get_scenario_preset("balanced_farm")
    domain = AgriculturalDomain(scenario)
    evaluator = ObjectiveEvaluator(scenario, max_evaluations=100)

    target_x = domain.compute_target_irrigation_depths()
    result = evaluator.evaluate(target_x)

    np.testing.assert_allclose(result.final_moisture_pct, domain.target_moisture_pct, atol=1e-10)
    assert result.total_water_m3 == pytest.approx(305.0721925, abs=0.01)
    assert result.total_water_m3 <= scenario.reservoir_capacity_m3
    assert result.is_feasible is True
    assert result.water_violation_m3 == pytest.approx(0.0, abs=1e-12)
    assert result.bounds_violation_mm == pytest.approx(0.0, abs=1e-12)
    assert result.moisture_satisfaction_pct == pytest.approx(100.0, abs=1e-9)


def test_objective_components_and_penalties() -> None:
    """Verify J_moisture, J_water, J_balance, configurable weights, and comfort penalties."""
    scenario = get_scenario_preset("balanced_farm")
    domain = AgriculturalDomain(scenario)
    evaluator = ObjectiveEvaluator(scenario, max_evaluations=100)

    # At exact target moisture: J_moisture = 0, J_balance = 0, J_water = V_total / 340
    target_x = domain.compute_target_irrigation_depths()
    target_res = evaluator.evaluate(target_x)
    assert target_res.components.j_moisture == pytest.approx(0.0, abs=1e-12)
    assert target_res.components.j_balance == pytest.approx(0.0, abs=1e-12)
    expected_j_water = target_res.total_water_m3 / 340.0
    assert target_res.components.j_water == pytest.approx(expected_j_water, rel=1e-12)
    assert target_res.objective_cost == pytest.approx(0.20 * expected_j_water, rel=1e-12)
    assert target_res.display_fitness == pytest.approx(
        1.0 / (1.0 + target_res.objective_cost), rel=1e-12
    )

    # Zero irrigation puts all zones below lower moisture limit -> triggers under_penalty_total > 0
    zero_res = evaluator.evaluate([0.0, 0.0, 0.0, 0.0, 0.0])
    assert zero_res.components.under_penalty_total > 0.0
    assert zero_res.components.over_penalty_total == pytest.approx(0.0, abs=1e-12)
    assert zero_res.components.j_moisture > 1.0

    # High irrigation (within bounds) triggers over-moisture penalty (> upper_moisture_pct)
    high_res = evaluator.evaluate([75.0, 80.0, 70.0, 75.0, 80.0])
    assert high_res.components.over_penalty_total > 0.0
    assert high_res.is_feasible is False  # exceeds 340 m^3 reservoir capacity

    # Custom weights affect objective cost as configured
    custom_scenario = scenario.model_copy(
        update={
            "objective_weights": ObjectiveWeights(
                w_moisture=0.50,
                w_water=0.40,
                w_balance=0.10,
                under_moisture_penalty=8.0,
                over_moisture_penalty=1.0,
            )
        }
    )
    custom_eval = ObjectiveEvaluator(custom_scenario, max_evaluations=10)
    custom_zero = custom_eval.evaluate([0.0, 0.0, 0.0, 0.0, 0.0])
    assert custom_zero.components.under_penalty_total == pytest.approx(
        2.0 * zero_res.components.under_penalty_total, rel=1e-12
    )


def test_reservoir_and_bounds_constraints_without_silent_clipping() -> None:
    """Ensure evaluator does not clip out-of-bounds values and accurately measures violations."""
    scenario = get_scenario_preset("balanced_farm")
    evaluator = ObjectiveEvaluator(scenario, max_evaluations=20)

    # Out-of-bounds: -5 mm below Zone 1 min (0) and 90 mm above Zone 3 max (75) -> 5 + 15 = 20 mm
    invalid_x = [-5.0, 30.0, 90.0, 30.0, 30.0]
    res = evaluator.evaluate(invalid_x)

    # Decision vector must remain unclipped.
    assert res.decision_vector == pytest.approx(invalid_x, rel=1e-12)
    assert res.is_feasible is False
    assert res.bounds_violation_mm == pytest.approx(20.0, rel=1e-12)
    assert res.normalized_bounds_violation > 0.0

    # Reservoir violation test: 70 mm across all zones = 5400 * 70 / 1000 = 378 m^3 (> 340 m^3)
    over_water_x = [70.0, 70.0, 70.0, 70.0, 70.0]
    res_water = evaluator.evaluate(over_water_x)
    assert res_water.bounds_violation_mm == pytest.approx(0.0, abs=1e-12)
    assert res_water.total_water_m3 == pytest.approx(378.0, rel=1e-12)
    assert res_water.water_violation_m3 == pytest.approx(38.0, rel=1e-12)
    assert res_water.normalized_water_violation == pytest.approx(38.0 / 340.0, rel=1e-12)
    assert res_water.is_feasible is False


def test_moisture_satisfaction_calculations() -> None:
    """Verify moisture satisfaction is 100% at target, 75% at comfort limit, and drops outside."""
    scenario = get_scenario_preset("balanced_farm")
    domain = AgriculturalDomain(scenario)
    evaluator = ObjectiveEvaluator(scenario, max_evaluations=20)

    # Exact comfort boundary (lower limit) for each zone
    required_net_lower = (
        (domain.lower_moisture_pct - domain.initial_moisture_pct) * domain.root_depth_mm / 100.0
        + domain.evapotranspiration_mm
    )
    lower_x = required_net_lower / domain.irrigation_efficiency
    res_lower = evaluator.evaluate(lower_x)
    assert res_lower.is_feasible is True
    assert res_lower.moisture_satisfaction_pct == pytest.approx(75.0, abs=1e-9)
    np.testing.assert_allclose(res_lower.zone_satisfaction_pct, [75.0] * 5, atol=1e-9)

    # Extreme drought (0 mm) gives much lower satisfaction than comfort boundary
    res_dry = evaluator.evaluate([0.0, 0.0, 0.0, 0.0, 0.0])
    assert 0.0 <= res_dry.moisture_satisfaction_pct < res_lower.moisture_satisfaction_pct


def test_feasibility_first_candidate_comparison() -> None:
    """Verify feasibility-first comparison rules and that display_fitness never overrides them."""
    scenario = get_scenario_preset("strict_water_cap")  # 240 m^3 cap
    domain = AgriculturalDomain(scenario)
    evaluator = ObjectiveEvaluator(scenario, max_evaluations=20)

    # Candidate A: hits exact targets (~305.07 m^3 > 240 m^3), so LOW cost & HIGH display fitness,
    # but INFEASIBLE due to reservoir violation.
    infeasible_low_cost = evaluator.evaluate(domain.compute_target_irrigation_depths())

    # Candidate B: lower comfort boundary (~188.89 m^3 <= 240 m^3), FEASIBLE, higher cost.
    feasible_x = (
        ((domain.lower_moisture_pct - domain.initial_moisture_pct) * domain.root_depth_mm / 100.0)
        + domain.evapotranspiration_mm
    ) / domain.irrigation_efficiency
    feasible_higher_cost = evaluator.evaluate(feasible_x)

    assert infeasible_low_cost.is_feasible is False
    assert feasible_higher_cost.is_feasible is True
    assert infeasible_low_cost.display_fitness > feasible_higher_cost.display_fitness

    # Feasibility-first MUST rank feasible candidate above infeasible candidate!
    assert compare_candidates(feasible_higher_cost, infeasible_low_cost) == -1
    assert compare_candidates(infeasible_low_cost, feasible_higher_cost) == 1
    assert is_better_candidate(feasible_higher_cost, infeasible_low_cost) is True
    assert is_better_candidate(infeasible_low_cost, feasible_higher_cost) is False

    # Among two infeasible candidates, smaller normalized constraint violation wins first.
    more_infeasible = evaluator.evaluate([70.0, 70.0, 70.0, 70.0, 70.0])  # 378 m^3
    assert more_infeasible.is_feasible is False
    assert (
        infeasible_low_cost.total_normalized_violation
        < more_infeasible.total_normalized_violation
    )
    assert compare_candidates(infeasible_low_cost, more_infeasible) == -1

    # Among two feasible candidates, lower objective cost wins.
    suboptimal_feasible = evaluator.evaluate([30.0, 40.0, 25.0, 20.0, 35.0])
    assert suboptimal_feasible.is_feasible is True
    if feasible_higher_cost.objective_cost < suboptimal_feasible.objective_cost:
        assert compare_candidates(feasible_higher_cost, suboptimal_feasible) == -1
    else:
        assert compare_candidates(suboptimal_feasible, feasible_higher_cost) == -1


def test_evaluation_budget_enforcement_and_independent_counters() -> None:
    """Verify exact evaluation counting, strict budget rejection, and isolated counters."""
    scenario = get_scenario_preset("balanced_farm")
    eval_bfo = ObjectiveEvaluator(scenario, max_evaluations=3)
    eval_ga = ObjectiveEvaluator(scenario, max_evaluations=3)

    x = [30.0, 40.0, 30.0, 30.0, 40.0]
    assert eval_bfo.can_evaluate() is True
    assert eval_bfo.remaining_evaluations == 3

    eval_bfo.evaluate(x)
    eval_bfo.evaluate(x)
    assert eval_bfo.evaluations_used == 2
    assert eval_bfo.remaining_evaluations == 1
    # GA evaluator remains completely independent
    assert eval_ga.evaluations_used == 0
    assert eval_ga.remaining_evaluations == 3

    eval_bfo.evaluate(x)
    assert eval_bfo.evaluations_used == 3
    assert eval_bfo.remaining_evaluations == 0
    assert eval_bfo.is_budget_exhausted is True
    assert eval_bfo.can_evaluate() is False

    # 4th evaluation must be rejected BEFORE execution (count stays 3)
    with pytest.raises(EvaluationBudgetExhaustedError):
        eval_bfo.evaluate(x)
    assert eval_bfo.evaluations_used == 3
    assert len(eval_bfo.trace) == 3


def test_scenario_presets_and_validation() -> None:
    """Verify the three documented synthetic educational scenarios and schema validation."""
    presets = list_scenario_presets()
    assert [p.id for p in presets] == ["balanced_farm", "drought_stress", "strict_water_cap"]

    for preset in presets:
        assert preset.is_synthetic_educational is True
        assert "synthetic educational" in preset.data_disclaimer.lower()
        assert len(preset.zones) == 5

    balanced = get_scenario_preset("balanced_farm")
    drought = get_scenario_preset("drought_stress")
    strict = get_scenario_preset("strict_water_cap")

    # Drought Stress has reduced initial moisture relative to Balanced Farm
    for z_bal, z_drought in zip(balanced.zones, drought.zones):
        assert z_drought.initial_moisture_pct < z_bal.initial_moisture_pct
    assert drought.reservoir_capacity_m3 == balanced.reservoir_capacity_m3 == 340.0

    # Strict Water Cap reduces reservoir capacity below Balanced Farm
    assert strict.reservoir_capacity_m3 < balanced.reservoir_capacity_m3
    assert strict.reservoir_capacity_m3 == 240.0

    # Invalid scenario (wrong number of zones or invalid thresholds) is rejected
    bad_zones = balanced.zones[:4]
    with pytest.raises(ValidationError):
        FarmScenario(
            id="custom",
            name="Invalid",
            description="Only 4 zones",
            reservoir_capacity_m3=300.0,
            target_benchmark_cost=0.25,
            zones=bad_zones,
        )

    bad_zone = balanced.zones[0].model_copy(update={"lower_moisture_pct": 29.0})
    with pytest.raises(ValidationError):
        balanced.zones[0].__class__.model_validate(bad_zone.model_dump())


def test_deterministic_visualization_projection() -> None:
    """Verify 5D->2D projection is deterministic, orthonormal, non-mutating, and preserves 5D X."""
    scenario = get_scenario_preset("balanced_farm")
    proj_a = DeterministicProjection(scenario)
    proj_b = DeterministicProjection(scenario)

    # Basis matrix rows are orthonormal
    basis = proj_a.basis_matrix
    assert basis.shape == (2, 5)
    np.testing.assert_allclose(basis @ basis.T, np.eye(2), atol=1e-12)

    original = np.array([45.88, 66.67, 45.29, 47.73, 66.67], dtype=np.float64)
    snapshot = original.copy()

    p1 = proj_a.project(original)
    p2 = proj_b.project(original)

    # Reproducible across calls and independent projection instances
    assert p1.u == pytest.approx(p2.u, rel=1e-15, abs=1e-15)
    assert p1.v == pytest.approx(p2.v, rel=1e-15, abs=1e-15)
    assert p1.normalized_u == pytest.approx(p2.normalized_u, rel=1e-15, abs=1e-15)
    assert p1.normalized_v == pytest.approx(p2.normalized_v, rel=1e-15, abs=1e-15)

    # Input vector was never mutated and 5D vector is preserved accurately
    np.testing.assert_array_equal(original, snapshot)
    assert list(p1.decision_vector) == pytest.approx(original.tolist(), rel=1e-15)
    assert 0.0 <= p1.normalized_u <= 1.0
    assert 0.0 <= p1.normalized_v <= 1.0
