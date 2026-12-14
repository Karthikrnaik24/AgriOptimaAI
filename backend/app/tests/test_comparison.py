"""Scientific correctness tests for paired BFO vs GA comparison and multi-seed benchmarking."""

import numpy as np
import pytest

from app.core.domain import get_scenario_preset
from app.experiments.benchmark import run_batch_benchmark, run_single_comparison
from app.schemas.algorithms import BfoConfig, GaConfig


def test_single_comparison_fairness_and_reproducibility() -> None:
    """Paired single comparison enforces identical scenario, seed, and independent FE budgets."""
    scenario = get_scenario_preset("balanced_farm")
    bfo_cfg = BfoConfig(population_size=8, chemotactic_steps=4, reproduction_steps=2, seed=999, max_evaluations=50)
    ga_cfg = GaConfig(population_size=8, elitism_count=2, tournament_size=3, seed=111, max_evaluations=90)

    # Shared seed=77 and max_evaluations=160 must override differing input seeds/budgets.
    res1 = run_single_comparison(
        scenario=scenario,
        seed=77,
        max_evaluations=160,
        bfo_config=bfo_cfg,
        ga_config=ga_cfg,
    )
    res2 = run_single_comparison(
        scenario=scenario,
        seed=77,
        max_evaluations=160,
        bfo_config=bfo_cfg,
        ga_config=ga_cfg,
    )

    assert res1.seed == 77
    assert res1.max_evaluations == 160
    assert res1.bfo.max_evaluations == 160
    assert res1.ga.max_evaluations == 160
    assert res1.bfo.evaluations_used <= 160
    assert res1.ga.evaluations_used <= 160
    assert res1.bfo.iteration_label == "chemotactic_steps"
    assert res1.ga.iteration_label == "generations"

    # Identical scenario + seed produces identical results
    assert res1.bfo.best_candidate.decision_vector == res2.bfo.best_candidate.decision_vector
    assert res1.ga.best_candidate.decision_vector == res2.ga.best_candidate.decision_vector
    assert res1.winner == res2.winner

    # Convergence curves are indexed monotonically by FE
    for curve in (res1.bfo.convergence_curve, res1.ga.convergence_curve):
        assert len(curve) >= 2
        evals = [p.evaluation for p in curve]
        assert evals == sorted(evals)
        assert evals[0] >= 1
        assert evals[-1] <= 160


def test_batch_benchmark_statistics_and_paired_seeds() -> None:
    """Multi-seed benchmark computes accurate statistics across paired seeds."""
    scenario = get_scenario_preset("strict_water_cap")
    bfo_cfg = BfoConfig(population_size=6, chemotactic_steps=3, reproduction_steps=2, elimination_dispersal_steps=2)
    ga_cfg = GaConfig(population_size=6, elitism_count=2, tournament_size=3)

    batch = run_batch_benchmark(
        scenario=scenario,
        num_seeds=4,
        base_seed=10,
        max_evaluations=120,
        bfo_config=bfo_cfg,
        ga_config=ga_cfg,
    )

    assert batch.num_seeds == 4
    assert batch.seeds == [10, 11, 12, 13]
    assert len(batch.seed_results) == 4

    bfo_costs = [t.bfo_cost for t in batch.seed_results]
    ga_costs = [t.ga_cost for t in batch.seed_results]

    assert batch.bfo_stats.mean_cost == pytest.approx(float(np.mean(bfo_costs)), rel=1e-12)
    assert batch.bfo_stats.std_cost == pytest.approx(float(np.std(bfo_costs, ddof=1)), rel=1e-12)
    assert batch.bfo_stats.median_cost == pytest.approx(float(np.median(bfo_costs)), rel=1e-12)
    assert batch.bfo_stats.best_cost == pytest.approx(float(np.min(bfo_costs)), rel=1e-12)
    assert batch.bfo_stats.worst_cost == pytest.approx(float(np.max(bfo_costs)), rel=1e-12)

    assert batch.ga_stats.mean_cost == pytest.approx(float(np.mean(ga_costs)), rel=1e-12)
    assert batch.ga_stats.std_cost == pytest.approx(float(np.std(ga_costs, ddof=1)), rel=1e-12)

    # Win counts + ties must equal num_seeds
    assert batch.bfo_stats.win_count + batch.ga_stats.win_count + batch.tie_count == 4
    assert (
        batch.bfo_stats.win_rate_pct + batch.ga_stats.win_rate_pct + (100.0 * batch.tie_count / 4.0)
        == pytest.approx(100.0, rel=1e-12)
    )
    for trial in batch.seed_results:
        assert trial.bfo_evals <= 120
        assert trial.ga_evals <= 120
