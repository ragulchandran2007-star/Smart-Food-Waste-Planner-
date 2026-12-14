# "I Can Explain This" — Module Defense Cheat Sheet (ML-05)

1. **Inventory Reconciliation (`backend/app/services/reconciliation.py`):**  
   Checks `Prepared = Sold + Leftover + Other Disposal` on every service log (`FR-01`). Mismatches are flagged with their exact difference rather than silently overwriting raw kitchen counts. Managers can document verified spill/spoilage disposals separately to preserve audit integrity.

2. **Stock-Out Censoring & EM Imputation (`backend/app/ml/censoring.py`):**  
   When an item sells out early (`units_sold == units_prepared` and `leftover == 0`), observed sales only record a lower bound on true demand (`FR-03`). Dropping censored days biases demand downward because high-demand days are removed. Iterative EM truncated-normal imputation estimates `E[D | D >= sold]` using the inverse Mills ratio, cutting holdout bias against hidden ground truth from `-3.12` (exclude) to `+0.86`.

3. **Forecasting & Rolling-Origin CV (`backend/app/ml/forecaster.py`):**  
   Compares three baselines (`HistoricalMean`, `Rolling7`, `SeasonalDOW`) against `RandomForest` and `HistGradientBoosting` using strictly past `shift(1)` features so zero future leakage occurs. Candidate selection uses Validation MAE and 4-fold expanding-window CV—never the Holdout split. Once selected, the model is refitted on `Train + Validation` for serving.

4. **Split-Conformal Uncertainty & Newsvendor Engine (`backend/app/ml/decision_engine.py`):**  
   Instead of assuming Gaussian demand or hard-coding interval floors, we collect actual validation residuals to form empirical 80% conformal intervals. The Newsvendor engine integrates directly over those empirical residual samples to balance unit overage cost (`prep + disposal`) against underage cost (`margin + shortage_penalty`). Expected costs match a 10,000-draw Monte Carlo simulation within `< 2%`.

5. **Food-Safety & Shelf-Life Rules (`backend/app/ml/food_safety.py`):**  
   Centralizes `NFR-01` constraints so cost optimization can never ignore perishability. High-perishability items (`<= 4h` shelf life) are hard-capped at `105%` of the upper prediction bound and automatically display a "Prepare in 2 Batches" kitchen suggestion when quantity `>= 50`.

6. **Three-Policy Cost Simulator (`backend/app/analytics/cost_simulator.py`):**  
   Simulates Conservative, Balanced, and High-Demand policies over the same historical window and evaluation cost matrix (`NFR-02`, `AT-03`). Varying the shortage penalty slider updates the Newsvendor critical ratio and displays per-item break-even penalties.
