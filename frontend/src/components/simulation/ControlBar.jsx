import {
  Play,
  Pause,
  SkipForward,
  RotateCcw,
  Sparkles,
  Gauge,
  Radio,
} from 'lucide-react';
import { SPEED_OPTIONS } from '../../constants/defaultConfigs';

export function ControlBar({
  algorithmName,
  connectionState,
  sessionStatus,
  isInitialized,
  isPlaying,
  isCompleted,
  phase,
  speedMs,
  onInitialize,
  onPlay,
  onPause,
  onStep,
  onReset,
  onSpeedChange,
}) {
  const wsConnected = connectionState === 'connected';

  const statusTone = isCompleted
    ? 'border-agri-cyan/40 bg-agri-cyan/10 text-agri-cyan'
    : isPlaying
    ? 'border-agri-emerald/40 bg-agri-emerald/15 text-agri-emerald'
    : isInitialized
    ? 'border-agri-lime/35 bg-agri-lime/10 text-agri-lime'
    : 'border-agri-border bg-agri-surfaceAlt text-agri-secondary';

  return (
    <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {/* Action buttons */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onInitialize}
            disabled={!wsConnected}
            className="inline-flex items-center gap-1.5 rounded-xl bg-agri-emerald px-3.5 py-2 text-xs font-semibold text-agri-bg hover:bg-agri-emerald/90 disabled:opacity-45 disabled:cursor-not-allowed transition-colors"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {isInitialized ? 'Re-Initialize' : `Initialize ${algorithmName}`}
          </button>

          {!isPlaying ? (
            <button
              type="button"
              onClick={onPlay}
              disabled={!wsConnected || !isInitialized || isCompleted}
              className="inline-flex items-center gap-1.5 rounded-xl border border-agri-emerald/40 bg-agri-emerald/15 px-3.5 py-2 text-xs font-semibold text-agri-emerald hover:bg-agri-emerald/25 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              <Play className="h-3.5 w-3.5" />
              {sessionStatus === 'paused' ? 'Resume' : 'Play'}
            </button>
          ) : (
            <button
              type="button"
              onClick={onPause}
              disabled={!wsConnected}
              className="inline-flex items-center gap-1.5 rounded-xl border border-agri-warning/45 bg-agri-warning/15 px-3.5 py-2 text-xs font-semibold text-agri-warning hover:bg-agri-warning/25 disabled:opacity-40 transition-colors"
            >
              <Pause className="h-3.5 w-3.5" />
              Pause
            </button>
          )}

          <button
            type="button"
            onClick={onStep}
            disabled={!wsConnected || !isInitialized || isCompleted}
            className="inline-flex items-center gap-1.5 rounded-xl border border-agri-border bg-agri-surfaceAlt px-3.5 py-2 text-xs font-medium text-agri-text hover:border-agri-cyan/50 hover:text-agri-cyan disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <SkipForward className="h-3.5 w-3.5" />
            Single Step
          </button>

          <button
            type="button"
            onClick={onReset}
            disabled={!wsConnected || !isInitialized}
            className="inline-flex items-center gap-1.5 rounded-xl border border-agri-border bg-agri-surfaceAlt px-3.5 py-2 text-xs font-medium text-agri-text hover:border-agri-warning/50 hover:text-agri-warning disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </button>
        </div>

        {/* Speed selector + WS + Phase badge */}
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-1.5 rounded-xl border border-agri-border bg-agri-bg/70 px-2.5 py-1.5">
            <Gauge className="h-3.5 w-3.5 text-agri-secondary" />
            <label htmlFor={`${algorithmName}-speed-select`} className="text-[11px] text-agri-secondary">
              Speed
            </label>
            <select
              id={`${algorithmName}-speed-select`}
              value={speedMs}
              onChange={(e) => onSpeedChange(Number(e.target.value))}
              className="bg-transparent text-xs font-medium text-agri-text focus:outline-none cursor-pointer"
            >
              {SPEED_OPTIONS.map((opt) => (
                <option key={opt.intervalMs} value={opt.intervalMs} className="bg-agri-card text-agri-text">
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <span
            className={`inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-[11px] font-medium ${
              wsConnected
                ? 'border-agri-emerald/30 bg-agri-emerald/10 text-agri-emerald'
                : 'border-agri-warning/35 bg-agri-warning/10 text-agri-warning'
            }`}
          >
            <Radio className="h-3 w-3" />
            WS: {connectionState}
          </span>

          <span className={`inline-flex items-center rounded-xl border px-3 py-1.5 text-[11px] font-semibold ${statusTone}`}>
            {phase || 'IDLE'}
          </span>
        </div>
      </div>
    </div>
  );
}
