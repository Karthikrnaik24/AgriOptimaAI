export const DEFAULT_BFO_CONFIG = {
  population_size: 20,
  chemotactic_steps: 10,
  swim_length: 4,
  reproduction_steps: 4,
  elimination_dispersal_steps: 2,
  elimination_dispersal_prob: 0.15,
  step_size: 0.08,
  seed: 42,
  max_evaluations: 2000,
};

export const DEFAULT_GA_CONFIG = {
  population_size: 20,
  max_evaluations: 2000,
  crossover_probability: 0.85,
  mutation_probability: 0.10,
  mutation_scale: 0.08,
  tournament_size: 3,
  elitism_count: 2,
  eta_c: 15,
  seed: 42,
};

export const SPEED_OPTIONS = [
  { label: '0.5x (240ms)', intervalMs: 240 },
  { label: '1x (120ms)', intervalMs: 120 },
  { label: '2x (60ms)', intervalMs: 60 },
  { label: '4x (30ms)', intervalMs: 30 },
  { label: 'Max (15ms)', intervalMs: 15 },
];

export const ZONE_ACCENT_COLORS = [
  '#22C55E', // Wheat
  '#84CC16', // Maize
  '#38BDF8', // Tomato
  '#A78BFA', // Soybean
  '#F59E0B', // Citrus
];

export const ROUTES = [
  { path: '/bfo', label: 'BFO Simulation', subtitle: 'Bacterial Foraging Optimization' },
  { path: '/ga', label: 'GA Simulation', subtitle: 'Real-Coded Genetic Algorithm' },
  { path: '/comparison', label: 'Algorithm Comparison', subtitle: 'Paired & Multi-Seed Benchmarks' },
  { path: '/overview', label: 'Project Overview', subtitle: 'Problem Model & Farm Scenarios' },
  { path: '/about', label: 'About Algorithms', subtitle: 'Academic Theory & Mechanics' },
];
