# Surprising Demand Day Analysis (SRS Section 08)

- **Date:** `2026-11-18` (Wednesday)
- **Event / Context:** Unscheduled heavy afternoon rain combined with an unannounced student club showcase near the main canteen courtyard.
- **Data Provenance:** Synthetic scenario (`data_source='synthetic'`) modeled to satisfy SRS Section 08 ("observe and document one genuinely surprising demand day").

## Observed vs. Expected Behavior
- On a typical Wednesday without a scheduled calendar event, `Chicken Biryani (ITEM-004)` averages ~124 units and `Samosa & Chutney (ITEM-006)` averages ~155 units.
- On `2026-11-18`, true demand spiked by `+40%` on `ITEM-001` (Masala Dosa), `ITEM-004` (Chicken Biryani), and `ITEM-006` (Samosa & Chutney), causing early stock-outs (`units_sold == units_prepared`, `leftover == 0`, `is_censored == True`) because no advance event was entered in the `events` table.

## Operational & Modeling Takeaway
1. **Why the model missed it:** Without a calendar entry in `events`, no causal model can anticipate an unannounced weather/club shock from past Wednesday lags alone.
2. **How the system responds safely:** Because the stock-outs on `2026-11-18` are flagged as `is_censored=True`, `em_censored_imputation` prevents the spike-day stock-out cap from dragging down subsequent Wednesday forecasts, while the Newsvendor `Explain` drawer surfaces the resulting stock-out risk alert to the manager.
