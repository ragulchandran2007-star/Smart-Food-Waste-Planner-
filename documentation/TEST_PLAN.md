# Test Plan & Requirement-to-Test Traceability Matrix (ML-05)

## 1. Traceability Matrix

| SRS ID | Requirement Summary | Automated Test ID / Module | Evidence Artifact |
|---|---|---|---|
| **FR-01** | Check `prepared = sold + leftover` (+ `other_disposal`) | `test_reconciliation_and_csv_import_export`, `test_reconciliation_and_censoring_unit_cases` | [reconciled_daily_ledger.csv](file:///d:/Smart%20Canteen%20Food%20Waste%20Planner/backend/tests/test_api_and_ml.py) |
| **FR-02** | Seasonal/rolling baseline & candidate ML models | `test_censoring_comparison_and_at01_em_higher_than_naive`, `test_no_future_leakage_and_regression_gate` | [model_results_table.csv](file:///d:/Smart%20Canteen%20Food%20Waste%20Planner/reports/results/model_results_table.csv) |
| **FR-03** | Safe quantity rules & stock-out censoring | `test_censoring_comparison_and_at01_em_higher_than_naive`, `test_reconciliation_and_censoring_unit_cases` | [censoring_strategy_comparison.csv](file:///d:/Smart%20Canteen%20Food%20Waste%20Planner/reports/results/censoring_strategy_comparison.csv) |
| **FR-04** | Simulate waste & lost-sales cost under 3 policies | `test_at03_shortage_penalty_monotonic_and_override`, `test_newsvendor_matches_monte_carlo_within_2_pct` | [acceptance_test_evidence.md](file:///d:/Smart%20Canteen%20Food%20Waste%20Planner/documentation/acceptance_test_evidence.md) |
| **FR-05** | Per-item uncertainty & manager override | `test_at03_shortage_penalty_monotonic_and_override`, `App.test.tsx` (`UncertaintyBar`, `ExplainDrawer`) | [final_report.pdf](file:///d:/Smart%20Canteen%20Food%20Waste%20Planner/documentation/final_report.pdf) |
| **NFR-01** | Never optimize costs ignoring food-safety/shelf-life | `test_food_safety_nfr01_constraints`, `test_newsvendor_properties_hypothesis` | [food_safety.py](file:///d:/Smart%20Canteen%20Food%20Waste%20Planner/backend/app/ml/food_safety.py) |
| **NFR-02** | Declare costs, assumptions, horizon & data source | `AssumptionsBadge` RTL test, `test_eda_and_pdf_reports` | [cost_assumption_sheet.csv](file:///d:/Smart%20Canteen%20Food%20Waste%20Planner/reports/results/cost_assumption_sheet.csv) |
| **NFR-03** | Manual correction of unusual closure days | `test_reconciliation_and_censoring_unit_cases`, `DailyRecordsPage` closure toggle | [data_source_manifest.json](file:///d:/Smart%20Canteen%20Food%20Waste%20Planner/data/manifests/data_source_manifest.json) |
| **AT-01** | Best-selling item sells out early | `test_censoring_comparison_and_at01_em_higher_than_naive` | [acceptance_test_evidence.md](file:///d:/Smart%20Canteen%20Food%20Waste%20Planner/documentation/acceptance_test_evidence.md) |
| **AT-02** | Planned event cancelled | `test_at02_event_cancellation_directional_and_selective` | [acceptance_test_evidence.md](file:///d:/Smart%20Canteen%20Food%20Waste%20Planner/documentation/acceptance_test_evidence.md) |
| **AT-03** | Mentor changes shortage penalty | `test_at03_shortage_penalty_monotonic_and_override` | [acceptance_test_evidence.md](file:///d:/Smart%20Canteen%20Food%20Waste%20Planner/documentation/acceptance_test_evidence.md) |
| **CP-1..5** | Mentor checkpoints (Reconciliation, Provenance, Errors, Penalty, Live variation) | `test_api_and_ml.py`, `test_ml_and_properties.py`, `demo_script.md` | [experiment_journal.md](file:///d:/Smart%20Canteen%20Food%20Waste%20Planner/documentation/experiment_journal.md) |
