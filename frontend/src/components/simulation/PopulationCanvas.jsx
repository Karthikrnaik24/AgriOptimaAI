import { useEffect, useMemo, useRef, useState } from 'react';
import { Crosshair, Info } from 'lucide-react';

const ZONE_LABELS = ['Wheat', 'Maize', 'Tomato', 'Soybean', 'Citrus'];

function lerp(a, b, t) {
  return a + (b - a) * t;
}

export function PopulationCanvas({
  algorithm,
  algoState,
  selectedId,
  onSelectMember,
  scenarioZones,
}) {
  const containerRef = useRef(null);
  const canvasRef = useRef(null);
  const [size, setSize] = useState({ width: 640, height: 420 });

  // Store previous rendered positions per member ID for smooth visual interpolation
  // strictly between real backend frames.
  const animRef = useRef({
    prevPositions: new Map(),
    targetPositions: new Map(),
    transitionStart: 0,
    transitionDuration: 110,
  });

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return undefined;

    const updateSize = () => {
      const rect = el.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        setSize({ width: Math.floor(rect.width), height: Math.floor(rect.height) });
      }
    };
    updateSize();
    const observer = new ResizeObserver(updateSize);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // Update interpolation targets whenever new real backend population arrives
  useEffect(() => {
    if (!algoState?.population) return;
    const anim = animRef.current;
    const now = performance.now();
    const elapsed = now - anim.transitionStart;
    const t = Math.min(1, elapsed / anim.transitionDuration);

    const nextPrev = new Map();
    const nextTarget = new Map();

    for (const member of algoState.population) {
      const prev = anim.prevPositions.get(member.id);
      const tgt = anim.targetPositions.get(member.id);
      if (prev && tgt) {
        nextPrev.set(member.id, {
          u: lerp(prev.u, tgt.u, t),
          v: lerp(prev.v, tgt.v, t),
        });
      } else {
        nextPrev.set(member.id, { u: member.normalized_u, v: member.normalized_v });
      }
      nextTarget.set(member.id, { u: member.normalized_u, v: member.normalized_v });
    }

    anim.prevPositions = nextPrev;
    anim.targetPositions = nextTarget;
    anim.transitionStart = now;
  }, [algoState]);

  const bestMemberId = useMemo(() => {
    if (!algoState?.population?.length || !algoState?.best_candidate) return null;
    const bestVec = algoState.best_candidate.decision_vector;
    let matchId = null;
    let bestDist = Infinity;
    for (const m of algoState.population) {
      const dist = m.vector.reduce((acc, val, idx) => acc + Math.abs(val - bestVec[idx]), 0);
      if (dist < 1e-6 && dist < bestDist) {
        bestDist = dist;
        matchId = m.id;
      }
    }
    return matchId;
  }, [algoState]);

  const selectedMember = useMemo(() => {
    if (!algoState?.population?.length) return null;
    return algoState.population.find((m) => m.id === selectedId) || null;
  }, [algoState, selectedId]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;

    let rafId = 0;

    const draw = (now) => {
      const dpr = window.devicePixelRatio || 1;
      const { width, height } = size;
      if (canvas.width !== width * dpr || canvas.height !== height * dpr) {
        canvas.width = width * dpr;
        canvas.height = height * dpr;
      }

      const ctx = canvas.getContext('2d');
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      // Clear background
      ctx.fillStyle = '#070D0B';
      ctx.fillRect(0, 0, width, height);

      const pad = 42;
      const plotW = Math.max(100, width - pad * 2);
      const plotH = Math.max(100, height - pad * 2);
      const cx = pad + plotW / 2;
      const cy = pad + plotH / 2;
      const radius = Math.min(plotW, plotH) * 0.44;

      const toPx = (nu, nv) => ({
        x: pad + nu * plotW,
        y: pad + (1 - nv) * plotH,
      });

      // Concentric reference rings matching pentagonal RadViz harmonic basis
      ctx.strokeStyle = 'rgba(27, 48, 37, 0.85)';
      ctx.lineWidth = 1;
      [0.35, 0.68, 1.0].forEach((rScale) => {
        ctx.beginPath();
        ctx.arc(cx, cy, radius * rScale, 0, Math.PI * 2);
        ctx.stroke();
      });

      // Crosshair axes
      ctx.strokeStyle = 'rgba(27, 48, 37, 0.55)';
      ctx.beginPath();
      ctx.moveTo(pad, cy);
      ctx.lineTo(pad + plotW, cy);
      ctx.moveTo(cx, pad);
      ctx.lineTo(cx, pad + plotH);
      ctx.stroke();

      // 5 Zone anchor vertices around the pentagon (matching backend DeterministicProjection)
      const zoneNames = scenarioZones?.map((z) => z.crop_name) || ZONE_LABELS;
      zoneNames.forEach((name, idx) => {
        const angle = (2 * Math.PI * idx) / 5;
        const ax = cx + Math.cos(angle) * radius;
        const ay = cy - Math.sin(angle) * radius;

        ctx.strokeStyle = 'rgba(56, 189, 248, 0.20)';
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.lineTo(ax, ay);
        ctx.stroke();

        ctx.fillStyle = 'rgba(56, 189, 248, 0.75)';
        ctx.beginPath();
        ctx.arc(ax, ay, 3.5, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = '#94A3B8';
        ctx.font = '11px Inter, system-ui, sans-serif';
        ctx.textAlign = Math.cos(angle) >= 0 ? 'left' : 'right';
        ctx.textBaseline = Math.sin(angle) >= 0 ? 'bottom' : 'top';
        const lx = cx + Math.cos(angle) * (radius + 10);
        const ly = cy - Math.sin(angle) * (radius + 10);
        ctx.fillText(name, lx, ly);
      });

      if (algoState?.population?.length) {
        const anim = animRef.current;
        const t = Math.min(1, (now - anim.transitionStart) / anim.transitionDuration);
        const posById = new Map();

        for (const m of algoState.population) {
          const prev = anim.prevPositions.get(m.id) || { u: m.normalized_u, v: m.normalized_v };
          const tgt = anim.targetPositions.get(m.id) || { u: m.normalized_u, v: m.normalized_v };
          const px = toPx(lerp(prev.u, tgt.u, t), lerp(prev.v, tgt.v, t));
          posById.set(m.id, px);
        }

        // GA Crossover/Replacement lineage edges using real parent_ids
        if (algorithm === 'ga') {
          if (algoState.offspring_preview?.length) {
            for (const child of algoState.offspring_preview) {
              const childPx = toPx(child.normalized_u, child.normalized_v);
              for (const pid of child.parent_ids || []) {
                const pPx = posById.get(pid);
                if (!pPx) continue;
                ctx.strokeStyle = child.mutated_gene_indices?.length
                  ? 'rgba(167, 139, 250, 0.35)'
                  : 'rgba(132, 204, 22, 0.32)';
                ctx.lineWidth = 1;
                ctx.beginPath();
                ctx.moveTo(pPx.x, pPx.y);
                ctx.lineTo(childPx.x, childPx.y);
                ctx.stroke();
              }

              // Draw offspring preview node
              ctx.fillStyle = child.mutated_gene_indices?.length ? '#A78BFA' : '#84CC16';
              ctx.beginPath();
              ctx.arc(childPx.x, childPx.y, 4.2, 0, Math.PI * 2);
              ctx.fill();
            }
          } else {
            for (const m of algoState.population) {
              if (!m.parent_ids?.length) continue;
              const childPx = posById.get(m.id);
              if (!childPx) continue;
              for (const pid of m.parent_ids) {
                const pPx = posById.get(pid);
                if (!pPx) continue;
                ctx.strokeStyle = 'rgba(56, 189, 248, 0.16)';
                ctx.lineWidth = 1;
                ctx.beginPath();
                ctx.moveTo(pPx.x, pPx.y);
                ctx.lineTo(childPx.x, childPx.y);
                ctx.stroke();
              }
            }
          }
        }

        // Draw every population member
        const selectedParentSet = new Set(algoState.selected_parent_ids || []);
        for (const m of algoState.population) {
          const px = posById.get(m.id);
          if (!px) continue;

          const isBest = m.id === bestMemberId;
          const isSelected = m.id === selectedId;
          const isParent = selectedParentSet.has(m.id);

          // BFO tumble/swim directional trail from previous position
          if (algorithm === 'bfo' && (m.status_tag === 'tumbled' || m.status_tag === 'swam')) {
            const prev = anim.prevPositions.get(m.id);
            if (prev) {
              const prevPx = toPx(prev.u, prev.v);
              ctx.strokeStyle =
                m.status_tag === 'swam'
                  ? 'rgba(56, 189, 248, 0.7)'
                  : 'rgba(132, 204, 22, 0.65)';
              ctx.lineWidth = 1.6;
              ctx.beginPath();
              ctx.moveTo(prevPx.x, prevPx.y);
              ctx.lineTo(px.x, px.y);
              ctx.stroke();
            }
          }

          // Dispersal or mutation outer ring
          if (
            (algorithm === 'bfo' && m.status_tag === 'dispersed') ||
            (algorithm === 'ga' && m.status_tag === 'mutated')
          ) {
            ctx.strokeStyle = 'rgba(167, 139, 250, 0.75)';
            ctx.lineWidth = 1.6;
            ctx.beginPath();
            ctx.arc(px.x, px.y, 11, 0, Math.PI * 2);
            ctx.stroke();
          }

          // Best-so-far pulsing halo
          if (isBest) {
            const pulse = 11 + Math.sin(now * 0.006) * 2.5;
            ctx.strokeStyle = 'rgba(34, 197, 94, 0.85)';
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.arc(px.x, px.y, pulse, 0, Math.PI * 2);
            ctx.stroke();
          }

          // GA Elite or Selected Parent ring
          if (algorithm === 'ga' && m.is_elite) {
            ctx.strokeStyle = '#F59E0B';
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.arc(px.x, px.y, 9.5, 0, Math.PI * 2);
            ctx.stroke();
          } else if (algorithm === 'ga' && isParent) {
            ctx.strokeStyle = '#38BDF8';
            ctx.lineWidth = 1.6;
            ctx.beginPath();
            ctx.arc(px.x, px.y, 8.5, 0, Math.PI * 2);
            ctx.stroke();
          }

          // Particle fill color by feasibility & role
          let fill = m.is_feasible ? '#22C55E' : '#F59E0B';
          if (isBest) fill = '#84CC16';
          if (algorithm === 'bfo' && m.status_tag === 'reproduced') fill = '#38BDF8';

          ctx.fillStyle = fill;
          ctx.beginPath();
          ctx.arc(px.x, px.y, isBest ? 6.5 : 5, 0, Math.PI * 2);
          ctx.fill();

          if (isSelected) {
            ctx.strokeStyle = '#F8FAFC';
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.arc(px.x, px.y, 12.5, 0, Math.PI * 2);
            ctx.stroke();
          }
        }
      } else {
        ctx.fillStyle = '#94A3B8';
        ctx.font = '13px Inter, system-ui, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(
          `Initialize ${algorithm.toUpperCase()} to stream live 5D -> 2D population coordinates`,
          cx,
          cy
        );
      }

      if (tContinue(algoState, animRef.current, now)) {
        rafId = requestAnimationFrame(draw);
      }
    };

    const tContinue = (state, anim, now) =>
      Boolean(state?.population?.length) || now - anim.transitionStart < anim.transitionDuration + 200;

    rafId = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(rafId);
  }, [algoState, algorithm, bestMemberId, scenarioZones, selectedId, size]);

  const handleCanvasClick = (event) => {
    if (!algoState?.population?.length || !canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const clickX = event.clientX - rect.left;
    const clickY = event.clientY - rect.top;

    const pad = 42;
    const plotW = Math.max(100, size.width - pad * 2);
    const plotH = Math.max(100, size.height - pad * 2);

    let closest = null;
    let closestDist = 18;
    for (const m of algoState.population) {
      const mx = pad + m.normalized_u * plotW;
      const my = pad + (1 - m.normalized_v) * plotH;
      const d = Math.hypot(mx - clickX, my - clickY);
      if (d < closestDist) {
        closestDist = d;
        closest = m;
      }
    }
    if (closest) {
      onSelectMember?.(closest.id);
    }
  };

  return (
    <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-agri-text">
            {algorithm === 'bfo'
              ? 'Live Bacterial Foraging Search Space (5D -> 2D Projection)'
              : 'Live Chromosome Population & Lineage (5D -> 2D Projection)'}
          </h2>
          <p className="text-[11px] text-agri-secondary">
            Real coordinates from backend DeterministicProjection &middot; Click any particle to inspect its 5-zone vector
          </p>
        </div>

        {/* Legend */}
        <div className="flex flex-wrap items-center gap-3 text-[11px] text-agri-secondary">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-agri-lime ring-2 ring-agri-emerald/50" />
            Best
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-agri-emerald" />
            Feasible
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-agri-warning" />
            Infeasible
          </span>
          {algorithm === 'bfo' ? (
            <>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full bg-agri-cyan" />
                Reproduced
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full border border-violet-400" />
                Dispersed
              </span>
            </>
          ) : (
            <>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full border-2 border-agri-warning" />
                Elite
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full border border-agri-cyan" />
                Selected Parent
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full border border-violet-400" />
                Mutated
              </span>
            </>
          )}
        </div>
      </div>

      {/* Canvas wrapper */}
      <div
        ref={containerRef}
        className="relative w-full h-[360px] sm:h-[420px] rounded-xl overflow-hidden border border-agri-border bg-agri-bg"
      >
        <canvas
          ref={canvasRef}
          onClick={handleCanvasClick}
          className="block w-full h-full cursor-crosshair"
        />
      </div>

      {/* Selected member inspector */}
      {selectedMember ? (
        <div className="rounded-xl border border-agri-border bg-agri-bg/80 p-3 text-xs flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Crosshair className="h-4 w-4 text-agri-cyan shrink-0" />
            <span className="font-semibold text-agri-text">
              {algorithm === 'bfo' ? `Bacterium #${selectedMember.id}` : `Chromosome #${selectedMember.id}`}
            </span>
            <span className="rounded-md border border-agri-border bg-agri-card px-2 py-0.5 text-[10px] uppercase text-agri-secondary">
              {selectedMember.status_tag}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-4 font-mono text-[11px]">
            <span>
              X = [{selectedMember.vector.map((v) => v.toFixed(1)).join(', ')}] mm
            </span>
            <span>Cost: {selectedMember.cost.toFixed(4)}</span>
            <span>Water: {selectedMember.water_consumption_m3.toFixed(1)} m³</span>
            <span>Sat: {selectedMember.moisture_satisfaction_pct.toFixed(1)}%</span>
            <span className={selectedMember.is_feasible ? 'text-agri-emerald' : 'text-agri-warning'}>
              {selectedMember.is_feasible ? 'Feasible' : `Viol: ${selectedMember.constraint_violation.toFixed(3)}`}
            </span>
          </div>
        </div>
      ) : (
        <div className="flex items-center gap-2 text-[11px] text-agri-secondary">
          <Info className="h-3.5 w-3.5 text-agri-cyan shrink-0" />
          <span>{algoState?.event_description || 'Waiting for simulation events.'}</span>
        </div>
      )}
    </div>
  );
}
