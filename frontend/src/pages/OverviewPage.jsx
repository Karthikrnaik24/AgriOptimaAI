import { Sprout, Target, Calculator, Cpu, Layers, ArrowRight } from 'lucide-react';

export function OverviewPage({ scenarios, onNavigate }) {
  const baseline = scenarios?.find((s) => s.id === 'balanced_farm') || scenarios?.[0];

  return (
    <div className="space-y-5">
      {/* Hero Banner */}
      <div className="rounded-2xl border border-agri-border bg-agri-card p-6 shadow-panel space-y-3">
        <div className="inline-flex items-center gap-2 rounded-full border border-agri-emerald/35 bg-agri-emerald/10 px-3 py-1 text-xs font-medium text-agri-emerald">
          <Sprout className="h-3.5 w-3.5" />
          Nature-Inspired Computation Academic Project
        </div>
        <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-agri-text">
          Interactive Smart Irrigation Optimization Using Bacterial Foraging Optimization and Genetic Algorithm
        </h2>
        <p className="text-sm leading-relaxed text-agri-secondary max-w-4xl">
          AgriOptima AI implements, simulates, visualizes, and benchmarks two genuine metaheuristic optimization algorithms—<strong className="text-agri-text">Bacterial Foraging Optimization (BFO)</strong> and a <strong className="text-agri-text">Real-Coded Genetic Algorithm (GA)</strong>—solving an identical 5-zone agricultural irrigation scheduling problem under shared constraints, shared evaluation budgets, and reproducible random seeds.
        </p>
        <div className="flex flex-wrap gap-2.5 pt-2">
          <button
            type="button"
            onClick={() => onNavigate('/bfo')}
            className="inline-flex items-center gap-1.5 rounded-xl bg-agri-emerald px-4 py-2 text-xs font-semibold text-agri-bg hover:bg-agri-emerald/90"
          >
            Launch BFO Simulation <ArrowRight className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => onNavigate('/ga')}
            className="inline-flex items-center gap-1.5 rounded-xl border border-agri-cyan/40 bg-agri-cyan/15 px-4 py-2 text-xs font-semibold text-agri-cyan hover:bg-agri-cyan/25"
          >
            Launch GA Simulation <ArrowRight className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => onNavigate('/comparison')}
            className="inline-flex items-center gap-1.5 rounded-xl border border-agri-border bg-agri-surfaceAlt px-4 py-2 text-xs font-semibold text-agri-text hover:border-agri-lime/50"
          >
            Open Comparison &amp; Benchmarks <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Objectives & Mathematical Model */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-2xl border border-agri-border bg-agri-card p-5 shadow-panel space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-agri-text">
            <Target className="h-4 w-4 text-agri-emerald" />
            <span>Problem Statement &amp; Objectives</span>
          </div>
          <ul className="space-y-2 text-xs text-agri-secondary leading-relaxed list-disc pl-4">
            <li>Determine optimal irrigation depths X = [x₁, x₂, x₃, x₄, x₅] (mm) across five crop zones.</li>
            <li>Maintain post-irrigation soil moisture near crop targets while penalizing wilting below comfort bounds more heavily than mild over-watering.</li>
            <li>Conserve water relative to the shared reservoir capacity V_max (m³) and balance moisture stress across zones.</li>
            <li>Enforce strict fairness: identical ObjectiveEvaluator logic, isolated FE counters, and feasibility-first ranking for both BFO and GA.</li>
          </ul>
        </div>

        <div className="rounded-2xl border border-agri-border bg-agri-card p-5 shadow-panel space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-agri-text">
            <Calculator className="h-4 w-4 text-agri-cyan" />
            <span>Common Mathematical Objective Model</span>
          </div>
          <div className="rounded-xl border border-agri-border bg-agri-bg p-3 font-mono text-xs text-agri-text space-y-1.5">
            <div>θ_final = θ_initial + 100 · (η · x − ET) / D</div>
            <div>V_total = Σ (area_i · x_i / 1000) ≤ V_max</div>
            <div className="text-agri-emerald">
              J(X) = 0.75 · J_moisture + 0.20 · J_water + 0.05 · J_balance
            </div>
            <div className="text-agri-secondary text-[11px]">
              Display Fitness = 1 / (1 + J) &middot; Ranking: Feasible &gt; Infeasible (by violation)
            </div>
          </div>
        </div>
      </div>

      {/* Three Scenarios */}
      <div className="rounded-2xl border border-agri-border bg-agri-card p-5 shadow-panel space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-agri-text">
          <Layers className="h-4 w-4 text-agri-lime" />
          <span>Three Synthetic Educational Farm Scenarios</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {(scenarios || []).map((sc) => (
            <div
              key={sc.id}
              className="rounded-xl border border-agri-border bg-agri-bg/70 p-4 space-y-2"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold text-agri-text">{sc.name}</span>
                <span className="rounded-md bg-agri-cyan/15 px-2 py-0.5 text-[11px] font-mono text-agri-cyan">
                  {sc.reservoir_capacity_m3} m³
                </span>
              </div>
              <p className="text-xs text-agri-secondary leading-relaxed">{sc.description}</p>
              <div className="text-[11px] font-mono text-agri-lime">
                Benchmark target cost: {sc.target_benchmark_cost}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Five Agricultural Zones Table */}
      {baseline && (
        <div className="rounded-2xl border border-agri-border bg-agri-card p-5 shadow-panel space-y-3 overflow-x-auto">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-agri-text">
              Five Agricultural Zones (Baseline Synthetic Educational Data)
            </h3>
            <span className="text-[11px] text-agri-warning">{baseline.data_disclaimer}</span>
          </div>
          <table className="w-full text-left text-xs">
            <thead className="border-b border-agri-border text-[10px] uppercase tracking-wider text-agri-secondary">
              <tr>
                <th className="py-2 pr-3">Crop</th>
                <th className="py-2 px-3">Area (m²)</th>
                <th className="py-2 px-3">Initial θ</th>
                <th className="py-2 px-3">Target θ</th>
                <th className="py-2 px-3">Comfort Band</th>
                <th className="py-2 px-3">Root Depth</th>
                <th className="py-2 px-3">ET (mm)</th>
                <th className="py-2 px-3">Efficiency</th>
                <th className="py-2 px-3">Bounds (mm)</th>
                <th className="py-2 pl-3">Sensitivity</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-agri-border/60 font-mono text-[11px]">
              {baseline.zones.map((z) => (
                <tr key={z.name}>
                  <td className="py-2 pr-3 font-sans font-semibold text-agri-text">{z.crop_name}</td>
                  <td className="py-2 px-3">{z.area_m2}</td>
                  <td className="py-2 px-3">{z.initial_moisture_pct}%</td>
                  <td className="py-2 px-3 text-agri-emerald">{z.target_moisture_pct}%</td>
                  <td className="py-2 px-3">[{z.lower_moisture_pct}%, {z.upper_moisture_pct}%]</td>
                  <td className="py-2 px-3">{z.root_depth_mm} mm</td>
                  <td className="py-2 px-3">{z.evapotranspiration_mm}</td>
                  <td className="py-2 px-3">{z.irrigation_efficiency}</td>
                  <td className="py-2 px-3">[{z.min_irrigation_mm}, {z.max_irrigation_mm}]</td>
                  <td className="py-2 pl-3">{z.sensitivity_weight}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Technology Stack */}
      <div className="rounded-2xl border border-agri-border bg-agri-card p-5 shadow-panel space-y-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-agri-text">
          <Cpu className="h-4 w-4 text-agri-emerald" />
          <span>Technology Stack</span>
        </div>
        <p className="text-xs text-agri-secondary leading-relaxed">
          <strong className="text-agri-text">Frontend:</strong> React 18, Vite, Tailwind CSS, Framer Motion, Recharts, Lucide Icons, HTML5 Canvas &nbsp;|&nbsp;{' '}
          <strong className="text-agri-text">Backend:</strong> Python 3.12, FastAPI, NumPy, Pydantic v2, WebSockets, Pytest.
        </p>
      </div>
    </div>
  );
}
