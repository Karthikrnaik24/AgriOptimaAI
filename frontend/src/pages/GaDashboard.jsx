import { useEffect, useRef, useState } from 'react';
import {
  Activity,
  Cpu,
  Droplets,
  Gauge,
  CheckCircle2,
  GitFork,
  Sparkles,
  Dna,
} from 'lucide-react';
import { DEFAULT_GA_CONFIG } from '../constants/defaultConfigs';
import { useSimulation } from '../hooks/useSimulation';
import { MetricCard } from '../components/common/MetricCard';
import { StatusBanner } from '../components/common/StatusBanner';
import { ControlBar } from '../components/simulation/ControlBar';
import { ParameterPanel } from '../components/simulation/ParameterPanel';
import { PopulationCanvas } from '../components/simulation/PopulationCanvas';
import { GaGeneInspector } from '../components/simulation/GaGeneInspector';
import { ZoneAllocationGrid } from '../components/simulation/ZoneAllocationGrid';
import { LiveConvergenceCharts } from '../components/simulation/LiveConvergenceCharts';
import { AlgorithmExplainer } from '../components/simulation/AlgorithmExplainer';

export function GaDashboard({ scenario, selectedScenarioId, onStatusChange }) {
  const [config, setConfig] = useState(DEFAULT_GA_CONFIG);
  const [selectedId, setSelectedId] = useState(null);

  const sim = useSimulation('ga');
  const gaState = sim.algoState;
  const lastStatusKeyRef = useRef('');

  useEffect(() => {
    const phase = gaState?.phase || 'IDLE';
    const label = gaState
      ? `GA: Gen ${gaState.generation ?? 0} · ${phase}`
      : 'GA: Idle';
    const key = `${sim.isPlaying}|${sim.isCompleted}|${phase}|${gaState?.generation ?? 0}`;
    if (lastStatusKeyRef.current !== key) {
      lastStatusKeyRef.current = key;
      onStatusChange?.({
        active: sim.isPlaying,
        completed: sim.isCompleted,
        label,
      });
    }
  }, [gaState?.phase, gaState?.generation, onStatusChange, sim.isCompleted, sim.isPlaying]);

  const handleInitialize = () => {
    setSelectedId(null);
    sim.initialize({
      scenarioId: selectedScenarioId,
      seed: config.seed,
      maxEvaluations: config.max_evaluations,
      gaConfig: config,
    });
  };

  const feasibilityRatePct = gaState
    ? (100 * gaState.feasible_count) / gaState.population_size
    : null;

  return (
    <div className="space-y-5">
      {(sim.transportError || sim.sessionError) && (
        <StatusBanner
          tone="error"
          title="Simulation Connection Notice"
          message={sim.sessionError || sim.transportError}
          onRetry={sim.reconnect}
        />
      )}

      <ControlBar
        algorithmName="GA"
        connectionState={sim.connectionState}
        sessionStatus={sim.sessionStatus}
        isInitialized={sim.isInitialized}
        isPlaying={sim.isPlaying}
        isCompleted={sim.isCompleted}
        phase={gaState?.phase || 'IDLE'}
        speedMs={sim.speedMs}
        onInitialize={handleInitialize}
        onPlay={sim.play}
        onPause={sim.pause}
        onStep={sim.step}
        onReset={sim.reset}
        onSpeedChange={sim.updateSpeed}
      />

      {/* Live Metric Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <MetricCard
          label="Best Cost J(X)"
          value={gaState ? gaState.best_cost.toFixed(5) : '—'}
          subtext={gaState ? `${gaState.elapsed_compute_ms.toFixed(1)} ms compute` : 'Not started'}
          icon={Activity}
          accent="emerald"
        />
        <MetricCard
          label="Display Fitness"
          value={gaState ? gaState.best_candidate.display_fitness.toFixed(4) : '—'}
          subtext="1 / (1 + J)"
          icon={Sparkles}
          accent="lime"
        />
        <MetricCard
          label="Generation"
          value={gaState ? `Gen ${gaState.generation ?? 0}` : 'Gen 0'}
          subtext={gaState ? gaState.phase.replaceAll('_', ' ') : 'Idle'}
          icon={Dna}
          accent="cyan"
        />
        <MetricCard
          label="Evaluations"
          value={
            gaState
              ? `${gaState.evaluations_used} / ${gaState.max_evaluations}`
              : `0 / ${config.max_evaluations}`
          }
          subtext={`Elitism ${config.elitism_count}`}
          icon={Cpu}
          accent="neutral"
        />
        <MetricCard
          label="Diversity (Std)"
          value={
            gaState?.diversity_std !== null && gaState?.diversity_std !== undefined
              ? `${gaState.diversity_std.toFixed(2)} mm`
              : '—'
          }
          subtext="Mean gene spread"
          icon={GitFork}
          accent="lime"
        />
        <MetricCard
          label="Total Water"
          value={gaState ? `${gaState.water_consumption_m3.toFixed(2)} m³` : '—'}
          subtext={scenario ? `Cap ${scenario.reservoir_capacity_m3} m³` : 'Reservoir'}
          icon={Droplets}
          accent="cyan"
        />
        <MetricCard
          label="Satisfaction"
          value={gaState ? `${gaState.moisture_satisfaction_pct.toFixed(1)}%` : '—'}
          subtext="5-zone mean"
          icon={Gauge}
          accent="emerald"
        />
        <MetricCard
          label="Feasibility Rate"
          value={feasibilityRatePct !== null ? `${feasibilityRatePct.toFixed(0)}%` : '—'}
          subtext={gaState ? `${gaState.feasible_count}/${gaState.population_size} feasible` : 'Population'}
          icon={CheckCircle2}
          accent={
            feasibilityRatePct === null
              ? 'neutral'
              : feasibilityRatePct >= 80
              ? 'emerald'
              : 'warning'
          }
        />
      </div>

      {/* Main Simulation Workspace */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        <div className="xl:col-span-8 space-y-5">
          <PopulationCanvas
            algorithm="ga"
            algoState={gaState}
            selectedId={selectedId}
            onSelectMember={setSelectedId}
            scenarioZones={scenario?.zones}
          />

          <GaGeneInspector
            gaState={gaState}
            scenario={scenario}
            selectedId={selectedId}
            onSelectMember={setSelectedId}
          />

          <AlgorithmExplainer
            algorithm="ga"
            currentPhase={gaState?.phase}
            eventDescription={gaState?.event_description}
          />
        </div>

        <div className="xl:col-span-4">
          <ParameterPanel
            algorithm="ga"
            config={config}
            onChange={setConfig}
            onApplyInitialize={handleInitialize}
            disabled={sim.connectionState !== 'connected'}
          />
        </div>
      </div>

      <ZoneAllocationGrid
        scenario={scenario}
        bestCandidate={gaState?.best_candidate}
      />

      <LiveConvergenceCharts
        algorithm="ga"
        stepHistory={sim.gaStepHistory}
        convergenceHistory={gaState?.convergence_history}
      />
    </div>
  );
}
