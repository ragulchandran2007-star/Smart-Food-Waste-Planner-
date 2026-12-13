# Smart Canteen Food Waste Planner (ML-05)

**Project Code:** ML-05 | **Focus:** Demand Forecasting + Decision Analytics | **Duration:** 4 Weeks

An intelligent campus canteen decision-support application that forecasts item-level meal demand, accounts for stock-out censoring, recommends optimal preparation quantities via a Newsvendor cost engine, and simulates three preparation policies under explicit waste and shortage penalty assumptions.

## Key Capabilities
- **Inventory Reconciliation (FR-01):** Validates `Prepared = Sold + Leftover` (or `Sold + Leftover + Other Disposal`), flagging mismatches without silently altering raw records.
- **Data Quality & Provenance (CP-2):** Explicitly separates transparent synthetic demand (54 days) from observed spot-count records (2 days) and supports manual closure day tagging (NFR-03).
- **Local ML Demand Forecasting (FR-02):** Compares 3 baselines (`HistoricalMeanBaseline`, `Rolling7Baseline`, `SeasonalDOWBaseline`) against `RandomForest` and `HistGradientBoosting` using chronological Train/Validation/Holdout splits with zero target leakage.
- **Stock-Out Censoring & Uncertainty (FR-03, FR-05):** Identifies early stock-outs as right-censored demand, excludes censored rows from direct target fitting, emits censoring alerts, and computes 80% empirical residual conformal prediction intervals.
- **Newsvendor Preparation Planner & Manager Override (FR-05, NFR-01):** Recommends whole-number prep quantities bounded by capacity and perishability/shelf-life constraints, while recording manager overrides with reasons and timestamps.
- **Three-Policy Cost Simulator (FR-04, AT-03):** Compares Conservative, Balanced, and High-Demand policies with live shortage penalty sensitivity.
- **12 Reports & Exports:** CSV and PDF report generation for daily/weekly/monthly sales, wastage, lost sales, model comparison, overrides, and data quality.

## Project Structure
```
smart-canteen-food-waste-planner/
├── frontend/               # React + TypeScript + Vite + Tailwind CSS + Recharts
├── backend/                # FastAPI + SQLAlchemy + Scikit-learn + SciPy + ReportLab
│   ├── app/
│   │   ├── api/            # REST API routers
│   │   ├── core/           # Environment & settings
│   │   ├── database/       # SQLAlchemy session & seed pipeline
│   │   ├── ml/             # Forecaster & Newsvendor decision engine
│   │   ├── analytics/      # Cost simulator & EDA service
│   │   ├── models/         # Normalized ORM models (MySQL 8 & SQLite)
│   │   ├── schemas/        # Pydantic validation schemas
│   │   └── services/       # Reconciliation & CSV/PDF services
│   └── tests/              # Pytest API & ML acceptance tests
├── data/                   # Raw spot counts, synthetic demand & manifest
├── models/                 # Persisted Joblib model bundles
├── reports/                # Generated EDA figures & results
├── documentation/          # SRS.pdf, final_report.pdf, demo script & evidence
├── scripts/                # Verification & artifact generation scripts
├── .env.example
├── requirements.txt
└── environment.yml
```

## Local Setup & Execution

### 1. Backend (Python)
```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn backend.app.main:app --reload --port 8000
```
*(For MySQL 8, update `DATABASE_URL` in `.env` to `mysql+pymysql://<user>:<password>@localhost:3306/smart_canteen`.)*

### 2. Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 3. Run Automated Tests
```powershell
# Backend API, ML & Acceptance Tests (AT-01, AT-02, AT-03)
.\.venv\Scripts\pytest.exe -v backend\tests

# Frontend build check
cd frontend
npm run build
```
