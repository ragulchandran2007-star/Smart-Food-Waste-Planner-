# Smart Canteen Food Waste Planner

A full-stack demand forecasting and kitchen preparation planning web application that helps campus canteens decide how much of each menu item to prepare—reducing food waste without causing frequent stock-outs.

---

## Key Features

- **Preparation Sheet**: Daily cooking recommendations with low–high demand ranges, shelf-life safety caps, batch-preparation suggestions, one-tap **Accept** persistence, and plain-English explanations.
- **Kitchen Overview**: Real-time KPIs for units prepared, sold, leftover, food waste cost, and estimated lost-sales cost across selectable date ranges.
- **Food Inventory & Daily Sales Log**: Menu item management, daily prepared/sold/leftover logging (`Prepared = Sold + Leftover + Other Disposal`), CSV import with preview & duplicate skipping, and CSV export.
- **Local ML Demand Forecasting**: Compares baselines (historical average, rolling average, day-of-week) and tree models (Random Forest, HistGradientBoosting) with sell-out adjustment and prediction ranges—100% local, no paid external AI APIs.
- **Policy Simulator (in Settings)**: Compares **Conservative (Less Waste)**, **Balanced (Best Overall Cost)**, and **High-Demand (Fewer Stock-Outs)** policies under configurable shortage penalties and disposal costs.
- **Events & Holidays Calendar**: Track campus events, exam days, holidays, and closure days so forecasts adjust automatically.
- **Forecast Accuracy & Data Health**: Dish-by-dish error metrics, day-of-week baseline comparison, record balance checks, and optional technical details.
- **Waste & Sales Reports**: Daily, weekly, monthly, wastage, lost-sales, override, and simulation reports exportable to **CSV** and **PDF**.
- **Multi-Tenant Accounts & Security**: Separate isolated workspace (`organization_id`) per email signup, **Password**, **Email OTP** (EmailJS / SMTP), and **Google Sign-In**, plus **Account Settings** (Log Out & Delete Account), rate limiting, and `HttpOnly` refresh cookies.

---

## Architecture

```mermaid
flowchart LR
  UI["React 18 + TypeScript + Vite SPA<br/>(Tailwind CSS, Recharts, Dark/Light Mode)"] -->|"/api/v1/* (JWT + HttpOnly Refresh)"| API["FastAPI + Uvicorn + GZip<br/>(Auth, Multi-Tenancy, Rate Limit, /health, /ready)"]
  API --> ML["scikit-learn & SciPy Engine<br/>(Sell-Out Adjustment, Cost-Balanced Optimizer)"]
  API --> DB[("PostgreSQL / MySQL 8 / SQLite<br/>(SQLAlchemy + Alembic Migrations)")]
  ML -->|"Joblib"| ART["Per-Organization Model Artifacts"]
```

---

## Tech Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide React
- **Backend**: Python, FastAPI, Pydantic, SQLAlchemy, Alembic, ReportLab
- **Machine Learning**: pandas, NumPy, scikit-learn, SciPy, Joblib
- **Database**: SQLite (local development default), PostgreSQL (`psycopg[binary]`), MySQL 8 (`PyMySQL`)
- **Testing**: Pytest, Hypothesis, Vitest, React Testing Library

---

## Quick Start

### 1. Docker (App + PostgreSQL)
```bash
docker compose up --build
```
Open `http://localhost:8000`.

### 2. Local Development

**Backend**
```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
uvicorn backend.app.main:app --reload --port 8000
```

**Create First Manager Account (Optional CLI)**
```powershell
.\.venv\Scripts\python.exe -m scripts.create_admin --email manager@campus.edu --name "Canteen Manager" --password "StrongPassword123"
```

**Frontend (in a second terminal)**
```powershell
cd frontend
npm ci
npm run dev
```
Open `http://localhost:5173`.

---

## Environment Variables (`.env.example`)

| Variable | Description |
|---|---|
| `APP_ENV` | `development` or `production` |
| `DEMO_MODE` | `true` for local demo seeding; must be `false` in production |
| `DATABASE_URL` | `sqlite:///./smart_canteen.db` (dev) or `postgresql+psycopg://...` / `mysql+pymysql://...` |
| `JWT_SECRET_KEY` | Strong 32+ character secret required in production |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins |
| `GOOGLE_CLIENT_ID` | Google OAuth 2.0 Web Client ID (optional) |
| `EMAILJS_*` / `SMTP_*` | Email OTP delivery credentials |

---

## Automated Tests & Build

```powershell
# Backend test suite (49 tests)
.\.venv\Scripts\python.exe -m pytest -v backend\tests

# Frontend unit tests & production build
cd frontend
npm test
npm run build
```

---

## Known Limitations

- Sample datasets use `data_source='synthetic'` and observed spot counts use `data_source='observed_spot'`, clearly labelled in the UI. Live multi-week canteen sales history improves forecast calibration.
- Shelf-life caps and batch-preparation suggestions are planning aids based on configured item shelf-life hours and do not replace local food-safety regulations or kitchen inspections.
