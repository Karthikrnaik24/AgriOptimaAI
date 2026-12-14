import { SlidersHorizontal, PlayCircle } from 'lucide-react';

const BFO_FIELDS = [
  { key: 'population_size', label: 'Population Size (S)', min: 2, max: 100, step: 2, help: 'Even integer >= 2' },
  { key: 'chemotactic_steps', label: 'Chemotactic Steps (Nc)', min: 1, max: 100, step: 1 },
  { key: 'swim_length', label: 'Max Swim Steps (Ns)', min: 0, max: 20, step: 1 },
  { key: 'reproduction_steps', label: 'Reproduction Steps (Nre)', min: 1, max: 50, step: 1 },
  { key: 'elimination_dispersal_steps', label: 'Elim.-Dispersal Events (Ned)', min: 1, max: 25, step: 1 },
  { key: 'elimination_dispersal_prob', label: 'Dispersal Prob (Ped)', min: 0, max: 1, step: 0.05 },
  { key: 'step_size', label: 'Chemotactic Step Size (C)', min: 0.01, max: 0.5, step: 0.01 },
  { key: 'max_evaluations', label: 'FE Budget (max_evaluations)', min: 20, max: 20000, step: 50 },
  { key: 'seed', label: 'Random Seed', min: 0, max: 999999, step: 1 },
];

const GA_FIELDS = [
  { key: 'population_size', label: 'Population Size (P)', min: 4, max: 100, step: 1 },
  { key: 'crossover_probability', label: 'Crossover Prob (pc)', min: 0, max: 1, step: 0.05 },
  { key: 'mutation_probability', label: 'Mutation Prob (pm)', min: 0, max: 1, step: 0.02 },
  { key: 'mutation_scale', label: 'Mutation Scale', min: 0.01, max: 0.5, step: 0.01 },
  { key: 'tournament_size', label: 'Tournament Size (k)', min: 2, max: 20, step: 1 },
  { key: 'elitism_count', label: 'Elitism Count (E)', min: 0, max: 20, step: 1 },
  { key: 'eta_c', label: 'SBX Index (eta_c)', min: 1, max: 50, step: 1 },
  { key: 'max_evaluations', label: 'FE Budget (max_evaluations)', min: 20, max: 20000, step: 50 },
  { key: 'seed', label: 'Random Seed', min: 0, max: 999999, step: 1 },
];

export function validateAlgoConfig(algorithm, config) {
  if (algorithm === 'bfo') {
    if (config.population_size < 2 || config.population_size % 2 !== 0) {
      return 'BFO population size (S) must be an even integer >= 2.';
    }
    if (config.max_evaluations < config.population_size) {
      return 'FE budget must be >= population size.';
    }
    if (config.step_size <= 0 || config.step_size > 1) {
      return 'Step size (C) must be in (0, 1].';
    }
    return null;
  }

  if (config.population_size < 2) {
    return 'GA population size must be >= 2.';
  }
  if (config.elitism_count < 0 || config.elitism_count >= config.population_size) {
    return `Elitism count must be between 0 and ${config.population_size - 1}.`;
  }
  if (config.tournament_size < 2 || config.tournament_size > config.population_size) {
    return `Tournament size must be between 2 and ${config.population_size}.`;
  }
  if (config.max_evaluations < config.population_size) {
    return 'FE budget must be >= population size.';
  }
  return null;
}

export function ParameterPanel({
  algorithm,
  config,
  onChange,
  onApplyInitialize,
  disabled = false,
  compact = false,
}) {
  const fields = algorithm === 'bfo' ? BFO_FIELDS : GA_FIELDS;
  const validationError = validateAlgoConfig(algorithm, config);

  const handleFieldChange = (key, rawVal, step) => {
    const parsed = step < 1 ? parseFloat(rawVal) : parseInt(rawVal, 10);
    if (Number.isNaN(parsed)) return;
    onChange({
      ...config,
      [key]: parsed,
    });
  };

  return (
    <div className="rounded-2xl border border-agri-border bg-agri-card p-4 shadow-panel space-y-3.5">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <SlidersHorizontal className="h-4 w-4 text-agri-emerald" />
          <h2 className="text-sm font-semibold text-agri-text">
            {algorithm === 'bfo' ? 'BFO Parameters' : 'GA Parameters'}
          </h2>
        </div>
        {onApplyInitialize && (
          <button
            type="button"
            onClick={onApplyInitialize}
            disabled={disabled || Boolean(validationError)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-agri-emerald/40 bg-agri-emerald/15 px-2.5 py-1 text-[11px] font-semibold text-agri-emerald hover:bg-agri-emerald/25 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <PlayCircle className="h-3.5 w-3.5" />
            Apply &amp; Init
          </button>
        )}
      </div>

      <div className={`grid gap-2.5 ${compact ? 'grid-cols-2 sm:grid-cols-3' : 'grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-1'}`}>
        {fields.map((field) => (
          <div key={field.key} className="space-y-1">
            <div className="flex items-center justify-between gap-2">
              <label
                htmlFor={`${algorithm}-${field.key}`}
                className="text-[11px] font-medium text-agri-secondary"
              >
                {field.label}
              </label>
              <span className="text-[11px] font-mono text-agri-text">
                {config[field.key]}
              </span>
            </div>
            <input
              id={`${algorithm}-${field.key}`}
              type="number"
              min={field.min}
              max={field.max}
              step={field.step}
              value={config[field.key]}
              onChange={(e) => handleFieldChange(field.key, e.target.value, field.step)}
              className="w-full rounded-lg border border-agri-border bg-agri-bg px-2.5 py-1.5 text-xs font-mono text-agri-text focus:border-agri-emerald focus:outline-none"
            />
          </div>
        ))}
      </div>

      {validationError && (
        <div className="rounded-lg border border-agri-warning/40 bg-agri-warning/10 px-3 py-2 text-[11px] text-agri-warning">
          {validationError}
        </div>
      )}
    </div>
  );
}
