import { useMemo, useState } from 'react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import {
  Play,
  BarChart3,
  Download,
  Trophy,
  Loader2,
  Clock,
  Droplets,
  Gauge,
  Activity,
  Radio,
  Cpu,
  CheckCircle2,
} from 'lucide-react';
import { apiClient } from '../api/client';
import { DEFAULT_BFO_CONFIG, DEFAULT_GA_CONFIG } from '../constants/defaultConfigs';
import { useSimulation } from '../hooks/useSimulation';
import { MetricCard } from '../components/common/MetricCard';
import { StatusBanner } from '../components/common/StatusBanner';
import { ParameterPanel, validateAlgoConfig } from '../components/simulation/ParameterPanel';
import { ControlBar } from '../components/simulation/ControlBar';
import { PopulationCanvas } from '../components/simulation/PopulationCanvas';

const TOOLTIP_STYLE = {
  backgroundColor: '#0A120F',
  border: '1px solid #1B3025',
  borderRadius: '10px',
  fontSize: '11px',
  color: '#F8FAFC',
};

const LEGEND_STYLE = { fontSize: '11px' };
const DOMAIN_FE = ['dataMin', 'dataMax'];
const DOMAIN_AUTO = ['auto', 'auto'];
const DOMAIN_PCT = [0, 100];

function mergeConvergenceByEvaluation(bfoCurve = [], gaCurve = []) {
  const allEvals = new Set();
  bfoCurve.forEach((p) => allEvals.add(p.evaluation));
  gaCurve.forEach((p) => allEvals.add(p.evaluation));
  const sorted = Array.from(allEvals).sort((a, b) => a - b);

  let bIdx = 0;
  let gIdx = 0;
  let lastBfo = null;
  let lastGa = null;

  return sorted.map((ev) => {
    while (bIdx < bfoCurve.length && bfoCurve[bIdx].evaluation <= ev) {
      lastBfo = bfoCurve[bIdx].best_cost;
      bIdx += 1;
    }
    while (gIdx < gaCurve.length && gaCurve[gIdx].evaluation <= ev) {
      lastGa = gaCurve[gIdx].best_cost;
      gIdx += 1;
    }
    return {
      evaluation: ev,
      bfo_cost: lastBfo,
      ga_cost: lastGa,
    };
  });
}

function mergeBatchMeanConvergence(bfoPts = [], gaPts = []) {
  const gaByEval = new Map(gaPts.map((p) => [p.evaluation, p]));
  return bfoPts.map((p) => ({
    evaluation: p.evaluation,
    bfo_mean_cost: p.mean_cost,
    ga_mean_cost: gaByEval.get(p.evaluation)?.mean_cost ?? null,
  }));
}

export function ComparisonDashboard({
  scenarios,
  selectedScenarioId,
  onSelectScenario,
  scenario,
}) {
  const [activeTab, setActiveTab] = useState('single'); // 'single' | 'batch' | 'dual'

  // Shared parameters
  const [seed, setSeed] = useState(42);
  const [maxEvaluations, setMaxEvaluations] = useState(2000);
  const [bfoConfig, setBfoConfig] = useState(DEFAULT_BFO_CONFIG);
  const [gaConfig, setGaConfig] = useState(DEFAULT_GA_CONFIG);
  const [showAlgoParams, setShowAlgoParams] = useState(false);

  // Mode A: Single Comparison
  const [singleLoading, setSingleLoading] = useState(false);
  const [singleError, setSingleError] = useState(null);
  const [singleResult, setSingleResult] = useState(null);

  // Mode B: Multi-Seed Benchmark
  const [numSeeds, setNumSeeds] = useState(20);
  const [baseSeed, setBaseSeed] = useState(1);
  const [batchLoading, setBatchLoading] = useState(false);
  const [batchError, setBatchError] = useState(null);
  const [batchResult, setBatchResult] = useState(null);

  // Mode C: Live Dual WebSocket
  const dualSim = useSimulation('dual');
  const [selectedBfoId, setSelectedBfoId] = useState(null);
  const [selectedGaId, setSelectedGaId] = useState(null);

  const syncedBfo = useMemo(
    () => ({ ...bfoConfig, seed, max_evaluations: maxEvaluations }),
    [bfoConfig, maxEvaluations, seed]
  );
  const syncedGa = useMemo(
    () => ({ ...gaConfig, seed, max_evaluations: maxEvaluations }),
    [gaConfig, maxEvaluations, seed]
  );

  const bfoValidationErr = validateAlgoConfig('bfo', syncedBfo);
  const gaValidationErr = validateAlgoConfig('ga', syncedGa);
  const configValidationErr = bfoValidationErr || gaValidationErr;

  const handleRunSingle = async () => {
    if (singleLoading || configValidationErr) return;
    setSingleLoading(true);
    setSingleError(null);
    try {
      const data = await apiClient.compareSingle({
        scenario_id: selectedScenarioId,
        seed,
        max_evaluations: maxEvaluations,
        bfo_config: syncedBfo,
        ga_config: syncedGa,
      });
      setSingleResult(data);
    } catch (err) {
      setSingleError(err.message || 'Single comparison failed.');
    } finally {
      setSingleLoading(false);
    }
  };

  const handleRunBatch = async () => {
    if (batchLoading || configValidationErr) return;
    setBatchLoading(true);
    setBatchError(null);
    try {
      const data = await apiClient.compareBatch({
        scenario_id: selectedScenarioId,
        num_seeds: numSeeds,
        base_seed: baseSeed,
        max_evaluations: maxEvaluations,
        bfo_config: syncedBfo,
        ga_config: syncedGa,
      });
      setBatchResult(data);
    } catch (err) {
      setBatchError(err.message || 'Multi-seed benchmark failed.');
    } finally {
      setBatchLoading(false);
    }
  };

  const handleExportCsv = () => {
    if (!batchResult?.seed_results?.length) return;
    const headers = [
      'seed',
      'bfo_cost',
      'bfo_feasible',
      'bfo_water_m3',
      'bfo_satisfaction_pct',
      'bfo_time_ms',
      'bfo_evals',
      'bfo_target_fe',
      'ga_cost',
      'ga_feasible',
      'ga_water_m3',
      'ga_satisfaction_pct',
      'ga_time_ms',
      'ga_evals',
      'ga_target_fe',
      'winner',
    ];
    const rows = batchResult.seed_results.map((r) =>
      [
        r.seed,
        r.bfo_cost,
        r.bfo_feasible,
        r.bfo_water_m3,
        r.bfo_satisfaction_pct,
        r.bfo_time_ms,
        r.bfo_evals,
        r.bfo_target_fe ?? '',
        r.ga_cost,
        r.ga_feasible,
        r.ga_water_m3,
        r.ga_satisfaction_pct,
        r.ga_time_ms,
        r.ga_evals,
        r.ga_target_fe ?? '',
        r.winner,
      ].join(',')
    );
    const csv = [headers.join(','), ...rows].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `agrioptima_${batchResult.scenario.id}_${batchResult.num_seeds}seeds.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const singleConvergenceData = useMemo(() => {
    if (!singleResult) return [];
    return mergeConvergenceByEvaluation(
      singleResult.bfo.convergence_curve,
      singleResult.ga.convergence_curve
    );
  }, [singleResult]);

  const singleZoneCompareData = useMemo(() => {
    if (!singleResult) return [];
    return singleResult.scenario.zones.map((z, idx) => ({
      zone: z.crop_name,
      BFO: Number(singleResult.bfo.best_candidate.decision_vector[idx].toFixed(2)),
      GA: Number(singleResult.ga.best_candidate.decision_vector[idx].toFixed(2)),
    }));
  }, [singleResult]);

  const batchConvergenceData = useMemo(() => {
    if (!batchResult) return [];
    return mergeBatchMeanConvergence(
      batchResult.mean_convergence_bfo,
      batchResult.mean_convergence_ga
    );
  }, [batchResult]);

  const dualBfo = dualSim.frame?.bfo || null;
  const dualGa = dualSim.frame?.ga || null;

  const dualConvergenceData = useMemo(() => {
    return mergeConvergenceByEvaluation(
      dualBfo?.convergence_history || [],
      dualGa?.convergence_history || []
    );
  }, [dualBfo?.convergence_history, dualGa?.convergence_history]);

  const dualWaterChartData = useMemo(() => {
    if (!dualBfo || !dualGa) return [];
    return [
      {
        metric: 'Water Used (m³)',
        BFO: Number(dualBfo.water_consumption_m3.toFixed(2)),
        GA: Number(dualGa.water_consumption_m3.toFixed(2)),
        ReservoirCap: scenario?.reservoir_capacity_m3 ?? 340,
      },
    ];
  }, [dualBfo, dualGa, scenario?.reservoir_capacity_m3]);

  const dualZoneCompareData = useMemo(() => {
    if (!dualBfo?.best_candidate || !dualGa?.best_candidate || !scenario?.zones) return [];
    return scenario.zones.map((z, idx) => ({
      zone: z.crop_name,
      BFO: Number(dualBfo.best_candidate.decision_vector[idx].toFixed(2)),
      GA: Number(dualGa.best_candidate.decision_vector[idx].toFixed(2)),
    }));
  }, [dualBfo?.best_candidate, dualGa?.best_candidate, scenario?.zones]);

  return (
    <div className="space-y-5">
      {/* Mode Switcher Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-agri-border bg-agri-card p-3 shadow-panel">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setActiveTab('single')}
            className={`rounded-xl px-4 py-2 text-xs font-semibold transition-colors ${
              activeTab === 'single'
                ? 'bg-agri-emerald text-agri-bg'
                : 'bg-agri-bg text-agri-secondary hover:text-agri-text border border-agri-border'
            }`}
          >
            Mode A &mdash; Single Comparison
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('batch')}
            className={`rounded-xl px-4 py-2 text-xs font-semibold transition-colors ${
              activeTab === 'batch'
                ? 'bg-agri-emerald text-agri-bg'
                : 'bg-agri-bg text-agri-secondary hover:text-agri-text border border-agri-border'
            }`}
          >
            Mode B &mdash; Multi-Seed Experiment
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('dual')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold transition-colors ${
              activeTab === 'dual'
                ? 'bg-agri-cyan text-agri-bg'
                : 'bg-agri-bg text-agri-secondary hover:text-agri-text border border-agri-border'
            }`}
          >
            <Radio className="h-3.5 w-3.5" />
            Live Dual Optimization Arena
          </button>
        </div>

        <button
          type="button"
          onClick={() => setShowAlgoParams((s) => !s)}
          className="rounded-xl border border-agri-border bg-agri-surfaceAlt px-3 py-1.5 text-xs font-medium text-agri-text hover:border-agri-emerald/50"
        >
          {showAlgoParams ? 'Hide Algorithm Hyperparameters' : 'Configure BFO & GA Hyperparameters'}
        </button>
      </div>

      {/* Shared Configuration Bar */}
      <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="space-y-1">
            <label htmlFor="cmp-scenario" className="text-[11px] font-medium text-agri-secondary">
              Farm Scenario
            </label>
            <select
              id="cmp-scenario"
              value={selectedScenarioId}
              onChange={(e) => onSelectScenario(e.target.value)}
              className="w-full rounded-xl border border-agri-border bg-agri-bg px-3 py-2 text-xs text-agri-text focus:border-agri-emerald focus:outline-none"
            >
              {scenarios.map((s) => (
                <option key={s.id} value={s.id} className="bg-agri-card">
                  {s.name} ({s.reservoir_capacity_m3} m³)
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1">
            <label htmlFor="cmp-budget" className="text-[11px] font-medium text-agri-secondary">
              Shared FE Budget (max_evaluations)
            </label>
            <input
              id="cmp-budget"
              type="number"
              min={20}
              max={20000}
              step={50}
              value={maxEvaluations}
              onChange={(e) => setMaxEvaluations(Number(e.target.value) || 2000)}
              className="w-full rounded-xl border border-agri-border bg-agri-bg px-3 py-2 text-xs font-mono text-agri-text focus:border-agri-emerald focus:outline-none"
            />
          </div>

          {activeTab === 'batch' ? (
            <>
              <div className="space-y-1">
                <label htmlFor="cmp-num-seeds" className="text-[11px] font-medium text-agri-secondary">
                  Number of Paired Seeds
                </label>
                <input
                  id="cmp-num-seeds"
                  type="number"
                  min={2}
                  max={50}
                  step={1}
                  value={numSeeds}
                  onChange={(e) => setNumSeeds(Math.max(2, Number(e.target.value) || 20))}
                  className="w-full rounded-xl border border-agri-border bg-agri-bg px-3 py-2 text-xs font-mono text-agri-text focus:border-agri-emerald focus:outline-none"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="cmp-base-seed" className="text-[11px] font-medium text-agri-secondary">
                  Starting Seed
                </label>
                <input
                  id="cmp-base-seed"
                  type="number"
                  min={0}
                  max={999999}
                  step={1}
                  value={baseSeed}
                  onChange={(e) => setBaseSeed(Math.max(0, Number(e.target.value) || 1))}
                  className="w-full rounded-xl border border-agri-border bg-agri-bg px-3 py-2 text-xs font-mono text-agri-text focus:border-agri-emerald focus:outline-none"
                />
              </div>
            </>
          ) : (
            <div className="space-y-1">
              <label htmlFor="cmp-seed" className="text-[11px] font-medium text-agri-secondary">
                Paired Random Seed
              </label>
              <input
                id="cmp-seed"
                type="number"
                min={0}
                max={999999}
                step={1}
                value={seed}
                onChange={(e) => setSeed(Math.max(0, Number(e.target.value) || 0))}
                className="w-full rounded-xl border border-agri-border bg-agri-bg px-3 py-2 text-xs font-mono text-agri-text focus:border-agri-emerald focus:outline-none"
              />
            </div>
          )}

          {activeTab !== 'dual' && (
            <div className="flex items-end">
              {activeTab === 'single' ? (
                <button
                  type="button"
                  onClick={handleRunSingle}
                  disabled={singleLoading || Boolean(configValidationErr)}
                  className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-agri-emerald px-4 py-2 text-xs font-semibold text-agri-bg hover:bg-agri-emerald/90 disabled:opacity-45 disabled:cursor-not-allowed transition-colors"
                >
                  {singleLoading ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Play className="h-4 w-4" />
                  )}
                  {singleLoading ? 'Running Comparison...' : 'RUN BFO VS GA COMPARISON'}
                </button>
              ) : (
                <button
                  type="button"
                  onClick={handleRunBatch}
                  disabled={batchLoading || Boolean(configValidationErr)}
                  className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-agri-emerald px-4 py-2 text-xs font-semibold text-agri-bg hover:bg-agri-emerald/90 disabled:opacity-45 disabled:cursor-not-allowed transition-colors"
                >
                  {batchLoading ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <BarChart3 className="h-4 w-4" />
                  )}
                  {batchLoading ? 'Running Statistical Benchmark...' : 'RUN STATISTICAL BENCHMARK'}
                </button>
              )}
            </div>
          )}
        </div>

        {configValidationErr && (
          <StatusBanner tone="warning" title="Invalid Algorithm Parameters" message={configValidationErr} />
        )}

        {showAlgoParams && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-2 border-t border-agri-border">
            <ParameterPanel algorithm="bfo" config={syncedBfo} onChange={setBfoConfig} compact />
            <ParameterPanel algorithm="ga" config={syncedGa} onChange={setGaConfig} compact />
          </div>
        )}
      </div>

      {/* ======================== MODE A: SINGLE COMPARISON ======================== */}
      {activeTab === 'single' && (
        <div className="space-y-5">
          {singleError && (
            <StatusBanner
              tone="error"
              title="Single Comparison Error"
              message={singleError}
              onRetry={handleRunSingle}
            />
          )}

          {singleLoading && (
            <div className="rounded-2xl border border-agri-border bg-agri-card p-6 flex items-center gap-3 text-sm text-agri-text">
              <Loader2 className="h-5 w-5 animate-spin text-agri-emerald" />
              <span>
                Executing independent BFO and GA optimization runs on <strong>{scenario?.name}</strong> (seed={seed}, budget={maxEvaluations} FEs)...
              </span>
            </div>
          )}

          {!singleLoading && !singleResult && !singleError && (
            <div className="rounded-2xl border border-agri-border bg-agri-card p-8 text-center text-xs text-agri-secondary">
              Click <strong className="text-agri-text">RUN BFO VS GA COMPARISON</strong> to execute both algorithms on identical initial bounds, objective function, seed, and FE budget.
            </div>
          )}

          {singleResult && (
            <>
              <div className="rounded-2xl border border-agri-emerald/35 bg-agri-emerald/10 p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <Trophy className="h-5 w-5 text-agri-lime shrink-0" />
                  <div>
                    <div className="text-sm font-semibold text-agri-text">
                      Single-Seed Winner:{' '}
                      <span className="text-agri-emerald uppercase">{singleResult.winner}</span>
                    </div>
                    <p className="text-xs text-agri-secondary">{singleResult.academic_note}</p>
                  </div>
                </div>
                <span className="rounded-xl border border-agri-border bg-agri-card px-3 py-1.5 text-[11px] font-mono text-agri-text">
                  BFO {singleResult.bfo.iterations_or_generations} chemotactic steps vs. GA {singleResult.ga.iterations_or_generations} generations
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <MetricCard
                  label="BFO Best Cost"
                  value={singleResult.bfo.best_candidate.objective_cost.toFixed(5)}
                  subtext={`${singleResult.bfo.evaluations_used} FEs · ${singleResult.bfo.best_candidate.is_feasible ? 'Feasible' : 'Infeasible'}`}
                  icon={Activity}
                  accent="emerald"
                />
                <MetricCard
                  label="GA Best Cost"
                  value={singleResult.ga.best_candidate.objective_cost.toFixed(5)}
                  subtext={`${singleResult.ga.evaluations_used} FEs · ${singleResult.ga.best_candidate.is_feasible ? 'Feasible' : 'Infeasible'}`}
                  icon={Activity}
                  accent="cyan"
                />
                <MetricCard
                  label="BFO Execution Time"
                  value={`${singleResult.bfo.elapsed_compute_ms.toFixed(1)} ms`}
                  subtext={`Target FE: ${singleResult.bfo.first_target_evaluation ?? '—'}`}
                  icon={Clock}
                  accent="emerald"
                />
                <MetricCard
                  label="GA Execution Time"
                  value={`${singleResult.ga.elapsed_compute_ms.toFixed(1)} ms`}
                  subtext={`Target FE: ${singleResult.ga.first_target_evaluation ?? '—'}`}
                  icon={Clock}
                  accent="cyan"
                />
                <MetricCard
                  label="BFO Water Used"
                  value={`${singleResult.bfo.best_candidate.total_water_m3.toFixed(2)} m³`}
                  subtext={`Cap ${singleResult.scenario.reservoir_capacity_m3} m³`}
                  icon={Droplets}
                  accent="emerald"
                />
                <MetricCard
                  label="GA Water Used"
                  value={`${singleResult.ga.best_candidate.total_water_m3.toFixed(2)} m³`}
                  subtext={`Cap ${singleResult.scenario.reservoir_capacity_m3} m³`}
                  icon={Droplets}
                  accent="cyan"
                />
                <MetricCard
                  label="BFO Satisfaction"
                  value={`${singleResult.bfo.best_candidate.moisture_satisfaction_pct.toFixed(2)}%`}
                  subtext="5-zone mean"
                  icon={Gauge}
                  accent="emerald"
                />
                <MetricCard
                  label="GA Satisfaction"
                  value={`${singleResult.ga.best_candidate.moisture_satisfaction_pct.toFixed(2)}%`}
                  subtext="5-zone mean"
                  icon={Gauge}
                  accent="cyan"
                />
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel">
                  <h3 className="text-xs font-semibold text-agri-text mb-3">
                    1. Convergence Comparison (Objective Cost vs. Function Evaluations)
                  </h3>
                  <div className="h-64 w-full min-w-0">
                    <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={200} debounce={50}>
                      <LineChart data={singleConvergenceData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                        <XAxis type="number" dataKey="evaluation" domain={DOMAIN_FE} allowDecimals={false} stroke="#94A3B8" fontSize={10} />
                        <YAxis stroke="#94A3B8" fontSize={10} domain={DOMAIN_AUTO} width={52} />
                        <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                        <Legend wrapperStyle={LEGEND_STYLE} />
                        <Line type="monotone" dataKey="bfo_cost" name="BFO Cost" stroke="#22C55E" strokeWidth={2} dot={false} isAnimationActive={false} />
                        <Line type="monotone" dataKey="ga_cost" name="GA Cost" stroke="#38BDF8" strokeWidth={2} dot={false} isAnimationActive={false} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel">
                  <h3 className="text-xs font-semibold text-agri-text mb-3">
                    2. Final Five-Zone Irrigation Allocation (mm)
                  </h3>
                  <div className="h-64 w-full min-w-0">
                    <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={200} debounce={50}>
                      <BarChart data={singleZoneCompareData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                        <XAxis dataKey="zone" stroke="#94A3B8" fontSize={10} />
                        <YAxis stroke="#94A3B8" fontSize={10} width={44} />
                        <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                        <Legend wrapperStyle={LEGEND_STYLE} />
                        <Bar dataKey="BFO" fill="#22C55E" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                        <Bar dataKey="GA" fill="#38BDF8" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel">
                  <h3 className="text-xs font-semibold text-agri-text mb-3">
                    3. Final Objective Cost J(X*) Comparison (Lower is Better)
                  </h3>
                  <div className="h-52 w-full min-w-0">
                    <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={170} debounce={50}>
                      <BarChart
                        data={[
                          {
                            metric: 'Objective Cost',
                            BFO: Number(singleResult.bfo.best_candidate.objective_cost.toFixed(5)),
                            GA: Number(singleResult.ga.best_candidate.objective_cost.toFixed(5)),
                          },
                        ]}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                        <XAxis dataKey="metric" stroke="#94A3B8" fontSize={10} />
                        <YAxis stroke="#94A3B8" fontSize={10} width={52} />
                        <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                        <Legend wrapperStyle={LEGEND_STYLE} />
                        <Bar dataKey="BFO" fill="#22C55E" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                        <Bar dataKey="GA" fill="#38BDF8" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel">
                  <h3 className="text-xs font-semibold text-agri-text mb-3">
                    4. Pure Compute Execution Time (ms)
                  </h3>
                  <div className="h-52 w-full min-w-0">
                    <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={170} debounce={50}>
                      <BarChart
                        data={[
                          {
                            metric: 'Compute Time (ms)',
                            BFO: Number(singleResult.bfo.elapsed_compute_ms.toFixed(2)),
                            GA: Number(singleResult.ga.elapsed_compute_ms.toFixed(2)),
                          },
                        ]}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                        <XAxis dataKey="metric" stroke="#94A3B8" fontSize={10} />
                        <YAxis stroke="#94A3B8" fontSize={10} width={48} />
                        <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                        <Legend wrapperStyle={LEGEND_STYLE} />
                        <Bar dataKey="BFO" fill="#22C55E" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                        <Bar dataKey="GA" fill="#38BDF8" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel">
                  <h3 className="text-xs font-semibold text-agri-text mb-3">
                    5. Total Water Consumption (m³)
                  </h3>
                  <div className="h-52 w-full min-w-0">
                    <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={170} debounce={50}>
                      <BarChart
                        data={[
                          {
                            metric: 'Water Used (m³)',
                            BFO: Number(singleResult.bfo.best_candidate.total_water_m3.toFixed(2)),
                            GA: Number(singleResult.ga.best_candidate.total_water_m3.toFixed(2)),
                          },
                        ]}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                        <XAxis dataKey="metric" stroke="#94A3B8" fontSize={10} />
                        <YAxis stroke="#94A3B8" fontSize={10} width={48} />
                        <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                        <Legend wrapperStyle={LEGEND_STYLE} />
                        <Bar dataKey="BFO" fill="#22C55E" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                        <Bar dataKey="GA" fill="#38BDF8" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel">
                  <h3 className="text-xs font-semibold text-agri-text mb-3">
                    6. Soil Moisture Satisfaction (%)
                  </h3>
                  <div className="h-52 w-full min-w-0">
                    <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={170} debounce={50}>
                      <BarChart
                        data={[
                          {
                            metric: 'Satisfaction (%)',
                            BFO: Number(singleResult.bfo.best_candidate.moisture_satisfaction_pct.toFixed(2)),
                            GA: Number(singleResult.ga.best_candidate.moisture_satisfaction_pct.toFixed(2)),
                          },
                        ]}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                        <XAxis dataKey="metric" stroke="#94A3B8" fontSize={10} />
                        <YAxis stroke="#94A3B8" fontSize={10} domain={DOMAIN_PCT} width={44} />
                        <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                        <Legend wrapperStyle={LEGEND_STYLE} />
                        <Bar dataKey="BFO" fill="#22C55E" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                        <Bar dataKey="GA" fill="#38BDF8" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* ======================== MODE B: MULTI-SEED BENCHMARK ======================== */}
      {activeTab === 'batch' && (
        <div className="space-y-5">
          {batchError && (
            <StatusBanner
              tone="error"
              title="Multi-Seed Benchmark Error"
              message={batchError}
              onRetry={handleRunBatch}
            />
          )}

          {batchLoading && (
            <div className="rounded-2xl border border-agri-cyan/35 bg-agri-card p-6 flex items-start gap-3 text-sm text-agri-text">
              <Loader2 className="h-5 w-5 animate-spin text-agri-cyan shrink-0 mt-0.5" />
              <div>
                <div className="font-semibold">
                  Statistical benchmark running ({numSeeds} paired seeds &times; 2 algorithms = {numSeeds * 2} independent runs)...
                </div>
                <p className="text-xs text-agri-secondary mt-1">
                  Running real NumPy optimizations on the backend. A 20-seed benchmark at 2,000 FEs can take up to several minutes; please keep this tab open and do not resubmit.
                </p>
              </div>
            </div>
          )}

          {!batchLoading && !batchResult && !batchError && (
            <div className="rounded-2xl border border-agri-border bg-agri-card p-8 text-center text-xs text-agri-secondary">
              Configure paired seeds (default 20) and click <strong className="text-agri-text">RUN STATISTICAL BENCHMARK</strong> to compute actual multi-seed statistics.
            </div>
          )}

          {batchResult && (
            <>
              <div className="rounded-2xl border border-agri-emerald/35 bg-agri-emerald/10 p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-start gap-3 max-w-4xl">
                  <Trophy className="h-5 w-5 text-agri-lime shrink-0 mt-0.5" />
                  <div>
                    <div className="text-sm font-semibold text-agri-text">
                      Scenario Benchmark Result ({batchResult.num_seeds} Paired Seeds):{' '}
                      <span className="text-agri-emerald uppercase">{batchResult.overall_winner}</span>
                      <span className="text-xs font-normal text-agri-secondary ml-2">
                        (Ties: {batchResult.tie_count})
                      </span>
                    </div>
                    <p className="text-xs text-agri-secondary mt-1 leading-relaxed">
                      {batchResult.academic_summary}
                    </p>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={handleExportCsv}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-agri-border bg-agri-card px-3.5 py-2 text-xs font-semibold text-agri-text hover:border-agri-emerald/50 transition-colors"
                >
                  <Download className="h-3.5 w-3.5 text-agri-emerald" />
                  Export CSV
                </button>
              </div>

              <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel overflow-x-auto">
                <h3 className="text-sm font-semibold text-agri-text mb-3">
                  Statistical Comparison Table ({batchResult.scenario.name}, {batchResult.max_evaluations} FEs)
                </h3>
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-agri-border text-[11px] uppercase tracking-wider text-agri-secondary">
                    <tr>
                      <th className="py-2 pr-4">Metric</th>
                      <th className="py-2 px-4 text-agri-emerald">BFO</th>
                      <th className="py-2 px-4 text-agri-cyan">GA</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-agri-border/60 font-mono">
                    {[
                      ['Mean Objective Cost', batchResult.bfo_stats.mean_cost.toFixed(6), batchResult.ga_stats.mean_cost.toFixed(6)],
                      ['Std. Deviation Cost', batchResult.bfo_stats.std_cost.toFixed(6), batchResult.ga_stats.std_cost.toFixed(6)],
                      ['Median Cost', batchResult.bfo_stats.median_cost.toFixed(6), batchResult.ga_stats.median_cost.toFixed(6)],
                      ['Best Cost', batchResult.bfo_stats.best_cost.toFixed(6), batchResult.ga_stats.best_cost.toFixed(6)],
                      ['Worst Cost', batchResult.bfo_stats.worst_cost.toFixed(6), batchResult.ga_stats.worst_cost.toFixed(6)],
                      ['Mean Execution Time (ms)', batchResult.bfo_stats.mean_execution_time_ms.toFixed(2), batchResult.ga_stats.mean_execution_time_ms.toFixed(2)],
                      ['Mean Water Consumption (m³)', batchResult.bfo_stats.mean_water_m3.toFixed(2), batchResult.ga_stats.mean_water_m3.toFixed(2)],
                      ['Mean Moisture Satisfaction (%)', `${batchResult.bfo_stats.mean_satisfaction_pct.toFixed(2)}%`, `${batchResult.ga_stats.mean_satisfaction_pct.toFixed(2)}%`],
                      ['Feasibility Rate', `${batchResult.bfo_stats.feasibility_rate_pct.toFixed(1)}%`, `${batchResult.ga_stats.feasibility_rate_pct.toFixed(1)}%`],
                      ['Target Attainment Rate', `${batchResult.bfo_stats.target_attainment_rate_pct.toFixed(1)}%`, `${batchResult.ga_stats.target_attainment_rate_pct.toFixed(1)}%`],
                      ['Mean Evaluations to Target', batchResult.bfo_stats.mean_evaluations_to_target?.toFixed(1) ?? 'N/A', batchResult.ga_stats.mean_evaluations_to_target?.toFixed(1) ?? 'N/A'],
                      ['Win Rate', `${batchResult.bfo_stats.win_rate_pct.toFixed(1)}% (${batchResult.bfo_stats.win_count}/${batchResult.num_seeds})`, `${batchResult.ga_stats.win_rate_pct.toFixed(1)}% (${batchResult.ga_stats.win_count}/${batchResult.num_seeds})`],
                    ].map(([label, bfoVal, gaVal]) => (
                      <tr key={label}>
                        <td className="py-2 pr-4 font-sans text-agri-secondary">{label}</td>
                        <td className="py-2 px-4 text-agri-text">{bfoVal}</td>
                        <td className="py-2 px-4 text-agri-text">{gaVal}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel">
                  <h3 className="text-xs font-semibold text-agri-text mb-3">
                    Mean Convergence Curve Across {batchResult.num_seeds} Seeds
                  </h3>
                  <div className="h-64 w-full min-w-0">
                    <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={200} debounce={50}>
                      <LineChart data={batchConvergenceData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                        <XAxis type="number" dataKey="evaluation" domain={DOMAIN_FE} allowDecimals={false} stroke="#94A3B8" fontSize={10} />
                        <YAxis stroke="#94A3B8" fontSize={10} domain={DOMAIN_AUTO} width={52} />
                        <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                        <Legend wrapperStyle={LEGEND_STYLE} />
                        <Line type="monotone" dataKey="bfo_mean_cost" name="BFO Mean Cost" stroke="#22C55E" strokeWidth={2} dot={false} isAnimationActive={false} />
                        <Line type="monotone" dataKey="ga_mean_cost" name="GA Mean Cost" stroke="#38BDF8" strokeWidth={2} dot={false} isAnimationActive={false} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel">
                  <h3 className="text-xs font-semibold text-agri-text mb-3">
                    Rates Comparison (Feasibility, Target Attainment, Win Rate %)
                  </h3>
                  <div className="h-64 w-full min-w-0">
                    <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={200} debounce={50}>
                      <BarChart
                        data={[
                          {
                            metric: 'Feasibility %',
                            BFO: batchResult.bfo_stats.feasibility_rate_pct,
                            GA: batchResult.ga_stats.feasibility_rate_pct,
                          },
                          {
                            metric: 'Target Rate %',
                            BFO: batchResult.bfo_stats.target_attainment_rate_pct,
                            GA: batchResult.ga_stats.target_attainment_rate_pct,
                          },
                          {
                            metric: 'Win Rate %',
                            BFO: batchResult.bfo_stats.win_rate_pct,
                            GA: batchResult.ga_stats.win_rate_pct,
                          },
                        ]}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                        <XAxis dataKey="metric" stroke="#94A3B8" fontSize={10} />
                        <YAxis stroke="#94A3B8" fontSize={10} domain={DOMAIN_PCT} width={44} />
                        <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                        <Legend wrapperStyle={LEGEND_STYLE} />
                        <Bar dataKey="BFO" fill="#22C55E" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                        <Bar dataKey="GA" fill="#38BDF8" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel overflow-x-auto max-h-80 overflow-y-auto">
                <h3 className="text-sm font-semibold text-agri-text mb-3">
                  Per-Seed Paired Trial Results
                </h3>
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 bg-agri-sidebar text-[10px] uppercase tracking-wider text-agri-secondary border-b border-agri-border">
                    <tr>
                      <th className="px-2 py-2">Seed</th>
                      <th className="px-2 py-2">BFO Cost</th>
                      <th className="px-2 py-2">BFO Water</th>
                      <th className="px-2 py-2">BFO Sat</th>
                      <th className="px-2 py-2">GA Cost</th>
                      <th className="px-2 py-2">GA Water</th>
                      <th className="px-2 py-2">GA Sat</th>
                      <th className="px-2 py-2">Winner</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-agri-border/60 font-mono text-[11px]">
                    {batchResult.seed_results.map((trial) => (
                      <tr key={trial.seed}>
                        <td className="px-2 py-1.5">{trial.seed}</td>
                        <td className="px-2 py-1.5">{trial.bfo_cost.toFixed(5)}</td>
                        <td className="px-2 py-1.5">{trial.bfo_water_m3.toFixed(1)} m³</td>
                        <td className="px-2 py-1.5">{trial.bfo_satisfaction_pct.toFixed(1)}%</td>
                        <td className="px-2 py-1.5">{trial.ga_cost.toFixed(5)}</td>
                        <td className="px-2 py-1.5">{trial.ga_water_m3.toFixed(1)} m³</td>
                        <td className="px-2 py-1.5">{trial.ga_satisfaction_pct.toFixed(1)}%</td>
                        <td className="px-2 py-1.5 uppercase font-semibold text-agri-emerald">
                          {trial.winner}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      )}

      {/* ======================== MODE C: LIVE DUAL ARENA ======================== */}
      {activeTab === 'dual' && (
        <div className="space-y-5">
          {(dualSim.transportError || dualSim.sessionError) && (
            <StatusBanner
              tone="error"
              title="Dual WebSocket Error"
              message={dualSim.sessionError || dualSim.transportError}
              onRetry={dualSim.reconnect}
            />
          )}

          <ControlBar
            algorithmName="Dual Arena"
            connectionState={dualSim.connectionState}
            sessionStatus={dualSim.sessionStatus}
            isInitialized={dualSim.isInitialized}
            isPlaying={dualSim.isPlaying}
            isCompleted={dualSim.isCompleted}
            phase={dualSim.frame?.phase || 'IDLE'}
            speedMs={dualSim.speedMs}
            onInitialize={() => {
              setSelectedBfoId(null);
              setSelectedGaId(null);
              dualSim.initialize({
                scenarioId: selectedScenarioId,
                seed,
                maxEvaluations,
                bfoConfig: syncedBfo,
                gaConfig: syncedGa,
              });
            }}
            onPlay={dualSim.play}
            onPause={dualSim.pause}
            onStep={dualSim.step}
            onReset={dualSim.reset}
            onSpeedChange={dualSim.updateSpeed}
          />

          {/* Separate BFO and GA Real-Time Telemetry Cards */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <MetricCard
              label="BFO Best Cost"
              value={dualBfo ? dualBfo.best_cost.toFixed(5) : '—'}
              subtext={dualBfo ? `${dualBfo.phase} · ${dualBfo.elapsed_compute_ms.toFixed(1)} ms` : 'Awaiting INIT'}
              icon={Activity}
              accent="emerald"
            />
            <MetricCard
              label="BFO Evaluations"
              value={dualBfo ? `${dualBfo.evaluations_used} / ${dualBfo.max_evaluations}` : `0 / ${maxEvaluations}`}
              subtext={dualBfo ? `Chem ${dualBfo.chemotaxis_index ?? 0} · Rep ${dualBfo.reproduction_index ?? 0}` : 'Independent FE counter'}
              icon={Cpu}
              accent="emerald"
            />
            <MetricCard
              label="GA Best Cost"
              value={dualGa ? dualGa.best_cost.toFixed(5) : '—'}
              subtext={dualGa ? `${dualGa.phase} · ${dualGa.elapsed_compute_ms.toFixed(1)} ms` : 'Awaiting INIT'}
              icon={Activity}
              accent="cyan"
            />
            <MetricCard
              label="GA Evaluations"
              value={dualGa ? `${dualGa.evaluations_used} / ${dualGa.max_evaluations}` : `0 / ${maxEvaluations}`}
              subtext={dualGa ? `Gen ${dualGa.generation ?? 0} · ${dualGa.feasible_count}/${dualGa.population_size} feasible` : 'Independent FE counter'}
              icon={Cpu}
              accent="cyan"
            />
          </div>

          {/* Final / Leading Arena Winner & Trade-Off Card */}
          {dualBfo && dualGa && (
            <div
              className={`rounded-2xl border p-4 flex flex-wrap items-center justify-between gap-3 ${
                dualSim.isCompleted
                  ? 'border-agri-emerald/45 bg-agri-emerald/12'
                  : 'border-agri-border bg-agri-card'
              }`}
            >
              <div className="flex items-start gap-3">
                {dualSim.isCompleted ? (
                  <Trophy className="h-5 w-5 text-agri-lime shrink-0 mt-0.5" />
                ) : (
                  <CheckCircle2 className="h-5 w-5 text-agri-cyan shrink-0 mt-0.5" />
                )}
                <div>
                  <div className="text-sm font-semibold text-agri-text">
                    {dualSim.isCompleted ? 'Final Dual Arena Result' : 'Live Feasibility-First Leader'}:{' '}
                    <span className="text-agri-emerald uppercase">
                      {dualSim.frame?.comparison_winner || 'tie'}
                    </span>
                  </div>
                  <p className="text-xs text-agri-secondary mt-0.5">
                    BFO ({dualBfo.best_cost.toFixed(5)}, {dualBfo.water_consumption_m3.toFixed(2)} m³, {dualBfo.moisture_satisfaction_pct.toFixed(1)}% sat, {dualBfo.is_completed ? 'Done' : 'Running'}) vs. GA ({dualGa.best_cost.toFixed(5)}, {dualGa.water_consumption_m3.toFixed(2)} m³, {dualGa.moisture_satisfaction_pct.toFixed(1)}% sat, {dualGa.is_completed ? 'Done' : 'Running'}).
                    {dualSim.isCompleted
                      ? ' Outcome applies to this specific scenario, seed, and FE budget.'
                      : ''}
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap gap-2 text-[11px] font-mono">
                <span className="rounded-lg border border-agri-emerald/30 bg-agri-bg px-2.5 py-1 text-agri-emerald">
                  BFO Best: [{dualBfo.best_candidate.decision_vector.map((v) => v.toFixed(1)).join(', ')}] mm
                </span>
                <span className="rounded-lg border border-agri-cyan/30 bg-agri-bg px-2.5 py-1 text-agri-cyan">
                  GA Best: [{dualGa.best_candidate.decision_vector.map((v) => v.toFixed(1)).join(', ')}] mm
                </span>
              </div>
            </div>
          )}

          {/* Side-by-Side Populations */}
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            <PopulationCanvas
              algorithm="bfo"
              algoState={dualBfo}
              selectedId={selectedBfoId}
              onSelectMember={setSelectedBfoId}
              scenarioZones={scenario?.zones}
            />
            <PopulationCanvas
              algorithm="ga"
              algoState={dualGa}
              selectedId={selectedGaId}
              onSelectMember={setSelectedGaId}
              scenarioZones={scenario?.zones}
            />
          </div>

          {/* Shared FE Convergence + Live Water & Zone Allocation */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel">
              <h3 className="text-xs font-semibold text-agri-text mb-3">
                Live Dual Convergence vs. Function Evaluations
              </h3>
              <div className="h-64 w-full min-w-0">
                {dualConvergenceData.length === 0 ? (
                  <div className="h-full flex items-center justify-center text-xs text-agri-secondary">
                    Initialize Dual Arena to watch BFO and GA optimize simultaneously
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={200} debounce={50}>
                    <LineChart data={dualConvergenceData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                      <XAxis type="number" dataKey="evaluation" domain={DOMAIN_FE} allowDecimals={false} stroke="#94A3B8" fontSize={10} />
                      <YAxis stroke="#94A3B8" fontSize={10} domain={DOMAIN_AUTO} width={52} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                      <Legend wrapperStyle={LEGEND_STYLE} />
                      <Line type="monotone" dataKey="bfo_cost" name="BFO Best Cost" stroke="#22C55E" strokeWidth={2} dot={false} isAnimationActive={false} />
                      <Line type="monotone" dataKey="ga_cost" name="GA Best Cost" stroke="#38BDF8" strokeWidth={2} dot={false} isAnimationActive={false} />
                    </LineChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>

            <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel">
              <h3 className="text-xs font-semibold text-agri-text mb-3">
                Live Water Consumption &amp; Zone Allocation Comparison
              </h3>
              <div className="h-64 w-full min-w-0">
                {dualZoneCompareData.length === 0 ? (
                  <div className="h-full flex items-center justify-center text-xs text-agri-secondary">
                    Water &amp; zone allocations will update live upon initialization
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={200} debounce={50}>
                    <BarChart data={dualZoneCompareData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                      <XAxis dataKey="zone" stroke="#94A3B8" fontSize={10} />
                      <YAxis stroke="#94A3B8" fontSize={10} width={44} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                      <Legend wrapperStyle={LEGEND_STYLE} />
                      <Bar dataKey="BFO" fill="#22C55E" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                      <Bar dataKey="GA" fill="#38BDF8" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
              {dualWaterChartData.length > 0 && (
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-agri-secondary border-t border-agri-border/60 pt-2">
                  <span>
                    BFO Water: <strong className="text-agri-emerald">{dualWaterChartData[0].BFO} m³</strong>
                  </span>
                  <span>
                    GA Water: <strong className="text-agri-cyan">{dualWaterChartData[0].GA} m³</strong>
                  </span>
                  <span>
                    Reservoir Cap: <strong className="text-agri-text">{dualWaterChartData[0].ReservoirCap} m³</strong>
                  </span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
