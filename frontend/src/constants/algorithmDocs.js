export const BFO_PHASE_EXPLANATIONS = {
  IDLE: {
    title: 'Ready to Initialize',
    summary:
      'Configure BFO population size (S), chemotactic steps, swim length, reproduction, and elimination-dispersal parameters, then click Initialize to sample S bacteria uniformly across the 5-zone irrigation bounds.',
  },
  INITIALIZATION: {
    title: 'Population Initialization',
    summary:
      'S bacteria are sampled uniformly inside the 5D irrigation depth bounds [x_min, x_max] using np.random.default_rng(seed) and evaluated via the shared ObjectiveEvaluator.',
  },
  CHEMOTAXIS_TUMBLE: {
    title: 'Chemotaxis: Tumble',
    summary:
      'Each bacterium draws a random 5D unit direction u_i = Delta / ||Delta|| from N(0, I_5) and tests a dimension-scaled step X_new = clip(X_old + C_vec * u_i). It moves only if the candidate improves under feasibility-first comparison.',
  },
  CHEMOTAXIS_SWIM: {
    title: 'Chemotaxis: Swim',
    summary:
      'Bacteria whose tumble improved continue swimming along the exact same unit direction u_i up to Ns additional steps, stopping immediately when improvement stops or the FE budget is reached.',
  },
  REPRODUCTION: {
    title: 'Feasibility-Aware Reproduction',
    summary:
      'After Nc chemotactic steps, bacteria are ranked by (infeasible visits, cumulative violation, cumulative cost). The healthiest S/2 survive and clone identical daughters (0 extra FEs), replacing the less healthy half.',
  },
  ELIMINATION_DISPERSAL: {
    title: 'Elimination & Dispersal',
    summary:
      'With probability Ped, individual bacteria are eliminated and relocated to fresh random 5D positions to escape local optima. The evaluator preserves the global best-so-far candidate even if its carrier is dispersed.',
  },
  COMPLETED: {
    title: 'Optimization Completed',
    summary:
      'All configured elimination-dispersal, reproduction, and chemotaxis cycles finished within the evaluation budget.',
  },
  BUDGET_EXHAUSTED: {
    title: 'FE Budget Exhausted',
    summary:
      'The shared maximum function evaluation budget was reached cleanly. No extra evaluations were executed beyond max_evaluations.',
  },
};

export const GA_PHASE_EXPLANATIONS = {
  IDLE: {
    title: 'Ready to Initialize',
    summary:
      'Configure GA population size, SBX crossover, Gaussian mutation, tournament size, and elitism, then click Initialize to generate the initial 5-gene chromosome population.',
  },
  INITIALIZATION: {
    title: 'Population Initialization',
    summary:
      'P chromosomes (each a 5-gene vector for Wheat, Maize, Tomato, Soybean, Citrus irrigation depths) are uniformly sampled and evaluated using the shared ObjectiveEvaluator.',
  },
  SELECTION: {
    title: 'Feasibility-First Tournament Selection & Elitism',
    summary:
      'Top E chromosomes are preserved as elites (0 extra FEs). Remaining parent slots are filled by tournaments of size k comparing contenders via feasibility-first rules (feasible > infeasible; lower violation/cost wins).',
  },
  CROSSOVER: {
    title: 'Simulated Binary Crossover (SBX)',
    summary:
      'Paired parents undergo real-coded SBX with distribution index eta_c according to crossover probability pc, blending continuous irrigation genes while respecting zone bounds.',
  },
  MUTATION: {
    title: 'Gaussian Mutation',
    summary:
      'Each offspring gene mutates independently with probability pm by adding zero-mean Gaussian noise scaled to the zone range (mutation_scale), clipped to valid bounds.',
  },
  GENERATION_REPLACEMENT: {
    title: 'Generation Replacement',
    summary:
      'New offspring are evaluated within the remaining FE budget and combined with preserved elites. If budget expires mid-generation, only evaluated offspring enter so every chromosome remains genuinely evaluated.',
  },
  COMPLETED: {
    title: 'Optimization Completed',
    summary:
      'The Genetic Algorithm completed its configured generation limit cleanly within the FE budget.',
  },
  BUDGET_EXHAUSTED: {
    title: 'FE Budget Exhausted',
    summary:
      'The shared function evaluation budget was reached. Final incomplete generations are handled safely without exceeding max_evaluations.',
  },
};
