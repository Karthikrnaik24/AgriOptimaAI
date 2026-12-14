import { Droplets } from 'lucide-react';
import { ZONE_ACCENT_COLORS } from '../../constants/defaultConfigs';

export function ZoneAllocationGrid({ scenario, bestCandidate }) {
  if (!scenario?.zones) {
    return null;
  }

  const irrigationDepths = bestCandidate?.decision_vector || null;
  const finalMoistures = bestCandidate?.final_moisture_pct || null;
  const zoneWaters = bestCandidate?.zone_water_m3 || null;
  const zoneSatisfactions = bestCandidate?.zone_satisfaction_pct || null;

  return (
    <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Droplets className="h-4 w-4 text-agri-cyan" />
          <h2 className="text-sm font-semibold text-agri-text">
            Five-Zone Irrigation &amp; Soil Moisture Status
          </h2>
        </div>
        <span className="text-[11px] text-agri-secondary">
          Reservoir Cap: <strong className="text-agri-text">{scenario.reservoir_capacity_m3} m³</strong>
          {bestCandidate ? (
            <>
              {' '}&middot; Used:{' '}
              <strong
                className={
                  bestCandidate.is_feasible ? 'text-agri-emerald' : 'text-agri-warning'
                }
              >
                {bestCandidate.total_water_m3.toFixed(2)} m³
              </strong>
            </>
          ) : null}
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {scenario.zones.map((zone, idx) => {
          const depth = irrigationDepths ? irrigationDepths[idx] : null;
          const optMoisture = finalMoistures ? finalMoistures[idx] : null;
          const water = zoneWaters ? zoneWaters[idx] : null;
          const sat = zoneSatisfactions ? zoneSatisfactions[idx] : null;
          const inComfort =
            optMoisture !== null &&
            optMoisture >= zone.lower_moisture_pct &&
            optMoisture <= zone.upper_moisture_pct;

          // Map moisture into a 10% - 35% visual bar scale
          const barPct =
            optMoisture !== null
              ? Math.min(100, Math.max(0, ((optMoisture - 10) / 25) * 100))
              : Math.min(100, Math.max(0, ((zone.initial_moisture_pct - 10) / 25) * 100));
          const lowMarker = Math.min(100, Math.max(0, ((zone.lower_moisture_pct - 10) / 25) * 100));
          const highMarker = Math.min(100, Math.max(0, ((zone.upper_moisture_pct - 10) / 25) * 100));

          return (
            <div
              key={zone.name}
              className="rounded-xl border border-agri-border bg-agri-bg/70 p-3 space-y-2.5"
            >
              <div className="flex items-center justify-between gap-2">
                <div>
                  <div className="text-xs font-semibold text-agri-text flex items-center gap-1.5">
                    <span
                      className="h-2 w-2 rounded-full"
                      style={{ backgroundColor: ZONE_ACCENT_COLORS[idx] }}
                    />
                    {zone.crop_name}
                  </div>
                  <div className="text-[10px] text-agri-secondary">
                    {zone.area_m2} m² &middot; Sens {zone.sensitivity_weight}
                  </div>
                </div>
                {sat !== null && (
                  <span
                    className={`rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${
                      inComfort
                        ? 'bg-agri-emerald/15 text-agri-emerald'
                        : 'bg-agri-warning/15 text-agri-warning'
                    }`}
                  >
                    {sat.toFixed(1)}%
                  </span>
                )}
              </div>

              {/* Comfort band bar */}
              <div className="space-y-1">
                <div className="relative h-2 w-full rounded-full bg-agri-surfaceAlt overflow-hidden">
                  <div
                    className="absolute top-0 bottom-0 bg-agri-emerald/20"
                    style={{
                      left: `${lowMarker}%`,
                      width: `${Math.max(2, highMarker - lowMarker)}%`,
                    }}
                  />
                  <div
                    className="absolute top-0 bottom-0 rounded-full transition-all duration-200"
                    style={{
                      width: `${barPct}%`,
                      backgroundColor:
                        optMoisture === null
                          ? '#64748B'
                          : inComfort
                          ? '#22C55E'
                          : '#F59E0B',
                    }}
                  />
                </div>
                <div className="flex justify-between text-[10px] text-agri-secondary">
                  <span>Init {zone.initial_moisture_pct}%</span>
                  <span>Target {zone.target_moisture_pct}%</span>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-1.5 pt-1 border-t border-agri-border/60 text-[11px]">
                <div>
                  <span className="text-agri-secondary block text-[10px]">Irrigation</span>
                  <span className="font-mono font-semibold text-agri-text">
                    {depth !== null ? `${depth.toFixed(2)} mm` : '—'}
                  </span>
                </div>
                <div>
                  <span className="text-agri-secondary block text-[10px]">Optimized θ</span>
                  <span className="font-mono font-semibold text-agri-cyan">
                    {optMoisture !== null ? `${optMoisture.toFixed(2)}%` : '—'}
                  </span>
                </div>
                <div className="col-span-2 text-[10px] text-agri-secondary">
                  Volume: {water !== null ? `${water.toFixed(2)} m³` : '—'} &middot; Comfort [{zone.lower_moisture_pct}%, {zone.upper_moisture_pct}%]
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
