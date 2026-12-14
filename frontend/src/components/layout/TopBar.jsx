import { Menu, Wifi, WifiOff, RefreshCw, Droplets, Bell } from 'lucide-react';

export function TopBar({
  pageTitle,
  pageSubtitle,
  scenarios,
  selectedScenarioId,
  onSelectScenario,
  scenariosLoading,
  backendHealth,
  backendError,
  onRefreshBackend,
  algorithmStatus,
  notification,
  onOpenMobileMenu,
}) {
  const isOnline = Boolean(backendHealth && backendHealth.status === 'ok');

  return (
    <header className="sticky top-0 z-30 border-b border-agri-border bg-agri-bg/90 backdrop-blur-md">
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        {/* Left: mobile menu + title */}
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={onOpenMobileMenu}
            aria-label="Open navigation menu"
            className="inline-flex lg:hidden items-center justify-center rounded-lg border border-agri-border bg-agri-card p-2 text-agri-text hover:border-agri-emerald/50"
          >
            <Menu className="h-5 w-5" />
          </button>
          <div className="min-w-0">
            <h1 className="text-base sm:text-lg font-semibold tracking-tight text-agri-text truncate">
              {pageTitle}
            </h1>
            <p className="text-xs text-agri-secondary truncate">{pageSubtitle}</p>
          </div>
        </div>

        {/* Right: scenario selector + status + backend health */}
        <div className="flex flex-wrap items-center gap-2.5">
          {/* Scenario selector */}
          <div className="flex items-center gap-2 rounded-xl border border-agri-border bg-agri-card px-3 py-1.5">
            <Droplets className="h-3.5 w-3.5 text-agri-cyan shrink-0" />
            <label htmlFor="topbar-scenario-select" className="sr-only">
              Farm Scenario
            </label>
            <select
              id="topbar-scenario-select"
              value={selectedScenarioId}
              onChange={(e) => onSelectScenario(e.target.value)}
              disabled={scenariosLoading || scenarios.length === 0}
              className="bg-transparent text-xs font-medium text-agri-text focus:outline-none cursor-pointer"
            >
              {scenarios.length === 0 ? (
                <option value="balanced_farm" className="bg-agri-card">
                  Loading scenarios...
                </option>
              ) : (
                scenarios.map((s) => (
                  <option key={s.id} value={s.id} className="bg-agri-card text-agri-text">
                    {s.name} ({s.reservoir_capacity_m3} m³)
                  </option>
                ))
              )}
            </select>
          </div>

          {/* Active algorithm status pill */}
          {algorithmStatus && (
            <div className="hidden sm:inline-flex items-center gap-1.5 rounded-xl border border-agri-border bg-agri-card px-3 py-1.5 text-xs font-medium text-agri-text">
              <span
                className={`h-2 w-2 rounded-full ${
                  algorithmStatus.active
                    ? 'bg-agri-emerald animate-pulse'
                    : algorithmStatus.completed
                    ? 'bg-agri-cyan'
                    : 'bg-agri-secondary'
                }`}
              />
              <span>{algorithmStatus.label}</span>
            </div>
          )}

          {/* Notification indicator */}
          {notification && (
            <div
              className={`hidden xl:inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs ${
                notification.tone === 'warning'
                  ? 'border-agri-warning/40 bg-agri-warning/10 text-agri-warning'
                  : 'border-agri-border bg-agri-card text-agri-secondary'
              }`}
            >
              <Bell className="h-3.5 w-3.5 shrink-0" />
              <span className="max-w-[220px] truncate">{notification.text}</span>
            </div>
          )}

          {/* Backend connection indicator */}
          <button
            type="button"
            onClick={onRefreshBackend}
            title={
              isOnline
                ? `Connected to ${backendHealth.service} v${backendHealth.version}`
                : backendError || 'Backend disconnected — click to retry'
            }
            className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-medium transition-colors ${
              isOnline
                ? 'border-agri-emerald/35 bg-agri-emerald/10 text-agri-emerald hover:bg-agri-emerald/15'
                : 'border-agri-warning/40 bg-agri-warning/10 text-agri-warning hover:bg-agri-warning/15'
            }`}
          >
            {isOnline ? (
              <Wifi className="h-3.5 w-3.5" />
            ) : (
              <WifiOff className="h-3.5 w-3.5" />
            )}
            <span>{isOnline ? 'API Connected' : 'API Offline'}</span>
            <RefreshCw className="h-3 w-3 opacity-70" />
          </button>
        </div>
      </div>
    </header>
  );
}
