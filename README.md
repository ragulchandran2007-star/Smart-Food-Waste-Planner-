# Smart Canteen Food Waste Planner (ML-05)

![CI](https://github.com/example/smart-canteen-ml05/actions/workflows/ci.yml/badge.svg)

**Project Code:** ML-05 | **Focus:** Demand Forecasting + Decision Analytics | **Duration:** 4 Weeks

An intelligent campus canteen decision-support application that forecasts item-level meal demand, accounts for stock-out censoring via iterative EM imputation, recommends optimal preparation quantities via an empirical Newsvendor engine, and simulates three preparation policies under explicit waste and shortage penalty assumptions.

---

## Architecture

```mermaid
flowchart LR
  UI["React 18 + TypeScript + Vite SPA<br/>(Prep Sheet, What-If, Forecast, EDA)"] -->|"/api/v1/* (JWT + JSON)"| API["FastAPI + Gunicorn/Uvicorn<br/>(Auth, Rate Limit, Cache, /ready)"]
  API --> ML["Scikit-learn & SciPy Engine<br/>(EM Censoring, Rolling-Origin CV, Conformal Newsvendor)"]
  API --> DB[("PostgreSQL / MySQL 8 / SQLite<br/>(Alembic Migrations + 14 Tables)")]
  ML -->|"Joblib"| ART["Persisted Model Bundles"]
```

---

## Quick Start

### 1. One-Command Docker Run (App + Postgres)
```bash
docker compose up --build
```
Open `http://localhost:8000`.

### 2. Local Development Run
```powershell
# Backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
uvicorn backend.app.main:app --reload --port 8000

# Frontend (in a second terminal)
cd frontend
npm ci
npm run dev
```
Open `http://localhost:5173`. Demo credentials (seeded from `.env`):
- **Manager:** `manager` / `canteen-manager-demo` (full read/write, override, retrain, import)
- **Viewer:** `viewer` / `canteen-viewer-demo` (read-only)

### 3. Automated Tests & Verification
```powershell
# Backend tests + >=85% coverage gate (Pytest + Hypothesis)
.\.venv\Scripts\python.exe -m pytest -v --cov=backend/app --cov-fail-under=85 backend\tests

# Frontend unit/component tests & production build
cd frontend; npm test; npm run build

# Lint & Production Smoke Test
.\.venv\Scripts\ruff.exe check backend scripts --select E9,F63,F7,F82
.\.venv\Scripts\python.exe -m scripts.smoke_test http://127.0.0.1:8000
```

## Environment Variables (`.env.example`)
- `DATABASE_URL`: `sqlite:///./smart_canteen.db` (dev) or `postgresql+psycopg://...` / `mysql+pymysql://...`
- `JWT_SECRET_KEY`: HMAC secret for JWT auth
- `DEMO_MANAGER_USER` / `DEMO_MANAGER_PASSWORD` / `DEMO_VIEWER_USER` / `DEMO_VIEWER_PASSWORD`
- `CORS_ORIGINS`: Allowed frontend origins

## Known Limitations
- Primary dataset consists of 54 days of seeded synthetic demand (`data_source='synthetic'`) plus 2 days of observed spot counts (`data_source='observed_spot'`), clearly labelled throughout the UI.
- With ~4–5 calibration samples per item in the validation window, empirical 80% conformal interval coverage on the holdout split was `68.75%` for the selected baseline; multi-month live POS logs will tighten calibration.
- No automated food-safety judgments are made (`NFR-01` enforces static shelf-life caps only).
