import { useEffect, useRef, useState } from 'react';
import {
  Activity,
  Cpu,
  Droplets,
  Gauge,
  CheckCircle2,
  Users,
  Sparkles,
  Layers,
} from 'lucide-react';
import { DEFAULT_BFO_CONFIG } from '../constants/defaultConfigs';
import { useSimulation } from '../hooks/useSimulation';
import { MetricCard } from '../components/common/MetricCard';
import { StatusBanner } from '../components/common/StatusBanner';
import { ControlBar } from '../components/simulation/ControlBar';
import { ParameterPanel } from '../components/simulation/ParameterPanel';
import { PopulationCanvas } from '../components/simulation/PopulationCanvas';
import { ZoneAllocationGrid } from '../components/simulation/ZoneAllocationGrid';
import { LiveConvergenceCharts } from '../components/simulation/LiveConvergenceCharts';
import { AlgorithmExplainer } from '../components/simulation/AlgorithmExplainer';

export function BfoDashboard({ scenario, selectedScenarioId, onStatusChange }) {
  const [config, setConfig] = useState(DEFAULT_BFO_CONFIG);
  const [selectedId, setSelectedId] = useState(null);

  const sim = useSimulation('bfo');
  const bfoState = sim.algoState;
  const lastStatusKeyRef = useRef('');

  useEffect(() => {
    const phase = bfoState?.phase || 'IDLE';
    const label = bfoState
      ? `BFO: ${phase} (${bfoState.is_completed ? `${bfoState.evaluations_used}/${bfoState.max_evaluations} FEs` : `Rep ${bfoState.reproduction_index ?? 0}`})`
      : 'BFO: Idle';
    const key = `${sim.isPlaying}|${sim.isCompleted}|${phase}|${bfoState?.reproduction_index ?? 0}|${bfoState?.is_completed ?? false}`;
    if (lastStatusKeyRef.current !== key) {
      lastStatusKeyRef.current = key;
      onStatusChange?.({
        active: sim.isPlaying,
        completed: sim.isCompleted,
        label,
      });
    }
  }, [bfoState?.phase, bfoState?.reproduction_index, bfoState?.is_completed, bfoState?.evaluations_used, bfoState?.max_evaluations, onStatusChange, sim.isCompleted, sim.isPlaying]);

  const handleInitialize = () => {
    setSelectedId(null);
    sim.initialize({
      scenarioId: selectedScenarioId,
      seed: config.seed,
      maxEvaluations: config.max_evaluations,
      bfoConfig: config,
    });
  };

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
        algorithmName="BFO"
        connectionState={sim.connectionState}
        sessionStatus={sim.sessionStatus}
        isInitialized={sim.isInitialized}
        isPlaying={sim.isPlaying}
        isCompleted={sim.isCompleted}
        phase={bfoState?.phase || 'IDLE'}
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
          value={bfoState ? bfoState.best_cost.toFixed(5) : '—'}
          subtext={bfoState ? `${bfoState.elapsed_compute_ms.toFixed(1)} ms compute` : 'Not started'}
          icon={Activity}
          accent="emerald"
        />
        <MetricCard
          label="Display Fitness"
          value={bfoState ? bfoState.best_candidate.display_fitness.toFixed(4) : '—'}
          subtext="1 / (1 + J)"
          icon={Sparkles}
          accent="lime"
        />
        <MetricCard
          label="Evaluations"
          value={
            bfoState
              ? `${bfoState.evaluations_used} / ${bfoState.max_evaluations}`
              : `0 / ${config.max_evaluations}`
          }
          subtext={
            bfoState
              ? `Chem ${bfoState.chemotaxis_index ?? 0} · Rep ${bfoState.reproduction_index ?? 0} · ED ${bfoState.elimination_dispersal_index ?? 0}`
              : 'FE budget'
          }
          icon={Cpu}
          accent="cyan"
        />
        <MetricCard
          label="Population (S)"
          value={bfoState ? bfoState.population_size : config.population_size}
          subtext="Bacteria count"
          icon={Users}
          accent="neutral"
        />
        <MetricCard
          label="Feasible Bacteria"
          value={bfoState ? `${bfoState.feasible_count} / ${bfoState.population_size}` : '—'}
          subtext={
            bfoState?.best_candidate?.is_feasible ? 'Best is feasible' : 'Feasibility-first'
          }
          icon={CheckCircle2}
          accent={bfoState?.best_candidate?.is_feasible ? 'emerald' : 'warning'}
        />
        <MetricCard
          label="Total Water"
          value={bfoState ? `${bfoState.water_consumption_m3.toFixed(2)} m³` : '—'}
          subtext={scenario ? `Cap ${scenario.reservoir_capacity_m3} m³` : 'Reservoir'}
          icon={Droplets}
          accent="cyan"
        />
        <MetricCard
          label="Satisfaction"
          value={bfoState ? `${bfoState.moisture_satisfaction_pct.toFixed(1)}%` : '—'}
          subtext="5-zone mean"
          icon={Gauge}
          accent="lime"
        />
        <MetricCard
          label="Active Phase"
          value={bfoState ? bfoState.phase.replace('CHEMOTAXIS_', '') : 'IDLE'}
          subtext="Atomic step state"
          icon={Layers}
          accent="neutral"
        />
      </div>

      {/* Main Simulation Workspace */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        <div className="xl:col-span-8 space-y-5">
          <PopulationCanvas
            algorithm="bfo"
            algoState={bfoState}
            selectedId={selectedId}
            onSelectMember={setSelectedId}
            scenarioZones={scenario?.zones}
          />

          <AlgorithmExplainer
            algorithm="bfo"
            currentPhase={bfoState?.phase}
            eventDescription={bfoState?.event_description}
          />
        </div>

        <div className="xl:col-span-4">
          <ParameterPanel
            algorithm="bfo"
            config={config}
            onChange={setConfig}
            onApplyInitialize={handleInitialize}
            disabled={sim.connectionState !== 'connected'}
          />
        </div>
      </div>

      <ZoneAllocationGrid
        scenario={scenario}
        bestCandidate={bfoState?.best_candidate}
      />

      <LiveConvergenceCharts
        algorithm="bfo"
        stepHistory={sim.bfoStepHistory}
        convergenceHistory={bfoState?.convergence_history}
      />
    </div>
  );
}
