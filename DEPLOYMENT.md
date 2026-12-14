# AgriOptima AI — Deployment Guide

This guide covers end-to-end production deployment of the **AgriOptima AI** monorepo using **GitHub**, **Render** (FastAPI + WebSocket backend), and **Vercel** (React + Vite frontend).

---

## 1. GitHub Repository Setup

1. Create a new repository on GitHub (e.g., `agrioptima-ai`) without initializing a README/license.
2. Verify local Git status and commit history in `d:\AgriOptimaAI`:
   ```powershell
   git status
   git log --oneline -n 5
   ```
3. Add your GitHub remote and push `main`:
   ```powershell
   git remote add origin https://github.com/<your-username>/<your-repo>.git
   git push -u origin main
   ```
   > **Security check:** `.gitignore` excludes `backend/.venv/`, `frontend/node_modules/`, `frontend/dist/`, `.env`, `.env.*` (while keeping `!.env.example`), `__pycache__/`, and `.vercel/`. Never commit `.env` files or credentials.

---

## 2. Render Backend Service Creation

You can deploy via the included root [render.yaml](./render.yaml) Blueprint or manually in the Render Dashboard:

- **Service Type:** Web Service (`Python 3`)
- **Repository:** Your connected GitHub repository
- **Root Directory:** `backend`
- **Build Command:**
  ```bash
  pip install -r requirements.txt
  ```
- **Start Command:**
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port $PORT --ws-ping-interval 20 --ws-ping-timeout 20
  ```
- **Health Check Path:**
  ```text
  /api/v1/health
  ```

### Render Environment Variables

| Key | Value | Notes |
| :--- | :--- | :--- |
| `PYTHON_VERSION` | `3.12.3` | Matches tested runtime |
| `AGRIOPTIMA_ENVIRONMENT` | `production` | Rejects wildcard `*` CORS origins |
| `FRONTEND_ORIGINS` | `https://<your-vercel-domain>.vercel.app` | Set after Vercel URL is created (comma-separated if multiple) |
| `AGRIOPTIMA_WS_HEARTBEAT_SECONDS` | `25` | Idle WebSocket keepalive interval |

Confirm the deployed backend URL (e.g., `https://agrioptima-ai-backend.onrender.com`) responds `200 OK` on `GET /api/v1/health` before configuring the frontend.

---

## 3. Vercel Frontend Project Creation

1. In the Vercel Dashboard, click **Add New Project** and import your GitHub repository.
2. Configure Project Settings:
   - **Framework Preset:** `Vite`
   - **Root Directory:** `frontend`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. [frontend/vercel.json](./frontend/vercel.json) provides SPA fallback rewrites so direct navigation to `/bfo`, `/ga`, `/comparison`, `/overview`, and `/about` routes cleanly to `/index.html`.

### Vercel Environment Variables

Set these in **Vercel Project Settings -> Environment Variables** (Production & Preview):

| Key | Format | Example |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | `https://<render-host>` | `https://agrioptima-ai-backend.onrender.com` |
| `VITE_WS_BASE_URL` | `wss://<render-host>` | `wss://agrioptima-ai-backend.onrender.com` |

> **Important:** Do not include trailing slashes and do not store secrets in `VITE_*` variables (they are bundled into browser JavaScript).

---

## 4. Production CORS & URL Integration

1. After Vercel deploys and assigns your production domain (e.g., `https://agrioptima-ai.vercel.app`), update **`FRONTEND_ORIGINS`** on Render to include that exact `https://` origin (plus any custom domain, comma-separated, no trailing slash).
2. Trigger a Render redeploy (or save env vars so Render restarts) so FastAPI's `CORSMiddleware` allows requests from your Vercel origin.
3. If you change the Render backend domain later, redeploy Vercel so `VITE_API_BASE_URL` and `VITE_WS_BASE_URL` are baked into the static bundle.

---

## 5. Post-Deployment Smoke Test Checklist

1. **Backend REST:**
   - `GET https://<render-host>/api/v1/health` returns `{"status": "ok", "environment": "production", ...}`
   - `GET https://<render-host>/api/v1/scenarios` returns 3 scenarios
   - `POST https://<render-host>/api/v1/simulate/bfo`, `/simulate/ga`, `/compare/single` return `200 OK`
2. **Backend WebSocket (`WSS`):**
   - Connect to `wss://<render-host>/ws/simulate`, send `INIT`, `STEP`, `PLAY`, `PAUSE`, `RESET`, `PING` -> verify `pong` and live frames stream over TLS (`wss://`).
3. **Frontend Routes & Features:**
   - Directly visit `/bfo`, `/ga`, `/comparison`, `/overview`, `/about` (refresh browser on each route to confirm Vercel SPA rewrites).
   - Verify TopBar shows `API Connected` and `WS: connected`.
   - Test BFO live simulation, GA live simulation, Comparison Mode A (single), Mode B (small smoke benchmark, e.g., 3 seeds / 100 FEs + CSV export), Mode C (Live Dual Arena), mobile drawer navigation (`390x844`), and zero browser console errors.
