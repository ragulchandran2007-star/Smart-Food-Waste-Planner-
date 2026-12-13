# Experiment Journal & Mentor Checkpoint Log (ML-05)

## Checkpoint Readiness Summary
| Checkpoint | Requirement | Implementation & Evidence |
|---|---|---|
| **CP-1** | Verify inventory reconciliation and identify censored days | `compute_reconciliation()` enforces `prepared = sold + leftover + other_disposal`; `detect_stock_out_censoring()` flags stock-outs (`units_sold >= units_prepared` with `leftover == 0` or `stock_out_flag=True`). |
| **CP-2** | Approve event calendar and prohibit fabricated observed sales | `data_source` column explicitly tags `synthetic` (54 days) vs. `observed_spot` (2 days). Event calendar tracks `Planned`, `Cancelled`, `Completed`, `Closure`. |
| **CP-3** | Check baseline, forecast intervals and by-item errors | `ModelPerformancePage` displays `HistoricalMeanBaseline`, `Rolling7Baseline`, `SeasonalDOWBaseline` vs. `RandomForest` & `HistGradientBoosting`, 80% conformal intervals, and per-item holdout MAE/RMSE/WAPE. |
| **CP-4** | Defend waste-vs-stock-out penalty choices | `CostAssumption` & `CostSimulatorPage` declare explicit unit prep cost, disposal cost (₹3/unit), unit margin, and shortage penalty (default ₹25/unit). |
| **CP-5** | Vary perishability or penalty during live demonstration | Interactive shortage penalty slider in Cost Simulator & Preparation Planner + editable item perishability/shelf-life in Food Items. |

## Experiment Log
1. **Exp-01 (Dataset & Provenance):** Generated 54 days of transparent synthetic demand (`2026-10-12` to `2026-12-04`) + 2 days of observed spot counts (`2026-12-05` to `2026-12-06`) across 8 menu items. Documented closure day `2026-11-08` (NFR-03), spill disposal `2026-11-22`, and surprising demand day `2026-11-18`.
2. **Exp-02 (Censoring Strategy):** Compared naive fit (including censored stock-outs) vs. `exclude_censored_from_fit` (excluding stock-out rows from direct target fitting while using +10% right-tail lag adjustment). Selected `exclude_censored_from_fit` to prevent systematic downward bias on best-selling items like Chicken Biryani (`ITEM-004`).
3. **Exp-03 (Model Selection):** Evaluated 5 candidates on chronological Validation split (never Holdout). Selected the lowest-MAE candidate and evaluated strictly once on unseen Holdout dates with 80% empirical residual conformal intervals.
4. **Exp-04 (Newsvendor Policy Calibration):** Calibrated Conservative (50% SL cap), Balanced (Newsvendor critical ratio `Cu / (Cu + Co)`), and High-Demand (90% SL floor), bounded by NFR-01 shelf-life safety caps for High-perishability items (`<= 4h`).
