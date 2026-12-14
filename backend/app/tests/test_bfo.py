"""Comprehensive unit tests for Phase 3 Bacterial Foraging Optimization (BFO)."""

import numpy as np
import pytest
from pydantic import ValidationError

from app.algorithms.bfo import BacterialForagingOptimizer
from app.core.domain import get_scenario_preset
from app.core.objective import is_better_candidate
from app.core.projection import DeterministicProjection
from app.schemas.algorithms import AlgorithmPhase, BfoConfig


def test_bfo_config_validation() -> None:
    """Reject odd population sizes and budgets smaller than population size."""
    with pytest.raises(ValidationError):
        BfoConfig(population_size=5)

    with pytest.raises(ValidationError):
        BfoConfig(population_size=10, max_evaluations=8)

    with pytest.raises(ValidationError):
        BfoConfig(elimination_dispersal_prob=1.2)

    with pytest.raises(ValidationError):
        BfoConfig(step_size=0.0)


def test_initialization_size_bounds_and_fields() -> None:
    """Tests 1, 2, 3: Initialization creates S bacteria within 5D domain bounds."""
    scenario = get_scenario_preset("balanced_farm")
    config = BfoConfig(population_size=8, chemotactic_steps=2, reproduction_steps=1, seed=7, max_evaluations=100)
    bfo = BacterialForagingOptimizer(scenario, config)

    init_event = bfo.initialize()
    assert init_event.phase == AlgorithmPhase.INITIALIZATION
    assert init_event.population_size == 8
    assert len(init_event.population) == 8
    assert init_event.evaluations_used == 8

    lower = bfo.lower_bounds
    upper = bfo.upper_bounds
    ids = set()
    for bact in init_event.population:
        ids.add(bact.id)
        pos = np.array(bact.position)
        assert pos.shape == (5,)
        assert np.all(pos >= lower)
        assert np.all(pos <= upper)
        assert bact.cumulative_health == 0.0
        assert bact.cumulative_violation == 0.0
        assert bact.infeasible_visits == 0
        assert bact.display_fitness == pytest.approx(1.0 / (1.0 + bact.cost), rel=1e-12)
    assert len(ids) == 8


def test_tumble_direction_normalization_and_dimension_scaling() -> None:
    """Tests 4, 5: Tumble direction is unit-norm and scaled by C * (upper - lower)."""
    scenario = get_scenario_preset("balanced_farm")
    config = BfoConfig(
        population_size=4,
        chemotactic_steps=1,
        swim_length=0,
        reproduction_steps=1,
        elimination_dispersal_steps=1,
        step_size=0.05,
        seed=11,
        max_evaluations=50,
    )
    bfo = BacterialForagingOptimizer(scenario, config)
    init_event = bfo.initialize()

    # Place all bacteria near center of bounds so tumble step cannot hit boundary clipping
    center = 0.5 * (bfo.lower_bounds + bfo.upper_bounds)
    for bact_state in bfo._population:
        bact_state.position = center.copy()
        bact_state.evaluation = bfo.evaluator.evaluate(center)

    tumble_event = bfo.step()
    assert tumble_event.phase == AlgorithmPhase.CHEMOTAXIS_TUMBLE

    c_vec = config.step_size * (bfo.upper_bounds - bfo.lower_bounds)
    for bact in tumble_event.population:
        assert bact.last_direction is not None
        u = np.array(bact.last_direction)
        assert np.linalg.norm(u) == pytest.approx(1.0, abs=1e-12)
        if bact.status_tag == "tumbled":
            delta_x = np.array(bact.position) - center
            np.testing.assert_allclose(delta_x, c_vec * u, atol=1e-10)


def test_swim_direction_consistency_and_stopping_when_no_improvement() -> None:
    """Tests 6, 7: Swim moves along same u_i and stops when improvement stops."""
    scenario = get_scenario_preset("balanced_farm")
    config = BfoConfig(
        population_size=2,
        chemotactic_steps=1,
        swim_length=4,
        reproduction_steps=1,
        elimination_dispersal_steps=1,
        step_size=0.04,
        seed=19,
        max_evaluations=100,
    )
    bfo = BacterialForagingOptimizer(scenario, config)
    bfo.initialize()

    # Put bacterium 0 at dry [10, 10, 10, 10, 10] and force it to accept a tumble toward target,
    # while bacterium 1 sits near exact target so its tumble is rejected and it cannot swim.
    target_x = bfo.domain.compute_target_irrigation_depths()
    bfo._population[0].position = np.array([10.0, 10.0, 10.0, 10.0, 10.0])
    bfo._population[0].evaluation = bfo.evaluator.evaluate(bfo._population[0].position)
    bfo._population[1].position = target_x.copy()
    bfo._population[1].evaluation = bfo.evaluator.evaluate(target_x)

    # Manually test _perform_swim_round with known improving direction toward target_x
    direction_to_target = target_x - bfo._population[0].position
    direction_to_target /= np.linalg.norm(direction_to_target)
    bfo._population[0].last_direction = direction_to_target
    bfo._population[0].can_swim = True
    bfo._population[1].can_swim = False

    prev_pos = bfo._population[0].position.copy()
    c_vec = config.step_size * (bfo.upper_bounds - bfo.lower_bounds)

    swam_steps = 0
    for _ in range(config.swim_length):
        active = [b for b in bfo._population if b.can_swim]
        if not active:
            break
        improved, exhausted = bfo._perform_swim_round(active)
        assert not exhausted
        if improved > 0:
            swam_steps += 1
            actual_step = bfo._population[0].position - prev_pos
            np.testing.assert_allclose(actual_step, c_vec * direction_to_target, atol=1e-10)
            prev_pos = bfo._population[0].position.copy()
        else:
            assert bfo._population[0].can_swim is False
            break

    assert swam_steps >= 1
    assert bfo._population[0].swim_steps_taken == swam_steps

    # Now verify swim stops immediately when moving away from target (non-improving direction)
    bfo._population[0].position = target_x.copy()
    bfo._population[0].evaluation = bfo.evaluator.evaluate(target_x)
    bfo._population[0].last_direction = np.array([1.0, 0.0, 0.0, 0.0, 0.0])
    bfo._population[0].can_swim = True
    improved_bad, _ = bfo._perform_swim_round([bfo._population[0]])
    assert improved_bad == 0
    assert bfo._population[0].can_swim is False
    np.testing.assert_allclose(bfo._population[0].position, target_x, atol=1e-12)


def test_feasibility_first_candidate_acceptance() -> None:
    """Test 8: Tumble/swim acceptance follows feasibility-first rules strictly."""
    scenario = get_scenario_preset("strict_water_cap")  # 240 m^3 cap
    config = BfoConfig(population_size=2, seed=5, max_evaluations=20)
    bfo = BacterialForagingOptimizer(scenario, config)
    bfo.initialize()

    # Candidate A: exact targets (~305.07 m^3 > 240 m^3), infeasible but low raw cost
    infeasible_eval = bfo.evaluator.evaluate(bfo.domain.compute_target_irrigation_depths())
    # Candidate B: lower moisture boundary (~188.89 m^3 <= 240 m^3), feasible
    lower_x = (
        ((bfo.domain.lower_moisture_pct - bfo.domain.initial_moisture_pct) * bfo.domain.root_depth_mm / 100.0)
        + bfo.domain.evapotranspiration_mm
    ) / bfo.domain.irrigation_efficiency
    feasible_eval = bfo.evaluator.evaluate(lower_x)

    assert infeasible_eval.is_feasible is False
    assert feasible_eval.is_feasible is True
    assert infeasible_eval.objective_cost < feasible_eval.objective_cost
    assert is_better_candidate(feasible_eval, infeasible_eval) is True
    assert is_better_candidate(infeasible_eval, feasible_eval) is False


def test_accumulated_health_and_reproduction_mechanics() -> None:
    """Tests 9, 10, 11, 12, 13, 14: Health accumulation, feasibility-aware reproduction, resets."""
    scenario = get_scenario_preset("balanced_farm")
    config = BfoConfig(
        population_size=4,
        chemotactic_steps=2,
        swim_length=0,
        reproduction_steps=1,
        elimination_dispersal_steps=1,
        seed=21,
        max_evaluations=100,
    )
    bfo = BacterialForagingOptimizer(scenario, config)
    bfo.initialize()

    # Assign controlled positions so 2 are feasible and 2 are infeasible
    feasible_good = np.array([45.0, 60.0, 45.0, 45.0, 60.0])  # ~281.5 m^3 (feasible, low cost)
    feasible_ok = np.array([25.0, 30.0, 25.0, 25.0, 30.0])    # ~148.5 m^3 (feasible, higher cost)
    infeasible_1 = np.array([75.0, 80.0, 70.0, 75.0, 80.0])   # >340 m^3 (infeasible)
    infeasible_2 = np.array([80.0, 85.0, 75.0, 80.0, 85.0])   # >340 m^3 (more infeasible)

    controlled_positions = [infeasible_2, feasible_ok, infeasible_1, feasible_good]
    for bact, pos in zip(bfo._population, controlled_positions):
        bact.position = pos.copy()
        bact.evaluation = bfo.evaluator.evaluate(pos)

    # Accumulate 2 chemotactic visits
    bfo._accumulate_chemotactic_health()
    bfo._accumulate_chemotactic_health()

    assert bfo._population[0].infeasible_visits == 2
    assert bfo._population[1].infeasible_visits == 0
    assert bfo._population[1].cumulative_health == pytest.approx(
        2.0 * bfo._population[1].evaluation.objective_cost, rel=1e-12
    )

    evals_before_repro = bfo.evaluator.evaluations_used
    retained_ids, daughter_ids = bfo._perform_reproduction()

    # Test 12: No extra evaluations performed during reproduction
    assert bfo.evaluator.evaluations_used == evals_before_repro

    # Test 10: Healthier feasible pair (feasible_good and feasible_ok) survived
    assert len(retained_ids) == 2
    assert len(daughter_ids) == 2
    assert set(retained_ids) == {bfo._population[0].id, bfo._population[2].id}

    # Test 11: Population remains exactly S = 4
    assert len(bfo._population) == 4

    # Test 13: All IDs are unique
    all_ids = [b.id for b in bfo._population]
    assert len(set(all_ids)) == 4

    # Test 12 & 14: Daughters match parent positions and health resets to zero
    for i in range(0, 4, 2):
        parent = bfo._population[i]
        daughter = bfo._population[i + 1]
        np.testing.assert_allclose(daughter.position, parent.position, atol=1e-12)
        assert daughter.evaluation.objective_cost == pytest.approx(
            parent.evaluation.objective_cost, rel=1e-12
        )
        assert parent.cumulative_health == 0.0
        assert parent.cumulative_violation == 0.0
        assert parent.infeasible_visits == 0
        assert daughter.cumulative_health == 0.0
        assert daughter.cumulative_violation == 0.0
        assert daughter.infeasible_visits == 0


def test_elimination_dispersal_ped_zero_and_one_and_best_retention() -> None:
    """Tests 15, 16, 17, 18: Ped=0 disperses none; Ped=1 disperses all inside bounds; best retained."""
    scenario = get_scenario_preset("balanced_farm")

    # Ped = 0 -> no dispersal, 0 extra evaluations
    cfg_zero = BfoConfig(population_size=6, elimination_dispersal_prob=0.0, seed=3, max_evaluations=50)
    bfo_zero = BacterialForagingOptimizer(scenario, cfg_zero)
    bfo_zero.initialize()
    positions_before = [b.position.copy() for b in bfo_zero._population]
    evals_before = bfo_zero.evaluator.evaluations_used
    dispersed_0, exhausted_0 = bfo_zero._perform_elimination_dispersal()
    assert not exhausted_0
    assert dispersed_0 == 0
    assert bfo_zero.evaluator.evaluations_used == evals_before
    for before, bact in zip(positions_before, bfo_zero._population):
        np.testing.assert_array_equal(before, bact.position)

    # Ped = 1 -> all S bacteria dispersed within bounds, global best retained
    cfg_one = BfoConfig(population_size=6, elimination_dispersal_prob=1.0, seed=3, max_evaluations=50)
    bfo_one = BacterialForagingOptimizer(scenario, cfg_one)
    bfo_one.initialize()

    # Inject optimal feasible solution so it becomes global best-so-far
    target_x = bfo_one.domain.compute_target_irrigation_depths()
    bfo_one._population[0].position = target_x.copy()
    bfo_one._population[0].evaluation = bfo_one.evaluator.evaluate(target_x)
    best_before = bfo_one.evaluator.best_result
    assert best_before is not None

    evals_before_ed = bfo_one.evaluator.evaluations_used
    dispersed_1, exhausted_1 = bfo_one._perform_elimination_dispersal()
    assert not exhausted_1
    assert dispersed_1 == 6
    assert bfo_one.evaluator.evaluations_used == evals_before_ed + 6

    for bact in bfo_one._population:
        assert np.all(bact.position >= bfo_one.lower_bounds)
        assert np.all(bact.position <= bfo_one.upper_bounds)
        assert bact.status_tag == "dispersed"

    # Global best-so-far in evaluator is never lost even though bacterium 0 was eliminated
    assert bfo_one.evaluator.best_result is not None
    assert not is_better_candidate(best_before, bfo_one.evaluator.best_result)


def test_budget_enforcement_and_graceful_exhaustion() -> None:
    """Tests 19, 20: Budget never exceeded and mid-run exhaustion terminates gracefully."""
    scenario = get_scenario_preset("balanced_farm")

    # Small budget relative to configured cycles: S=6, Nc=5, Ns=3, Nre=2, Ned=2 would want > 100 FEs,
    # cap strictly at 15 FEs so exhaustion triggers mid-chemotaxis/swim.
    config = BfoConfig(
        population_size=6,
        chemotactic_steps=5,
        swim_length=3,
        reproduction_steps=2,
        elimination_dispersal_steps=2,
        seed=99,
        max_evaluations=15,
    )
    bfo = BacterialForagingOptimizer(scenario, config)
    result = bfo.run()

    assert result.evaluations_used <= 15
    assert result.evaluations_used == 15
    assert result.final_event.phase == AlgorithmPhase.BUDGET_EXHAUSTED
    assert result.final_event.is_terminal is True
    assert result.final_event.remaining_evaluations == 0

    # Calling step() after termination is idempotent and performs 0 extra evaluations
    extra_step = bfo.step()
    assert extra_step.phase == AlgorithmPhase.BUDGET_EXHAUSTED
    assert bfo.evaluator.evaluations_used == 15


def test_seed_reproducibility_and_deterministic_projection() -> None:
    """Tests 21, 22: Identical seeds yield identical runs; different seeds diverge; projection matches."""
    scenario = get_scenario_preset("drought_stress")
    cfg_a = BfoConfig(
        population_size=6,
        chemotactic_steps=3,
        swim_length=2,
        reproduction_steps=2,
        elimination_dispersal_steps=2,
        seed=1234,
        max_evaluations=150,
    )
    cfg_b = cfg_a.model_copy()
    cfg_diff = cfg_a.model_copy(update={"seed": 5678})

    res_a = BacterialForagingOptimizer(scenario, cfg_a).run()
    res_b = BacterialForagingOptimizer(scenario, cfg_b).run()
    res_diff = BacterialForagingOptimizer(scenario, cfg_diff).run()

    assert res_a.evaluations_used == res_b.evaluations_used
    assert res_a.best_candidate.decision_vector == res_b.best_candidate.decision_vector
    assert res_a.best_candidate.objective_cost == res_b.best_candidate.objective_cost
    assert res_a.events_summary == res_b.events_summary

    assert res_a.best_candidate.decision_vector != res_diff.best_candidate.decision_vector

    # Verify projection coordinates match standalone DeterministicProjection
    projector = DeterministicProjection(scenario)
    for bact in res_a.final_event.population:
        expected_proj = projector.project(bact.position)
        assert bact.projection_u == pytest.approx(expected_proj.u, rel=1e-15, abs=1e-15)
        assert bact.projection_v == pytest.approx(expected_proj.v, rel=1e-15, abs=1e-15)


def test_full_bfo_lifecycle_and_reset() -> None:
    """Test 23: Full lifecycle emits all expected phases and reset() replays identically."""
    scenario = get_scenario_preset("balanced_farm")
    config = BfoConfig(
        population_size=6,
        chemotactic_steps=3,
        swim_length=2,
        reproduction_steps=2,
        elimination_dispersal_steps=2,
        elimination_dispersal_prob=0.35,
        step_size=0.08,
        seed=42,
        max_evaluations=500,
    )
    bfo = BacterialForagingOptimizer(scenario, config)
    events = list(bfo.iter_steps())

    phases_seen = {ev.phase for ev in events}
    assert AlgorithmPhase.INITIALIZATION in phases_seen
    assert AlgorithmPhase.CHEMOTAXIS_TUMBLE in phases_seen
    assert AlgorithmPhase.REPRODUCTION in phases_seen
    assert AlgorithmPhase.ELIMINATION_DISPERSAL in phases_seen
    assert events[-1].phase == AlgorithmPhase.COMPLETED
    assert events[-1].is_terminal is True

    # Reset and run again -> exact identical final best candidate & evaluation count
    bfo.reset()
    assert bfo.is_initialized is False
    assert bfo.evaluator.evaluations_used == 0
    rerun = bfo.run()
    assert rerun.evaluations_used == events[-1].evaluations_used
    assert rerun.best_candidate.decision_vector == events[-1].best_candidate.decision_vector
