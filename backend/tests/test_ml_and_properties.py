from datetime import date
from hypothesis import given, settings as h_settings, strategies as st
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.database.init_db import seed_items_and_records
from backend.app.database.session import Base
from backend.app.ml.decision_engine import compute_newsvendor_expectations, recommend_preparation_quantity
from backend.app.ml.feature_cache import invalidate_feature_cache
from backend.app.ml.forecaster import _build_feature_dataframe, _run_rolling_origin_backtest
from backend.app.models.entities import CostAssumption, DailyRecord, FoodItem, Prediction
from backend.app.services.reconciliation import compute_reconciliation, detect_stock_out_censoring


@h_settings(max_examples=40, deadline=None)
@given(
    mu=st.floats(min_value=10.0, max_value=180.0),
    p_low=st.floats(min_value=0.0, max_value=40.0),
    p_delta=st.floats(min_value=0.0, max_value=80.0),
)
def test_newsvendor_properties_hypothesis(mu: float, p_low: float, p_delta: float):
    p_high = p_low + p_delta
    item = FoodItem(
        id=1,
        item_code="ITEM-T",
        name="Test Dish",
        category="Lunch",
        meal_slot="Lunch",
        selling_price=100.0,
        preparation_cost=45.0,
        price_band="Standard",
        shelf_life_hours=6.0,
        perishability="Medium",
        min_prep_qty=10,
        max_prep_capacity=200,
        is_active=True,
    )
    pred = Prediction(
        id=1,
        model_version_id=1,
        target_date=date(2026, 12, 10),
        meal_slot="Lunch",
        item_id=1,
        predicted_demand=mu,
        lower_bound=max(0.0, mu - 15.0),
        upper_bound=min(200.0, mu + 18.0),
        uncertainty_method="Test",
        censoring_warning=False,
        event_flag_used=False,
    )
    assumption = CostAssumption(
        id=1,
        name="Test",
        shortage_penalty_per_unit=p_low,
        waste_disposal_cost_per_unit=3.0,
        conservative_service_level=0.50,
        balanced_service_level=0.72,
        high_demand_service_level=0.90,
        time_horizon_days=30,
        is_active=True,
    )
    residuals = [-15.0, -8.0, -3.0, 0.0, 4.0, 9.0, 16.0]

    rec_low = recommend_preparation_quantity(item, pred, assumption, "Balanced", p_low, residuals)
    rec_high = recommend_preparation_quantity(item, pred, assumption, "Balanced", p_high, residuals)

    q_low = rec_low["recommended_qty"]
    q_high = rec_high["recommended_qty"]

    assert item.min_prep_qty <= q_low <= item.max_prep_capacity
    assert item.min_prep_qty <= q_high <= item.max_prep_capacity
    assert q_low <= q_high  # Monotonic in shortage penalty

    for rec in (rec_low, rec_high):
        assert rec["expected_leftover"] >= 0.0
        assert rec["expected_shortage"] >= 0.0
        assert rec["expected_waste_cost"] >= 0.0
        assert rec["expected_lost_sales_cost"] >= 0.0
        assert rec["expected_total_cost"] >= 0.0


def test_no_future_leakage_and_regression_gate(tmp_path):
    db_path = tmp_path / "leak_test.db"
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
    Session = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = Session()
    try:
        db.add(CostAssumption(name="LeakTest", shortage_penalty_per_unit=25.0, waste_disposal_cost_per_unit=3.0))
        db.commit()
        seed_items_and_records(db)
        invalidate_feature_cache()

        # 1. Regression gate on 4-fold rolling-origin CV
        df_base = _build_feature_dataframe(db, censoring_strategy="naive")
        ro = _run_rolling_origin_backtest(df_base, censoring_strategy="naive", n_folds=4)
        best_cv_mae = min(v["cv_mae_mean"] for v in ro.values())
        assert best_cv_mae < ro["HistoricalMeanBaseline"]["cv_mae_mean"]
        assert best_cv_mae < ro["Rolling7Baseline"]["cv_mae_mean"]

        # 2. No future target leakage: altering future dates (> 2026-11-15) must NOT change lag features on 2026-11-15
        check_date = date(2026, 11, 15)
        before_rows = df_base[df_base["service_date"] == check_date].sort_values("item_code")
        before_lags = before_rows[["lag_1_demand", "lag_7_demand", "rolling_7_mean", "rolling_14_mean"]].to_numpy()

        db.query(DailyRecord).filter(DailyRecord.service_date > check_date).update({DailyRecord.units_sold: 999})
        db.commit()
        invalidate_feature_cache()

        df_mutated = _build_feature_dataframe(db, censoring_strategy="naive")
        after_rows = df_mutated[df_mutated["service_date"] == check_date].sort_values("item_code")
        after_lags = after_rows[["lag_1_demand", "lag_7_demand", "rolling_7_mean", "rolling_14_mean"]].to_numpy()

        assert (before_lags == after_lags).all()
    finally:
        db.close()


def test_reconciliation_and_censoring_unit_cases():
    assert compute_reconciliation(100, 80, 20, 0) == ("matched", 0)
    assert compute_reconciliation(100, 80, 16, 4) == ("matched", 0)
    assert compute_reconciliation(100, 80, 15, 0) == ("mismatch", 5)

    assert detect_stock_out_censoring(100, 100, 0, False, False) is True
    assert detect_stock_out_censoring(100, 95, 5, True, False) is True
    assert detect_stock_out_censoring(0, 0, 0, True, True) is False
    assert compute_newsvendor_expectations(0, 0.0, [0.0], 10.0, 20.0, 25.0, 3.0)["expected_total_cost"] == 0.0
