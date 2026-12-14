# AgriOptima AI

**Interactive Smart Irrigation Optimization Using Bacterial Foraging Optimization and Genetic Algorithm**

AgriOptima AI is an educational **Nature-Inspired Computation** platform that implements, simulates, visualizes, and rigorously benchmarks two genuine metaheuristic optimization algorithms—**Bacterial Foraging Optimization (BFO)** and a **Real-Coded Genetic Algorithm (GA)**—on a shared five-zone agricultural smart irrigation problem.

> **Educational Simulation Notice:** All agricultural zone datasets, soil moisture levels, evapotranspiration rates, and crop sensitivity weights in this project are documented synthetic educational simulation data, not real farm sensor measurements.

---

## Table of Contents

- [Problem Statement & Objectives](#problem-statement--objectives)
- [Mathematical Optimization Model](#mathematical-optimization-model)
- [Algorithms Implemented](#algorithms-implemented)
- [Software Architecture](#software-architecture)
- [Technology Stack](#technology-stack)
- [Features & Dashboards](#features--dashboards)
- [Local Installation & Setup](#local-installation--setup)
- [API Documentation](#api-documentation)
- [Deployment Architecture (GitHub + Render + Vercel)](#deployment-architecture-github--render--vercel)

---

## Problem Statement & Objectives

Efficient agricultural irrigation must balance crop soil moisture requirements across heterogeneous fields against limited water reservoir capacity. Under-irrigation causes severe crop water stress and yield loss, while over-irrigation wastes water and increases leaching.

**Project Objectives:**
1. Implement genuine, reproducible **BFO** and **Real-Coded GA** engines in Python/NumPy with zero simulated or hardcoded trajectories.
2. Enforce strict experimental fairness: identical 5-zone objective function, identical constraints, feasibility-first candidate ranking, isolated `ObjectiveEvaluator` instances, and equal Function Evaluation (FE) budgets (`max_evaluations`).
3. Provide real-time interactive WebSocket visualization (HTML5 Canvas + Recharts) for BFO chemotaxis/reproduction/dispersal and GA selection/SBX/mutation/replacement.
4. Benchmark both algorithms across single-seed and multi-seed paired experiments without making unsubstantiated universal superiority claims.

---

## Mathematical Optimization Model

Decision vector $\mathbf{x} = [x_1, x_2, x_3, x_4, x_5] \in \mathbb{R}^5$ represents irrigation depths ($\text{mm}$) for **Wheat, Maize, Tomato, Soybean, and Citrus**, bounded by zone-specific valve limits $x_i^{\min} \le x_i \le x_i^{\max}$.

### Soil Moisture & Water Volume Physics
$$\theta_{\text{final}, i} = \theta_{\text{initial}, i} + 100 \cdot \frac{\eta_i x_i - E_i}{D_i}$$
$$V_i = \frac{A_i x_i}{1000}, \qquad V_{\text{total}}(\mathbf{x}) = \sum_{i=1}^{5} V_i \le V_{\max}$$

### Shared Objective Function (Minimization)
$$J(\mathbf{x}) = 0.75 \, J_{\text{moisture}}(\mathbf{x}) + 0.20 \, J_{\text{water}}(\mathbf{x}) + 0.05 \, J_{\text{balance}}(\mathbf{x})$$

- **$J_{\text{moisture}}$:** Sensitivity-weighted normalized squared deviation around $\theta_i^{\text{target}}$, plus asymmetric penalties for falling below $\theta_i^{\text{lower}}$ ($\alpha_{\text{under}} = 4.0$) or exceeding $\theta_i^{\text{upper}}$ ($\alpha_{\text{over}} = 2.5$).
- **$J_{\text{water}}$:** Normalized reservoir consumption $V_{\text{total}} / V_{\max}$.
- **$J_{\text{balance}}$:** Variance of normalized zone moisture errors across all five crops.
- **Feasibility-First Comparison:** Feasible candidates always outrank infeasible candidates; feasible candidates are ordered by $J(\mathbf{x})$, and infeasible candidates are ordered by normalized total constraint violation first.
- **Three Synthetic Scenarios:** `balanced_farm` ($340\text{ m}^3$), `drought_stress` ($-2.5\%$ initial moisture, $340\text{ m}^3$), and `strict_water_cap` ($240\text{ m}^3$).

---

## Algorithms Implemented

### 1. Bacterial Foraging Optimization (BFO)
- **Initialization:** Uniformly samples $S$ bacteria in $[x^{\min}, x^{\max}]^5$ using `np.random.default_rng(seed)`.
- **Chemotaxis (Tumble & Swim):** Draws $\Delta_i \sim \mathcal{N}(0, I_5)$, normalizes $\mathbf{u}_i = \Delta_i / \|\Delta_i\|_2$, scales by $C \cdot (\mathbf{x}^{\max} - \mathbf{x}^{\min})$, clips to bounds, and accepts moves via feasibility-first ranking; accepted tumbles swim up to $N_s$ steps along $\mathbf{u}_i$ while improving.
- **Feasibility-Aware Reproduction:** After $N_c$ steps, ranks bacteria by `(infeasible_visits, cumulative_violation, cumulative_health)` and clones the healthiest $S/2$ without extra evaluations.
- **Elimination & Dispersal:** Relocates bacteria with probability $P_{ed}$ while preserving the evaluator's global best-so-far solution.

### 2. Real-Coded Continuous Genetic Algorithm (GA)
- **Representation:** Continuous 5-gene chromosomes $[x_1, \dots, x_5]$.
- **Tournament Selection & Elitism:** Preserves top $E$ elites unchanged and fills parent slots via feasibility-first tournaments of size $k$.
- **Simulated Binary Crossover (SBX):** Blends parent pairs with probability $p_c$ and distribution index $\eta_c = 15$.
- **Gaussian Mutation & Safe Replacement:** Perturbs genes independently with probability $p_m$ and range-scaled $\sigma_m$; safely handles incomplete final generations when `max_evaluations` expires mid-generation.

---

## Software Architecture

```text
AgriOptimaAI/
├── README.md
├── DEPLOYMENT.md
├── render.yaml                  # Render Python Web Service blueprint
├── .gitignore
├── backend/
│   ├── .env.example
│   ├── pyproject.toml
│   ├── requirements.txt
│   └── app/
│       ├── main.py              # FastAPI app, CORS, health & root probes
│       ├── config.py            # Production & local settings (FRONTEND_ORIGINS)
│       ├── api/                 # REST routes + WebSocket session manager
│       ├── core/                # Domain physics, ObjectiveEvaluator, 5D->2D projection
│       ├── algorithms/          # BaseOptimizer, BFO, GA engines
│       ├── experiments/         # Paired single & multi-seed benchmark runner
│       ├── schemas/             # Pydantic v2 models
│       └── tests/               # Pytest unit & integration suite (38 tests)
└── frontend/
    ├── .env.example
    ├── vercel.json              # Vercel SPA fallback rewrites
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── api/                 # REST client & keepalive WebSocket client
        ├── hooks/               # useWebSocket & useSimulation hooks
        ├── constants/           # Default configs & academic phase docs
        ├── components/          # Layout, HTML5 Canvas, Recharts, ZoneGrid, GeneInspector
        └── pages/               # Lazy-loaded BFO, GA, Comparison, Overview, About pages
```

---

## Technology Stack

- **Frontend:** React 18, Vite 6, JavaScript, Tailwind CSS, Framer Motion, Recharts 3, Lucide React, HTML5 Canvas
- **Backend:** Python 3.12, FastAPI, Uvicorn, NumPy, Pydantic v2, WebSockets, Pytest, HTTPX

---

## Features & Dashboards

1. **BFO Simulation (`/bfo`):** Live 5D $\to$ 2D pentagonal Canvas particle animation with tumble/swim vectors, parameter panel, 4 Recharts live curves, 5-zone moisture meters, and phase-synchronized explainer.
2. **GA Simulation (`/ga`):** Live chromosome & parent-to-offspring lineage Canvas, 5-gene table inspector with mutated gene highlighting, 9-parameter panel, 4 Recharts curves, and zone meters.
3. **Algorithm Comparison (`/comparison`):**
   - **Mode A (Single Comparison):** Paired BFO vs. GA run with 8 metric cards and 6 Recharts comparison charts.
   - **Mode B (Multi-Seed Experiment):** Paired statistical benchmark (default 20 seeds) with 12-metric statistical table, convergence & rate charts, per-seed table, and CSV export.
   - **Mode C (Live Dual Optimization Arena):** Simultaneous WebSocket BFO & GA execution on shared FE axis with live water/zone comparison and final winner summary.
4. **Project Overview (`/overview`) & About Algorithms (`/about`):** Full problem formulation, scenario breakdown, 5-zone dataset table, and academic theory guides.

---

## Local Installation & Setup

### Backend (FastAPI + NumPy)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Run backend tests:

```powershell
.\.venv\Scripts\python.exe -m pytest app\tests -v
```

### Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

Build production bundle:

```powershell
npm run build
```

---

## API Documentation

Interactive Swagger UI is served at `/docs` on the running FastAPI backend.

| Method / Protocol | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Root service metadata |
| `GET` | `/api/v1/health` | Health status, environment, NumPy version, defaults |
| `GET` | `/api/v1/scenarios` | List all 3 synthetic educational 5-zone scenarios |
| `GET` | `/api/v1/scenarios/{scenario_id}` | Detailed parameters for one scenario |
| `POST` | `/api/v1/scenarios/validate` | Validate a custom 5-zone farm configuration |
| `POST` | `/api/v1/simulate/bfo` | Run full BFO optimization synchronously |
| `POST` | `/api/v1/simulate/ga` | Run full GA optimization synchronously |
| `POST` | `/api/v1/compare/single` | Paired single-seed BFO vs. GA comparison |
| `POST` | `/api/v1/compare/batch` | Multi-seed statistical benchmark (default 20 seeds) |
| `WS` | `/ws/simulate` | Interactive streaming (`INIT`, `PLAY`, `PAUSE`, `STEP`, `RESET`, `UPDATE_SPEED`, `PING`, `DISCONNECT`) |

---

## Deployment Architecture (GitHub + Render + Vercel)

- **Source Control:** GitHub monorepo (`frontend/` and `backend/`)
- **Backend Hosting:** Render Python Web Service (`rootDir: backend`, `render.yaml`) serving HTTPS REST + WSS WebSockets
- **Frontend Hosting:** Vercel static Vite deployment (`rootDir: frontend`, `frontend/vercel.json` SPA rewrites)

See [DEPLOYMENT.md](./DEPLOYMENT.md) for complete step-by-step deployment, environment variable, CORS, and post-deployment smoke test instructions.
