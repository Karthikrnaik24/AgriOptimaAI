import { Dna, Crown, GitBranch, Sparkles } from 'lucide-react';
import { ZONE_ACCENT_COLORS } from '../../constants/defaultConfigs';

const CROP_NAMES = ['Wheat', 'Maize', 'Tomato', 'Soybean', 'Citrus'];

export function GaGeneInspector({ gaState, scenario, selectedId, onSelectMember }) {
  if (!gaState?.population?.length) {
    return (
      <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel text-xs text-agri-secondary">
        Initialize GA to inspect real 5-gene chromosomes, tournament parents, SBX crossover pairs, and mutated gene indices.
      </div>
    );
  }

  const zones = scenario?.zones || [];
  const selectedParents = new Set(gaState.selected_parent_ids || []);
  const bestVec = gaState.best_candidate?.decision_vector;

  const isBestMember = (member) =>
    bestVec &&
    member.vector.every((val, idx) => Math.abs(val - bestVec[idx]) < 1e-6);

  return (
    <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Dna className="h-4 w-4 text-agri-lime" />
          <h2 className="text-sm font-semibold text-agri-text">
            Chromosome Genes &amp; Lineage Inspector (Gen {gaState.generation ?? 0})
          </h2>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-[11px] text-agri-secondary">
          <span>Elites: <strong className="text-agri-warning">{gaState.elite_ids?.length || 0}</strong></span>
          <span>&middot; Selected Parents: <strong className="text-agri-cyan">{gaState.selected_parent_ids?.length || 0}</strong></span>
          {gaState.offspring_preview?.length ? (
            <span>&middot; Offspring Pending: <strong className="text-agri-lime">{gaState.offspring_preview.length}</strong></span>
          ) : null}
        </div>
      </div>

      {/* Crossover & Mutation Offspring Lineage Preview (fixed-height container avoids layout shift) */}
      <div className="rounded-xl border border-agri-border bg-agri-bg/70 p-3 space-y-2">
        <div className="flex items-center justify-between gap-2 text-xs font-semibold text-agri-lime">
          <span className="inline-flex items-center gap-2">
            <GitBranch className="h-3.5 w-3.5" />
            <span>
              Offspring Lineage ({gaState.offspring_preview?.length ? (gaState.phase === 'CROSSOVER' ? 'SBX Crossover' : 'Gaussian Mutation') : gaState.phase})
            </span>
          </span>
          <span className="text-[11px] font-normal text-agri-secondary">
            {gaState.offspring_preview?.length ? `${gaState.offspring_preview.length} pending offspring` : 'Awaiting crossover/mutation'}
          </span>
        </div>
        <div className="h-36 overflow-y-auto pr-1">
          {gaState.offspring_preview?.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
              {gaState.offspring_preview.slice(0, 8).map((child, idx) => (
                <div
                  key={`off-${idx}`}
                  className="rounded-lg border border-agri-border bg-agri-card/80 p-2 text-[11px] space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-agri-cyan">
                      Parents #{child.parent_ids[0]} &times; #{child.parent_ids[1]}
                    </span>
                    <div className="flex items-center gap-1">
                      {child.crossed && (
                        <span className="rounded bg-agri-lime/15 px-1.5 py-0.5 text-[10px] text-agri-lime">
                          SBX
                        </span>
                      )}
                      {child.mutated_gene_indices?.length > 0 && (
                        <span className="rounded bg-violet-500/20 px-1.5 py-0.5 text-[10px] text-violet-300">
                          Mutated: {child.mutated_gene_indices.map((g) => CROP_NAMES[g]).join(', ')}
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="grid grid-cols-5 gap-1">
                    {child.genes.map((gene, gIdx) => {
                      const isMut = child.mutated_gene_indices?.includes(gIdx);
                      return (
                        <div
                          key={gIdx}
                          className={`rounded px-1.5 py-1 text-center font-mono text-[10px] border ${
                            isMut
                              ? 'border-violet-400/60 bg-violet-500/15 text-violet-200 font-semibold'
                              : 'border-agri-border bg-agri-bg text-agri-text'
                          }`}
                        >
                          <span className="block text-[9px] text-agri-secondary">
                            {CROP_NAMES[gIdx].slice(0, 3)}
                          </span>
                          {gene.toFixed(1)}
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="h-full flex items-center justify-center text-xs text-agri-secondary">
              During CROSSOVER and MUTATION phases, parent-to-offspring SBX &amp; mutated gene indices appear here.
            </div>
          )}
        </div>
      </div>

      {/* Active Population 5-Gene Table */}
      <div className="overflow-x-auto max-h-72 overflow-y-auto rounded-xl border border-agri-border">
        <table className="w-full text-left text-xs">
          <thead className="sticky top-0 bg-agri-sidebar text-[10px] uppercase tracking-wider text-agri-secondary border-b border-agri-border">
            <tr>
              <th className="px-3 py-2">Chromosome</th>
              <th className="px-3 py-2">Role / Lineage</th>
              {CROP_NAMES.map((name, idx) => (
                <th key={name} className="px-2 py-2">
                  <span className="inline-flex items-center gap-1">
                    <span
                      className="h-2 w-2 rounded-full"
                      style={{ backgroundColor: ZONE_ACCENT_COLORS[idx] }}
                    />
                    {name} (mm)
                  </span>
                </th>
              ))}
              <th className="px-3 py-2">Cost J(X)</th>
              <th className="px-3 py-2">Feasible</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-agri-border/60">
            {gaState.population.map((chrom) => {
              const isBest = isBestMember(chrom);
              const isParent = selectedParents.has(chrom.id);
              const isSelected = chrom.id === selectedId;
              return (
                <tr
                  key={chrom.id}
                  onClick={() => onSelectMember?.(chrom.id)}
                  className={`cursor-pointer transition-colors ${
                    isSelected
                      ? 'bg-agri-cyan/10'
                      : isBest
                      ? 'bg-agri-emerald/10'
                      : 'hover:bg-agri-surfaceAlt/60'
                  }`}
                >
                  <td className="px-3 py-2 font-mono font-medium text-agri-text whitespace-nowrap">
                    <span className="inline-flex items-center gap-1.5">
                      #{chrom.id}
                      {isBest && <Sparkles className="h-3 w-3 text-agri-lime" />}
                      {chrom.is_elite && <Crown className="h-3 w-3 text-agri-warning" />}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-[11px] whitespace-nowrap">
                    <span className="rounded border border-agri-border bg-agri-bg px-1.5 py-0.5 text-[10px] text-agri-secondary">
                      {chrom.status_tag}
                    </span>
                    {isParent && (
                      <span className="ml-1 rounded bg-agri-cyan/15 px-1.5 py-0.5 text-[10px] text-agri-cyan">
                        parent
                      </span>
                    )}
                    {chrom.parent_ids?.length === 2 && (
                      <span className="ml-1 font-mono text-[10px] text-agri-secondary">
                        ({chrom.parent_ids[0]}&times;{chrom.parent_ids[1]})
                      </span>
                    )}
                  </td>
                  {chrom.vector.map((val, gIdx) => {
                    const maxMm = zones[gIdx]?.max_irrigation_mm || 85;
                    const pct = Math.min(100, Math.max(0, (val / maxMm) * 100));
                    return (
                      <td key={gIdx} className="px-2 py-2 font-mono text-[11px] min-w-[78px]">
                        <div className="flex items-center justify-between gap-1 mb-0.5">
                          <span>{val.toFixed(1)}</span>
                        </div>
                        <div className="h-1.5 w-full rounded-full bg-agri-bg overflow-hidden">
                          <div
                            className="h-full rounded-full"
                            style={{
                              width: `${pct}%`,
                              backgroundColor: ZONE_ACCENT_COLORS[gIdx],
                            }}
                          />
                        </div>
                      </td>
                    );
                  })}
                  <td className="px-3 py-2 font-mono text-[11px] text-agri-text">
                    {chrom.cost.toFixed(4)}
                  </td>
                  <td className="px-3 py-2 text-[11px]">
                    <span
                      className={
                        chrom.is_feasible ? 'text-agri-emerald font-medium' : 'text-agri-warning'
                      }
                    >
                      {chrom.is_feasible ? 'Yes' : 'No'}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
