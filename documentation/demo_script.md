# Smart Canteen Food Waste Planner (ML-05)
## 3–5 Minute Live Mentor Demonstration Script

**Duration:** ~4 minutes | **Target Audience:** Cybernaut ML-05 Mentor

---

### 0:00 – 0:45 | Problem & Dashboard Overview
- Open the **Dashboard** (`/`).
- Point out the 6 live KPI cards (Total Food Items, Units Prepared, Units Sold, Leftover Units, Food Waste Cost, Est. Lost-Sales Cost) computed directly from the database.
- Highlight the **Prepared vs. Sold & Leftover** trend chart and **Stock-Out Alerts** panel.

### 0:45 – 1:30 | Data Integrity, Reconciliation & Provenance (CP-1 & CP-2)
- Navigate to **Daily Records** (`/daily-records`) and **Inventory & EDA** (`/inventory`).
- Show **FR-01**: `Prepared = Sold + Leftover` (and `Other Disposal` where documented), with any mismatch flagged rather than silently edited.
- Show **CP-2**: Explicit separation of `synthetic` (54 days) vs. `observed_spot` (2 days) records, plus the manual closure day (`2026-11-08`, NFR-03) and surprising demand day (`2026-11-18`).

### 1:30 – 2:30 | ML Forecasting, Stock-Out Censoring & AT-01 (CP-3)
- Navigate to **Model Performance** (`/model-performance`).
- Show the chronological Train / Validation / Holdout split, the 3 baselines vs. `RandomForest` / `HistGradientBoosting` comparison table, and per-item holdout MAE/RMSE/WAPE.
- Navigate to **Demand Forecast** (`/forecast`) to demonstrate **AT-01**:
  - Point to **Chicken Biryani (`ITEM-004`)**, which shows a **Stock-Out Censoring Alert** because it sold out early on peak days.
  - Explain that censored rows were excluded from target fitting so the model does not assume observed sales equal unconstrained demand, and show the 80% empirical conformal prediction interval `[lower, upper]`.

### 2:30 – 3:15 | Event Cancellation Response — AT-02
- Navigate to **Event Calendar** (`/events`) and locate **Annual Cultural Fest Day 1** (`Planned`, `+32%`).
- Click **Cancel Event**.
- Return to **Preparation Planner** (`/planner`) for `2026-12-09` and click **Generate Recommendations**.
- Show that the forecast and Newsvendor-recommended preparation quantities immediately adjust downward in response to the cancelled event feature.

### 3:15 – 4:15 | Shortage Penalty Sensitivity & 3-Policy Simulator — AT-03 (CP-4 & CP-5)
- Navigate to **Cost Simulator** (`/simulator`).
- Compare **Conservative**, **Balanced**, and **High-Demand** policies side by side.
- Move the **Shortage Penalty (₹/unit)** slider from `₹10` to `₹75` live in front of the mentor.
- Show the immediate recalculation of optimal units prepared, wastage cost, lost-sales cost, and total expected cost.
- Return to **Preparation Planner** (`/planner`), click **Override** on an item, enter a manager reason, and save—demonstrating human-in-the-loop auditability (FR-05).

### 4:15 – 4:30 | Reports & Wrap-Up
- Open **Analytics & Reports** (`/reports`), select a report, and export CSV/PDF to conclude.
