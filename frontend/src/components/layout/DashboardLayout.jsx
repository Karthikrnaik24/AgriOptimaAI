import { useState } from 'react';
import { motion } from 'framer-motion';
import { Sidebar } from './Sidebar';
import { TopBar } from './TopBar';

export function DashboardLayout({
  currentPath,
  onNavigate,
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
  children,
}) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen bg-agri-bg text-agri-text flex">
      <Sidebar
        currentPath={currentPath}
        onNavigate={onNavigate}
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((c) => !c)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex-1 min-w-0 flex flex-col">
        <TopBar
          pageTitle={pageTitle}
          pageSubtitle={pageSubtitle}
          scenarios={scenarios}
          selectedScenarioId={selectedScenarioId}
          onSelectScenario={onSelectScenario}
          scenariosLoading={scenariosLoading}
          backendHealth={backendHealth}
          backendError={backendError}
          onRefreshBackend={onRefreshBackend}
          algorithmStatus={algorithmStatus}
          notification={notification}
          onOpenMobileMenu={() => setMobileOpen(true)}
        />

        <main className="flex-1 p-4 sm:p-6">
          <motion.div
            key={currentPath}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.15 }}
            className="mx-auto max-w-[1600px] space-y-5"
          >
            {children}
          </motion.div>
        </main>

        <footer className="border-t border-agri-border bg-agri-sidebar/60 px-6 py-3.5 text-xs text-agri-secondary flex flex-col sm:flex-row items-center justify-between gap-2">
          <span>AgriOptima AI | Nature-Inspired Computation Project.</span>
          <span>Synthetic educational simulation data &middot; Shared FE budget &amp; feasibility-first ranking</span>
        </footer>
      </div>
    </div>
  );
}
