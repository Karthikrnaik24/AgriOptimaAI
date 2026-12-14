"""Comprehensive unit tests for Phase 4 real-coded Genetic Algorithm (GA)."""

import numpy as np
import pytest
from pydantic import ValidationError

from app.algorithms.ga import GeneticAlgorithmOptimizer, _ChromosomeState
from app.core.domain import get_scenario_preset
from app.core.objective import is_better_candidate
from app.core.projection import DeterministicProjection
from app.schemas.algorithms import AlgorithmPhase, GaConfig


def test_ga_config_validation() -> None:
    """Validate GaConfig constraints for population, elitism, tournament, probabilities, and budget."""
    cfg = GaConfig()
    assert cfg.population_size == 20
    assert cfg.max_evaluations == 2000
    assert cfg.crossover_probability == 0.85
    assert cfg.mutation_probability == 0.10
    assert cfg.mutation_scale == 0.08
    assert cfg.tournament_size == 3
    assert cfg.elitism_count == 2
    assert cfg.eta_c == 15.0
    assert cfg.seed == 42

    with pytest.raises(ValidationError):
        GaConfig(population_size=1)

    with pytest.raises(ValidationError):
        GaConfig(population_size=6, elitism_count=6)

    with pytest.raises(ValidationError):
        GaConfig(population_size=4, tournament_size=5)

    with pytest.raises(ValidationError):
        GaConfig(tournament_size=1)

    with pytest.raises(ValidationError):
        GaConfig(crossover_probability=1.2)

    with pytest.raises(ValidationError):
        GaConfig(mutation_probability=-0.1)

    with pytest.raises(ValidationError):
        GaConfig(mutation_scale=0.0)

    with pytest.raises(ValidationError):
        GaConfig(eta_c=0.0)

    with pytest.raises(ValidationError):
        GaConfig(population_size=10, max_evaluations=8)


def test_ga_initialization_defaults_bounds_and_fields() -> None:
    """Verify default population size 20, unique IDs, 5D bounds, and evaluation fields."""
    scenario = get_scenario_preset("balanced_farm")
    ga = GeneticAlgorithmOptimizer(scenario, GaConfig())
    init_event = ga.initialize()

    assert init_event.phase == AlgorithmPhase.INITIALIZATION
    assert init_event.generation == 0
    assert init_event.population_size == 20
    assert len(init_event.population) == 20
    assert init_event.evaluations_used == 20

    ids = set()
    for chrom in init_event.population:
        ids.add(chrom.id)
        genes = np.array(chrom.genes)
        assert genes.shape == (5,)
        assert np.all(genes >= ga.lower_bounds)
        assert np.all(genes <= ga.upper_bounds)
        assert chrom.display_fitness == pytest.approx(
            1.0 / (1.0 + chrom.objective_cost), rel=1e-12
        )
        assert chrom.water_consumption_m3 == pytest.approx(
            chrom.evaluation.total_water_m3, rel=1e-12
        )
        assert chrom.moisture_satisfaction_pct == pytest.approx(
            chrom.evaluation.moisture_satisfaction_pct, rel=1e-12
        )
        assert chrom.constraint_violation == pytest.approx(
            chrom.evaluation.total_normalized_violation, rel=1e-12
        )
    assert len(ids) == 20


def test_feasibility_first_ranking_and_tournament_selection() -> None:
    """Verify feasible chromosomes outrank lower-cost infeasible ones in ranking & tournaments."""
    scenario = get_scenario_preset("strict_water_cap")  # 240 m^3 cap
    config = GaConfig(
        population_size=4,
        tournament_size=4,  # deterministic full-pop tournament -> always picks best
        elitism_count=1,
        max_evaluations=50,
        seed=11,
    )
    ga = GeneticAlgorithmOptimizer(scenario, config)
    ga.initialize()

    # Construct 3 infeasible low-cost candidates + 1 feasible higher-cost candidate
    target_x = ga.domain.compute_target_irrigation_depths()  # ~305.07 m^3 > 240 m^3 (infeasible)
    lower_x = (
        ((ga.domain.lower_moisture_pct - ga.domain.initial_moisture_pct) * ga.domain.root_depth_mm / 100.0)
        + ga.domain.evapotranspiration_mm
    ) / ga.domain.irrigation_efficiency  # ~188.89 m^3 <= 240 m^3 (feasible)

    controlled = [
        target_x.copy(),
        target_x + 2.0,
        target_x + 5.0,
        lower_x.copy(),
    ]
    for chrom, genes in zip(ga._population, controlled):
        chrom.genes = genes
        chrom.evaluation = ga.evaluator.evaluate(genes)

    assert ga._population[0].evaluation.is_feasible is False
    assert ga._population[3].evaluation.is_feasible is True
    assert ga._population[0].evaluation.display_fitness > ga._population[3].evaluation.display_fitness

    evals_before = ga.evaluator.evaluations_used
    elites, _, selected_parents = ga._perform_selection()
    # Selection consumes 0 extra evaluations
    assert ga.evaluator.evaluations_used == evals_before

    # Feasible chromosome (index 3) MUST be the elite and tournament winner
    feasible_id = ga._population[3].id
    assert len(elites) == 1
    assert elites[0].id == feasible_id
    assert all(parent.id == feasible_id for parent in selected_parents)


def test_sbx_crossover_mechanics_and_zero_fe_cost() -> None:
    """Verify SBX probability 0 vs 1, bounds preservation, eta_c spread, and 0 FEs in CROSSOVER."""
    scenario = get_scenario_preset("balanced_farm")

    # pc = 0.0 -> offspring genes match selected parents verbatim
    cfg_no_cross = GaConfig(
        population_size=6,
        crossover_probability=0.0,
        mutation_probability=0.0,
        tournament_size=2,
        elitism_count=2,
        max_evaluations=40,
        seed=17,
    )
    ga_no = GeneticAlgorithmOptimizer(scenario, cfg_no_cross)
    ga_no.initialize()
    sel_ev = ga_no.step()
    assert sel_ev.phase == AlgorithmPhase.SELECTION
    cross_ev = ga_no.step()
    assert cross_ev.phase == AlgorithmPhase.CROSSOVER
    assert cross_ev.evaluations_used == 6  # 0 extra FEs during selection/crossover
    assert len(cross_ev.offspring_preview) == 4
    assert all(not child.crossed for child in cross_ev.offspring_preview)

    # pc = 1.0 -> distinct parents produce recombined offspring inside bounds
    cfg_cross = cfg_no_cross.model_copy(update={"crossover_probability": 1.0})
    ga_yes = GeneticAlgorithmOptimizer(scenario, cfg_cross)
    ga_yes.initialize()
    ga_yes.step()  # SELECTION
    evals_before_cross = ga_yes.evaluator.evaluations_used
    cross_ev_yes = ga_yes.step()
    assert cross_ev_yes.phase == AlgorithmPhase.CROSSOVER
    assert ga_yes.evaluator.evaluations_used == evals_before_cross
    for child in cross_ev_yes.offspring_preview:
        assert child.crossed is True
        g = np.array(child.genes)
        assert np.all(g >= ga_yes.lower_bounds)
        assert np.all(g <= ga_yes.upper_bounds)

    # Verify higher eta_c produces tighter offspring around parents than low eta_c
    p1 = np.array([20.0, 20.0, 20.0, 20.0, 20.0])
    p2 = np.array([60.0, 60.0, 60.0, 60.0, 60.0])
    ga_tight = GeneticAlgorithmOptimizer(scenario, GaConfig(population_size=4, eta_c=40.0, seed=1, max_evaluations=20))
    ga_wide = GeneticAlgorithmOptimizer(scenario, GaConfig(population_size=4, eta_c=1.0, seed=1, max_evaluations=20))
    tight_dists = []
    wide_dists = []
    mid = 0.5 * (p1 + p2)
    for _ in range(100):
        c1_t, c2_t = ga_tight._sbx_pair(p1, p2)
        c1_w, c2_w = ga_wide._sbx_pair(p1, p2)
        tight_dists.append(np.linalg.norm(c1_t - mid) + np.linalg.norm(c2_t - mid))
        wide_dists.append(np.linalg.norm(c1_w - mid) + np.linalg.norm(c2_w - mid))
    assert np.mean(tight_dists) < np.mean(wide_dists)


def test_gaussian_mutation_bounds_and_probability() -> None:
    """Verify pm=0 leaves offspring unchanged and pm=1 mutates genes within bounds with 0 FEs."""
    scenario = get_scenario_preset("balanced_farm")

    cfg = GaConfig(
        population_size=6,
        crossover_probability=0.0,
        mutation_probability=1.0,
        mutation_scale=0.15,
        tournament_size=2,
        elitism_count=2,
        max_evaluations=50,
        seed=23,
    )
    ga = GeneticAlgorithmOptimizer(scenario, cfg)
    ga.initialize()
    ga.step()  # SELECTION
    cross_ev = ga.step()  # CROSSOVER
    evals_before_mut = ga.evaluator.evaluations_used
    mut_ev = ga.step()  # MUTATION

    assert mut_ev.phase == AlgorithmPhase.MUTATION
    assert ga.evaluator.evaluations_used == evals_before_mut
    assert len(mut_ev.offspring_preview) == 4

    for before, after in zip(cross_ev.offspring_preview, mut_ev.offspring_preview):
        assert after.mutated_gene_indices == [0, 1, 2, 3, 4]
        assert before.genes != after.genes
        g = np.array(after.genes)
        assert np.all(g >= ga.lower_bounds)
        assert np.all(g <= ga.upper_bounds)


def test_elitism_preservation_and_monotonic_best() -> None:
    """Verify elites carry over without re-evaluation and best-so-far never worsens."""
    scenario = get_scenario_preset("balanced_farm")
    config = GaConfig(
        population_size=8,
        max_evaluations=100,
        max_generations=5,
        elitism_count=2,
        tournament_size=3,
        seed=7,
    )
    ga = GeneticAlgorithmOptimizer(scenario, config)
    events = list(ga.iter_steps())

    replacement_events = [e for e in events if e.phase == AlgorithmPhase.GENERATION_REPLACEMENT]
    assert len(replacement_events) == 5

    # Check exact FE count: 8 init + 5 * (8 - 2) offspring = 38 evaluations
    assert events[-1].phase == AlgorithmPhase.COMPLETED
    assert events[-1].evaluations_used == 38

    # Check elite count and monotonic non-worsening best candidate across generations
    prev_best = None
    for ev in replacement_events:
        elites_in_pop = [c for c in ev.population if c.is_elite]
        assert len(elites_in_pop) == 2
        if prev_best is not None:
            assert not is_better_candidate(prev_best, ev.best_candidate)
        prev_best = ev.best_candidate


def test_incomplete_final_generation_and_budget_cap() -> None:
    """Verify incomplete final GA generation never exceeds max_evaluations and keeps valid population."""
    scenario = get_scenario_preset("balanced_farm")
    # pop=10, elites=2 -> 8 offspring per generation.
    # Budget=23: 10 (init) + 8 (gen 1) + 5 (partial gen 2) = 23 exact!
    config = GaConfig(
        population_size=10,
        elitism_count=2,
        tournament_size=3,
        max_evaluations=23,
        seed=99,
    )
    ga = GeneticAlgorithmOptimizer(scenario, config)
    events = list(ga.iter_steps())

    assert events[-1].phase == AlgorithmPhase.BUDGET_EXHAUSTED
    assert events[-1].is_terminal is True
    assert events[-1].evaluations_used == 23
    assert events[-1].remaining_evaluations == 0
    assert events[-1].population_size == 10
    assert len(events[-1].population) == 10

    # Verify partial generation composition: 2 elites + 5 offspring + 3 retained prior
    rep_gen2 = [
        e for e in events if e.phase == AlgorithmPhase.GENERATION_REPLACEMENT and e.generation == 2
    ][0]
    tags = [c.status_tag for c in rep_gen2.population]
    assert tags.count("elite") == 2
    assert tags.count("retained_incomplete_gen") == 3
    assert len(rep_gen2.population) == 10

    # Step after termination performs 0 extra evaluations
    extra = ga.step()
    assert extra.phase == AlgorithmPhase.BUDGET_EXHAUSTED
    assert ga.evaluator.evaluations_used == 23


def test_ga_seed_reproducibility_projection_and_reset() -> None:
    """Verify identical seed reproducibility, seed divergence, projection match, and reset()."""
    scenario = get_scenario_preset("drought_stress")
    cfg_a = GaConfig(
        population_size=8,
        max_evaluations=120,
        elitism_count=2,
        tournament_size=3,
        seed=2026,
    )
    cfg_b = cfg_a.model_copy()
    cfg_diff = cfg_a.model_copy(update={"seed": 9001})

    ga_a = GeneticAlgorithmOptimizer(scenario, cfg_a)
    res_a = ga_a.run()
    res_b = GeneticAlgorithmOptimizer(scenario, cfg_b).run()
    res_diff = GeneticAlgorithmOptimizer(scenario, cfg_diff).run()

    assert res_a.evaluations_used == res_b.evaluations_used
    assert res_a.generations_completed == res_b.generations_completed
    assert res_a.best_candidate.decision_vector == res_b.best_candidate.decision_vector
    assert res_a.best_candidate.objective_cost == res_b.best_candidate.objective_cost
    assert res_a.events_summary == res_b.events_summary

    assert res_a.best_candidate.decision_vector != res_diff.best_candidate.decision_vector

    # Projection coordinates match standalone DeterministicProjection
    projector = DeterministicProjection(scenario)
    for chrom in res_a.final_event.population:
        expected = projector.project(chrom.genes)
        assert chrom.projection_u == pytest.approx(expected.u, rel=1e-15, abs=1e-15)
        assert chrom.projection_v == pytest.approx(expected.v, rel=1e-15, abs=1e-15)

    # Reset replays identically
    ga_a.reset()
    assert ga_a.is_initialized is False
    assert ga_a.evaluator.evaluations_used == 0
    rerun = ga_a.run()
    assert rerun.best_candidate.decision_vector == res_a.best_candidate.decision_vector
    assert rerun.evaluations_used == res_a.evaluations_used
