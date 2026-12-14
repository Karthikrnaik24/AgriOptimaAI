import { BookOpen } from 'lucide-react';
import {
  BFO_PHASE_EXPLANATIONS,
  GA_PHASE_EXPLANATIONS,
} from '../../constants/algorithmDocs';

const BFO_ORDERED_PHASES = [
  'INITIALIZATION',
  'CHEMOTAXIS_TUMBLE',
  'CHEMOTAXIS_SWIM',
  'REPRODUCTION',
  'ELIMINATION_DISPERSAL',
];

const GA_ORDERED_PHASES = [
  'INITIALIZATION',
  'SELECTION',
  'CROSSOVER',
  'MUTATION',
  'GENERATION_REPLACEMENT',
];

export function AlgorithmExplainer({ algorithm, currentPhase, eventDescription }) {
  const map = algorithm === 'bfo' ? BFO_PHASE_EXPLANATIONS : GA_PHASE_EXPLANATIONS;
  const phases = algorithm === 'bfo' ? BFO_ORDERED_PHASES : GA_ORDERED_PHASES;
  const activePhase = currentPhase || 'IDLE';
  const info = map[activePhase] || map.IDLE;

  return (
    <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-agri-lime" />
          <h2 className="text-sm font-semibold text-agri-text">
            Live Phase Explainer &mdash; {info.title}
          </h2>
        </div>
        <span className="rounded-lg border border-agri-border bg-agri-bg px-2 py-0.5 text-[10px] font-mono text-agri-cyan">
          {activePhase}
        </span>
      </div>

      {/* Phase progression pills */}
      <div className="flex flex-wrap gap-1.5">
        {phases.map((p) => {
          const active = p === activePhase;
          return (
            <span
              key={p}
              className={`rounded-lg border px-2 py-1 text-[10px] font-medium transition-colors ${
                active
                  ? 'border-agri-emerald/50 bg-agri-emerald/15 text-agri-emerald'
                  : 'border-agri-border bg-agri-bg/50 text-agri-secondary'
              }`}
            >
              {p.replaceAll('_', ' ')}
            </span>
          );
        })}
      </div>

      <p className="text-xs leading-relaxed text-agri-secondary">{info.summary}</p>

      {eventDescription && (
        <div className="rounded-lg border border-agri-border/70 bg-agri-bg/60 px-3 py-2 text-[11px] font-mono text-agri-text">
          {eventDescription}
        </div>
      )}
    </div>
  );
}
