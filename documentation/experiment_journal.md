# Experiment Journal & Mentor Checkpoint Log (ML-05)

## Checkpoint Readiness Summary
| Checkpoint | Requirement | Implementation & Evidence |
|---|---|---|
| **CP-1** | Verify inventory reconciliation and identify censored days | `compute_reconciliation()` enforces `prepared = sold + leftover + other_disposal`; `detect_stock_out_censoring()` flags stock-outs (`units_sold >= units_prepared` with `leftover == 0` or `stock_out_flag=True`). |
| **CP-2** | Approve event calendar and prohibit fabricated observed sales | `data_source` column explicitly tags `synthetic` (54 days) vs. `observed_spot` (2 days). Event calendar tracks `Planned`, `Cancelled`, `Completed`, `Closure`, and `affected_meal_slots`. |
| **CP-3** | Check baseline, forecast intervals and by-item errors | `ModelPerformancePage` & `model_results_table.csv` show 3 baselines vs. `RandomForest` & `HistGradientBoosting`, 4-fold rolling-origin CV, split-conformal intervals, and per-item holdout MAE/RMSE/WAPE. |
| **CP-4** | Defend waste-vs-stock-out penalty choices | `CostAssumption` & `CostSimulatorPage` declare explicit unit prep cost, disposal cost (₹3/unit), unit margin, shortage penalty (default ₹25/unit), and like-for-like sensitivity (`0..100`). |
| **CP-5** | Vary perishability or penalty during live demonstration | Interactive shortage penalty slider in Cost Simulator & Preparation Planner + editable item perishability/shelf-life in Food Items. |

## Experiment Log
1. **Exp-01 (Baseline Audit — Phase 0):** Original dataset had `57.05%` censored rows (`251/440`), leaving only `118` training rows. `SeasonalDOWBaseline` (`5.039`) beat `RandomForest` (`5.595`). `AT-02` had `112.0 -> 112.0` forecast before/after event cancellation.
2. **Exp-02 (Seeded Synthetic Data & 3-Strategy Censoring Comparison — Phase 1.1, seed=`20261012`):**
   - Regenerated 54 synthetic days (`432` rows, `89/424 = 21.0%` non-closure censored; `ITEM-004` Chicken Biryani `44%` censored) with hidden ground truth in `data/synthetic/_ground_truth_demand.csv`.
   - Evaluated against hidden `true_demand` (`reports/results/censoring_strategy_comparison.csv`):
     - `naive`: `holdout_true_mae = 19.849`, `holdout_true_bias = -2.598`
     - `exclude_censored`: `holdout_true_mae = 19.989`, `holdout_true_bias = -3.116`, `censored_mae_vs_true = 28.797`
     - `em_censored_imputation`: **`holdout_true_mae = 18.565`**, **`holdout_true_bias = +0.861`**, `censored_mae_vs_true = 11.564`
   - Selected `em_censored_imputation` (iterative truncated-normal EM imputation via inverse Mills ratio) because it eliminates downward bias and achieves the lowest holdout error against true demand.
3. **Exp-03 (Event Modeling, Split-Conformal Intervals & Rolling-Origin CV — Phase 1.2–1.4):**
   - Added `event_impact_pct`, `days_to_event`, and `affected_meal_slots` across all candidates.
   - 4-fold rolling-origin CV MAE (mean ± std): `SeasonalDOWBaseline` `10.180 ± 0.963`, `RandomForest` `13.921 ± 3.402`, `HistGradientBoosting` `15.028 ± 3.455`, `HistoricalMeanBaseline` `18.206 ± 2.794`, `Rolling7Baseline` `20.089 ± 3.201`.
   - Holdout MAE (scored once): `RandomForest` `9.572` (bias `+0.469`), `SeasonalDOWBaseline` `9.628` (selected on Validation MAE, empirical coverage `68.75%`). Refitted selected model on `Train + Validation` for production serving.
4. **Exp-04 (Empirical Newsvendor & NFR-01 — Phase 1.3, 1.5, 1.6):**
   - Replaced Gaussian normality assumption with empirical split-conformal residual integration; verified `< 2%` difference against 10,000-draw Monte Carlo simulation.
   - Centralized NFR-01 shelf-life caps and two-batch preparation suggestions in `backend/app/ml/food_safety.py`.
