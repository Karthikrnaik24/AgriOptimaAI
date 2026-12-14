import { Suspense, lazy, useCallback, useEffect, useMemo, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { apiClient } from './api/client';
import { ROUTES } from './constants/defaultConfigs';
import { DashboardLayout } from './components/layout/DashboardLayout';
import { StatusBanner } from './components/common/StatusBanner';

const BfoDashboard = lazy(() =>
  import('./pages/BfoDashboard').then((m) => ({ default: m.BfoDashboard }))
);
const GaDashboard = lazy(() =>
  import('./pages/GaDashboard').then((m) => ({ default: m.GaDashboard }))
);
const ComparisonDashboard = lazy(() =>
  import('./pages/ComparisonDashboard').then((m) => ({ default: m.ComparisonDashboard }))
);
const OverviewPage = lazy(() =>
  import('./pages/OverviewPage').then((m) => ({ default: m.OverviewPage }))
);
const AboutAlgorithmsPage = lazy(() =>
  import('./pages/AboutAlgorithmsPage').then((m) => ({ default: m.AboutAlgorithmsPage }))
);

const VALID_PATHS = new Set(ROUTES.map((r) => r.path));

function normalizePath(rawPath) {
  const cleaned = rawPath === '/' ? '/bfo' : rawPath.replace(/\/+$/, '');
  return VALID_PATHS.has(cleaned) ? cleaned : '/bfo';
}

function RouteLoadingFallback() {
  return (
    <div className="rounded-2xl border border-agri-border bg-agri-card p-10 flex items-center justify-center gap-3 text-sm text-agri-secondary shadow-panel">
      <Loader2 className="h-5 w-5 animate-spin text-agri-emerald" />
      <span>Loading dashboard module...</span>
    </div>
  );
}

function App() {
  const [currentPath, setCurrentPath] = useState(() => normalizePath(window.location.pathname));
  const [scenarios, setScenarios] = useState([]);
  const [scenariosLoading, setScenariosLoading] = useState(true);
  const [selectedScenarioId, setSelectedScenarioId] = useState('balanced_farm');
  const [backendHealth, setBackendHealth] = useState(null);
  const [backendError, setBackendError] = useState(null);
  const [algorithmStatus, setAlgorithmStatus] = useState(null);

  const navigate = useCallback((path) => {
    const next = normalizePath(path);
    if (window.location.pathname !== next) {
      window.history.pushState({}, '', next);
    }
    setCurrentPath(next);
    if (next !== '/bfo' && next !== '/ga') {
      setAlgorithmStatus(null);
    }
  }, []);

  useEffect(() => {
    if (window.location.pathname === '/' || !VALID_PATHS.has(window.location.pathname)) {
      window.history.replaceState({}, '', '/bfo');
    }
    const onPopState = () => {
      setCurrentPath(normalizePath(window.location.pathname));
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  const loadBackendState = useCallback(async () => {
    setScenariosLoading(true);
    setBackendError(null);
    try {
      const [healthRes, scenariosRes] = await Promise.all([
        apiClient.getHealth(),
        apiClient.getScenarios(),
      ]);
      setBackendHealth(healthRes);
      setScenarios(scenariosRes);
    } catch (err) {
      setBackendError(err.message || 'Unable to connect to FastAPI backend.');
      setBackendHealth(null);
    } finally {
      setScenariosLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBackendState();
  }, [loadBackendState]);

  const activeScenario = useMemo(
    () => scenarios.find((s) => s.id === selectedScenarioId) || scenarios[0] || null,
    [scenarios, selectedScenarioId]
  );

  const routeMeta = useMemo(
    () => ROUTES.find((r) => r.path === currentPath) || ROUTES[0],
    [currentPath]
  );

  const notification = backendError
    ? { tone: 'warning', text: 'Backend offline — start uvicorn on port 8000' }
    : activeScenario
    ? { tone: 'info', text: `Synthetic dataset: ${activeScenario.name}` }
    : null;

  return (
    <DashboardLayout
      currentPath={currentPath}
      onNavigate={navigate}
      pageTitle={routeMeta.label}
      pageSubtitle={routeMeta.subtitle}
      scenarios={scenarios}
      selectedScenarioId={selectedScenarioId}
      onSelectScenario={setSelectedScenarioId}
      scenariosLoading={scenariosLoading}
      backendHealth={backendHealth}
      backendError={backendError}
      onRefreshBackend={loadBackendState}
      algorithmStatus={algorithmStatus}
      notification={notification}
    >
      {backendError && (
        <StatusBanner
          tone="error"
          title="Backend Service Unreachable"
          message={`${backendError}. Ensure FastAPI is running on port 8000 to run simulations and benchmarks.`}
          onRetry={loadBackendState}
        />
      )}

      <Suspense fallback={<RouteLoadingFallback />}>
        {currentPath === '/bfo' && (
          <BfoDashboard
            scenario={activeScenario}
            selectedScenarioId={selectedScenarioId}
            onStatusChange={setAlgorithmStatus}
          />
        )}
        {currentPath === '/ga' && (
          <GaDashboard
            scenario={activeScenario}
            selectedScenarioId={selectedScenarioId}
            onStatusChange={setAlgorithmStatus}
          />
        )}
        {currentPath === '/comparison' && (
          <ComparisonDashboard
            scenarios={scenarios}
            selectedScenarioId={selectedScenarioId}
            onSelectScenario={setSelectedScenarioId}
            scenario={activeScenario}
          />
        )}
        {currentPath === '/overview' && (
          <OverviewPage scenarios={scenarios} onNavigate={navigate} />
        )}
        {currentPath === '/about' && <AboutAlgorithmsPage />}
      </Suspense>
    </DashboardLayout>
  );
}

export default App;
