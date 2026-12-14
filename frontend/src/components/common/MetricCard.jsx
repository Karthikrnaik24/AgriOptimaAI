export function MetricCard({
  label,
  value,
  subtext,
  icon: Icon,
  accent = 'emerald',
}) {
  const accentStyles = {
    emerald: 'text-agri-emerald bg-agri-emerald/10 border-agri-emerald/25',
    lime: 'text-agri-lime bg-agri-lime/10 border-agri-lime/25',
    cyan: 'text-agri-cyan bg-agri-cyan/10 border-agri-cyan/25',
    warning: 'text-agri-warning bg-agri-warning/10 border-agri-warning/25',
    neutral: 'text-agri-secondary bg-agri-surfaceAlt border-agri-border',
  };

  return (
    <div className="rounded-xl border border-agri-border bg-agri-card p-3.5 shadow-panel flex flex-col justify-between gap-2">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-medium uppercase tracking-wider text-agri-secondary truncate">
          {label}
        </span>
        {Icon && (
          <span
            className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border ${
              accentStyles[accent] || accentStyles.emerald
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
          </span>
        )}
      </div>
      <div className="text-lg sm:text-xl font-semibold tracking-tight text-agri-text truncate">
        {value}
      </div>
      {subtext && (
        <div className="text-[11px] text-agri-secondary truncate">{subtext}</div>
      )}
    </div>
  );
}
