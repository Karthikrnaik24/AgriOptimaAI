import { AlertTriangle, RefreshCw, Info } from 'lucide-react';

export function StatusBanner({ tone = 'info', title, message, onRetry }) {
  const styles =
    tone === 'error'
      ? 'border-red-500/35 bg-red-500/10 text-red-200'
      : tone === 'warning'
      ? 'border-agri-warning/35 bg-agri-warning/10 text-amber-100'
      : 'border-agri-cyan/30 bg-agri-cyan/10 text-sky-100';

  const Icon = tone === 'info' ? Info : AlertTriangle;

  return (
    <div className={`rounded-xl border px-4 py-3 flex items-start justify-between gap-3 text-xs ${styles}`}>
      <div className="flex items-start gap-2.5">
        <Icon className="h-4 w-4 shrink-0 mt-0.5" />
        <div>
          {title && <div className="font-semibold mb-0.5">{title}</div>}
          <div className="opacity-90 leading-relaxed">{message}</div>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1 rounded-lg border border-current/30 px-2.5 py-1 text-[11px] font-medium hover:bg-white/10 shrink-0"
        >
          <RefreshCw className="h-3 w-3" />
          Retry
        </button>
      )}
    </div>
  );
}
