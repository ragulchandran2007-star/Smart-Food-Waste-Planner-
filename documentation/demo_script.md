# Smart Canteen Food Waste Planner (ML-05)
## Timed 3–5 Minute Live Mentor Demonstration Script

**Duration:** ~4 minutes | **Pre-check:** Backend & Frontend running, Demo Manager signed in (`One-Tap Manager`).

### Pre-Demo Checklist
- [ ] Open `/` (**Today's Prep Sheet**) and verify `Demo / Synthetic + Spot` badge is visible.
- [ ] Click **Demo Login** -> **One-Tap Manager** in the top bar.
- [ ] Keep **What-If Simulator** (`/simulator`) and **Event Calendar** (`/events`) ready in quick jump (`Ctrl/Cmd+K`).

---

### 0:00 – 0:50 | Today's Prep Sheet & Explain Drawer (Home `/`)
- Show **Today's Kitchen Prep Sheet** (`/`): hero recommended quantities, `<UncertaintyBar />`, NFR-01 status chips (`Prepare in 2 Batches`, `Censoring Alert`), and `<AssumptionsBadge />`.
- Click **Explain** on **Chicken Biryani (`ITEM-004`)** to open the slide-over **Explain Drawer**, showing the plain-language summary, 14-day sparkline, Newsvendor math, and `NFR-01` constraints.
- Click **Accept** or **Adjust** (enter a reason) to demonstrate human-in-the-loop override (`FR-05`).

### 0:50 – 1:40 | Data Integrity, Reconciliation & Provenance (CP-1 & CP-2)
- Jump (`Ctrl/Cmd+K`) to **Daily Records** (`/daily-records`) and **Data Quality & EDA** (`/inventory`).
- Show `FR-01` reconciliation (`Prepared = Sold + Leftover + Other Disposal`) and the `synthetic` (54d) vs `observed_spot` (2d) provenance split (`CP-2`).

### 1:40 – 2:30 | Rolling-Origin CV, Censoring Comparison & AT-01 (CP-3)
- Open **Model Performance** (`/model-performance`): show the **Censoring Strategy Comparison** table (proving `em_censored_imputation` achieves `+0.86` bias vs `-3.12` for dropping censored rows), 4-fold rolling-origin CV results, and per-item holdout errors.
- Open **Demand Forecast** (`/forecast`) for `AT-01`: show `Chicken Biryani` emitting the plain-language **Stock-Out Censoring Alert**.

### 2:30 – 3:15 | Event Cancellation Response — AT-02
- Open **Event Calendar** (`/events`) and click **Cancel Event** on **Annual Cultural Fest Day 1** (`2026-12-09`, `Lunch,Snacks`, `+30%`).
- Regenerate the prep sheet for `2026-12-09`: show `Chicken Biryani` dropping meaningfully (`173.9 -> 133.7` forecast, `174 -> 135` prep) while unaffected Breakfast `Masala Dosa` stays unchanged.

### 3:15 – 4:15 | Live Shortage Penalty & Perishability Variation — AT-03 (CP-4 & CP-5)
- Open **What-If Simulator** (`/simulator`): move the **Shortage Penalty** slider from `₹10` to `₹80` live, showing the updated 3-policy cards, like-for-like sensitivity curve (`0..100`), and per-item break-even penalties.
- Open **Food Items** (`/food-items`) and vary an item's shelf life / perishability (`CP-5`), then conclude on **Analytics & Reports** (`/reports`) with CSV/PDF export.
