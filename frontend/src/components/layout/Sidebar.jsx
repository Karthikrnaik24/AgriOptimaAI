import {
  Sprout,
  Bug,
  Dna,
  GitCompareArrows,
  LayoutDashboard,
  BookOpen,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from 'lucide-react';
import { ROUTES } from '../../constants/defaultConfigs';

const ICON_MAP = {
  '/bfo': Bug,
  '/ga': Dna,
  '/comparison': GitCompareArrows,
  '/overview': LayoutDashboard,
  '/about': BookOpen,
};

export function Sidebar({
  currentPath,
  onNavigate,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}) {
  const navContent = (isMobile = false) => (
    <div className="flex h-full flex-col bg-agri-sidebar border-r border-agri-border">
      {/* Brand header */}
      <div className="flex h-16 items-center justify-between px-4 border-b border-agri-border">
        <button
          type="button"
          onClick={() => {
            onNavigate('/bfo');
            if (isMobile) onCloseMobile();
          }}
          className="flex items-center gap-3 text-left focus:outline-none"
        >
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-agri-emerald/15 border border-agri-emerald/35 text-agri-emerald">
            <Sprout className="h-5 w-5" />
          </div>
          {(!collapsed || isMobile) && (
            <div className="min-w-0">
              <div className="text-sm font-semibold tracking-tight text-agri-text truncate">
                AgriOptima AI
              </div>
              <div className="text-[11px] text-agri-secondary truncate">
                Smart Irrigation Lab
              </div>
            </div>
          )}
        </button>

        {isMobile ? (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="rounded-lg p-1.5 text-agri-secondary hover:bg-agri-card hover:text-agri-text"
          >
            <X className="h-5 w-5" />
          </button>
        ) : (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="hidden lg:inline-flex rounded-lg p-1.5 text-agri-secondary hover:bg-agri-card hover:text-agri-text transition-colors"
          >
            {collapsed ? (
              <PanelLeftOpen className="h-4 w-4" />
            ) : (
              <PanelLeftClose className="h-4 w-4" />
            )}
          </button>
        )}
      </div>

      {/* Navigation links */}
      <nav aria-label="Primary Navigation" className="flex-1 overflow-y-auto px-3 py-4 space-y-1.5">
        {!collapsed || isMobile ? (
          <div className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-agri-secondary/70">
            Simulation &amp; Analysis
          </div>
        ) : null}

        {ROUTES.slice(0, 3).map((item) => {
          const Icon = ICON_MAP[item.path];
          const active = currentPath === item.path;
          return (
            <button
              key={item.path}
              type="button"
              onClick={() => {
                onNavigate(item.path);
                if (isMobile) onCloseMobile();
              }}
              title={collapsed && !isMobile ? item.label : undefined}
              className={`group relative flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
                active
                  ? 'bg-agri-emerald/12 text-agri-emerald border border-agri-emerald/30'
                  : 'text-agri-secondary hover:bg-agri-card hover:text-agri-text border border-transparent'
              }`}
            >
              {active && (
                <span className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-agri-emerald" />
              )}
              <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-agri-emerald' : 'text-agri-secondary group-hover:text-agri-text'}`} />
              {(!collapsed || isMobile) && (
                <span className="truncate">{item.label}</span>
              )}
            </button>
          );
        })}

        <div className="my-3 border-t border-agri-border/70" />

        {!collapsed || isMobile ? (
          <div className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-agri-secondary/70">
            Documentation
          </div>
        ) : null}

        {ROUTES.slice(3).map((item) => {
          const Icon = ICON_MAP[item.path];
          const active = currentPath === item.path;
          return (
            <button
              key={item.path}
              type="button"
              onClick={() => {
                onNavigate(item.path);
                if (isMobile) onCloseMobile();
              }}
              title={collapsed && !isMobile ? item.label : undefined}
              className={`group relative flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
                active
                  ? 'bg-agri-emerald/12 text-agri-emerald border border-agri-emerald/30'
                  : 'text-agri-secondary hover:bg-agri-card hover:text-agri-text border border-transparent'
              }`}
            >
              {active && (
                <span className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-agri-emerald" />
              )}
              <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-agri-emerald' : 'text-agri-secondary group-hover:text-agri-text'}`} />
              {(!collapsed || isMobile) && (
                <span className="truncate">{item.label}</span>
              )}
            </button>
          );
        })}
      </nav>

      {/* Academic Notice */}
      {(!collapsed || isMobile) && (
        <div className="p-3 border-t border-agri-border">
          <div className="rounded-xl border border-agri-border bg-agri-card/70 p-3 text-[11px] leading-relaxed text-agri-secondary">
            <span className="font-semibold text-agri-lime block mb-0.5">
              Educational Dataset
            </span>
            Synthetic 5-zone farm model with isolated FE budgets &amp; feasibility-first ranking.
          </div>
        </div>
      )}
    </div>
  );

  return (
    <>
      {/* Desktop sidebar */}
      <aside
        className={`hidden lg:block shrink-0 transition-all duration-200 ${
          collapsed ? 'w-[72px]' : 'w-64'
        }`}
      >
        <div className="sticky top-0 h-screen">{navContent(false)}</div>
      </aside>

      {/* Mobile slide-over drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <div className="relative z-10 w-72 max-w-[85vw] h-full shadow-2xl">
            {navContent(true)}
          </div>
        </div>
      )}
    </>
  );
}
