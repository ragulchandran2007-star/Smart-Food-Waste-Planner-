"""
Stock-Out Censoring Strategies & Validation Against Ground Truth (FR-03, AT-01)

Compares:
  (a) naive: treat observed units_sold as true demand on all rows.
  (b) exclude_censored: drop censored stock-out rows from target fitting.
  (c) em_censored_imputation: iterative EM truncated-normal imputation of E[D | D >= units_sold]
      per item using inverse Mills ratio.
"""
from pathlib import Path
from typing import Dict, List, Tuple
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import norm


def apply_censoring_strategy(df: pd.DataFrame, strategy: str = "em_censored_imputation") -> pd.Series:
    """
    Returns adjusted target demand series for training rows in `df`.
    Requires columns: ['item_code', 'units_sold', 'is_censored'].
    """
    if strategy == "naive":
        return df["units_sold"].astype(float).copy()

    if strategy == "exclude_censored":
        # Caller filters ~is_censored; return units_sold for uncensored rows
        return df["units_sold"].astype(float).copy()

    if strategy == "em_censored_imputation":
        adjusted = df["units_sold"].astype(float).copy()
        for code, idx in df.groupby("item_code").groups.items():
            sub = df.loc[idx]
            uncens = sub.loc[~sub["is_censored"], "units_sold"].to_numpy(dtype=float)
            if len(uncens) >= 3:
                mu = float(np.mean(uncens))
                sigma = max(4.0, float(np.std(uncens)))
            else:
                mu = float(sub["units_sold"].mean())
                sigma = max(4.0, float(sub["units_sold"].std()) if len(sub) > 1 else 8.0)

            y_curr = sub["units_sold"].to_numpy(dtype=float).copy()
            cens_mask = sub["is_censored"].to_numpy(dtype=bool)
            if not np.any(cens_mask):
                continue

            for _ in range(20):
                prev_mu = mu
                for i in np.where(cens_mask)[0]:
                    s = float(sub["units_sold"].iloc[i])
                    alpha = (s - mu) / sigma
                    tail_prob = max(1e-6, float(1.0 - norm.cdf(alpha)))
                    inv_mills = float(norm.pdf(alpha)) / tail_prob
                    imputed = mu + sigma * inv_mills
                    # Bound upward extrapolation to avoid extreme tails from weekday/weekend mix
                    y_curr[i] = max(s, min(s * 1.22, imputed))
                mu = float(np.mean(y_curr))
                sigma = max(4.0, float(np.std(y_curr)))
                if abs(mu - prev_mu) < 0.05:
                    break

            adjusted.loc[idx] = np.round(y_curr, 2)
        return adjusted

    raise ValueError(f"Unknown censoring strategy: {strategy}")


def evaluate_censoring_strategies(
    synth_csv: Path = Path("data/synthetic/canteen_synthetic_demand.csv"),
    gt_csv: Path = Path("data/synthetic/_ground_truth_demand.csv"),
    out_csv: Path = Path("reports/results/censoring_strategy_comparison.csv"),
    out_fig: Path = Path("reports/figures/censoring_strategy_comparison.png"),
) -> pd.DataFrame:
    if not synth_csv.exists() or not gt_csv.exists():
        from scripts.generate_synthetic_data import generate_dataset

        generate_dataset(data_dir=gt_csv.parent.parent)

    df = pd.read_csv(synth_csv)
    if "item_code" not in df.columns and "item_id" in df.columns:
        df = df.rename(columns={"item_id": "item_code"})
    gt = pd.read_csv(gt_csv)
    merged = df.merge(
        gt[["service_date", "meal_slot", "item_code", "true_demand"]],
        on=["service_date", "meal_slot", "item_code"],
        how="inner",
    )
    merged = merged[~merged["is_closure_day"]].copy()

    # Chronological train (70%) / test (30%) to measure how well each strategy estimates item demand
    dates = sorted(merged["service_date"].unique())
    split_idx = int(len(dates) * 0.70)
    train_df = merged[merged["service_date"].isin(dates[:split_idx])].copy()
    cens_train = train_df[train_df["is_censored"]].copy()

    rows: List[Dict] = []
    for strat in ["naive", "exclude_censored", "em_censored_imputation"]:
        if strat == "exclude_censored":
            fit_df = train_df[~train_df["is_censored"]].copy()
            item_means = fit_df.groupby("item_code")["units_sold"].mean().to_dict()
            est_on_cens = cens_train["item_code"].map(item_means).fillna(fit_df["units_sold"].mean()).to_numpy()
        else:
            adj_target = apply_censoring_strategy(train_df, strategy=strat)
            train_df["_adj"] = adj_target
            est_on_cens = train_df.loc[cens_train.index, "_adj"].to_numpy()

        true_on_cens = cens_train["true_demand"].to_numpy(dtype=float)
        errors = est_on_cens - true_on_cens
        mae_cens = float(np.mean(np.abs(errors)))
        bias_cens = float(np.mean(errors))
        rmse_cens = float(np.sqrt(np.mean(errors ** 2)))

        # Also evaluate downstream item-mean error against true_demand on held-out 30% dates
        test_df = merged[merged["service_date"].isin(dates[split_idx:])].copy()
        if strat == "exclude_censored":
            mu_map = train_df[~train_df["is_censored"]].groupby("item_code")["units_sold"].mean().to_dict()
        else:
            mu_map = train_df.groupby("item_code")["_adj"].mean().to_dict()
        test_pred = test_df["item_code"].map(mu_map).to_numpy()
        test_err = test_pred - test_df["true_demand"].to_numpy(dtype=float)

        rows.append(
            {
                "strategy": strat,
                "censored_rows_eval": int(len(cens_train)),
                "censored_mae_vs_true": round(mae_cens, 3),
                "censored_rmse_vs_true": round(rmse_cens, 3),
                "censored_bias_vs_true": round(bias_cens, 3),
                "holdout_true_mae": round(float(np.mean(np.abs(test_err))), 3),
                "holdout_true_bias": round(float(np.mean(test_err)), 3),
            }
        )

    res_df = pd.DataFrame(rows)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    res_df.to_csv(out_csv, index=False)

    out_fig.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    x = np.arange(len(res_df))
    w = 0.35
    ax.bar(x - w / 2, res_df["censored_mae_vs_true"], w, label="Censored Days MAE vs True Demand", color="#16A34A")
    ax.bar(x + w / 2, np.abs(res_df["censored_bias_vs_true"]), w, label="|Bias| on Censored Days", color="#F59E0B")
    ax.set_xticks(x)
    ax.set_xticklabels(res_df["strategy"])
    ax.set_ylabel("Units")
    ax.set_title("Censoring Strategy Comparison Against Hidden Ground Truth", fontweight="bold")
    ax.legend()
    plt.tight_layout()
    plt.savefig(out_fig, dpi=150)
    plt.close(fig)

    return res_df
