import io
import os
from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.database.session import Base, get_db
from backend.app.database.init_db import seed_items_and_records
from backend.app.main import app
from backend.app.models.entities import CostAssumption


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("db") / "test_canteen.db"
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    db.add(
        CostAssumption(
            name="Test Policy",
            shortage_penalty_per_unit=25.0,
            waste_disposal_cost_per_unit=3.0,
            conservative_service_level=0.50,
            balanced_service_level=0.72,
            high_demand_service_level=0.90,
            time_horizon_days=30,
            is_active=True,
        )
    )
    db.commit()
    seed_items_and_records(db)
    db.close()

    def override_get_db():
        s = TestingSessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_health_and_dashboard(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"

    dash = client.get("/api/v1/dashboard/summary?range_key=30d")
    assert dash.status_code == 200
    data = dash.json()
    assert data["has_data"] is True
    assert data["kpis"]["total_food_items"] == 8
    assert data["kpis"]["total_units_sold"] > 0
    assert data["kpis"]["stock_out_count"] > 0


def test_food_item_crud_and_validation(client: TestClient):
    # Invalid: prep cost >= selling price
    bad = client.post(
        "/api/v1/food-items",
        json={
            "item_code": "ITEM-BAD",
            "name": "Bad Item",
            "category": "Snacks",
            "meal_slot": "Snacks",
            "selling_price": 30,
            "preparation_cost": 35,
            "price_band": "Budget",
            "shelf_life_hours": 4,
            "perishability": "High",
            "min_prep_qty": 5,
            "max_prep_capacity": 50,
        },
    )
    assert bad.status_code == 422

    ok = client.post(
        "/api/v1/food-items",
        json={
            "item_code": "ITEM-099",
            "name": "Poha Plate",
            "category": "Breakfast",
            "meal_slot": "Breakfast",
            "selling_price": 35,
            "preparation_cost": 14,
            "price_band": "Budget",
            "shelf_life_hours": 3.5,
            "perishability": "High",
            "min_prep_qty": 10,
            "max_prep_capacity": 120,
        },
    )
    assert ok.status_code == 201
    item_id = ok.json()["id"]

    upd = client.put(f"/api/v1/food-items/{item_id}", json={"selling_price": 38})
    assert upd.status_code == 200
    assert upd.json()["selling_price"] == 38

    deact = client.delete(f"/api/v1/food-items/{item_id}")
    assert deact.status_code == 200


def test_reconciliation_and_csv_import_export(client: TestClient):
    # FR-01: mismatch should be flagged, not silently altered
    rec = client.post(
        "/api/v1/daily-records",
        json={
            "service_date": "2026-12-07",
            "meal_slot": "Lunch",
            "item_id": 3,
            "units_prepared": 100,
            "units_sold": 80,
            "leftover_units": 15,
            "other_disposal_units": 0,
            "stock_out_flag": False,
            "price_band": "Standard",
            "event_flag": False,
            "day_type": "Weekday",
            "data_source": "manual_log",
        },
    )
    assert rec.status_code == 201
    assert rec.json()["reconciliation_status"] == "mismatch"
    assert rec.json()["reconciliation_diff"] == 5

    # CSV preview & commit
    csv_body = (
        "service_date,meal_slot,item_id,units_prepared,units_sold,leftover_units,other_disposal_units,stock_out_flag,day_type,event_flag\n"
        "2026-12-07,Breakfast,ITEM-001,90,90,0,0,true,Weekday,false\n"
    ).encode("utf-8")
    prev = client.post("/api/v1/daily-records/import/preview", files={"file": ("test.csv", csv_body, "text/csv")})
    assert prev.status_code == 200
    assert prev.json()["valid_rows"] == 1

    comm = client.post("/api/v1/daily-records/import/commit", files={"file": ("test.csv", csv_body, "text/csv")})
    assert comm.status_code == 200
    assert comm.json()["inserted_rows"] == 1

    exp = client.get("/api/v1/daily-records/export/csv")
    assert exp.status_code == 200
    assert "service_date,meal_slot,item_id" in exp.text


def test_ml_training_and_at01_censoring(client: TestClient):
    res = client.post("/api/v1/ml/train", json={"censoring_strategy": "exclude_censored_from_fit"})
    assert res.status_code == 200
    mv = res.json()
    assert mv["is_active"] is True
    assert mv["training_rows"] > 0
    assert len(mv["metrics"]) >= 8
    assert os.path.exists(mv["artifact_path"])

    # AT-01: Chicken Biryani (ITEM-004) has frequent stock-outs -> forecast must include censoring warning
    fc = client.post("/api/v1/ml/forecast", json={"target_date": "2026-12-08"})
    assert fc.status_code == 200
    preds = fc.json()
    biryani = next(p for p in preds if p["item_code"] == "ITEM-004")
    assert biryani["censoring_warning"] is True
    assert "Stock-out censoring alert" in (biryani["censoring_note"] or "")
    assert biryani["lower_bound"] <= biryani["predicted_demand"] <= biryani["upper_bound"]


def test_at02_event_cancellation_changes_recommendation(client: TestClient):
    # 2026-12-09 has Planned 'Annual Cultural Fest Day 1'
    plan_before = client.post(
        "/api/v1/planner/generate",
        json={"plan_date": "2026-12-09", "policy_name": "Balanced"},
    )
    assert plan_before.status_code == 200
    before_map = {p["item_code"]: p for p in plan_before.json()}

    # Cancel the planned event
    events = client.get("/api/v1/events?status_filter=Planned").json()
    fest = next(e for e in events if e["event_date"] == "2026-12-09")
    canc = client.post(f"/api/v1/events/{fest['id']}/cancel")
    assert canc.status_code == 200
    assert canc.json()["status"] == "Cancelled"

    plan_after = client.post(
        "/api/v1/planner/generate",
        json={"plan_date": "2026-12-09", "policy_name": "Balanced"},
    )
    assert plan_after.status_code == 200
    after_map = {p["item_code"]: p for p in plan_after.json()}

    # At least one item's predicted demand or recommendation must respond to event cancellation
    changed = any(
        before_map[k]["predicted_demand"] != after_map[k]["predicted_demand"]
        or before_map[k]["recommended_qty"] != after_map[k]["recommended_qty"]
        for k in before_map
    )
    assert changed


def test_at03_shortage_penalty_and_manager_override(client: TestClient):
    sim_low = client.post(
        "/api/v1/simulator/run",
        json={"shortage_penalty_per_unit": 5.0, "waste_disposal_cost_per_unit": 3.0, "horizon_days": 30},
    )
    sim_high = client.post(
        "/api/v1/simulator/run",
        json={"shortage_penalty_per_unit": 80.0, "waste_disposal_cost_per_unit": 3.0, "horizon_days": 30},
    )
    assert sim_low.status_code == 200 and sim_high.status_code == 200
    bal_low = next(p for p in sim_low.json()["policies"] if p["policy_name"] == "Balanced")
    bal_high = next(p for p in sim_high.json()["policies"] if p["policy_name"] == "Balanced")

    assert bal_high["total_prepared"] > bal_low["total_prepared"]
    assert bal_high["total_expected_cost"] != bal_low["total_expected_cost"]

    # Manager override persistence
    plans = client.get("/api/v1/planner/plans?plan_date=2026-12-09").json()
    target_plan = plans[0]
    ov = client.post(
        f"/api/v1/planner/plans/{target_plan['id']}/override",
        json={"final_qty": target_plan["recommended_qty"] + 10, "reason": "Hostel mess closed tonight", "manager_name": "Chef Ravi"},
    )
    assert ov.status_code == 200
    assert ov.json()["is_overridden"] is True
    assert ov.json()["final_qty"] == target_plan["recommended_qty"] + 10


def test_eda_and_pdf_reports(client: TestClient):
    eda = client.get("/api/v1/reports/eda")
    assert eda.status_code == 200
    assert eda.json()["total_records"] > 400

    pdf = client.get("/api/v1/reports/generate?report_type=wastage&export_format=pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:4] == b"%PDF"
