# Acceptance Test Evidence (ML-05)

## AT-01: Best-Selling Item Sells Out Early
- **Condition:** `Chicken Biryani (ITEM-004)` has early stock-outs on high-demand days.
- **System Behaviour:** Censored rows (`is_censored=True`) are excluded from direct target fitting (`em_censored_imputation`), and forecasts emit a censoring alert.
- **Observed Result (`2026-12-08`):**
  - Predicted Demand: `137.1` units (80% interval: `[126.2, 156.3]`)
  - Censoring Warning: `True`
  - Note: `Stock-out censoring alert: 44% of historical days sold out early. Using em_censored_imputation so true demand is not underestimated.`

## AT-02: Planned Event Is Cancelled
- **Condition:** `Annual Cultural Fest Day 1` on `2026-12-09` transitions from `Planned` to `Cancelled`.
- **Observed Result (`Chicken Biryani` on `2026-12-09`):**
  - Before Cancellation (`event_flag_used=True`): Forecast = `173.9`, Recommended Prep = `174`
  - After Cancellation (`event_flag_used=False`): Forecast = `133.7`, Recommended Prep = `135`

## AT-03: Mentor Changes Shortage Penalty
- **Condition:** Decision shortage penalty varied from `Rs. 10/unit` to `Rs. 80/unit` over 30-day horizon (`Balanced` Newsvendor policy), evaluated like-for-like under `Rs. 25/unit` evaluation penalty.
- **Observed Result:**
  - At `Rs. 10/unit`: Total Prepared = `23577`, Waste Cost = `Rs. 114254.0`, Lost-Sales Cost = `Rs. 122590.0`, Total Cost = `Rs. 236844.0`
  - At `Rs. 80/unit`: Total Prepared = `26999`, Waste Cost = `Rs. 180453.0`, Lost-Sales Cost = `Rs. 41080.0`, Total Cost = `Rs. 221533.0`
