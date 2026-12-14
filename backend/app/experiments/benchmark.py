"""Shared experiment orchestration, scenario resolution, and multi-seed benchmarking."""

from __future__ import annotations

import numpy as np

from app.algorithms.bfo import BacterialForagingOptimizer
from app.algorithms.ga import GeneticAlgorithmOptimizer
from app.core.domain import get_scenario_preset
from app.core.objective import EvaluationTracePoint, compare_candidates
from app.schemas.algorithms import AlgorithmPhase, BfoConfig, BfoRunResult, GaConfig, GaRunResult
from app.schemas.farm import FarmScenario, ScenarioPresetId
from app.schemas.responses import (
    AlgorithmAggregateStats,
    AlgorithmSummaryMetrics,
    BatchComparisonResponse,
    ConvergencePoint,
    MeanConvergencePoint,
    SeedTrialResult,
    SingleComparisonResponse,
)


def resolve_scenario(
    scenario_id: ScenarioPresetId = "balanced_farm",
    custom_scenario: FarmScenario | None = None,
) -> FarmScenario:
    """Return the validated custom scenario or load a built-in preset."""
    if custom_scenario is not None:
        return custom_scenario
    return get_scenario_preset(scenario_id)


def build_convergence_curve(
    trace: list[EvaluationTracePoint],
    max_points: int = 200,
) -> list[ConvergencePoint]:
    """Convert raw FE trace points into an FE-indexed convergence curve.

    Preserves the first evaluation, all evaluations where best_cost or feasibility
    improved, and the final evaluation, downsampling only flat plateaus when trace
    length exceeds `max_points`.
    """
    if not trace:
        return []

    if len(trace) <= max_points:
        selected = trace
    else:
        indices: set[int] = {0, len(trace) - 1}
        prev = trace[0]
        for idx in range(1, len(trace) - 1):
            curr = trace[idx]
            if (
                curr.best_is_feasible != prev.best_is_feasible
                or abs(curr.best_objective_cost - prev.best_objective_cost) > 1e-12
            ):
                indices.add(idx)
                prev = curr

        # Add uniform grid samples so flat regions remain well-represented on the FE X-axis.
        step = max(1, len(trace) // max_points)
        for idx in range(0, len(trace), step):
            indices.add(idx)

        selected = [trace[i] for i in sorted(indices)]

    return [
        ConvergencePoint(
            evaluation=pt.evaluation,
            best_cost=float(pt.best_objective_cost),
            display_fitness=float(pt.best_display_fitness),
            is_feasible=bool(pt.best_is_feasible),
            total_water_m3=float(pt.best_total_water_m3),
            moisture_satisfaction_pct=float(pt.best_moisture_satisfaction_pct),
        )
        for pt in selected
    ]


def _count_bfo_chemotactic_cycles(run_result: BfoRunResult) -> int:
    """Count distinct CHEMOTAXIS_TUMBLE steps completed during a BFO run."""
    return sum(
        1
        for ev in run_result.events_summary
        if ev["phase"] == AlgorithmPhase.CHEMOTAXIS_TUMBLE.value
    )


def run_bfo_experiment(
    scenario: FarmScenario, config: BfoConfig
) -> tuple[BfoRunResult, AlgorithmSummaryMetrics]:
    """Execute one BFO optimization run and return full + summarized metrics."""
    optimizer = BacterialForagingOptimizer(scenario, config)
    run_result = optimizer.run()
    summary = AlgorithmSummaryMetrics(
        algorithm="bfo",
        evaluations_used=run_result.evaluations_used,
        max_evaluations=run_result.max_evaluations,
        iterations_or_generations=_count_bfo_chemotactic_cycles(run_result),
        iteration_label="chemotactic_steps",
        elapsed_compute_ms=run_result.elapsed_compute_ms,
        first_target_evaluation=run_result.first_target_evaluation,
        best_candidate=run_result.best_candidate,
        convergence_curve=build_convergence_curve(optimizer.evaluator.trace),
    )
    return run_result, summary


def run_ga_experiment(
    scenario: FarmScenario, config: GaConfig
) -> tuple[GaRunResult, AlgorithmSummaryMetrics]:
    """Execute one GA optimization run and return full + summarized metrics."""
    optimizer = GeneticAlgorithmOptimizer(scenario, config)
    run_result = optimizer.run()
    summary = AlgorithmSummaryMetrics(
        algorithm="ga",
        evaluations_used=run_result.evaluations_used,
        max_evaluations=run_result.max_evaluations,
        iterations_or_generations=run_result.generations_completed,
        iteration_label="generations",
        elapsed_compute_ms=run_result.elapsed_compute_ms,
        first_target_evaluation=run_result.first_target_evaluation,
        best_candidate=run_result.best_candidate,
        convergence_curve=build_convergence_curve(optimizer.evaluator.trace),
    )
    return run_result, summary


def build_paired_configs(
    seed: int,
    max_evaluations: int,
    bfo_config: BfoConfig | None = None,
    ga_config: GaConfig | None = None,
) -> tuple[BfoConfig, GaConfig]:
    """Create paired BFO and GA configurations enforcing identical seed and FE budget."""
    base_bfo = bfo_config or BfoConfig(seed=seed, max_evaluations=max_evaluations)
    paired_bfo = base_bfo.model_copy(
        update={"seed": seed, "max_evaluations": max_evaluations}
    )
    # Re-validate after update so pop_size <= max_evaluations holds strictly.
    paired_bfo = BfoConfig.model_validate(paired_bfo.model_dump())

    base_ga = ga_config or GaConfig(seed=seed, max_evaluations=max_evaluations)
    paired_ga = base_ga.model_copy(
        update={"seed": seed, "max_evaluations": max_evaluations}
    )
    paired_ga = GaConfig.model_validate(paired_ga.model_dump())
    return paired_bfo, paired_ga


def _determine_winner_from_candidates(bfo_best, ga_best) -> str:
    """Compare BFO vs GA best solutions via Phase 2 feasibility-first rules."""
    cmp_res = compare_candidates(bfo_best, ga_best)
    if cmp_res < 0:
        return "bfo"
    if cmp_res > 0:
        return "ga"
    return "tie"


def run_single_comparison(
    scenario: FarmScenario,
    seed: int,
    max_evaluations: int,
    bfo_config: BfoConfig | None = None,
    ga_config: GaConfig | None = None,
) -> SingleComparisonResponse:
    """Run BFO and GA independently on the identical scenario, seed, and FE budget."""
    paired_bfo, paired_ga = build_paired_configs(
        seed=seed,
        max_evaluations=max_evaluations,
        bfo_config=bfo_config,
        ga_config=ga_config,
    )

    _, bfo_summary = run_bfo_experiment(scenario, paired_bfo)
    _, ga_summary = run_ga_experiment(scenario, paired_ga)

    winner = _determine_winner_from_candidates(
        bfo_summary.best_candidate, ga_summary.best_candidate
    )

    note = (
        f"Paired comparison on '{scenario.name}' (seed={seed}, budget={max_evaluations} FEs) "
        f"using identical ObjectiveEvaluator and feasibility-first ranking. "
        f"Results reflect this specific single-seed configuration and do not imply universal superiority."
    )

    return SingleComparisonResponse(
        scenario=scenario,
        seed=seed,
        max_evaluations=max_evaluations,
        bfo=bfo_summary,
        ga=ga_summary,
        winner=winner,  # type: ignore[arg-type]
        academic_note=note,
    )


def _sample_trace_at_checkpoints(
    trace: list[EvaluationTracePoint], checkpoints: list[int]
) -> list[float]:
    """Sample best-so-far objective cost from an FE trace at fixed FE checkpoints."""
    if not trace:
        return []
    values: list[float] = []
    max_idx = len(trace) - 1
    for cp in checkpoints:
        idx = min(max(0, cp - 1), max_idx)
        values.append(float(trace[idx].best_objective_cost))
    return values


def _compute_aggregate_stats(
    algorithm: str,
    costs: list[float],
    feasible_flags: list[bool],
    waters: list[float],
    satisfactions: list[float],
    times_ms: list[float],
    target_fes: list[int | None],
    win_count: int,
    num_seeds: int,
) -> AlgorithmAggregateStats:
    """Compute statistical summary across multi-seed trials."""
    cost_arr = np.asarray(costs, dtype=np.float64)
    valid_target_fes = [fe for fe in target_fes if fe is not None]

    return AlgorithmAggregateStats(
        algorithm=algorithm,  # type: ignore[arg-type]
        mean_cost=float(np.mean(cost_arr)),
        std_cost=float(np.std(cost_arr, ddof=1)) if len(cost_arr) > 1 else 0.0,
        median_cost=float(np.median(cost_arr)),
        best_cost=float(np.min(cost_arr)),
        worst_cost=float(np.max(cost_arr)),
        mean_execution_time_ms=float(np.mean(times_ms)),
        mean_water_m3=float(np.mean(waters)),
        mean_satisfaction_pct=float(np.mean(satisfactions)),
        feasibility_rate_pct=100.0 * sum(1 for f in feasible_flags if f) / num_seeds,
        target_attainment_rate_pct=100.0 * len(valid_target_fes) / num_seeds,
        mean_evaluations_to_target=(
            float(np.mean(valid_target_fes)) if valid_target_fes else None
        ),
        win_count=win_count,
        win_rate_pct=100.0 * win_count / num_seeds,
    )


def run_batch_benchmark(
    scenario: FarmScenario,
    num_seeds: int = 20,
    base_seed: int = 1,
    max_evaluations: int = 2000,
    bfo_config: BfoConfig | None = None,
    ga_config: GaConfig | None = None,
) -> BatchComparisonResponse:
    """Execute paired multi-seed experiments for BFO and GA on identical scenario and FE budget."""
    seeds = [base_seed + offset for offset in range(num_seeds)]

    # Build ~25 evenly spaced FE checkpoints from initial pop size up to max_evaluations.
    init_pop = max(
        (bfo_config.population_size if bfo_config else 20),
        (ga_config.population_size if ga_config else 20),
    )
    checkpoints = sorted(
        {
            int(v)
            for v in np.linspace(min(init_pop, max_evaluations), max_evaluations, num=25)
        }
    )

    bfo_costs: list[float] = []
    bfo_feasible: list[bool] = []
    bfo_waters: list[float] = []
    bfo_sats: list[float] = []
    bfo_times: list[float] = []
    bfo_target_fes: list[int | None] = []
    bfo_curves: list[list[float]] = []

    ga_costs: list[float] = []
    ga_feasible: list[bool] = []
    ga_waters: list[float] = []
    ga_sats: list[float] = []
    ga_times: list[float] = []
    ga_target_fes: list[int | None] = []
    ga_curves: list[list[float]] = []

    seed_results: list[SeedTrialResult] = []
    bfo_wins = 0
    ga_wins = 0
    ties = 0

    for seed in seeds:
        paired_bfo, paired_ga = build_paired_configs(
            seed=seed,
            max_evaluations=max_evaluations,
            bfo_config=bfo_config,
            ga_config=ga_config,
        )

        bfo_opt = BacterialForagingOptimizer(scenario, paired_bfo)
        bfo_res = bfo_opt.run()

        ga_opt = GeneticAlgorithmOptimizer(scenario, paired_ga)
        ga_res = ga_opt.run()

        winner = _determine_winner_from_candidates(
            bfo_res.best_candidate, ga_res.best_candidate
        )
        if winner == "bfo":
            bfo_wins += 1
        elif winner == "ga":
            ga_wins += 1
        else:
            ties += 1

        bfo_costs.append(bfo_res.best_candidate.objective_cost)
        bfo_feasible.append(bfo_res.best_candidate.is_feasible)
        bfo_waters.append(bfo_res.best_candidate.total_water_m3)
        bfo_sats.append(bfo_res.best_candidate.moisture_satisfaction_pct)
        bfo_times.append(bfo_res.elapsed_compute_ms)
        bfo_target_fes.append(bfo_res.first_target_evaluation)
        bfo_curves.append(_sample_trace_at_checkpoints(bfo_opt.evaluator.trace, checkpoints))

        ga_costs.append(ga_res.best_candidate.objective_cost)
        ga_feasible.append(ga_res.best_candidate.is_feasible)
        ga_waters.append(ga_res.best_candidate.total_water_m3)
        ga_sats.append(ga_res.best_candidate.moisture_satisfaction_pct)
        ga_times.append(ga_res.elapsed_compute_ms)
        ga_target_fes.append(ga_res.first_target_evaluation)
        ga_curves.append(_sample_trace_at_checkpoints(ga_opt.evaluator.trace, checkpoints))

        seed_results.append(
            SeedTrialResult(
                seed=seed,
                bfo_cost=bfo_res.best_candidate.objective_cost,
                bfo_feasible=bfo_res.best_candidate.is_feasible,
                bfo_water_m3=bfo_res.best_candidate.total_water_m3,
                bfo_satisfaction_pct=bfo_res.best_candidate.moisture_satisfaction_pct,
                bfo_time_ms=bfo_res.elapsed_compute_ms,
                bfo_evals=bfo_res.evaluations_used,
                bfo_target_fe=bfo_res.first_target_evaluation,
                ga_cost=ga_res.best_candidate.objective_cost,
                ga_feasible=ga_res.best_candidate.is_feasible,
                ga_water_m3=ga_res.best_candidate.total_water_m3,
                ga_satisfaction_pct=ga_res.best_candidate.moisture_satisfaction_pct,
                ga_time_ms=ga_res.elapsed_compute_ms,
                ga_evals=ga_res.evaluations_used,
                ga_target_fe=ga_res.first_target_evaluation,
                winner=winner,  # type: ignore[arg-type]
            )
        )

    bfo_stats = _compute_aggregate_stats(
        algorithm="bfo",
        costs=bfo_costs,
        feasible_flags=bfo_feasible,
        waters=bfo_waters,
        satisfactions=bfo_sats,
        times_ms=bfo_times,
        target_fes=bfo_target_fes,
        win_count=bfo_wins,
        num_seeds=num_seeds,
    )
    ga_stats = _compute_aggregate_stats(
        algorithm="ga",
        costs=ga_costs,
        feasible_flags=ga_feasible,
        waters=ga_waters,
        satisfactions=ga_sats,
        times_ms=ga_times,
        target_fes=ga_target_fes,
        win_count=ga_wins,
        num_seeds=num_seeds,
    )

    if bfo_wins > ga_wins:
        overall_winner = "bfo"
    elif ga_wins > bfo_wins:
        overall_winner = "ga"
    else:
        overall_winner = "tie"

    bfo_mat = np.asarray(bfo_curves, dtype=np.float64)
    ga_mat = np.asarray(ga_curves, dtype=np.float64)

    mean_conv_bfo = [
        MeanConvergencePoint(
            evaluation=cp,
            mean_cost=float(np.mean(bfo_mat[:, idx])),
            std_cost=float(np.std(bfo_mat[:, idx], ddof=1)) if num_seeds > 1 else 0.0,
        )
        for idx, cp in enumerate(checkpoints)
    ]
    mean_conv_ga = [
        MeanConvergencePoint(
            evaluation=cp,
            mean_cost=float(np.mean(ga_mat[:, idx])),
            std_cost=float(np.std(ga_mat[:, idx], ddof=1)) if num_seeds > 1 else 0.0,
        )
        for idx, cp in enumerate(checkpoints)
    ]

    academic_summary = (
        f"Across {num_seeds} paired seeds ({seeds[0]}..{seeds[-1]}) on '{scenario.name}' "
        f"with {max_evaluations} FEs each: BFO achieved mean cost {bfo_stats.mean_cost:.4f} "
        f"(feasibility {bfo_stats.feasibility_rate_pct:.1f}%, wins {bfo_wins}/{num_seeds}) "
        f"and GA achieved mean cost {ga_stats.mean_cost:.4f} "
        f"(feasibility {ga_stats.feasibility_rate_pct:.1f}%, wins {ga_wins}/{num_seeds}). "
        f"Performance depends on scenario constraints, parameter tuning, and FE budget."
    )

    return BatchComparisonResponse(
        scenario=scenario,
        num_seeds=num_seeds,
        seeds=seeds,
        max_evaluations=max_evaluations,
        bfo_stats=bfo_stats,
        ga_stats=ga_stats,
        tie_count=ties,
        overall_winner=overall_winner,  # type: ignore[arg-type]
        mean_convergence_bfo=mean_conv_bfo,
        mean_convergence_ga=mean_conv_ga,
        seed_results=seed_results,
        academic_summary=academic_summary,
    )
