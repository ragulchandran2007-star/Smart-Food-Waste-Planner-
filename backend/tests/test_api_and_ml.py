import os
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import get_settings
from backend.app.core.security import hash_password
from backend.app.database.init_db import seed_items_and_records
from backend.app.database.session import Base, get_db
from backend.app.main import app
from backend.app.ml.censoring import evaluate_censoring_strategies
from backend.app.ml.decision_engine import compute_newsvendor_expectations
from backend.app.ml.food_safety import apply_food_safety_constraints
from backend.app.models.entities import CostAssumption, User
from backend.app.services.csv_service import sanitize_csv_cell


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("db") / "test_canteen.db"
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    settings = get_settings()
    db.add(User(username=settings.DEMO_MANAGER_USER, password_hash=hash_password(settings.DEMO_MANAGER_PASSWORD), role="manager", is_active=True))
    db.add(User(username=settings.DEMO_VIEWER_USER, password_hash=hash_password(settings.DEMO_VIEWER_PASSWORD), role="viewer", is_active=True))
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


@pytest.fixture(scope="module")
def manager_headers(client: TestClient) -> dict:
    settings = get_settings()
    res = client.post("/api/v1/auth/login", json={"username": settings.DEMO_MANAGER_USER, "password": settings.DEMO_MANAGER_PASSWORD})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture(scope="module")
def viewer_headers(client: TestClient) -> dict:
    settings = get_settings()
    res = client.post("/api/v1/auth/login", json={"username": settings.DEMO_VIEWER_USER, "password": settings.DEMO_VIEWER_PASSWORD})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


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


def test_food_item_crud_and_validation(client: TestClient, manager_headers: dict):
    bad = client.post(
        "/api/v1/food-items",
        headers=manager_headers,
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
        headers=manager_headers,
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

    upd = client.put(f"/api/v1/food-items/{item_id}", headers=manager_headers, json={"selling_price": 38})
    assert upd.status_code == 200
    assert upd.json()["selling_price"] == 38

    deact = client.delete(f"/api/v1/food-items/{item_id}", headers=manager_headers)
    assert deact.status_code == 200


def test_reconciliation_and_csv_import_export(client: TestClient, manager_headers: dict):
    rec = client.post(
        "/api/v1/daily-records",
        headers=manager_headers,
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

    csv_body = (
        "service_date,meal_slot,item_id,units_prepared,units_sold,leftover_units,other_disposal_units,stock_out_flag,day_type,event_flag\n"
        "2026-12-07,Breakfast,ITEM-001,90,90,0,0,true,Weekday,false\n"
    ).encode("utf-8")
    prev = client.post("/api/v1/daily-records/import/preview", headers=manager_headers, files={"file": ("test.csv", csv_body, "text/csv")})
    assert prev.status_code == 200
    assert prev.json()["valid_rows"] == 1

    comm = client.post("/api/v1/daily-records/import/commit", headers=manager_headers, files={"file": ("test.csv", csv_body, "text/csv")})
    assert comm.status_code == 200
    assert comm.json()["inserted_rows"] == 1

    exp = client.get("/api/v1/daily-records/export/csv")
    assert exp.status_code == 200
    assert "service_date,meal_slot,item_id" in exp.text


def test_censoring_comparison_and_at01_em_higher_than_naive(client: TestClient, manager_headers: dict):
    # Verify 3-strategy censoring evaluation against ground truth
    comp_df = evaluate_censoring_strategies()
    assert set(comp_df["strategy"]) == {"naive", "exclude_censored", "em_censored_imputation"}

    # Train naive first and generate plan for ITEM-004 (Chicken Biryani)
    naive_res = client.post("/api/v1/ml/train", headers=manager_headers, json={"censoring_strategy": "naive"})
    assert naive_res.status_code == 200
    naive_plan = client.post(
        "/api/v1/planner/generate",
        headers=manager_headers,
        json={"plan_date": "2026-12-08", "policy_name": "Balanced"},
    ).json()
    biryani_naive = next(p for p in naive_plan if p["item_code"] == "ITEM-004")

    # Train EM censoring-aware model and verify higher recommended prep & censoring badge
    em_res = client.post("/api/v1/ml/train", headers=manager_headers, json={"censoring_strategy": "em_censored_imputation"})
    assert em_res.status_code == 200
    mv = em_res.json()
    assert mv["is_active"] is True
    assert os.path.exists(mv["artifact_path"])

    em_plan = client.post(
        "/api/v1/planner/generate",
        headers=manager_headers,
        json={"plan_date": "2026-12-08", "policy_name": "Balanced"},
    ).json()
    biryani_em = next(p for p in em_plan if p["item_code"] == "ITEM-004")

    assert biryani_em["censoring_warning"] is True
    assert "Stock-out censoring alert" in (biryani_em["censoring_note"] or "")
    assert biryani_em["predicted_demand"] >= biryani_naive["predicted_demand"]
    assert biryani_em["recommended_qty"] >= biryani_naive["recommended_qty"]


def test_at02_event_cancellation_directional_and_selective(client: TestClient, manager_headers: dict):
    # 2026-12-09 has Planned 'Annual Cultural Fest Day 1' affecting Lunch,Snacks (+30%)
    plan_before = client.post(
        "/api/v1/planner/generate",
        headers=manager_headers,
        json={"plan_date": "2026-12-09", "policy_name": "Balanced"},
    )
    assert plan_before.status_code == 200
    before_map = {p["item_code"]: p for p in plan_before.json()}

    events = client.get("/api/v1/events?status_filter=Planned").json()
    fest = next(e for e in events if e["event_date"] == "2026-12-09")
    canc = client.post(f"/api/v1/events/{fest['id']}/cancel", headers=manager_headers)
    assert canc.status_code == 200
    assert canc.json()["status"] == "Cancelled"

    plan_after = client.post(
        "/api/v1/planner/generate",
        headers=manager_headers,
        json={"plan_date": "2026-12-09", "policy_name": "Balanced"},
    )
    assert plan_after.status_code == 200
    after_map = {p["item_code"]: p for p in plan_after.json()}

    # Affected Lunch/Snacks items MUST drop meaningfully (>= 5% lower)
    assert after_map["ITEM-004"]["predicted_demand"] < before_map["ITEM-004"]["predicted_demand"] * 0.95
    assert after_map["ITEM-004"]["recommended_qty"] < before_map["ITEM-004"]["recommended_qty"]
    assert after_map["ITEM-006"]["predicted_demand"] < before_map["ITEM-006"]["predicted_demand"] * 0.95

    # Unaffected Breakfast item MUST remain unchanged
    assert after_map["ITEM-001"]["predicted_demand"] == before_map["ITEM-001"]["predicted_demand"]
    assert after_map["ITEM-001"]["recommended_qty"] == before_map["ITEM-001"]["recommended_qty"]


def test_at03_shortage_penalty_monotonic_and_override(client: TestClient, manager_headers: dict):
    sens = client.get("/api/v1/simulator/sensitivity?eval_penalty=25&horizon_days=30")
    assert sens.status_code == 200
    curve = sens.json()["curve"]
    preps = [pt["total_prepared"] for pt in curve]
    # Monotonically non-decreasing prepared quantity as shortage penalty rises 0 -> 100
    assert all(preps[i] <= preps[i + 1] for i in range(len(preps) - 1))
    assert preps[-1] > preps[0]
    assert len(sens.json()["break_even_penalties"]) == 8

    # Manager override persistence
    plans = client.get("/api/v1/planner/plans?plan_date=2026-12-09").json()
    target_plan = plans[0]
    ov = client.post(
        f"/api/v1/planner/plans/{target_plan['id']}/override",
        headers=manager_headers,
        json={"final_qty": target_plan["recommended_qty"] + 10, "reason": "Hostel mess closed tonight", "manager_name": "Chef Ravi"},
    )
    assert ov.status_code == 200
    assert ov.json()["is_overridden"] is True
    assert ov.json()["final_qty"] == target_plan["recommended_qty"] + 10


def test_newsvendor_matches_monte_carlo_within_2_pct():
    rng = np.random.default_rng(42)
    mu = 110.0
    residuals = np.array([-18, -12, -7, -3, 0, 2, 5, 9, 14, 21], dtype=float)
    qty = 115
    prep_cost, margin, penalty, disposal = 75.0, 65.0, 25.0, 3.0

    analytical = compute_newsvendor_expectations(qty, mu, residuals, prep_cost, margin, penalty, disposal)
    draws = np.maximum(0.0, mu + rng.choice(residuals, size=10000, replace=True))
    mc_leftover = float(np.mean(np.maximum(0.0, qty - draws)))
    mc_shortage = float(np.mean(np.maximum(0.0, draws - qty)))
    mc_total = mc_leftover * (prep_cost + disposal) + mc_shortage * (margin + penalty)

    rel_diff = abs(analytical["expected_total_cost"] - mc_total) / max(1.0, mc_total)
    assert rel_diff < 0.02


def test_food_safety_nfr01_constraints():
    res = apply_food_safety_constraints(
        raw_qty=180,
        min_prep_qty=20,
        max_prep_capacity=200,
        perishability="High",
        shelf_life_hours=3.0,
        upper_bound=120.0,
    )
    # 105% of 120 = 126
    assert res.constrained_qty == 126
    assert "NFR-01 High-perishability cap" in res.constraint_applied
    assert res.batch_suggestion is not None and "two batches" in res.batch_suggestion


def test_mentor_holdout_scoring_and_pdf_reports(client: TestClient, manager_headers: dict):
    holdout_csv = (
        "service_date,meal_slot,item_code,units_sold,is_censored\n"
        "2026-12-08,Lunch,ITEM-004,122,false\n"
        "2026-12-08,Breakfast,ITEM-001,95,false\n"
    ).encode("utf-8")
    mh = client.post("/api/v1/ml/mentor-holdout", headers=manager_headers, files={"file": ("mentor_holdout.csv", holdout_csv, "text/csv")})
    assert mh.status_code == 200
    assert mh.json()["rows_scored"] == 2
    assert "mae" in mh.json()["metrics"]

    pdf = client.get("/api/v1/reports/generate?report_type=wastage&export_format=pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:4] == b"%PDF"


def test_auth_roles_error_schema_and_csv_sanitization(client: TestClient, manager_headers: dict, viewer_headers: dict):
    # Unauthenticated write -> 401 with consistent error schema + X-Request-ID
    unauth = client.post("/api/v1/food-items", json={})
    assert unauth.status_code == 401
    assert "X-Request-ID" in unauth.headers
    assert unauth.json()["error"]["code"] == "HTTP_401"

    # Viewer role write -> 403
    forb = client.post("/api/v1/planner/generate", headers=viewer_headers, json={"plan_date": "2026-12-09", "policy_name": "Balanced"})
    assert forb.status_code == 403

    me = client.get("/api/v1/auth/me", headers=manager_headers)
    assert me.status_code == 200
    assert me.json()["role"] == "manager"

    # CSV formula injection protection
    assert sanitize_csv_cell("=CMD()") == "'=CMD()"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("Masala Dosa") == "Masala Dosa"


def test_all_endpoints_and_eda_coverage(client: TestClient, manager_headers: dict):
    # EDA JSON + Figures
    eda = client.get("/api/v1/reports/eda")
    assert eda.status_code == 200
    assert eda.json()["total_records"] > 0

    figs = client.post("/api/v1/reports/eda/figures", headers=manager_headers)
    assert figs.status_code == 200
    assert figs.json()["generated"] == 3

    # All 12 report types + CSV export
    for rtype in [
        "daily_sales", "weekly_sales", "monthly_sales", "item_demand",
        "wastage", "lost_sales", "forecast_accuracy", "model_comparison",
        "preparation_recommendations", "manager_overrides", "cost_simulation", "data_quality",
    ]:
        r = client.get(f"/api/v1/reports/generate?report_type={rtype}&export_format=json")
        assert r.status_code == 200
    csv_rep = client.get("/api/v1/reports/generate?report_type=wastage&export_format=csv")
    assert csv_rep.status_code == 200

    # Food items list/get & Daily records list/update/import-jobs
    items = client.get("/api/v1/food-items?search=Biryani").json()
    assert len(items) >= 1
    one = client.get(f"/api/v1/food-items/{items[0]['id']}")
    assert one.status_code == 200

    recs = client.get("/api/v1/daily-records?page=1&page_size=10").json()
    assert recs["total"] > 0
    rec_id = recs["items"][0]["id"]
    upd_rec = client.put(f"/api/v1/daily-records/{rec_id}", headers=manager_headers, json={"notes": "Verified audit"})
    assert upd_rec.status_code == 200
    assert client.get("/api/v1/daily-records/import/jobs").status_code == 200

    # Bad CSV upload rejected
    bad_csv = client.post("/api/v1/daily-records/import/preview", headers=manager_headers, files={"file": ("bad.txt", b"hello", "text/plain")})
    assert bad_csv.status_code == 400

    # Events create & update
    ev = client.post(
        "/api/v1/events",
        headers=manager_headers,
        json={"title": "Guest Lecture", "event_date": "2026-12-18", "event_type": "Special", "expected_impact_pct": 10.0, "affected_meal_slots": "Snacks"},
    )
    assert ev.status_code == 201
    ev_id = ev.json()["id"]
    assert client.put(f"/api/v1/events/{ev_id}", headers=manager_headers, json={"expected_impact_pct": 15.0}).status_code == 200

    # ML endpoints: active, history, censoring-comparison, forecasts
    assert client.get("/api/v1/ml/models/active").status_code == 200
    assert len(client.get("/api/v1/ml/models/history").json()) >= 1
    assert len(client.get("/api/v1/ml/censoring-comparison").json()) == 3
    assert client.post("/api/v1/ml/forecast", headers=manager_headers, json={"target_date": "2026-12-10"}).status_code == 200
    assert len(client.get("/api/v1/ml/forecasts?target_date=2026-12-10").json()) > 0

    # Planner overrides, assumptions, simulator history & /ready
    assert len(client.get("/api/v1/planner/overrides").json()) >= 1
    assert client.get("/api/v1/planner/assumptions").status_code == 200
    assert client.put("/api/v1/planner/assumptions", headers=manager_headers, json={"shortage_penalty_per_unit": 25.0}).status_code == 200
    assert client.get("/api/v1/simulator/history").status_code == 200
    assert client.get("/ready").status_code in (200, 503)


def test_register_email_otp_set_password_and_google_auth(client: TestClient, monkeypatch):
    # 1. Register with email + create password
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "chef.anita@campus.edu", "full_name": "Chef Anita", "password": "StrongPassword123", "role": "manager"},
    )
    assert reg.status_code == 201
    assert reg.json()["email"] == "chef.anita@campus.edu"

    # Login with email + password
    login_res = client.post("/api/v1/auth/login", json={"username": "chef.anita@campus.edu", "password": "StrongPassword123"})
    assert login_res.status_code == 200

    # 2. Request OTP (mock SMTP delivery and verify OTP is NEVER returned in API response)
    captured = {}
    from backend.app.api import auth as auth_mod
    monkeypatch.setattr(auth_mod.settings, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_USER", "noreply@campus.edu")
    monkeypatch.setattr(auth_mod.settings, "SMTP_PASSWORD", "app-password")

    def fake_send(to_email: str, code: str, purpose: str) -> bool:
        captured["to"] = to_email
        captured["code"] = code
        return True

    monkeypatch.setattr(auth_mod, "_send_otp_email", fake_send)

    otp_req = client.post("/api/v1/auth/otp/request", json={"email": "otp.user@campus.edu", "purpose": "login"})
    assert otp_req.status_code == 200
    assert "dev_otp_preview" not in otp_req.json()
    code = captured["code"]
    assert len(code) == 6

    bad_otp = client.post("/api/v1/auth/otp/verify", json={"email": "otp.user@campus.edu", "otp": "000000"})
    assert bad_otp.status_code == 400

    ok_otp = client.post("/api/v1/auth/otp/verify", json={"email": "otp.user@campus.edu", "otp": code})
    assert ok_otp.status_code == 200
    otp_headers = {"Authorization": f"Bearer {ok_otp.json()['access_token']}"}

    # 3. Create password after OTP verification
    set_pwd = client.post("/api/v1/auth/set-password", headers=otp_headers, json={"new_password": "NewOtpPassword99"})
    assert set_pwd.status_code == 200
    login_after_otp = client.post("/api/v1/auth/login", json={"username": "otp.user@campus.edu", "password": "NewOtpPassword99"})
    assert login_after_otp.status_code == 200

    # 4. Google Email ID sign-in (local dev mode when GOOGLE_CLIENT_ID is unset)
    monkeypatch.setattr(auth_mod.settings, "GOOGLE_CLIENT_ID", "")
    goog = client.post("/api/v1/auth/google", json={"demo_email": "canteen.lead@gmail.com", "demo_name": "Canteen Lead"})
    assert goog.status_code == 200
    assert goog.json()["auth_provider"] == "google"
    assert goog.json()["email"] == "canteen.lead@gmail.com"
    assert "sc_refresh_token" in goog.cookies

    # Public auth config endpoint exposes google_client_id safely
    monkeypatch.setattr(auth_mod.settings, "GOOGLE_CLIENT_ID", "demo-client-id.apps.googleusercontent.com")
    cfg = client.get("/api/v1/auth/config")
    assert cfg.status_code == 200
    assert cfg.json()["google_client_id"] == "demo-client-id.apps.googleusercontent.com"


def test_emailjs_otp_delivery_over_https(client: TestClient, monkeypatch):
    from backend.app.api import auth as auth_mod

    monkeypatch.setattr(auth_mod.settings, "EMAILJS_SERVICE_ID", "service_demo")
    monkeypatch.setattr(auth_mod.settings, "EMAILJS_TEMPLATE_ID", "template_otp")
    monkeypatch.setattr(auth_mod.settings, "EMAILJS_PUBLIC_KEY", "pub_key_123")
    monkeypatch.setattr(auth_mod.settings, "EMAILJS_PRIVATE_KEY", "priv_key_456")
    monkeypatch.setattr(auth_mod.settings, "SMTP_HOST", "")

    posted = {}

    class DummyResp:
        status_code = 200
        text = "OK"

    def fake_post(url, json=None, headers=None, timeout=None):
        posted["url"] = url
        posted["json"] = json
        return DummyResp()

    monkeypatch.setattr(auth_mod.httpx, "post", fake_post)

    res = client.post("/api/v1/auth/otp/request", json={"email": "render.user@gmail.com", "purpose": "login"})
    assert res.status_code == 200
    assert "dev_otp_preview" not in res.json()
    assert posted["url"] == "https://api.emailjs.com/api/v1.0/email/send"
    assert posted["json"]["service_id"] == "service_demo"
    assert posted["json"]["template_id"] == "template_otp"
    assert posted["json"]["user_id"] == "pub_key_123"
    assert posted["json"]["accessToken"] == "priv_key_456"
    assert posted["json"]["template_params"]["to_email"] == "render.user@gmail.com"
    assert len(posted["json"]["template_params"]["passcode"]) == 6

    # 5. Refresh cookie & logout
    ref = client.post("/api/v1/auth/refresh")
    assert ref.status_code == 200
    assert ref.json()["access_token"]
    assert client.post("/api/v1/auth/logout").status_code == 200

    # 6. Weak password & extra="forbid" rejected (422)
    weak = client.post("/api/v1/auth/register", json={"email": "w@campus.edu", "full_name": "Weak", "password": "onlyletters"})
    assert weak.status_code == 422
    mass_assign = client.post("/api/v1/auth/login", json={"username": "manager", "password": "x", "is_admin": True})
    assert mass_assign.status_code == 422
