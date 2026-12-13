# QA Baseline Report (Phase 0)

**Date:** 2026-12-13  
**Baseline Commit:** `53f1500`  
**Audit Rule:** No feature changes made during Phase 0.

---

## 1. Automated Test & Build Results

| Check | Command | Result | Details |
|---|---|---|---|
| Backend Tests | `.\.venv\Scripts\python.exe -m pytest -v backend\tests` | **7 passed** (14.50s) | 1 external warning (`starlette.testclient` httpx deprecation) |
| Frontend Unit Tests | `cd frontend; npm test` | **1 passed** (3.70s) | Placeholder test in `src/App.test.ts` |
| Frontend Build | `cd frontend; npm run build` | **0 errors** (15.12s) | `dist/assets/index-CwTD1K_Q.js` = `697.50 kB` (`188.03 kB` gzip) — single-chunk warning (>500 kB) |

---

## 2. Live API Endpoint Audit (All 11 Pages + Health)

| Endpoint | HTTP Status | Response Bytes |
|---|---|---|
| `GET /health` | `200` | 61 |
| `GET /api/v1/dashboard/summary?range_key=30d` | `200` | 9032 |
| `GET /api/v1/food-items` | `200` | 2893 |
| `GET /api/v1/daily-records?page=1&page_size=20` | `200` | 10041 |
| `GET /api/v1/reports/eda` | `200` | 4866 |
| `GET /api/v1/ml/forecasts?target_date=2026-12-08` | `200` | 4595 |
| `GET /api/v1/planner/plans?plan_date=2026-12-09` | `200` | 6529 |
| `GET /api/v1/simulator/history` | `200` | 2453 |
| `GET /api/v1/reports/generate?report_type=wastage&export_format=json` | `200` | 566 |
| `GET /api/v1/ml/models/active` | `200` | 4910 |
| `GET /api/v1/events` | `200` | 2865 |
| `GET /api/v1/planner/assumptions` | `200` | 292 |

---

## 3. Baseline ML & Data Metrics (Observed)

- **Total Records:** `448` (56 days × 8 items)
- **Censored Stock-Out Rows:** `251` (`57.05%` of non-closure rows — **too high; biases demand downward when dropped**)
- **Active Model:** `RandomForest` (`v20261208_140511`)
- **Split Sizes:** Train=`118`, Val=`30`, Holdout=`41` (only 118 uncensored training rows)
- **Holdout Results (`reports/results/model_results_table.csv`):**
  - `HistoricalMeanBaseline`: MAE=`20.569`, RMSE=`23.362`, WAPE=`25.19%`, Bias=`2.911`
  - `Rolling7Baseline`: MAE=`21.386`, RMSE=`28.057`, WAPE=`26.19%`, Bias=`13.934`
  - `SeasonalDOWBaseline`: MAE=`5.039`, RMSE=`6.400`, WAPE=`6.17%`, Bias=`1.657`
  - `RandomForest` (Selected): MAE=`5.595`, RMSE=`7.008`, WAPE=`6.85%`, Bias=`-0.711`, Coverage=`78.05%`
  - `HistGradientBoosting`: MAE=`8.564`, RMSE=`11.817`, WAPE=`10.49%`, Bias=`-4.724`
- **AT-02 Baseline Defect:** On `2026-12-09`, `Chicken Biryani` forecast is `112.0` both before and after event cancellation (`Recommended Prep: 114 -> 113`).
- **AT-03 Baseline Defect:** `acceptance_test_evidence.md` compares total cost at `Rs. 10` (`Rs. 228,099`) vs `Rs. 75` (`Rs. 271,526`) using different penalty matrices rather than like-for-like evaluation.
