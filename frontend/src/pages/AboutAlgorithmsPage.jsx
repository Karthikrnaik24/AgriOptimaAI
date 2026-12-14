import { Bug, Dna } from 'lucide-react';

export function AboutAlgorithmsPage() {
  return (
    <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
      {/* BFO Section */}
      <section className="rounded-2xl border border-agri-border bg-agri-card p-6 shadow-panel space-y-4">
        <div className="flex items-center gap-3 border-b border-agri-border pb-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-agri-emerald/15 border border-agri-emerald/35 text-agri-emerald">
            <Bug className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-agri-text">
              Bacterial Foraging Optimization (BFO)
            </h2>
            <p className="text-xs text-agri-secondary">
              Inspired by E. coli chemotactic foraging behavior (Passino, 2002)
            </p>
          </div>
        </div>

        <div className="space-y-3 text-xs leading-relaxed text-agri-secondary">
          <div>
            <h3 className="text-sm font-semibold text-agri-text mb-1">Biological Inspiration</h3>
            <p>
              Bacteria such as <em>Escherichia coli</em> locate nutrient-rich regions and avoid noxious zones by alternating between random tumbling and directed swimming, reproducing when well-fed, and occasionally dispersing when environmental conditions shift.
            </p>
          </div>

          <div>
            <h3 className="text-sm font-semibold text-agri-text mb-1">Chemotaxis: Tumble &amp; Swim</h3>
            <p>
              At each chemotactic step j, bacterium i samples a random unit direction vector u_i = Δ / ||Δ|| from N(0, I₅) and tests a dimension-scaled step X_new = clip(X_old + C_vec · u_i). If the new irrigation strategy improves according to feasibility-first ranking, the bacterium swims up to Ns additional steps along the same vector u_i until improvement stops.
            </p>
          </div>

          <div>
            <h3 className="text-sm font-semibold text-agri-text mb-1">Reproduction</h3>
            <p>
              After Nc chemotactic steps, accumulated bacterial health is evaluated via (infeasible visits, cumulative violation, cumulative cost). The healthier half (S/2) survives and produces identical daughters with zero extra objective evaluations, maintaining population size S.
            </p>
          </div>

          <div>
            <h3 className="text-sm font-semibold text-agri-text mb-1">Elimination &amp; Dispersal</h3>
            <p>
              Every Nre reproduction cycles, each bacterium is eliminated with probability Ped and relocated uniformly inside the 5D bounds to maintain exploration, while the evaluator preserves the global best-so-far solution.
            </p>
          </div>

          <div className="rounded-xl border border-agri-border bg-agri-bg p-3 font-mono text-[11px] text-agri-emerald space-y-1">
            <div>C_vec = C · (x_max − x_min)</div>
            <div>u_i = Δ_i / ||Δ_i||₂,  Δ_i ~ N(0, I₅)</div>
            <div>X(j+1, k, l) = clip(X(j, k, l) + C_vec ⊙ u_i, x_min, x_max)</div>
          </div>
        </div>
      </section>

      {/* GA Section */}
      <section className="rounded-2xl border border-agri-border bg-agri-card p-6 shadow-panel space-y-4">
        <div className="flex items-center gap-3 border-b border-agri-border pb-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-agri-cyan/15 border border-agri-cyan/35 text-agri-cyan">
            <Dna className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-agri-text">
              Real-Coded Genetic Algorithm (GA)
            </h2>
            <p className="text-xs text-agri-secondary">
              Inspired by Darwinian natural selection and genetics (Holland; Deb SBX)
            </p>
          </div>
        </div>

        <div className="space-y-3 text-xs leading-relaxed text-agri-secondary">
          <div>
            <h3 className="text-sm font-semibold text-agri-text mb-1">Population, Chromosomes &amp; Genes</h3>
            <p>
              Each candidate irrigation schedule is encoded directly as a continuous 5-gene chromosome X = [x₁, x₂, x₃, x₄, x₅], where each real-valued gene corresponds to the irrigation depth (mm) for Wheat, Maize, Tomato, Soybean, and Citrus.
            </p>
          </div>

          <div>
            <h3 className="text-sm font-semibold text-agri-text mb-1">Feasibility-First Tournament Selection</h3>
            <p>
              To preserve constraint feasibility without distorting fitness scales, tournaments of size k compare candidates using Deb&apos;s feasibility-first rules: feasible solutions always beat infeasible ones, and infeasible candidates are compared by normalized constraint violation first.
            </p>
          </div>

          <div>
            <h3 className="text-sm font-semibold text-agri-text mb-1">Simulated Binary Crossover (SBX)</h3>
            <p>
              With probability pc, parent pairs recombine gene-by-gene using SBX with distribution index η_c = 15, producing offspring distributed symmetrically around parents while respecting domain bounds.
            </p>
          </div>

          <div>
            <h3 className="text-sm font-semibold text-agri-text mb-1">Gaussian Mutation &amp; Generation Replacement</h3>
            <p>
              Genes mutate independently with probability pm via zero-mean Gaussian perturbations scaled to each zone&apos;s irrigation span. Top E elites carry over unchanged, and offspring are evaluated safely within the remaining FE budget.
            </p>
          </div>

          <div className="rounded-xl border border-agri-border bg-agri-bg p-3 font-mono text-[11px] text-agri-cyan space-y-1">
            <div>β_q = (2u)^(1/(η_c+1))  if u ≤ 0.5  else  (1/(2(1−u)))^(1/(η_c+1))</div>
            <div>c₁ = 0.5[(1+β_q)p₁ + (1−β_q)p₂],  c₂ = 0.5[(1−β_q)p₁ + (1+β_q)p₂]</div>
            <div>x&apos;_j = clip(x_j + N(0, (σ_m · span_j)²), x_min_j, x_max_j)</div>
          </div>
        </div>
      </section>
    </div>
  );
}
