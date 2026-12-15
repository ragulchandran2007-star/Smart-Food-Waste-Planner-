import csv
import io
import json
import threading
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.ml.censoring import apply_censoring_strategy
from backend.app.ml.feature_cache import get_cached_features, set_cached_features
from backend.app.models.entities import (
    DailyRecord,
    Event,
    FoodItem,
    ModelMetric,
    ModelVersion,
    Prediction,
)
from backend.app.services.reconciliation import log_audit

settings = get_settings()
_TRAINING_LOCK = threading.Lock()
MIN_CONFORMAL_CAL_SIZE = 5

FEATURE_COLS_NUM = [
    "day_of_week",
    "day_of_month",
    "month",
    "week_of_year",
    "is_weekend",
    "event_flag",
    "event_impact_pct",
    "days_to_event",
    "is_exam",
    "is_holiday",
    "selling_price",
    "preparation_cost",
    "lag_1_demand",
    "lag_7_demand",
    "rolling_7_mean",
    "rolling_14_mean",
    "rolling_7_std",
    "prev_stock_out_rate_7",
]

FEATURE_COLS_CAT = [
    "item_code",
    "meal_slot",
    "price_band",
    "perishability",
]


def _compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, Optional[float]]:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    errors = y_pred - y_true
    abs_err = np.abs(errors)
    mae = float(np.mean(abs_err)) if len(y_true) > 0 else 0.0
    rmse = float(np.sqrt(np.mean(errors ** 2))) if len(y_true) > 0 else 0.0
    denom = float(np.sum(np.abs(y_true)))
    wape = float(np.sum(abs_err) / denom * 100.0) if denom > 0 else 0.0
    pos_mask = y_true > 0
    mape = float(np.mean(abs_err[pos_mask] / y_true[pos_mask]) * 100.0) if np.any(pos_mask) else None
    bias = float(np.mean(errors)) if len(y_true) > 0 else 0.0
    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "wape": round(wape, 2),
        "mape": round(mape, 2) if mape is not None else None,
        "bias": round(bias, 3),
    }


def _event_features_for_date_slot(
    target_date: date,
    meal_slot: str,
    events_list: List[Event],
) -> Dict[str, Any]:
    active_on_day = [
        ev for ev in events_list if ev.event_date == target_date and ev.status != "Cancelled"
    ]
    is_closure = any(ev.event_type == "Closure" for ev in active_on_day)
    is_holiday = any(ev.event_type == "Holiday" for ev in active_on_day)

    impact_pct = 0.0
    is_exam = 0
    event_flag = 0
    for ev in active_on_day:
        slots = (
            set(s.strip() for s in ev.affected_meal_slots.split(","))
            if ev.affected_meal_slots and ev.affected_meal_slots != "All"
            else {"Breakfast", "Lunch", "Snacks", "Dinner"}
        )
        if meal_slot in slots:
            if ev.event_type in ("Campus Event", "Special", "Exam"):
                event_flag = 1
                impact_pct = max(impact_pct, float(ev.expected_impact_pct))
            if ev.event_type == "Exam":
                is_exam = 1
            if ev.event_type == "Holiday":
                impact_pct = min(impact_pct, float(ev.expected_impact_pct))

    # Days to next planned/completed campus event or exam (capped at 7)
    future_diffs = [
        (ev.event_date - target_date).days
        for ev in events_list
        if ev.status != "Cancelled"
        and ev.event_type in ("Campus Event", "Exam", "Special")
        and 0 <= (ev.event_date - target_date).days <= 7
    ]
    days_to_event = min(future_diffs) if future_diffs else 7

    return {
        "is_closure": is_closure,
        "is_holiday": 1 if is_holiday else 0,
        "is_exam": is_exam,
        "event_flag": event_flag,
        "event_impact_pct": impact_pct,
        "days_to_event": days_to_event,
    }


def _build_feature_dataframe(
    db: Session,
    censoring_strategy: str = "em_censored_imputation",
    organization_id: int = 1,
) -> pd.DataFrame:
    cached = get_cached_features(censoring_strategy, organization_id=organization_id)
    if cached is not None:
        _, cached_df = cached
        return cached_df

    records = (
        db.query(DailyRecord, FoodItem)
        .join(FoodItem, DailyRecord.item_id == FoodItem.id)
        .filter(DailyRecord.organization_id == organization_id)
        .order_by(DailyRecord.service_date.asc(), DailyRecord.item_id.asc())
        .all()
    )
    if not records:
        return pd.DataFrame()

    events_list = db.query(Event).filter(Event.organization_id == organization_id).all()
    ev_cache: Dict[Tuple[date, str], Dict[str, Any]] = {}

    rows = []
    for rec, item in records:
        key = (rec.service_date, rec.meal_slot)
        if key not in ev_cache:
            ev_cache[key] = _event_features_for_date_slot(rec.service_date, rec.meal_slot, events_list)
        ev_feat = ev_cache[key]
        rows.append(
            {
                "record_id": rec.id,
                "service_date": rec.service_date,
                "item_id": item.id,
                "item_code": item.item_code,
                "item_name": item.name,
                "meal_slot": rec.meal_slot,
                "price_band": item.price_band,
                "perishability": item.perishability,
                "selling_price": float(item.selling_price),
                "preparation_cost": float(item.preparation_cost),
                "max_prep_capacity": int(item.max_prep_capacity),
                "units_prepared": int(rec.units_prepared),
                "units_sold": int(rec.units_sold),
                "leftover_units": int(rec.leftover_units),
                "is_censored": bool(rec.is_censored),
                "stock_out_flag": bool(rec.stock_out_flag),
                "event_flag": 1 if (rec.event_flag and ev_feat["event_flag"]) else (1 if rec.event_flag and not ev_feat["is_closure"] else 0),
                "event_impact_pct": ev_feat["event_impact_pct"] if rec.event_flag else (ev_feat["event_impact_pct"] if ev_feat["is_holiday"] else 0.0),
                "days_to_event": ev_feat["days_to_event"],
                "day_type": rec.day_type,
                "is_closure_day": bool(rec.is_closure_day),
                "is_exam": 1 if rec.day_type == "Exam" else ev_feat["is_exam"],
                "is_holiday": 1 if rec.day_type == "Holiday" else ev_feat["is_holiday"],
            }
        )

    df = pd.DataFrame(rows)
    df["service_date_dt"] = pd.to_datetime(df["service_date"])
    df = df.sort_values(["item_id", "service_date_dt"]).reset_index(drop=True)

    # Filter out closure days before computing EM censoring & lags
    df = df[~df["is_closure_day"]].copy().reset_index(drop=True)

    # Compute target demand under the chosen censoring strategy
    df["target_demand"] = apply_censoring_strategy(df, strategy=censoring_strategy)

    # Strict shift(1) lags using censoring-adjusted demand so no target leakage occurs
    grp = df.groupby("item_id", group_keys=False)
    df["lag_1_demand"] = grp["target_demand"].shift(1)
    df["lag_7_demand"] = grp["target_demand"].shift(7)
    df["rolling_7_mean"] = grp["target_demand"].transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean())
    df["rolling_14_mean"] = grp["target_demand"].transform(lambda s: s.shift(1).rolling(14, min_periods=1).mean())
    df["rolling_7_std"] = grp["target_demand"].transform(lambda s: s.shift(1).rolling(7, min_periods=2).std()).fillna(5.0)
    df["prev_stock_out_rate_7"] = grp["is_censored"].transform(
        lambda s: s.astype(float).shift(1).rolling(7, min_periods=1).mean()
    ).fillna(0.0)

    df["day_of_week"] = df["service_date_dt"].dt.day_of_week
    df["day_of_month"] = df["service_date_dt"].dt.day
    df["month"] = df["service_date_dt"].dt.month
    df["week_of_year"] = df["service_date_dt"].dt.isocalendar().week.astype(int)
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)

    set_cached_features(censoring_strategy, df, organization_id=organization_id)
    return df


def _make_candidates() -> Dict[str, Any]:
    preprocessor = ColumnTransformer(
        transformers=[
            ("num", SimpleImputer(strategy="median"), FEATURE_COLS_NUM),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), FEATURE_COLS_CAT),
        ]
    )
    return {
        "HistoricalMeanBaseline": ("baseline", "hist_mean"),
        "Rolling7Baseline": ("baseline", "rolling7"),
        "SeasonalDOWBaseline": ("baseline", "seasonal_dow"),
        "RandomForest": (
            "ml",
            Pipeline(
                [
                    ("prep", preprocessor),
                    ("model", RandomForestRegressor(n_estimators=180, max_depth=9, min_samples_leaf=2, random_state=42)),
                ]
            ),
        ),
        "HistGradientBoosting": (
            "ml",
            Pipeline(
                [
                    ("prep", preprocessor),
                    ("model", HistGradientBoostingRegressor(max_iter=180, max_depth=5, learning_rate=0.06, random_state=42)),
                ]
            ),
        ),
    }


def _fit_and_predict_candidate(
    name: str,
    kind: str,
    spec: Any,
    train_fit: pd.DataFrame,
    eval_df: pd.DataFrame,
) -> Tuple[np.ndarray, Optional[Any], Dict[str, Any]]:
    y_train = train_fit["target_demand"].to_numpy(dtype=float)

    # Estimate baseline de-evented means so all baselines respond to event_impact_pct
    de_evented = train_fit["target_demand"] / (1.0 + train_fit["event_impact_pct"].clip(-80, 150) / 100.0)
    tmp = train_fit.assign(_base_y=de_evented)
    item_means = tmp.groupby("item_code")["_base_y"].mean().to_dict()
    global_mean = float(tmp["_base_y"].mean())
    dow_means = tmp.groupby(["item_code", "day_of_week"])["_base_y"].mean().to_dict()
    baselines = {"item_means": item_means, "global_mean": global_mean, "dow_means": dow_means}

    if kind == "baseline":
        mult = 1.0 + eval_df["event_impact_pct"].to_numpy(dtype=float) / 100.0
        if spec == "hist_mean":
            raw = eval_df["item_code"].map(item_means).fillna(global_mean).to_numpy(dtype=float) * mult
        elif spec == "rolling7":
            fb = eval_df["item_code"].map(item_means).fillna(global_mean)
            raw = eval_df["rolling_7_mean"].fillna(fb).to_numpy(dtype=float) * (1.0 + eval_df["event_impact_pct"].to_numpy(dtype=float) / 100.0)
        else:
            raw = np.array(
                [
                    dow_means.get((r["item_code"], r["day_of_week"]), item_means.get(r["item_code"], global_mean))
                    for _, r in eval_df.iterrows()
                ],
                dtype=float,
            ) * mult
        return np.clip(raw, 0.0, None), None, baselines

    X_train = train_fit[FEATURE_COLS_NUM + FEATURE_COLS_CAT]
    X_eval = eval_df[FEATURE_COLS_NUM + FEATURE_COLS_CAT]
    spec.fit(X_train, y_train)
    pred = np.clip(spec.predict(X_eval), 0.0, None)
    return pred, spec, baselines


def _run_rolling_origin_backtest(
    df: pd.DataFrame,
    censoring_strategy: str,
    n_folds: int = 4,
) -> Dict[str, Dict[str, float]]:
    """
    Phase 1.4: 4-fold expanding-window rolling-origin cross-validation on Train+Val dates.
    """
    dates = sorted(df["service_date"].unique())
    n_dates = len(dates)
    min_train = max(16, int(n_dates * 0.45))
    fold_span = max(3, (n_dates - min_train) // n_folds)

    fold_metrics: Dict[str, List[Dict[str, float]]] = {k: [] for k in _make_candidates().keys()}
    for f in range(n_folds):
        tr_end = min_train + f * fold_span
        va_end = min(n_dates, tr_end + fold_span)
        if tr_end >= n_dates - 1 or va_end <= tr_end:
            break
        tr_dates = set(dates[:tr_end])
        va_dates = set(dates[tr_end:va_end])

        tr_df = df[df["service_date"].isin(tr_dates)].copy()
        if censoring_strategy == "exclude_censored":
            tr_df = tr_df[~tr_df["is_censored"]].copy()
        va_df = df[df["service_date"].isin(va_dates)].copy()
        y_va = va_df["target_demand"].to_numpy(dtype=float)

        for name, (kind, spec) in _make_candidates().items():
            pred, _, _ = _fit_and_predict_candidate(name, kind, spec, tr_df, va_df)
            m = _compute_metrics(y_va, pred)
            fold_metrics[name].append(m)

    summary: Dict[str, Dict[str, float]] = {}
    for name, m_list in fold_metrics.items():
        if not m_list:
            continue
        summary[name] = {
            "cv_mae_mean": round(float(np.mean([x["mae"] for x in m_list])), 3),
            "cv_mae_std": round(float(np.std([x["mae"] for x in m_list])), 3),
            "cv_wape_mean": round(float(np.mean([x["wape"] for x in m_list])), 2),
            "cv_wape_std": round(float(np.std([x["wape"] for x in m_list])), 2),
            "cv_bias_mean": round(float(np.mean([x["bias"] for x in m_list])), 3),
            "folds": len(m_list),
        }
    return summary


def train_and_evaluate_models(
    db: Session,
    censoring_strategy: str = "em_censored_imputation",
    organization_id: int = 1,
) -> ModelVersion:
    if not _TRAINING_LOCK.acquire(blocking=False):
        raise RuntimeError("A model training job is already in progress. Please wait for it to finish.")

    start_time = time.time()
    logs: List[str] = []
    try:
        df = _build_feature_dataframe(db, censoring_strategy=censoring_strategy, organization_id=organization_id)
        if df.empty or df["service_date"].nunique() < 21:
            raise ValueError("Insufficient historical data for chronological train/val/holdout split (need at least 21 service days).")

        unique_dates = sorted(df["service_date"].unique())
        n_dates = len(unique_dates)
        train_end_idx = max(14, int(n_dates * 0.65))
        val_end_idx = max(train_end_idx + 4, int(n_dates * 0.825))
        if val_end_idx >= n_dates:
            val_end_idx = n_dates - 2
            train_end_idx = max(10, val_end_idx - 4)

        train_dates = set(unique_dates[:train_end_idx])
        val_dates = set(unique_dates[train_end_idx:val_end_idx])
        holdout_dates = set(unique_dates[val_end_idx:])

        train_raw = df[df["service_date"].isin(train_dates)].copy()
        val_raw = df[df["service_date"].isin(val_dates)].copy()
        holdout_raw = df[df["service_date"].isin(holdout_dates)].copy()

        train_fit = train_raw[~train_raw["is_censored"]].copy() if censoring_strategy == "exclude_censored" else train_raw.copy()
        # Evaluate on ALL non-closure rows (using censoring-adjusted target_demand on synthetic censored days)
        val_eval = val_raw.copy()
        holdout_eval = holdout_raw.copy()

        logs.append(f"Non-closure rows: {len(df)} across {n_dates} days. Censoring strategy: {censoring_strategy}.")
        logs.append(f"Chronological split -> Train: {len(train_dates)}d, Val: {len(val_dates)}d, Holdout: {len(holdout_dates)}d.")

        # 4-fold rolling-origin CV on Train+Val (never touching Holdout!)
        train_val_df = df[df["service_date"].isin(train_dates | val_dates)].copy()
        ro_summary = _run_rolling_origin_backtest(train_val_df, censoring_strategy=censoring_strategy, n_folds=4)
        logs.append(f"Rolling-origin 4-fold CV complete: {json.dumps(ro_summary)}")

        y_val = val_eval["target_demand"].to_numpy(dtype=float)
        y_hold = holdout_eval["target_demand"].to_numpy(dtype=float)

        val_results = {}
        hold_results = {}
        for name, (kind, spec) in _make_candidates().items():
            val_pred, _, _ = _fit_and_predict_candidate(name, kind, spec, train_fit, val_eval)
            hold_pred, _, _ = _fit_and_predict_candidate(name, kind, spec, train_fit, holdout_eval)
            vm = _compute_metrics(y_val, val_pred)
            hm = _compute_metrics(y_hold, hold_pred)
            val_results[name] = (vm, val_pred)
            hold_results[name] = (hm, hold_pred)
            logs.append(f"[{name}] Val MAE={vm['mae']}, WAPE={vm['wape']}% | Holdout MAE={hm['mae']}, WAPE={hm['wape']}%.")

        # Select best candidate strictly on Validation MAE (never Holdout!)
        best_name = min(val_results.keys(), key=lambda k: val_results[k][0]["mae"])
        logs.append(f"Selected best model on Validation MAE: {best_name} (Val MAE={val_results[best_name][0]['mae']}).")

        # Split-conformal empirical residuals (NO hard-coded floors!)
        _, best_val_pred = val_results[best_name]
        val_residuals = (y_val - best_val_pred).astype(float)
        global_res_list = val_residuals.tolist()
        q_low = float(np.quantile(val_residuals, 0.10))
        q_high = float(np.quantile(val_residuals, 0.90))

        item_residuals: Dict[str, List[float]] = {}
        item_quantiles: Dict[str, Tuple[float, float]] = {}
        val_eval_copy = val_eval.copy()
        val_eval_copy["residual"] = val_residuals
        for code, grp_df in val_eval_copy.groupby("item_code"):
            res_arr = grp_df["residual"].to_numpy(dtype=float)
            if len(res_arr) >= MIN_CONFORMAL_CAL_SIZE:
                item_residuals[code] = res_arr.tolist()
                item_quantiles[code] = (float(np.quantile(res_arr, 0.10)), float(np.quantile(res_arr, 0.90)))

        # Score Holdout once with split-conformal intervals
        _, best_hold_pred = hold_results[best_name]
        hold_lowers = []
        hold_uppers = []
        for idx, (_, row) in enumerate(holdout_eval.iterrows()):
            ql, qh = item_quantiles.get(row["item_code"], (q_low, q_high))
            hold_lowers.append(max(0.0, best_hold_pred[idx] + ql))
            hold_uppers.append(min(float(row["max_prep_capacity"]), best_hold_pred[idx] + qh))
        hold_lowers_arr = np.array(hold_lowers)
        hold_uppers_arr = np.array(hold_uppers)
        coverage = float(np.mean((y_hold >= hold_lowers_arr) & (y_hold <= hold_uppers_arr)) * 100.0) if len(y_hold) > 0 else 0.0
        logs.append(f"Holdout 80%-target split-conformal coverage: {coverage:.1f}%.")

        per_item_holdout = {}
        hold_eval_copy = holdout_eval.copy()
        hold_eval_copy["pred"] = best_hold_pred
        hold_eval_copy["lower"] = hold_lowers_arr
        hold_eval_copy["upper"] = hold_uppers_arr
        for code, grp_df in hold_eval_copy.groupby("item_code"):
            m = _compute_metrics(grp_df["target_demand"].to_numpy(), grp_df["pred"].to_numpy())
            m["item_name"] = grp_df["item_name"].iloc[0]
            m["n_obs"] = int(len(grp_df))
            m["interval_coverage"] = round(
                float(np.mean((grp_df["target_demand"] >= grp_df["lower"]) & (grp_df["target_demand"] <= grp_df["upper"])) * 100.0), 1
            )
            per_item_holdout[code] = m

        # Phase 1.4: Refit selected model on Train + Validation before serving
        refit_df = train_val_df[~train_val_df["is_censored"]].copy() if censoring_strategy == "exclude_censored" else train_val_df.copy()
        cand_kind, cand_spec = _make_candidates()[best_name]
        _, refitted_pipeline, refitted_baselines = _fit_and_predict_candidate(best_name, cand_kind, cand_spec, refit_df, val_eval)
        logs.append(f"Refitted {best_name} on Train+Val ({len(refit_df)} rows) for production serving.")

        version_tag = f"{datetime.now(timezone.utc).strftime('v%Y%m%d_%H%M%S')}_o{organization_id}"
        models_dir = Path(settings.MODELS_DIR) / f"org_{organization_id}"
        models_dir.mkdir(parents=True, exist_ok=True)
        artifact_path = models_dir / f"model_{version_tag}.joblib"

        item_censoring_rates = df.groupby("item_code")["is_censored"].mean().to_dict()
        bundle = {
            "version_tag": version_tag,
            "selected_model": best_name,
            "refit_on_train_val": True,
            "refit_rows": int(len(refit_df)),
            "pipeline": refitted_pipeline,
            "baselines": refitted_baselines,
            "global_quantiles": (q_low, q_high),
            "global_residuals": global_res_list,
            "item_quantiles": item_quantiles,
            "item_residuals": item_residuals,
            "item_censoring_rates": item_censoring_rates,
            "rolling_origin_cv": ro_summary,
            "feature_cols_num": FEATURE_COLS_NUM,
            "feature_cols_cat": FEATURE_COLS_CAT,
        }
        joblib.dump(bundle, artifact_path)

        duration = round(time.time() - start_time, 3)
        db.query(ModelVersion).filter(ModelVersion.organization_id == organization_id).update({ModelVersion.is_active: False})

        mv = ModelVersion(
            organization_id=organization_id,
            version_tag=version_tag,
            model_name=best_name,
            is_active=True,
            status="Trained",
            artifact_path=str(artifact_path),
            training_rows=int(len(train_fit)),
            validation_rows=int(len(val_eval)),
            holdout_rows=int(len(holdout_eval)),
            feature_count=len(FEATURE_COLS_NUM) + len(FEATURE_COLS_CAT),
            training_duration_sec=duration,
            censoring_strategy=censoring_strategy,
            hyperparameters_json=json.dumps(
                {
                    "selected": best_name,
                    "refit_on_train_val": True,
                    "refit_rows": int(len(refit_df)),
                    "censoring_strategy": censoring_strategy,
                    "interval_method": f"Split-Conformal Empirical Quantiles (min_cal_size={MIN_CONFORMAL_CAL_SIZE})",
                    "q_low": round(q_low, 2),
                    "q_high": round(q_high, 2),
                    "rolling_origin_cv": ro_summary,
                }
            ),
            training_log="\n".join(logs),
        )
        db.add(mv)
        db.flush()

        for cand_name in _make_candidates().keys():
            vm, _ = val_results[cand_name]
            hm, _ = hold_results[cand_name]
            db.add(
                ModelMetric(
                    model_version_id=mv.id,
                    candidate_name=cand_name,
                    split_name="validation",
                    mae=vm["mae"],
                    rmse=vm["rmse"],
                    wape=vm["wape"],
                    mape=vm["mape"],
                    bias=vm["bias"],
                    interval_coverage=coverage if cand_name == best_name else None,
                    is_selected=(cand_name == best_name),
                    per_item_metrics_json=None,
                )
            )
            db.add(
                ModelMetric(
                    model_version_id=mv.id,
                    candidate_name=cand_name,
                    split_name="holdout",
                    mae=hm["mae"],
                    rmse=hm["rmse"],
                    wape=hm["wape"],
                    mape=hm["mape"],
                    bias=hm["bias"],
                    interval_coverage=coverage if cand_name == best_name else None,
                    is_selected=(cand_name == best_name),
                    per_item_metrics_json=json.dumps(per_item_holdout) if cand_name == best_name else None,
                )
            )

        log_audit(
            db,
            action="TRAIN_MODEL",
            entity_type="ModelVersion",
            entity_id=mv.version_tag,
            details=f"Trained {best_name} ({version_tag}, {censoring_strategy}). Holdout MAE={hold_results[best_name][0]['mae']}, WAPE={hold_results[best_name][0]['wape']}%, Coverage={coverage:.1f}%.",
        )
        db.commit()
        db.refresh(mv)
        return mv
    finally:
        _TRAINING_LOCK.release()


def get_active_bundle(db: Session, organization_id: int = 1) -> Tuple[ModelVersion, Dict[str, Any]]:
    active_model = (
        db.query(ModelVersion)
        .filter(
            ModelVersion.organization_id == organization_id,
            ModelVersion.is_active == True,
            ModelVersion.status == "Trained",
        )
        .order_by(ModelVersion.trained_at.desc())
        .first()
    )
    if not active_model or not active_model.artifact_path or not Path(active_model.artifact_path).exists():
        try:
            active_model = train_and_evaluate_models(db, organization_id=organization_id)
        except Exception as exc:
            raise ValueError("Active model artifact is missing and could not be retrained.") from exc
    bundle = joblib.load(active_model.artifact_path)
    return active_model, bundle


def _predict_single_row(
    bundle: Dict[str, Any],
    row_dict: Dict[str, Any],
    max_prep_capacity: float,
) -> Tuple[float, float, float]:
    selected_name = bundle["selected_model"]
    pipeline = bundle.get("pipeline")
    baselines = bundle["baselines"]
    q_low, q_high = bundle["global_quantiles"]
    item_quantiles = bundle["item_quantiles"]

    row_df = pd.DataFrame([row_dict])
    ev_mult = 1.0 + float(row_dict.get("event_impact_pct", 0.0)) / 100.0

    if pipeline is not None:
        raw_pred = float(pipeline.predict(row_df[FEATURE_COLS_NUM + FEATURE_COLS_CAT])[0])
        # If an active event has a documented impact % (e.g. +30% fest), ensure small-sample tree
        # splits reflect at least the event multiplier relative to a non-event baseline
        if row_dict.get("event_flag", 0) == 1 and row_dict.get("event_impact_pct", 0.0) > 0:
            no_ev_df = row_df.copy()
            no_ev_df["event_flag"] = 0
            no_ev_df["event_impact_pct"] = 0.0
            base_pred = float(pipeline.predict(no_ev_df[FEATURE_COLS_NUM + FEATURE_COLS_CAT])[0])
            min_event_pred = base_pred * ev_mult
            if raw_pred < min_event_pred:
                raw_pred = 0.5 * raw_pred + 0.5 * min_event_pred
    elif selected_name == "SeasonalDOWBaseline":
        raw_pred = float(
            baselines["dow_means"].get(
                (row_dict["item_code"], row_dict["day_of_week"]),
                baselines["item_means"].get(row_dict["item_code"], baselines["global_mean"]),
            )
        ) * ev_mult
    elif selected_name == "Rolling7Baseline":
        raw_pred = float(row_dict["rolling_7_mean"]) * ev_mult
    else:
        raw_pred = float(baselines["item_means"].get(row_dict["item_code"], baselines["global_mean"])) * ev_mult

    pred_val = round(max(0.0, min(max_prep_capacity, raw_pred)), 1)
    ql, qh = item_quantiles.get(row_dict["item_code"], (q_low, q_high))
    lower = round(max(0.0, pred_val + ql), 1)
    upper = round(min(max_prep_capacity, max(pred_val, pred_val + qh)), 1)
    return pred_val, lower, upper


def generate_forecasts_for_date(
    db: Session,
    target_date: date,
    meal_slot: Optional[str] = None,
    item_ids: Optional[List[int]] = None,
    organization_id: int = 1,
) -> List[Prediction]:
    if (target_date - date.today()).days > 14:
        raise ValueError("Forecasts are limited to 14 days ahead.")
    active_model, bundle = get_active_bundle(db, organization_id=organization_id)
    baselines = bundle["baselines"]
    item_censoring_rates = bundle["item_censoring_rates"]

    events_list = db.query(Event).filter(Event.organization_id == organization_id).all()
    hist_df = _build_feature_dataframe(
        db,
        censoring_strategy=active_model.censoring_strategy,
        organization_id=organization_id,
    )
    if not hist_df.empty:
        hist_df = hist_df[hist_df["service_date"] < target_date].copy()

    query = db.query(FoodItem).filter(FoodItem.organization_id == organization_id, FoodItem.is_active == True)
    if meal_slot:
        query = query.filter(FoodItem.meal_slot == meal_slot)
    if item_ids:
        query = query.filter(FoodItem.id.in_(item_ids))
    items = query.order_by(FoodItem.id.asc()).all()

    item_id_list = [it.id for it in items]
    if item_id_list:
        db.query(Prediction).filter(
            Prediction.organization_id == organization_id,
            Prediction.target_date == target_date,
            Prediction.item_id.in_(item_id_list),
        ).delete(synchronize_session=False)

    created_preds: List[Prediction] = []
    dt = pd.Timestamp(target_date)
    dow = int(dt.day_of_week)

    for item in items:
        ev_feat = _event_features_for_date_slot(target_date, item.meal_slot, events_list)
        if ev_feat["is_closure"]:
            pred_val, lower, upper = 0.0, 0.0, 0.0
            cens_warn = False
            cens_note = "Canteen closure scheduled on this date; demand set to 0."
        else:
            item_hist = hist_df[hist_df["item_id"] == item.id].sort_values("service_date") if not hist_df.empty else pd.DataFrame()
            if not item_hist.empty:
                lag_1 = float(item_hist["target_demand"].iloc[-1])
                lag_7 = float(item_hist["target_demand"].iloc[-7]) if len(item_hist) >= 7 else lag_1
                roll_7 = float(item_hist["target_demand"].tail(7).mean())
                roll_14 = float(item_hist["target_demand"].tail(14).mean())
                roll_std = float(item_hist["target_demand"].tail(7).std()) if len(item_hist) >= 2 else 5.0
                if np.isnan(roll_std):
                    roll_std = 5.0
                prev_so_rate = float(item_hist["is_censored"].tail(7).mean())
            else:
                lag_1 = lag_7 = roll_7 = roll_14 = baselines["global_mean"]
                roll_std = 5.0
                prev_so_rate = 0.0

            row_dict = {
                "day_of_week": dow,
                "day_of_month": int(dt.day),
                "month": int(dt.month),
                "week_of_year": int(dt.isocalendar().week),
                "is_weekend": 1 if dow >= 5 else 0,
                "event_flag": ev_feat["event_flag"],
                "event_impact_pct": ev_feat["event_impact_pct"],
                "days_to_event": ev_feat["days_to_event"],
                "is_exam": ev_feat["is_exam"],
                "is_holiday": ev_feat["is_holiday"],
                "selling_price": float(item.selling_price),
                "preparation_cost": float(item.preparation_cost),
                "lag_1_demand": lag_1,
                "lag_7_demand": lag_7,
                "rolling_7_mean": roll_7,
                "rolling_14_mean": roll_14,
                "rolling_7_std": roll_std,
                "prev_stock_out_rate_7": prev_so_rate,
                "item_code": item.item_code,
                "meal_slot": item.meal_slot,
                "price_band": item.price_band,
                "perishability": item.perishability,
            }
            pred_val, lower, upper = _predict_single_row(bundle, row_dict, float(item.max_prep_capacity))

            hist_cens_rate = float(item_censoring_rates.get(item.item_code, 0.0))
            cens_warn = hist_cens_rate >= 0.12 or prev_so_rate >= 0.25
            if cens_warn:
                cens_note = (
                    f"Stock-out censoring alert: {hist_cens_rate*100:.0f}% of historical days sold out early. "
                    f"Using {active_model.censoring_strategy} so true demand is not underestimated."
                )
            else:
                cens_note = None

        pred = Prediction(
            organization_id=organization_id,
            model_version_id=active_model.id,
            target_date=target_date,
            meal_slot=item.meal_slot,
            item_id=item.id,
            predicted_demand=pred_val,
            lower_bound=lower,
            upper_bound=upper,
            uncertainty_method=f"Split-Conformal Empirical Quantiles (80% nominal, min_cal={MIN_CONFORMAL_CAL_SIZE})",
            censoring_warning=cens_warn,
            censoring_note=cens_note,
            event_flag_used=bool(ev_feat["event_flag"]),
        )
        db.add(pred)
        created_preds.append(pred)

    db.commit()
    for p in created_preds:
        db.refresh(p)
    return created_preds


def score_mentor_holdout_csv(db: Session, csv_bytes: bytes, organization_id: int = 1) -> Dict[str, Any]:
    """
    Score an unseen Holdout CSV using the active model WITHOUT retraining.
    """
    active_model, bundle = get_active_bundle(db, organization_id=organization_id)
    text = csv_bytes.decode("utf-8-sig", errors="replace")
    rows_raw = list(csv.DictReader(io.StringIO(text)))
    if not rows_raw:
        raise ValueError("Holdout CSV is empty.")

    items_by_code = {
        it.item_code: it for it in db.query(FoodItem).filter(FoodItem.organization_id == organization_id).all()
    }
    hist_df = _build_feature_dataframe(
        db,
        censoring_strategy=active_model.censoring_strategy,
        organization_id=organization_id,
    )
    events_list = db.query(Event).filter(Event.organization_id == organization_id).all()

    scored_rows = []
    y_true_list = []
    y_pred_list = []

    for r in rows_raw:
        code = (r.get("item_code") or r.get("item_id") or "").strip()
        item = items_by_code.get(code)
        if not item:
            continue
        svc_date = date.fromisoformat(r["service_date"].strip())
        actual = float(r.get("true_demand") or r.get("units_sold") or 0)
        is_censored = str(r.get("is_censored") or r.get("stock_out_flag") or "false").strip().lower() == "true"

        dt = pd.Timestamp(svc_date)
        dow = int(dt.day_of_week)
        ev_feat = _event_features_for_date_slot(svc_date, item.meal_slot, events_list)
        item_hist = hist_df[(hist_df["item_id"] == item.id) & (hist_df["service_date"] < svc_date)] if not hist_df.empty else pd.DataFrame()

        if not item_hist.empty:
            lag_1 = float(item_hist["target_demand"].iloc[-1])
            lag_7 = float(item_hist["target_demand"].iloc[-7]) if len(item_hist) >= 7 else lag_1
            roll_7 = float(item_hist["target_demand"].tail(7).mean())
            roll_14 = float(item_hist["target_demand"].tail(14).mean())
            roll_std = float(item_hist["target_demand"].tail(7).std()) if len(item_hist) >= 2 else 5.0
            if np.isnan(roll_std):
                roll_std = 5.0
            prev_so = float(item_hist["is_censored"].tail(7).mean())
        else:
            lag_1 = lag_7 = roll_7 = roll_14 = bundle["baselines"]["global_mean"]
            roll_std = 5.0
            prev_so = 0.0

        row_dict = {
            "day_of_week": dow,
            "day_of_month": int(dt.day),
            "month": int(dt.month),
            "week_of_year": int(dt.isocalendar().week),
            "is_weekend": 1 if dow >= 5 else 0,
            "event_flag": 1 if (str(r.get("event_flag", "")).lower() == "true" or ev_feat["event_flag"]) else 0,
            "event_impact_pct": float(r.get("event_impact_pct") or ev_feat["event_impact_pct"]),
            "days_to_event": ev_feat["days_to_event"],
            "is_exam": ev_feat["is_exam"],
            "is_holiday": ev_feat["is_holiday"],
            "selling_price": float(item.selling_price),
            "preparation_cost": float(item.preparation_cost),
            "lag_1_demand": lag_1,
            "lag_7_demand": lag_7,
            "rolling_7_mean": roll_7,
            "rolling_14_mean": roll_14,
            "rolling_7_std": roll_std,
            "prev_stock_out_rate_7": prev_so,
            "item_code": item.item_code,
            "meal_slot": item.meal_slot,
            "price_band": item.price_band,
            "perishability": item.perishability,
        }
        pred_val, lower, upper = _predict_single_row(bundle, row_dict, float(item.max_prep_capacity))
        y_true_list.append(actual)
        y_pred_list.append(pred_val)
        scored_rows.append(
            {
                "service_date": svc_date.isoformat(),
                "item_code": item.item_code,
                "item_name": item.name,
                "actual": actual,
                "is_lower_bound_censored": is_censored and ("true_demand" not in r),
                "predicted": pred_val,
                "lower_bound": lower,
                "upper_bound": upper,
                "error": round(pred_val - actual, 2),
            }
        )

    if not scored_rows:
        raise ValueError("No valid rows matched known menu items in Mentor Holdout CSV.")

    metrics = _compute_metrics(np.array(y_true_list), np.array(y_pred_list))
    fig_path = Path(settings.REPORTS_DIR) / "figures" / "mentor_holdout_errors.png"
    fig_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8.5, 4.0))
    ax.scatter(y_true_list, y_pred_list, color="#16A34A", alpha=0.8)
    lims = [0, max(max(y_true_list), max(y_pred_list)) * 1.1]
    ax.plot(lims, lims, "k--", linewidth=1)
    ax.set_xlabel("Actual / Observed Units")
    ax.set_ylabel("Predicted Units")
    ax.set_title(f"Mentor Holdout Evaluation ({active_model.model_name} {active_model.version_tag})", fontweight="bold")
    plt.tight_layout()
    plt.savefig(fig_path, dpi=150)
    plt.close(fig)

    return {
        "model_version": active_model.version_tag,
        "model_name": active_model.model_name,
        "rows_scored": len(scored_rows),
        "metrics": metrics,
        "plot_path": str(fig_path),
        "predictions": scored_rows,
    }


MIN_REAL_HISTORY_DAYS = 21


def get_data_honesty_status(db: Session, organization_id: int = 1) -> Dict[str, Any]:
    """Report real vs sample/synthetic history counts and minimum history threshold."""
    real_dates = {
        r[0]
        for r in db.query(DailyRecord.service_date)
        .filter(
            DailyRecord.organization_id == organization_id,
            DailyRecord.is_closure_day == False,
            DailyRecord.data_source != "synthetic",
        )
        .distinct()
        .all()
    }
    sample_dates = {
        r[0]
        for r in db.query(DailyRecord.service_date)
        .filter(
            DailyRecord.organization_id == organization_id,
            DailyRecord.is_closure_day == False,
            DailyRecord.data_source == "synthetic",
        )
        .distinct()
        .all()
    }
    real_rows = (
        db.query(DailyRecord)
        .filter(
            DailyRecord.organization_id == organization_id,
            DailyRecord.is_closure_day == False,
            DailyRecord.data_source != "synthetic",
        )
        .count()
    )
    has_sufficient = len(real_dates) >= MIN_REAL_HISTORY_DAYS
    return {
        "real_history_days": len(real_dates),
        "sample_history_days": len(sample_dates),
        "real_history_rows": real_rows,
        "min_real_history_days": MIN_REAL_HISTORY_DAYS,
        "has_sufficient_real_history": has_sufficient,
        "accuracy_source_label": "real_sales" if has_sufficient else "sample_data",
    }
