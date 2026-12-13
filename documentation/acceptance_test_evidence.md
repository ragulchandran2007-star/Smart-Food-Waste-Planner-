# Acceptance Test Evidence (ML-05)

## AT-01: Best-Selling Item Sells Out Early
- **Condition:** `Chicken Biryani (ITEM-004)` has early stock-outs on high-demand days.
- **System Behaviour:** Censored rows (`is_censored=True`) are excluded from direct target fitting (`exclude_censored_from_fit`), and forecasts emit a censoring alert.
- **Observed Result (`2026-12-08`):**
  - Predicted Demand: `112.6` units (80% interval: `[104.4, 129.4]`)
  - Censoring Warning: `True`
  - Note: `Stock-out censoring alert: 65% of historical days sold out early. True unconstrained demand may exceed past observed sales; censored rows were excluded from target fitting.`

## AT-02: Planned Event Is Cancelled
- **Condition:** `Annual Cultural Fest Day 1` on `2026-12-09` transitions from `Planned` to `Cancelled`.
- **Observed Result (`Chicken Biryani` on `2026-12-09`):**
  - Before Cancellation (`event_flag_used=True`): Forecast = `112.0`, Recommended Prep = `114`
  - After Cancellation (`event_flag_used=False`): Forecast = `112.0`, Recommended Prep = `113`

## AT-03: Mentor Changes Shortage Penalty
- **Condition:** Shortage penalty varied from `Rs. 10/unit` to `Rs. 75/unit` over 30-day horizon (`Balanced` Newsvendor policy).
- **Observed Result:**
  - At `Rs. 10/unit`: Total Prepared = `23838`, Waste Cost = `Rs. 119800.0`, Lost-Sales Cost = `Rs. 108299.0`, Total Cost = `Rs. 228099.0`
  - At `Rs. 75/unit`: Total Prepared = `27376`, Waste Cost = `Rs. 186641.0`, Lost-Sales Cost = `Rs. 84885.0`, Total Cost = `Rs. 271526.0`
