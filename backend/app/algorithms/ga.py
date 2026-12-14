"""Genuine real-coded continuous Genetic Algorithm (GA) for 5-zone smart irrigation."""

from __future__ import annotations

import functools
import time
from dataclasses import dataclass, field
from typing import Iterator

import numpy as np

from app.algorithms.base import BaseOptimizer
from app.core.objective import ObjectiveEvaluator, compare_candidates, is_better_candidate
from app.schemas.algorithms import (
    AlgorithmPhase,
    ChromosomeSnapshot,
    GaConfig,
    GaRunResult,
    GaStepEvent,
    OffspringPreview,
)
from app.schemas.farm import EvaluationResult, FarmScenario


@dataclass
class _ChromosomeState:
    """Internal mutable state for a single evaluated chromosome in R^5."""

    id: int
    genes: np.ndarray
    evaluation: EvaluationResult
    is_elite: bool = False
    parent_ids: list[int] | None = None
    status_tag: str = "initialized"


@dataclass
class _PendingOffspring:
    """Internal unevaluated offspring produced by crossover and mutation."""

    genes: np.ndarray
    parent_ids: tuple[int, int]
    crossed: bool
    mutated_gene_indices: list[int] = field(default_factory=list)


class GeneticAlgorithmOptimizer(BaseOptimizer):
    """Real-coded continuous Genetic Algorithm with feasibility-first ranking.

    Implements tournament selection, Simulated Binary Crossover (SBX),
    dimension-scaled Gaussian mutation, elitism preservation, and safe
    incomplete-generation handling under a strict shared FE budget.
    """

    def __init__(self, scenario: FarmScenario, config: GaConfig | None = None) -> None:
        self.config = config or GaConfig()
        if self.config.max_evaluations < self.config.population_size:
            raise ValueError(
                f"Evaluation budget ({self.config.max_evaluations}) is too small to initialize "
                f"population of size {self.config.population_size}."
            )

        super().__init__(scenario=scenario, max_evaluations=self.config.max_evaluations)
        self.domain = self.evaluator.domain
        self.lower_bounds = self.domain.min_irrigation_mm.copy()
        self.upper_bounds = self.domain.max_irrigation_mm.copy()
        self.gene_span = self.upper_bounds - self.lower_bounds
        self.mutation_sigma = self.config.mutation_scale * self.gene_span

        self._rng: np.random.Generator = np.random.default_rng(self.config.seed)
        self._population: list[_ChromosomeState] = []
        self._next_chromosome_id: int = 1
        self._generation: int = 0
        self._generations_completed: int = 0
        self._global_step: int = 0
        self._compute_seconds: float = 0.0
        self._initialized: bool = False
        self._terminal_event: GaStepEvent | None = None
        self._step_generator: Iterator[GaStepEvent] | None = None

    @property
    def population(self) -> list[_ChromosomeState]:
        """Read-only access to current evaluated chromosomes (for inspection/testing)."""
        return list(self._population)

    @property
    def is_initialized(self) -> bool:
        """Return True after population initialization has executed."""
        return self._initialized

    @property
    def is_completed(self) -> bool:
        """Return True once the optimizer has emitted a terminal event."""
        return self._terminal_event is not None

    def reset(self) -> None:
        """Reset RNG, evaluator, counters, and population state cleanly."""
        self.evaluator = ObjectiveEvaluator(
            self.scenario, max_evaluations=self.config.max_evaluations
        )
        self._rng = np.random.default_rng(self.config.seed)
        self._population = []
        self._next_chromosome_id = 1
        self._generation = 0
        self._generations_completed = 0
        self._global_step = 0
        self._compute_seconds = 0.0
        self._initialized = False
        self._terminal_event = None
        self._step_generator = None

    def initialize(self) -> GaStepEvent:
        """Sample initial population uniformly in 5D irrigation bounds and evaluate all."""
        self.reset()
        t_start = time.perf_counter()

        for _ in range(self.config.population_size):
            genes = self._rng.uniform(self.lower_bounds, self.upper_bounds)
            evaluation = self.evaluator.evaluate(genes)
            self._population.append(
                _ChromosomeState(
                    id=self._next_chromosome_id,
                    genes=genes,
                    evaluation=evaluation,
                    is_elite=False,
                    status_tag="initialized",
                )
            )
            self._next_chromosome_id += 1

        self._initialized = True
        self._step_generator = self._lifecycle_generator()
        self._compute_seconds += time.perf_counter() - t_start

        return self._build_event(
            phase=AlgorithmPhase.INITIALIZATION,
            description=(
                f"Initialized {self.config.population_size} chromosomes uniformly across "
                f"5-zone irrigation bounds (seed={self.config.seed})."
            ),
            is_terminal=False,
        )

    def step(self) -> GaStepEvent:
        """Advance GA by one atomic phase and return its snapshot event."""
        if self._terminal_event is not None:
            return self._terminal_event

        if not self._initialized or self._step_generator is None:
            return self.initialize()

        t_start = time.perf_counter()
        try:
            event = next(self._step_generator)
        except StopIteration:
            assert self._terminal_event is not None
            return self._terminal_event
        finally:
            self._compute_seconds += time.perf_counter() - t_start

        if event.is_terminal:
            self._terminal_event = event
        return event

    def iter_steps(self) -> Iterator[GaStepEvent]:
        """Yield INITIALIZATION followed by all atomic GA phases through termination."""
        yield self.initialize()
        while not self.is_completed:
            yield self.step()

    def run(self) -> GaRunResult:
        """Execute the full GA optimization loop and return a structured run summary."""
        events: list[GaStepEvent] = list(self.iter_steps())
        final_event = events[-1]
        assert self.evaluator.best_result is not None

        events_summary = [
            {
                "global_step": ev.global_step,
                "phase": ev.phase.value,
                "generation": ev.generation,
                "evaluations_used": ev.evaluations_used,
                "best_cost": ev.best_candidate.objective_cost,
                "best_is_feasible": ev.best_candidate.is_feasible,
                "mean_cost": ev.mean_cost,
                "worst_cost": ev.worst_cost,
                "diversity_std": ev.diversity_std,
                "feasible_count": ev.feasible_count,
            }
            for ev in events
        ]

        return GaRunResult(
            config=self.config,
            final_event=final_event,
            best_candidate=self.evaluator.best_result,
            evaluations_used=self.evaluator.evaluations_used,
            max_evaluations=self.evaluator.max_evaluations,
            generations_completed=self._generations_completed,
            first_target_evaluation=self.evaluator.first_target_evaluation,
            elapsed_compute_ms=final_event.elapsed_compute_ms,
            total_steps=len(events),
            events_summary=events_summary,
        )

    def _lifecycle_generator(self) -> Iterator[GaStepEvent]:
        """Generator driving Selection -> Crossover -> Mutation -> Replacement per generation."""
        gen_idx = 0
        while True:
            if (
                self.config.max_generations is not None
                and gen_idx >= self.config.max_generations
            ):
                yield self._build_event(
                    phase=AlgorithmPhase.COMPLETED,
                    description=(
                        f"GA completed {self._generations_completed} generations using "
                        f"{self.evaluator.evaluations_used}/{self.evaluator.max_evaluations} evaluations."
                    ),
                    is_terminal=True,
                )
                return

            if not self.evaluator.can_evaluate(1):
                yield self._build_event(
                    phase=AlgorithmPhase.BUDGET_EXHAUSTED,
                    description=(
                        f"Evaluation budget exhausted after generation {self._generation} "
                        f"({self.evaluator.evaluations_used}/{self.evaluator.max_evaluations} FEs)."
                    ),
                    is_terminal=True,
                )
                return

            gen_idx += 1
            self._generation = gen_idx

            # 1. Elitism ranking + Feasibility-first Tournament Selection
            elites, non_elites, selected_parents = self._perform_selection()
            elite_ids = [e.id for e in elites]
            selected_parent_ids = [p.id for p in selected_parents]

            yield self._build_event(
                phase=AlgorithmPhase.SELECTION,
                description=(
                    f"Generation {gen_idx}: retained {len(elites)} elite(s) and selected "
                    f"{len(selected_parents)} parents via tournament selection (k={self.config.tournament_size})."
                ),
                selected_parent_ids=selected_parent_ids,
                elite_ids=elite_ids,
            )

            # 2. Simulated Binary Crossover (SBX)
            num_offspring = self.config.population_size - len(elites)
            pending_offspring, crossed_pairs = self._perform_crossover(
                selected_parents, num_offspring
            )

            yield self._build_event(
                phase=AlgorithmPhase.CROSSOVER,
                description=(
                    f"Generation {gen_idx}: SBX (eta_c={self.config.eta_c:.1f}, "
                    f"pc={self.config.crossover_probability:.2f}) produced {len(pending_offspring)} "
                    f"offspring across {crossed_pairs} crossed pair(s)."
                ),
                offspring_preview=self._build_offspring_previews(pending_offspring),
                selected_parent_ids=selected_parent_ids,
                elite_ids=elite_ids,
            )

            # 3. Dimension-scaled Gaussian Mutation
            mutated_genes_total, mutated_offspring_count = self._perform_mutation(
                pending_offspring
            )

            yield self._build_event(
                phase=AlgorithmPhase.MUTATION,
                description=(
                    f"Generation {gen_idx}: Gaussian mutation (pm={self.config.mutation_probability:.2f}, "
                    f"scale={self.config.mutation_scale:.2f}) modified {mutated_genes_total} gene(s) "
                    f"across {mutated_offspring_count} offspring."
                ),
                offspring_preview=self._build_offspring_previews(pending_offspring),
                selected_parent_ids=selected_parent_ids,
                elite_ids=elite_ids,
            )

            # 4. Offspring Evaluation & Generation Replacement (budget-safe)
            evaluated_count, exhausted_mid_gen = self._perform_replacement(
                elites, non_elites, pending_offspring
            )
            if not exhausted_mid_gen:
                self._generations_completed += 1

            replacement_msg = (
                f"Generation {gen_idx}: evaluated {evaluated_count}/{num_offspring} offspring "
                f"and merged with {len(elites)} elite(s)."
            )
            if exhausted_mid_gen:
                replacement_msg += (
                    f" Budget reached mid-generation; preserved {num_offspring - evaluated_count} "
                    f"top evaluated prior chromosome(s) to keep population valid."
                )

            yield self._build_event(
                phase=AlgorithmPhase.GENERATION_REPLACEMENT,
                description=replacement_msg,
                elite_ids=elite_ids,
            )

            if exhausted_mid_gen or self.evaluator.is_budget_exhausted:
                if (
                    self.config.max_generations is not None
                    and gen_idx >= self.config.max_generations
                    and not exhausted_mid_gen
                ):
                    yield self._build_event(
                        phase=AlgorithmPhase.COMPLETED,
                        description=(
                            f"GA completed {self._generations_completed} generations using "
                            f"{self.evaluator.evaluations_used}/{self.evaluator.max_evaluations} evaluations."
                        ),
                        is_terminal=True,
                    )
                else:
                    yield self._build_event(
                        phase=AlgorithmPhase.BUDGET_EXHAUSTED,
                        description=(
                            f"Evaluation budget exhausted ({self.evaluator.evaluations_used}/"
                            f"{self.evaluator.max_evaluations} FEs) at generation {gen_idx}."
                        ),
                        is_terminal=True,
                    )
                return

    @staticmethod
    def _rank_population(population: list[_ChromosomeState]) -> list[_ChromosomeState]:
        """Sort chromosomes via Phase 2 feasibility-first comparison with deterministic ID tie-break."""

        def _cmp(a: _ChromosomeState, b: _ChromosomeState) -> int:
            res = compare_candidates(a.evaluation, b.evaluation)
            if res != 0:
                return res
            return -1 if a.id < b.id else (1 if a.id > b.id else 0)

        return sorted(population, key=functools.cmp_to_key(_cmp))

    def _perform_selection(
        self,
    ) -> tuple[list[_ChromosomeState], list[_ChromosomeState], list[_ChromosomeState]]:
        """Rank population for elitism and run feasibility-first tournament selection."""
        ranked = self._rank_population(self._population)
        elites = ranked[: self.config.elitism_count]
        non_elites = ranked[self.config.elitism_count :]

        elite_id_set = {e.id for e in elites}
        for chrom in self._population:
            if chrom.id in elite_id_set:
                chrom.is_elite = True
                chrom.status_tag = "elite"
            else:
                chrom.is_elite = False
                chrom.status_tag = "population"

        num_offspring = self.config.population_size - len(elites)
        num_parents = num_offspring if num_offspring % 2 == 0 else num_offspring + 1

        selected_parents: list[_ChromosomeState] = []
        pop_size = len(self._population)
        k = self.config.tournament_size

        for _ in range(num_parents):
            contender_indices = self._rng.choice(pop_size, size=k, replace=False)
            winner = self._population[int(contender_indices[0])]
            for idx in contender_indices[1:]:
                contender = self._population[int(idx)]
                if is_better_candidate(contender.evaluation, winner.evaluation):
                    winner = contender
            if not winner.is_elite:
                winner.status_tag = "selected_parent"
            selected_parents.append(winner)

        return elites, non_elites, selected_parents

    def _sbx_pair(
        self, p1: np.ndarray, p2: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        """Apply Simulated Binary Crossover (SBX) to two 5D parent vectors."""
        eta_c = self.config.eta_c
        c1 = p1.copy()
        c2 = p2.copy()

        for j in range(self.domain.num_zones):
            if abs(p1[j] - p2[j]) <= 1e-14:
                continue

            u = float(self._rng.uniform(1e-12, 1.0 - 1e-12))
            if u <= 0.5:
                beta_q = (2.0 * u) ** (1.0 / (eta_c + 1.0))
            else:
                beta_q = (1.0 / (2.0 * (1.0 - u))) ** (1.0 / (eta_c + 1.0))

            child1_gene = 0.5 * ((1.0 + beta_q) * p1[j] + (1.0 - beta_q) * p2[j])
            child2_gene = 0.5 * ((1.0 - beta_q) * p1[j] + (1.0 + beta_q) * p2[j])

            if float(self._rng.random()) < 0.5:
                c1[j] = child1_gene
                c2[j] = child2_gene
            else:
                c1[j] = child2_gene
                c2[j] = child1_gene

        c1 = np.clip(c1, self.lower_bounds, self.upper_bounds)
        c2 = np.clip(c2, self.lower_bounds, self.upper_bounds)
        return c1, c2

    def _perform_crossover(
        self, selected_parents: list[_ChromosomeState], num_offspring: int
    ) -> tuple[list[_PendingOffspring], int]:
        """Pair selected parents and apply SBX according to crossover_probability."""
        offspring: list[_PendingOffspring] = []
        crossed_pairs = 0

        for i in range(0, len(selected_parents), 2):
            p1 = selected_parents[i]
            p2 = selected_parents[i + 1]
            parent_ids = (p1.id, p2.id)

            if float(self._rng.random()) <= self.config.crossover_probability:
                c1_genes, c2_genes = self._sbx_pair(p1.genes, p2.genes)
                crossed = True
                crossed_pairs += 1
            else:
                c1_genes = p1.genes.copy()
                c2_genes = p2.genes.copy()
                crossed = False

            offspring.append(
                _PendingOffspring(genes=c1_genes, parent_ids=parent_ids, crossed=crossed)
            )
            if len(offspring) < num_offspring:
                offspring.append(
                    _PendingOffspring(genes=c2_genes, parent_ids=parent_ids, crossed=crossed)
                )

        return offspring[:num_offspring], crossed_pairs

    def _perform_mutation(
        self, pending_offspring: list[_PendingOffspring]
    ) -> tuple[int, int]:
        """Apply dimension-scaled Gaussian mutation per gene and clip to domain bounds."""
        mutated_genes_total = 0
        mutated_offspring_count = 0

        for child in pending_offspring:
            mutated_indices: list[int] = []
            for j in range(self.domain.num_zones):
                if float(self._rng.random()) < self.config.mutation_probability:
                    delta = float(self._rng.normal(0.0, self.mutation_sigma[j]))
                    child.genes[j] = float(
                        np.clip(
                            child.genes[j] + delta,
                            self.lower_bounds[j],
                            self.upper_bounds[j],
                        )
                    )
                    mutated_indices.append(j)
                    mutated_genes_total += 1

            child.mutated_gene_indices = mutated_indices
            if mutated_indices:
                mutated_offspring_count += 1

        return mutated_genes_total, mutated_offspring_count

    def _perform_replacement(
        self,
        elites: list[_ChromosomeState],
        non_elites: list[_ChromosomeState],
        pending_offspring: list[_PendingOffspring],
    ) -> tuple[int, bool]:
        """Evaluate offspring safely within FE budget and construct next generation."""
        evaluated_offspring: list[_ChromosomeState] = []
        exhausted_mid_gen = False

        for child in pending_offspring:
            if not self.evaluator.can_evaluate(1):
                exhausted_mid_gen = True
                break

            evaluation = self.evaluator.evaluate(child.genes)
            if child.mutated_gene_indices:
                tag = "mutated"
            elif child.crossed:
                tag = "offspring_crossover"
            else:
                tag = "offspring_cloned"

            evaluated_offspring.append(
                _ChromosomeState(
                    id=self._next_chromosome_id,
                    genes=child.genes.copy(),
                    evaluation=evaluation,
                    is_elite=False,
                    parent_ids=list(child.parent_ids),
                    status_tag=tag,
                )
            )
            self._next_chromosome_id += 1

        next_population: list[_ChromosomeState] = []
        for elite in elites:
            next_population.append(
                _ChromosomeState(
                    id=elite.id,
                    genes=elite.genes.copy(),
                    evaluation=elite.evaluation.model_copy(deep=True),
                    is_elite=True,
                    parent_ids=elite.parent_ids,
                    status_tag="elite",
                )
            )

        next_population.extend(evaluated_offspring)

        # Safe handling of incomplete final GA generations: fill any unevaluated slots
        # with the best remaining evaluated chromosomes from the previous generation.
        shortfall = self.config.population_size - len(next_population)
        if shortfall > 0:
            for carry in non_elites[:shortfall]:
                next_population.append(
                    _ChromosomeState(
                        id=carry.id,
                        genes=carry.genes.copy(),
                        evaluation=carry.evaluation.model_copy(deep=True),
                        is_elite=False,
                        parent_ids=carry.parent_ids,
                        status_tag="retained_incomplete_gen",
                    )
                )

        self._population = next_population
        return len(evaluated_offspring), exhausted_mid_gen

    def _build_offspring_previews(
        self, pending_offspring: list[_PendingOffspring]
    ) -> list[OffspringPreview]:
        """Project unevaluated offspring vectors into 2D visualization coordinates."""
        previews: list[OffspringPreview] = []
        for child in pending_offspring:
            proj = self.projection.project(child.genes)
            previews.append(
                OffspringPreview(
                    genes=[float(v) for v in child.genes],
                    parent_ids=[int(child.parent_ids[0]), int(child.parent_ids[1])],
                    crossed=child.crossed,
                    mutated_gene_indices=list(child.mutated_gene_indices),
                    projection_u=proj.u,
                    projection_v=proj.v,
                    normalized_u=proj.normalized_u,
                    normalized_v=proj.normalized_v,
                )
            )
        return previews

    def _build_event(
        self,
        phase: AlgorithmPhase,
        description: str,
        offspring_preview: list[OffspringPreview] | None = None,
        selected_parent_ids: list[int] | None = None,
        elite_ids: list[int] | None = None,
        is_terminal: bool = False,
    ) -> GaStepEvent:
        """Assemble a serializable GaStepEvent with 2D visualization coordinates."""
        self._global_step += 1
        assert self.evaluator.best_result is not None

        snapshots: list[ChromosomeSnapshot] = []
        costs: list[float] = []
        gene_matrix: list[np.ndarray] = []
        feasible_count = 0

        for chrom in self._population:
            proj = self.projection.project(chrom.genes)
            ev = chrom.evaluation
            costs.append(ev.objective_cost)
            gene_matrix.append(chrom.genes)
            if ev.is_feasible:
                feasible_count += 1

            snapshots.append(
                ChromosomeSnapshot(
                    id=chrom.id,
                    genes=[float(v) for v in chrom.genes],
                    evaluation=ev,
                    objective_cost=ev.objective_cost,
                    display_fitness=ev.display_fitness,
                    is_feasible=ev.is_feasible,
                    constraint_violation=ev.total_normalized_violation,
                    water_consumption_m3=ev.total_water_m3,
                    moisture_satisfaction_pct=ev.moisture_satisfaction_pct,
                    projection_u=proj.u,
                    projection_v=proj.v,
                    normalized_u=proj.normalized_u,
                    normalized_v=proj.normalized_v,
                    is_elite=chrom.is_elite,
                    parent_ids=chrom.parent_ids,
                    status_tag=chrom.status_tag,
                )
            )

        stacked = np.vstack(gene_matrix)
        diversity_std = float(np.mean(np.std(stacked, axis=0)))

        return GaStepEvent(
            algorithm="ga",
            phase=phase,
            generation=self._generation,
            global_step=self._global_step,
            population_size=len(self._population),
            population=snapshots,
            offspring_preview=offspring_preview or [],
            selected_parent_ids=selected_parent_ids or [],
            elite_ids=elite_ids or [],
            best_candidate=self.evaluator.best_result,
            evaluations_used=self.evaluator.evaluations_used,
            max_evaluations=self.evaluator.max_evaluations,
            remaining_evaluations=self.evaluator.remaining_evaluations,
            mean_cost=float(np.mean(costs)) if costs else 0.0,
            worst_cost=float(np.max(costs)) if costs else 0.0,
            diversity_std=diversity_std,
            feasible_count=feasible_count,
            event_description=description,
            elapsed_compute_ms=self._compute_seconds * 1000.0,
            is_terminal=is_terminal,
        )
