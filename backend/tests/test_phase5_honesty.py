import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


def test_minimum_history_required_for_training(tmp_path):
    from backend.app.database.session import Base
    from backend.app.ml.feature_cache import invalidate_feature_cache
    from backend.app.ml.forecaster import train_and_evaluate_models
    from backend.app.models.entities import FoodItem

    invalidate_feature_cache()

    db_file = tmp_path / "tiny.db"
    eng = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    TinySession = sessionmaker(bind=eng)
    s = TinySession()
    try:
        s.add(
            FoodItem(
                item_code="ITEM-T1",
                name="Test Dosa",
                category="Breakfast",
                meal_slot="Breakfast",
                selling_price=50.0,
                preparation_cost=20.0,
                shelf_life_hours=4.0,
                perishability="High",
                min_prep_qty=10,
                max_prep_capacity=100,
                price_band="Medium",
                is_active=True,
            )
        )
        s.commit()
        with pytest.raises(ValueError, match="21"):
            train_and_evaluate_models(s)
    finally:
        s.close()
        eng.dispose()


def test_models_active_reports_dow_baseline_and_real_vs_sample_counts(client: TestClient, manager_headers: dict):
    tr = client.post("/api/v1/ml/train", headers=manager_headers, json={"censoring_strategy": "em_censored_imputation"})
    assert tr.status_code == 200

    res = client.get("/api/v1/ml/models/active", headers=manager_headers)
    assert res.status_code == 200
    data = res.json()
    # Must include Day-of-Week baseline in metrics
    dow = [m for m in data["metrics"] if m["candidate_name"] == "SeasonalDOWBaseline" and m["split_name"] == "holdout"]
    assert len(dow) == 1

    # Must expose honest real-vs-sample history status
    status_res = client.get("/api/v1/ml/data-status", headers=manager_headers)
    assert status_res.status_code == 200
    st = status_res.json()
    assert st["min_real_history_days"] == 21
    assert st["real_history_days"] < 21
    assert st["has_sufficient_real_history"] is False
    assert st["accuracy_source_label"] == "sample_data"


def test_censoring_evidence_matches_investigation():
    from backend.app.ml.censoring import evaluate_censoring_strategies

    df = evaluate_censoring_strategies()
    by_strat = df.set_index("strategy").to_dict(orient="index")
    assert by_strat["em_censored_imputation"]["censored_mae_vs_true"] > by_strat["naive"]["censored_mae_vs_true"]
    assert by_strat["em_censored_imputation"]["holdout_true_mae"] < by_strat["naive"]["holdout_true_mae"]
