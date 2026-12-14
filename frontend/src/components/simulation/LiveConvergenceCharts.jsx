import { memo } from 'react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';

function ChartCard({ title, children, empty }) {
  return (
    <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel">
      <h3 className="text-xs font-semibold text-agri-text mb-3">{title}</h3>
      <div className="h-56 w-full min-w-0">
        {empty ? (
          <div className="h-full flex items-center justify-center text-xs text-agri-secondary">
            Initialize simulation to plot real-time metrics
          </div>
        ) : (
          children
        )}
      </div>
    </div>
  );
}

const TOOLTIP_STYLE = {
  backgroundColor: '#0A120F',
  border: '1px solid #1B3025',
  borderRadius: '10px',
  fontSize: '11px',
  color: '#F8FAFC',
};

const LEGEND_STYLE = { fontSize: '11px' };
const DOMAIN_FE = ['dataMin', 'dataMax'];
const DOMAIN_AUTO = ['auto', 'auto'];
const DOMAIN_SAT = [0, 100];
const DOMAIN_DIV = [0, 'auto'];

const fmtCost = (v) => (typeof v === 'number' ? v.toFixed(3) : v);
const fmtOne = (v) => (typeof v === 'number' ? v.toFixed(1) : v);
const fmtInt = (v) => (typeof v === 'number' ? `${Math.round(v)}` : v);

function areChartPropsEqual(prev, next) {
  if (prev.algorithm !== next.algorithm || prev.stepHistory !== next.stepHistory) {
    return false;
  }
  const prevLen = prev.convergenceHistory?.length || 0;
  const nextLen = next.convergenceHistory?.length || 0;
  if (prevLen !== nextLen) return false;
  if (prevLen > 0 && prev.convergenceHistory[prevLen - 1]?.evaluation !== next.convergenceHistory[nextLen - 1]?.evaluation) {
    return false;
  }
  return true;
}

export const LiveConvergenceCharts = memo(function LiveConvergenceCharts({
  algorithm,
  stepHistory,
  convergenceHistory,
}) {
  const bestSeries = convergenceHistory?.length ? convergenceHistory : stepHistory;
  const hasStepData = Boolean(stepHistory && stepHistory.length > 0);
  const hasBestData = Boolean(bestSeries && bestSeries.length > 0);

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      {/* 1. Best objective cost vs FEs */}
      <ChartCard title="Best Objective Cost J(X) vs. Function Evaluations" empty={!hasBestData}>
        <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={180} debounce={80}>
          <LineChart data={bestSeries}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
            <XAxis
              type="number"
              dataKey="evaluation"
              domain={DOMAIN_FE}
              allowDecimals={false}
              stroke="#94A3B8"
              fontSize={10}
            />
            <YAxis stroke="#94A3B8" fontSize={10} domain={DOMAIN_AUTO} tickFormatter={fmtCost} width={52} />
            <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
            <Legend wrapperStyle={LEGEND_STYLE} />
            <Line
              type="monotone"
              dataKey="best_cost"
              name="Best Cost"
              stroke="#22C55E"
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </ChartCard>

      {/* 2. Mean population cost vs FEs */}
      <ChartCard title="Mean Population Cost vs. Function Evaluations" empty={!hasStepData}>
        <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={180} debounce={80}>
          <LineChart data={stepHistory}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
            <XAxis
              type="number"
              dataKey="evaluation"
              domain={DOMAIN_FE}
              allowDecimals={false}
              stroke="#94A3B8"
              fontSize={10}
            />
            <YAxis stroke="#94A3B8" fontSize={10} domain={DOMAIN_AUTO} tickFormatter={fmtCost} width={52} />
            <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
            <Legend wrapperStyle={LEGEND_STYLE} />
            <Line
              type="monotone"
              dataKey="mean_cost"
              name="Mean Cost"
              stroke="#38BDF8"
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </ChartCard>

      {algorithm === 'bfo' ? (
        <>
          {/* 3. BFO Moisture Satisfaction */}
          <ChartCard title="Best Moisture Satisfaction (%) Progression" empty={!hasBestData}>
            <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={180} debounce={80}>
              <LineChart data={bestSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                <XAxis
                  type="number"
                  dataKey="evaluation"
                  domain={DOMAIN_FE}
                  allowDecimals={false}
                  stroke="#94A3B8"
                  fontSize={10}
                />
                <YAxis stroke="#94A3B8" fontSize={10} domain={DOMAIN_SAT} tickFormatter={fmtInt} width={44} />
                <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                <Legend wrapperStyle={LEGEND_STYLE} />
                <Line
                  type="monotone"
                  dataKey="moisture_satisfaction_pct"
                  name="Satisfaction (%)"
                  stroke="#84CC16"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </ChartCard>

          {/* 4. BFO Water Consumption */}
          <ChartCard title="Best Solution Water Consumption (m³) Progression" empty={!hasBestData}>
            <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={180} debounce={80}>
              <LineChart data={bestSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                <XAxis
                  type="number"
                  dataKey="evaluation"
                  domain={DOMAIN_FE}
                  allowDecimals={false}
                  stroke="#94A3B8"
                  fontSize={10}
                />
                <YAxis stroke="#94A3B8" fontSize={10} domain={DOMAIN_AUTO} tickFormatter={fmtOne} width={48} />
                <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                <Legend wrapperStyle={LEGEND_STYLE} />
                <Line
                  type="monotone"
                  dataKey="total_water_m3"
                  name="Water (m³)"
                  stroke="#F59E0B"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </ChartCard>
        </>
      ) : (
        <>
          {/* 3. GA Worst population cost */}
          <ChartCard title="Worst Population Cost vs. Function Evaluations" empty={!hasStepData}>
            <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={180} debounce={80}>
              <LineChart data={stepHistory}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                <XAxis
                  type="number"
                  dataKey="evaluation"
                  domain={DOMAIN_FE}
                  allowDecimals={false}
                  stroke="#94A3B8"
                  fontSize={10}
                />
                <YAxis stroke="#94A3B8" fontSize={10} domain={DOMAIN_AUTO} tickFormatter={fmtCost} width={52} />
                <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                <Legend wrapperStyle={LEGEND_STYLE} />
                <Line
                  type="monotone"
                  dataKey="worst_cost"
                  name="Worst Cost"
                  stroke="#F59E0B"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </ChartCard>

          {/* 4. GA Population Diversity */}
          <ChartCard title="Population Diversity (Mean Gene Std Dev) vs. FEs" empty={!hasStepData}>
            <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={180} debounce={80}>
              <LineChart data={stepHistory}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1B3025" />
                <XAxis
                  type="number"
                  dataKey="evaluation"
                  domain={DOMAIN_FE}
                  allowDecimals={false}
                  stroke="#94A3B8"
                  fontSize={10}
                />
                <YAxis stroke="#94A3B8" fontSize={10} domain={DOMAIN_DIV} tickFormatter={fmtOne} width={44} />
                <Tooltip contentStyle={TOOLTIP_STYLE} isAnimationActive={false} />
                <Legend wrapperStyle={LEGEND_STYLE} />
                <Line
                  type="monotone"
                  dataKey="diversity_std"
                  name="Gene Std Dev (mm)"
                  stroke="#84CC16"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </ChartCard>
        </>
      )}
    </div>
  );
}, areChartPropsEqual);
