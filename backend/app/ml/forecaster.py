import json
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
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

FEATURE_COLS_NUM = [
    "day_of_week",
    "day_of_month",
    "month",
    "week_of_year",
    "is_weekend",
    "event_flag",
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


def _build_feature_dataframe(db: Session) -> pd.DataFrame:
    records = (
        db.query(DailyRecord, FoodItem)
        .join(FoodItem, DailyRecord.item_id == FoodItem.id)
        .order_by(DailyRecord.service_date.asc(), DailyRecord.item_id.asc())
        .all()
    )
    if not records:
        return pd.DataFrame()

    rows = []
    for rec, item in records:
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
                "event_flag": 1 if rec.event_flag else 0,
                "day_type": rec.day_type,
                "is_closure_day": bool(rec.is_closure_day),
                "is_exam": 1 if rec.day_type == "Exam" else 0,
                "is_holiday": 1 if rec.day_type == "Holiday" else 0,
            }
        )

    df = pd.DataFrame(rows)
    df["service_date_dt"] = pd.to_datetime(df["service_date"])
    df = df.sort_values(["item_id", "service_date_dt"]).reset_index(drop=True)

    # Exclude closure days from demand lag computation so a maintenance closure doesn't zero out next day's rolling mean
    df["demand_proxy"] = np.where(df["is_closure_day"], np.nan, df["units_sold"].astype(float))
    # For censored days, apply a conservative +10% empirical tail adjustment ONLY in lag features
    # so we don't underestimate historical momentum when an item stocked out early
    df["demand_for_lags"] = np.where(
        df["is_censored"] & (~df["is_closure_day"]),
        df["units_sold"] * 1.10,
        df["demand_proxy"],
    )

    grp = df.groupby("item_id", group_keys=False)
    df["lag_1_demand"] = grp["demand_for_lags"].shift(1)
    df["lag_7_demand"] = grp["demand_for_lags"].shift(7)
    df["rolling_7_mean"] = grp["demand_for_lags"].transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean())
    df["rolling_14_mean"] = grp["demand_for_lags"].transform(lambda s: s.shift(1).rolling(14, min_periods=1).mean())
    df["rolling_7_std"] = grp["demand_for_lags"].transform(lambda s: s.shift(1).rolling(7, min_periods=2).std()).fillna(5.0)
    df["prev_stock_out_rate_7"] = grp["is_censored"].transform(
        lambda s: s.astype(float).shift(1).rolling(7, min_periods=1).mean()
    ).fillna(0.0)

    df["day_of_week"] = df["service_date_dt"].dt.day_of_week
    df["day_of_month"] = df["service_date_dt"].dt.day
    df["month"] = df["service_date_dt"].dt.month
    df["week_of_year"] = df["service_date_dt"].dt.isocalendar().week.astype(int)
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)

    # Filter out closure days for demand modeling (closures have deterministic 0 demand)
    df = df[~df["is_closure_day"]].copy()
    return df


def train_and_evaluate_models(
    db: Session,
    censoring_strategy: str = "exclude_censored_from_fit",
) -> ModelVersion:
    if not _TRAINING_LOCK.acquire(blocking=False):
        raise RuntimeError("A model training job is already in progress. Please wait for it to finish.")

    start_time = time.time()
    logs: List[str] = []
    try:
        df = _build_feature_dataframe(db)
        if df.empty or df["service_date"].nunique() < 21:
            raise ValueError("Insufficient historical data for chronological train/val/holdout split (need at least 21 service days).")

        unique_dates = sorted(df["service_date"].unique())
        n_dates = len(unique_dates)
        train_end_idx = max(14, int(n_dates * 0.65))
        val_end_idx = max(train_end_idx + 3, int(n_dates * 0.825))
        if val_end_idx >= n_dates:
            val_end_idx = n_dates - 2
            train_end_idx = max(10, val_end_idx - 4)

        train_dates = set(unique_dates[:train_end_idx])
        val_dates = set(unique_dates[train_end_idx:val_end_idx])
        holdout_dates = set(unique_dates[val_end_idx:])

        train_raw = df[df["service_date"].isin(train_dates)].copy()
        val_raw = df[df["service_date"].isin(val_dates)].copy()
        holdout_raw = df[df["service_date"].isin(holdout_dates)].copy()

        censored_train_count = int(train_raw["is_censored"].sum())
        censored_val_count = int(val_raw["is_censored"].sum())
        censored_holdout_count = int(holdout_raw["is_censored"].sum())

        logs.append(f"Total non-closure rows: {len(df)} across {n_dates} days.")
        logs.append(
            f"Chronological split -> Train: {len(train_dates)}d ({len(train_raw)} rows), "
            f"Val: {len(val_dates)}d ({len(val_raw)} rows), Holdout: {len(holdout_dates)}d ({len(holdout_raw)} rows)."
        )
        logs.append(
            f"Stock-out censored rows detected -> Train: {censored_train_count}, Val: {censored_val_count}, Holdout: {censored_holdout_count}."
        )

        # FR-03 Stock-out censoring handling:
        # Exclude censored rows from target fitting so the model does NOT learn observed_sales == true_demand on stock-outs.
        if censoring_strategy == "exclude_censored_from_fit":
            train_fit = train_raw[~train_raw["is_censored"]].copy()
            if len(train_fit) < 20:
                train_fit = train_raw.copy()
                logs.append("Warning: Very few uncensored rows; falling back to all rows with censoring warning.")
            else:
                logs.append(
                    f"Censoring strategy '{censoring_strategy}': excluded {censored_train_count} censored rows from target fit; "
                    f"retained {len(train_fit)} uncensored rows."
                )
        else:
            train_fit = train_raw.copy()
            train_fit["units_sold"] = np.where(
                train_fit["is_censored"],
                np.round(train_fit["units_sold"] * 1.15),
                train_fit["units_sold"],
            )
            logs.append(f"Censoring strategy '{censoring_strategy}': applied +15% right-tail imputation on {censored_train_count} censored rows.")

        # Evaluate validation & holdout primarily on uncensored rows so true demand accuracy is fairly measured
        val_eval = val_raw[~val_raw["is_censored"]].copy()
        if val_eval.empty:
            val_eval = val_raw.copy()
        holdout_eval = holdout_raw[~holdout_raw["is_censored"]].copy()
        if holdout_eval.empty:
            holdout_eval = holdout_raw.copy()

        # --- Candidate Baselines ---
        item_means = train_fit.groupby("item_code")["units_sold"].mean().to_dict()
        global_mean = float(train_fit["units_sold"].mean())
        dow_means = train_fit.groupby(["item_code", "day_of_week"])["units_sold"].mean().to_dict()

        def pred_hist_mean(sub_df: pd.DataFrame) -> np.ndarray:
            return sub_df["item_code"].map(item_means).fillna(global_mean).to_numpy()

        def pred_rolling7(sub_df: pd.DataFrame) -> np.ndarray:
            fallback = sub_df["item_code"].map(item_means).fillna(global_mean)
            return sub_df["rolling_7_mean"].fillna(fallback).to_numpy()

        def pred_seasonal_dow(sub_df: pd.DataFrame) -> np.ndarray:
            preds = []
            for _, row in sub_df.iterrows():
                val = dow_means.get((row["item_code"], row["day_of_week"]))
                if val is None:
                    val = item_means.get(row["item_code"], global_mean)
                preds.append(val)
            return np.array(preds, dtype=float)

        # --- Candidate ML Models ---
        preprocessor = ColumnTransformer(
            transformers=[
                ("num", SimpleImputer(strategy="median"), FEATURE_COLS_NUM),
                ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), FEATURE_COLS_CAT),
            ]
        )

        candidates: Dict[str, Any] = {
            "HistoricalMeanBaseline": ("baseline", pred_hist_mean),
            "Rolling7Baseline": ("baseline", pred_rolling7),
            "SeasonalDOWBaseline": ("baseline", pred_seasonal_dow),
            "RandomForest": (
                "ml",
                Pipeline(
                    [
                        ("prep", preprocessor),
                        ("model", RandomForestRegressor(n_estimators=160, max_depth=8, min_samples_leaf=2, random_state=42)),
                    ]
                ),
            ),
            "HistGradientBoosting": (
                "ml",
                Pipeline(
                    [
                        ("prep", preprocessor),
                        ("model", HistGradientBoostingRegressor(max_iter=150, max_depth=5, learning_rate=0.06, random_state=42)),
                    ]
                ),
            ),
        }

        try:
            from xgboost import XGBRegressor
            candidates["XGBoost"] = (
                "ml",
                Pipeline(
                    [
                        ("prep", preprocessor),
                        ("model", XGBRegressor(n_estimators=140, max_depth=4, learning_rate=0.06, random_state=42, verbosity=0)),
                    ]
                ),
            )
            logs.append("XGBoost detected and included in candidate evaluation.")
        except ImportError:
            logs.append("XGBoost not installed; evaluating scikit-learn RandomForest & HistGradientBoosting alongside baselines.")

        X_train = train_fit[FEATURE_COLS_NUM + FEATURE_COLS_CAT]
        y_train = train_fit["units_sold"].to_numpy(dtype=float)
        X_val = val_eval[FEATURE_COLS_NUM + FEATURE_COLS_CAT]
        y_val = val_eval["units_sold"].to_numpy(dtype=float)
        X_hold = holdout_eval[FEATURE_COLS_NUM + FEATURE_COLS_CAT]
        y_hold = holdout_eval["units_sold"].to_numpy(dtype=float)

        val_results = {}
        hold_results = {}
        fitted_pipelines = {}

        for name, (kind, model_obj) in candidates.items():
            if kind == "baseline":
                val_pred = np.clip(model_obj(val_eval), 0, None)
                hold_pred = np.clip(model_obj(holdout_eval), 0, None)
            else:
                model_obj.fit(X_train, y_train)
                fitted_pipelines[name] = model_obj
                val_pred = np.clip(model_obj.predict(X_val), 0, None)
                hold_pred = np.clip(model_obj.predict(X_hold), 0, None)

            val_m = _compute_metrics(y_val, val_pred)
            hold_m = _compute_metrics(y_hold, hold_pred)
            val_results[name] = (val_m, val_pred)
            hold_results[name] = (hold_m, hold_pred)
            logs.append(f"[{name}] Val MAE={val_m['mae']}, WAPE={val_m['wape']}% | Holdout MAE={hold_m['mae']}, WAPE={hold_m['wape']}%.")

        # Select best model strictly by validation MAE (never test/holdout data!)
        best_name = min(val_results.keys(), key=lambda k: val_results[k][0]["mae"])
        logs.append(f"Selected best model on validation MAE: {best_name} (Val MAE={val_results[best_name][0]['mae']}).")

        # Residual-based conformal 80% prediction intervals from validation residuals
        _, best_val_pred = val_results[best_name]
        val_residuals = y_val - best_val_pred
        q_low = float(np.quantile(val_residuals, 0.10))
        q_high = float(np.quantile(val_residuals, 0.90))
        # Ensure asymmetric interval is sensible around 0
        q_low = min(q_low, -3.0)
        q_high = max(q_high, 3.0)

        # Compute per-item residual intervals where sample size >= 4, else fallback to global
        item_quantiles: Dict[str, Tuple[float, float]] = {}
        val_eval_copy = val_eval.copy()
        val_eval_copy["residual"] = val_residuals
        for code, grp_df in val_eval_copy.groupby("item_code"):
            if len(grp_df) >= 4:
                ql = min(float(np.quantile(grp_df["residual"], 0.10)), -2.0)
                qh = max(float(np.quantile(grp_df["residual"], 0.90)), 2.0)
                item_quantiles[code] = (ql, qh)

        # Evaluate holdout interval coverage and per-item holdout errors for the selected model
        _, best_hold_pred = hold_results[best_name]
        hold_lowers = []
        hold_uppers = []
        for idx, (_, row) in enumerate(holdout_eval.iterrows()):
            ql, qh = item_quantiles.get(row["item_code"], (q_low, q_high))
            hold_lowers.append(max(0.0, best_hold_pred[idx] + ql))
            hold_uppers.append(min(float(row["max_prep_capacity"]), best_hold_pred[idx] + qh))
        hold_lowers = np.array(hold_lowers)
        hold_uppers = np.array(hold_uppers)
        coverage = float(np.mean((y_hold >= hold_lowers) & (y_hold <= hold_uppers)) * 100.0) if len(y_hold) > 0 else 0.0
        logs.append(f"Holdout 80%-target prediction interval coverage: {coverage:.1f}%.")

        per_item_holdout = {}
        hold_eval_copy = holdout_eval.copy()
        hold_eval_copy["pred"] = best_hold_pred
        for code, grp_df in hold_eval_copy.groupby("item_code"):
            m = _compute_metrics(grp_df["units_sold"].to_numpy(), grp_df["pred"].to_numpy())
            m["item_name"] = grp_df["item_name"].iloc[0]
            m["n_obs"] = int(len(grp_df))
            per_item_holdout[code] = m

        # Refit selected ML pipeline on Train + Val (still before Holdout or full uncensored up to latest for production)
        # Keep holdout metrics honest (evaluated strictly before seeing holdout)
        version_tag = datetime.now(timezone.utc).strftime("v%Y%m%d_%H%M%S")
        models_dir = Path(settings.MODELS_DIR)
        models_dir.mkdir(parents=True, exist_ok=True)
        artifact_path = models_dir / f"model_{version_tag}.joblib"

        # Save artifact bundle
        item_censoring_rates = df.groupby("item_code")["is_censored"].mean().to_dict()
        bundle = {
            "version_tag": version_tag,
            "selected_model": best_name,
            "pipeline": fitted_pipelines.get(best_name),
            "baselines": {
                "item_means": item_means,
                "global_mean": global_mean,
                "dow_means": dow_means,
            },
            "global_quantiles": (q_low, q_high),
            "item_quantiles": item_quantiles,
            "item_censoring_rates": item_censoring_rates,
            "feature_cols_num": FEATURE_COLS_NUM,
            "feature_cols_cat": FEATURE_COLS_CAT,
        }
        joblib.dump(bundle, artifact_path)

        duration = round(time.time() - start_time, 3)

        # Deactivate previous active models ONLY after artifact is safely saved
        db.query(ModelVersion).update({ModelVersion.is_active: False})

        mv = ModelVersion(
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
                    "censoring_strategy": censoring_strategy,
                    "interval_method": "Empirical Residual Conformal (10th-90th pct)",
                    "q_low": round(q_low, 2),
                    "q_high": round(q_high, 2),
                }
            ),
            training_log="\n".join(logs),
        )
        db.add(mv)
        db.flush()

        for cand_name in candidates.keys():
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
            details=f"Trained {best_name} ({version_tag}). Holdout MAE={hold_results[best_name][0]['mae']}, WAPE={hold_results[best_name][0]['wape']}%, Coverage={coverage:.1f}%.",
        )
        db.commit()
        db.refresh(mv)
        return mv
    finally:
        _TRAINING_LOCK.release()


def generate_forecasts_for_date(
    db: Session,
    target_date: date,
    meal_slot: Optional[str] = None,
    item_ids: Optional[List[int]] = None,
) -> List[Prediction]:
    active_model = (
        db.query(ModelVersion)
        .filter(ModelVersion.is_active == True, ModelVersion.status == "Trained")
        .order_by(ModelVersion.trained_at.desc())
        .first()
    )
    if not active_model:
        active_model = train_and_evaluate_models(db)

    bundle = joblib.load(active_model.artifact_path)
    selected_name = bundle["selected_model"]
    pipeline = bundle.get("pipeline")
    baselines = bundle["baselines"]
    q_low, q_high = bundle["global_quantiles"]
    item_quantiles = bundle["item_quantiles"]
    item_censoring_rates = bundle["item_censoring_rates"]

    # Check active (non-cancelled) events on target_date (AT-02!)
    planned_events = (
        db.query(Event)
        .filter(Event.event_date == target_date, Event.status != "Cancelled")
        .all()
    )
    is_closure = any(ev.event_type == "Closure" for ev in planned_events)
    is_exam = any(ev.event_type == "Exam" for ev in planned_events)
    is_holiday = any(ev.event_type == "Holiday" for ev in planned_events)
    has_campus_event = any(ev.event_type in ("Campus Event", "Special") for ev in planned_events)
    event_flag = 1 if (has_campus_event or is_exam) else 0

    # Historical records for lag computation (strictly before target_date)
    hist_df = _build_feature_dataframe(db)
    if not hist_df.empty:
        hist_df = hist_df[hist_df["service_date"] < target_date].copy()

    query = db.query(FoodItem).filter(FoodItem.is_active == True)
    if meal_slot:
        query = query.filter(FoodItem.meal_slot == meal_slot)
    if item_ids:
        query = query.filter(FoodItem.id.in_(item_ids))
    items = query.order_by(FoodItem.id.asc()).all()

    # Clear existing predictions for same target_date + item_ids to keep forecasts fresh
    item_id_list = [it.id for it in items]
    if item_id_list:
        db.query(Prediction).filter(
            Prediction.target_date == target_date,
            Prediction.item_id.in_(item_id_list),
        ).delete(synchronize_session=False)

    created_preds: List[Prediction] = []
    dt = pd.Timestamp(target_date)
    dow = int(dt.day_of_week)

    for item in items:
        if is_closure:
            pred_val = 0.0
            lower = 0.0
            upper = 0.0
            cens_warn = False
            cens_note = "Canteen closure scheduled on this date; demand set to 0."
        else:
            item_hist = hist_df[hist_df["item_id"] == item.id].sort_values("service_date") if not hist_df.empty else pd.DataFrame()
            if not item_hist.empty:
                lag_1 = float(item_hist["demand_for_lags"].iloc[-1])
                lag_7 = float(item_hist["demand_for_lags"].iloc[-7]) if len(item_hist) >= 7 else lag_1
                roll_7 = float(item_hist["demand_for_lags"].tail(7).mean())
                roll_14 = float(item_hist["demand_for_lags"].tail(14).mean())
                roll_std = float(item_hist["demand_for_lags"].tail(7).std()) if len(item_hist) >= 2 else 5.0
                if np.isnan(roll_std):
                    roll_std = 5.0
                prev_so_rate = float(item_hist["is_censored"].tail(7).mean())
            else:
                lag_1 = lag_7 = roll_7 = roll_14 = baselines["global_mean"]
                roll_std = 5.0
                prev_so_rate = 0.0

            row_df = pd.DataFrame(
                [
                    {
                        "day_of_week": dow,
                        "day_of_month": int(dt.day),
                        "month": int(dt.month),
                        "week_of_year": int(dt.isocalendar().week),
                        "is_weekend": 1 if dow >= 5 else 0,
                        "event_flag": event_flag,
                        "is_exam": 1 if is_exam else 0,
                        "is_holiday": 1 if is_holiday else 0,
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
                ]
            )

            if pipeline is not None:
                raw_pred = float(pipeline.predict(row_df[FEATURE_COLS_NUM + FEATURE_COLS_CAT])[0])
            elif selected_name == "SeasonalDOWBaseline":
                raw_pred = float(
                    baselines["dow_means"].get((item.item_code, dow), baselines["item_means"].get(item.item_code, baselines["global_mean"]))
                )
            elif selected_name == "Rolling7Baseline":
                raw_pred = roll_7
            else:
                raw_pred = float(baselines["item_means"].get(item.item_code, baselines["global_mean"]))

            # Apply documented event uplift adjustment if an active campus event has expected_impact_pct
            # and the tree model's binary event_flag needs scaling for magnitude
            if has_campus_event:
                max_ev_pct = max((ev.expected_impact_pct for ev in planned_events if ev.event_type in ("Campus Event", "Special")), default=0.0)
                if max_ev_pct > 0 and selected_name in ("HistoricalMeanBaseline", "Rolling7Baseline", "SeasonalDOWBaseline"):
                    raw_pred *= (1.0 + max_ev_pct / 100.0)
            elif is_holiday:
                raw_pred *= 0.50

            pred_val = round(max(0.0, min(float(item.max_prep_capacity), raw_pred)), 1)
            ql, qh = item_quantiles.get(item.item_code, (q_low, q_high))
            lower = round(max(0.0, pred_val + ql), 1)
            upper = round(min(float(item.max_prep_capacity), max(pred_val + 2.0, pred_val + qh)), 1)

            hist_cens_rate = float(item_censoring_rates.get(item.item_code, 0.0))
            cens_warn = hist_cens_rate >= 0.12 or prev_so_rate >= 0.25
            if cens_warn:
                cens_note = (
                    f"Stock-out censoring alert: {hist_cens_rate*100:.0f}% of historical days sold out early. "
                    "True unconstrained demand may exceed past observed sales; censored rows were excluded from target fitting."
                )
            else:
                cens_note = None

        pred = Prediction(
            model_version_id=active_model.id,
            target_date=target_date,
            meal_slot=item.meal_slot,
            item_id=item.id,
            predicted_demand=pred_val,
            lower_bound=lower,
            upper_bound=upper,
            uncertainty_method="Empirical Residual Conformal Interval (80% target coverage)",
            censoring_warning=cens_warn,
            censoring_note=cens_note,
            event_flag_used=bool(event_flag),
        )
        db.add(pred)
        created_preds.append(pred)

    db.commit()
    for p in created_preds:
        db.refresh(p)
    return created_preds
