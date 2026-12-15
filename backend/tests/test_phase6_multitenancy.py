from fastapi.testclient import TestClient


def test_cross_tenant_isolation_between_organizations(client: TestClient, manager_headers: dict):
    from backend.app.core.security import create_access_token, hash_password
    from backend.app.database.session import get_db
    from backend.app.main import app
    from backend.app.models.entities import CostAssumption, FoodItem, Organization, User

    override = app.dependency_overrides[get_db]
    db = next(override())
    try:
        org_b = Organization(name="North Campus Canteen", slug="north-campus")
        db.add(org_b)
        db.flush()

        mgr_b = User(
            username="mgr_north@campus.edu",
            email="mgr_north@campus.edu",
            full_name="North Manager",
            password_hash=hash_password("NorthPass123"),
            role="manager",
            email_verified=True,
            is_active=True,
            organization_id=org_b.id,
        )
        db.add(mgr_b)
        db.add(
            CostAssumption(
                organization_id=org_b.id,
                name="North Policy",
                shortage_penalty_per_unit=30.0,
                waste_disposal_cost_per_unit=3.0,
                conservative_service_level=0.50,
                balanced_service_level=0.72,
                high_demand_service_level=0.90,
                time_horizon_days=30,
                is_active=True,
            )
        )
        # Same item_code ITEM-001 in Org B must be allowed (tenant-scoped unique constraint)
        org_b_item = FoodItem(
            organization_id=org_b.id,
            item_code="ITEM-001",
            name="North Special Poha",
            category="Breakfast",
            meal_slot="Breakfast",
            selling_price=45.0,
            preparation_cost=15.0,
            shelf_life_hours=4.0,
            perishability="High",
            min_prep_qty=10,
            max_prep_capacity=120,
            price_band="Budget",
            is_active=True,
        )
        db.add(org_b_item)
        db.commit()
        db.refresh(org_b_item)
        org_b_item_id = org_b_item.id
        org_b_token = create_access_token(subject=mgr_b.username, role="manager")
    finally:
        db.close()

    headers_b = {"Authorization": f"Bearer {org_b_token}"}

    # Org B only sees its own item, not Org A's 8 items
    items_b = client.get("/api/v1/food-items", headers=headers_b).json()
    assert len(items_b) == 1
    assert items_b[0]["name"] == "North Special Poha"

    # Org A cannot read, edit, or delete Org B's item
    assert client.get(f"/api/v1/food-items/{org_b_item_id}", headers=manager_headers).status_code == 404
    assert client.put(f"/api/v1/food-items/{org_b_item_id}", headers=manager_headers, json={"name": "Hijacked"}).status_code == 404
    assert client.delete(f"/api/v1/food-items/{org_b_item_id}", headers=manager_headers).status_code == 404

    # Org B sees 0 daily records (does not leak Org A's 448 records)
    recs_b = client.get("/api/v1/daily-records", headers=headers_b).json()
    assert recs_b["total"] == 0
    dash_b = client.get("/api/v1/dashboard/summary?range_key=30d", headers=headers_b).json()
    assert dash_b["kpis"]["total_food_items"] == 1
    assert dash_b["kpis"]["total_units_sold"] == 0

    # Events isolation: Org B sees 0 events initially, creates its own, Org A cannot cancel it
    assert client.get("/api/v1/events", headers=headers_b).json() == []
    ev_resp = client.post(
        "/api/v1/events",
        headers=headers_b,
        json={
            "event_date": "2026-12-20",
            "title": "North Cultural Fest",
            "event_type": "Campus Event",
            "expected_impact_pct": 20.0,
        },
    )
    assert ev_resp.status_code == 201
    ev_b_id = ev_resp.json()["id"]
    assert client.post(f"/api/v1/events/{ev_b_id}/cancel", headers=manager_headers).status_code == 404

    # Reports & active model isolation
    rep_b = client.get("/api/v1/reports/generate?report_type=wastage", headers=headers_b).json()
    assert rep_b["rows"] == []
    active_b = client.get("/api/v1/models/active", headers=headers_b)
    assert active_b.status_code == 404


def _clear_rate_limits():
    from backend.app.api import auth as auth_mod
    from backend.app.core.rate_limit import auth_ip_limiter
    from backend.app.database.session import SessionLocal
    from backend.app.models.entities import RateLimitHit

    auth_ip_limiter._hits.clear()
    auth_mod.otp_email_limiter._hits.clear()
    db_rl = SessionLocal()
    try:
        db_rl.query(RateLimitHit).delete(synchronize_session=False)
        db_rl.commit()
    finally:
        db_rl.close()


def test_different_email_signups_get_separate_organizations(client: TestClient, monkeypatch):
    from backend.app.api import auth as auth_mod

    _clear_rate_limits()

    monkeypatch.setattr(auth_mod.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_USER", "noreply@example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_PASSWORD", "test-pass")
    codes = {}

    def fake_send(to_email: str, code: str, purpose: str) -> bool:
        codes[to_email] = code
        return True

    monkeypatch.setattr(auth_mod, "_send_otp_email", fake_send)

    # User 1 signs up via /register and verifies via OTP
    r1 = client.post(
        "/api/v1/auth/register",
        json={"email": "alice.canteen@campus.edu", "full_name": "Alice", "password": "AlicePassword123"},
    )
    assert r1.status_code == 201
    assert client.post("/api/v1/auth/otp/request", json={"email": "alice.canteen@campus.edu", "purpose": "login"}).status_code == 200
    v1 = client.post("/api/v1/auth/otp/verify", json={"email": "alice.canteen@campus.edu", "otp": codes["alice.canteen@campus.edu"]})
    assert v1.status_code == 200
    tok1 = v1.json()["access_token"]

    # User 2 signs in via OTP directly
    assert client.post("/api/v1/auth/otp/request", json={"email": "bob.canteen@campus.edu", "purpose": "login"}).status_code == 200
    v2 = client.post("/api/v1/auth/otp/verify", json={"email": "bob.canteen@campus.edu", "otp": codes["bob.canteen@campus.edu"]})
    assert v2.status_code == 200
    tok2 = v2.json()["access_token"]

    me1 = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok1}"}).json()
    me2 = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok2}"}).json()
    assert me1["organization_id"] != 1
    assert me2["organization_id"] != 1
    assert me1["organization_id"] != me2["organization_id"]

    # Neither user sees Org 1's 8 seeded items
    assert client.get("/api/v1/food-items", headers={"Authorization": f"Bearer {tok1}"}).json() == []
    assert client.get("/api/v1/food-items", headers={"Authorization": f"Bearer {tok2}"}).json() == []
    _clear_rate_limits()


def test_load_sample_data_populates_only_caller_organization(client: TestClient, monkeypatch):
    from backend.app.api import auth as auth_mod

    _clear_rate_limits()
    monkeypatch.setattr(auth_mod.settings, "DEMO_MODE", False)
    monkeypatch.setattr(auth_mod.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_USER", "noreply@example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_PASSWORD", "test-pass")
    codes = {}

    def fake_send(to_email: str, code: str, purpose: str) -> bool:
        codes[to_email] = code
        return True

    monkeypatch.setattr(auth_mod, "_send_otp_email", fake_send)

    assert client.post("/api/v1/auth/otp/request", json={"email": "sample.one@campus.edu", "purpose": "login"}).status_code == 200
    v1 = client.post("/api/v1/auth/otp/verify", json={"email": "sample.one@campus.edu", "otp": codes["sample.one@campus.edu"]})
    assert v1.status_code == 200
    h1 = {"Authorization": f"Bearer {v1.json()['access_token']}"}

    assert client.post("/api/v1/auth/otp/request", json={"email": "sample.two@campus.edu", "purpose": "login"}).status_code == 200
    v2 = client.post("/api/v1/auth/otp/verify", json={"email": "sample.two@campus.edu", "otp": codes["sample.two@campus.edu"]})
    assert v2.status_code == 200
    h2 = {"Authorization": f"Bearer {v2.json()['access_token']}"}

    # Both start empty
    assert client.get("/api/v1/food-items", headers=h1).json() == []
    assert client.get("/api/v1/food-items", headers=h2).json() == []

    # User 1 loads sample dataset even when DEMO_MODE is False
    res = client.post("/api/v1/auth/load-sample-data", headers=h1)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "ok"
    assert body["already_populated"] is False
    assert body["model_version"]

    # User 1 now has 8 items, daily records, events, and an active model
    assert len(client.get("/api/v1/food-items", headers=h1).json()) == 8
    assert client.get("/api/v1/daily-records?page=1&page_size=5", headers=h1).json()["total"] > 0
    assert len(client.get("/api/v1/events", headers=h1).json()) >= 1
    assert client.get("/api/v1/ml/models/active", headers=h1).status_code == 200

    # Calling again is idempotent
    res_again = client.post("/api/v1/auth/load-sample-data", headers=h1)
    assert res_again.status_code == 200
    assert res_again.json()["already_populated"] is True

    # User 1 can edit and delete sample items, daily records, and events
    sample_items = client.get("/api/v1/food-items", headers=h1).json()
    first_item = sample_items[0]
    assert client.put(f"/api/v1/food-items/{first_item['id']}", headers=h1, json={"selling_price": first_item["selling_price"] + 5}).status_code == 200
    assert client.delete(f"/api/v1/food-items/{first_item['id']}", headers=h1).status_code == 200

    sample_recs = client.get("/api/v1/daily-records?page=1&page_size=5", headers=h1).json()
    first_rec = sample_recs["items"][0]
    assert client.put(f"/api/v1/daily-records/{first_rec['id']}", headers=h1, json={"notes": "Edited sample"}).status_code == 200
    assert client.delete(f"/api/v1/daily-records/{first_rec['id']}", headers=h1).status_code == 200

    sample_events = client.get("/api/v1/events", headers=h1).json()
    first_ev = sample_events[0]
    assert client.put(f"/api/v1/events/{first_ev['id']}", headers=h1, json={"title": "Edited Event"}).status_code == 200
    assert client.delete(f"/api/v1/events/{first_ev['id']}", headers=h1).status_code == 200

    # User 2's organization remains completely empty
    assert client.get("/api/v1/food-items", headers=h2).json() == []
    assert client.get("/api/v1/daily-records?page=1&page_size=5", headers=h2).json()["total"] == 0
    _clear_rate_limits()


def test_manual_data_creation_in_new_organization(client: TestClient, monkeypatch):
    from backend.app.api import auth as auth_mod

    _clear_rate_limits()
    monkeypatch.setattr(auth_mod.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_USER", "noreply@example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_PASSWORD", "test-pass")
    codes = {}

    def fake_send(to_email: str, code: str, purpose: str) -> bool:
        codes[to_email] = code
        return True

    monkeypatch.setattr(auth_mod, "_send_otp_email", fake_send)

    assert client.post("/api/v1/auth/otp/request", json={"email": "manual.owner@campus.edu", "purpose": "login"}).status_code == 200
    v = client.post("/api/v1/auth/otp/verify", json={"email": "manual.owner@campus.edu", "otp": codes["manual.owner@campus.edu"]})
    assert v.status_code == 200
    headers = {"Authorization": f"Bearer {v.json()['access_token']}"}

    # 1. Create two food items manually (same name as Org 1's Masala Dosa + decimal prices + whitespace)
    fi1 = client.post(
        "/api/v1/food-items",
        headers=headers,
        json={
            "item_code": " ITEM-001 ",
            "name": " Masala Dosa ",
            "category": " South Indian ",
            "meal_slot": "Breakfast",
            "selling_price": 52.5,
            "preparation_cost": 21.25,
            "price_band": "Budget",
            "shelf_life_hours": 3.5,
            "perishability": "High",
            "min_prep_qty": 10,
            "max_prep_capacity": 120,
        },
    )
    assert fi1.status_code == 201, fi1.text
    item1 = fi1.json()
    assert item1["item_code"] == "ITEM-001"
    assert item1["name"] == "Masala Dosa"

    fi2 = client.post(
        "/api/v1/food-items",
        headers=headers,
        json={
            "item_code": "ITEM-002",
            "name": "Idli Sambar",
            "category": "South Indian",
            "meal_slot": "Breakfast",
            "selling_price": 40.0,
            "preparation_cost": 16.0,
            "price_band": "Budget",
            "shelf_life_hours": 4.0,
            "perishability": "Medium",
            "min_prep_qty": 10,
            "max_prep_capacity": 150,
        },
    )
    assert fi2.status_code == 201, fi2.text

    # Updating item2 to item1's name returns 400 cleanly (not 500 IntegrityError)
    dup_upd = client.put(f"/api/v1/food-items/{fi2.json()['id']}", headers=headers, json={"name": "masala dosa"})
    assert dup_upd.status_code == 400

    # 2. Create a manual daily record for item1
    dr = client.post(
        "/api/v1/daily-records",
        headers=headers,
        json={
            "service_date": "2026-12-10",
            "meal_slot": "Breakfast",
            "item_id": item1["id"],
            "units_prepared": 50,
            "units_sold": 45,
            "leftover_units": 5,
            "other_disposal_units": 0,
        },
    )
    assert dr.status_code == 201, dr.text
    assert dr.json()["reconciliation_status"] == "matched"

    # 3. Create a manual event
    ev = client.post(
        "/api/v1/events",
        headers=headers,
        json={
            "title": "Campus Tech Day",
            "event_date": "2026-12-20",
            "event_type": "Campus Event",
            "expected_impact_pct": 25.0,
            "affected_meal_slots": "Breakfast,Lunch",
        },
    )
    assert ev.status_code == 201, ev.text

    # 4. Cost assumptions auto-initialize for new organizations (no 404/500)
    ca = client.get("/api/v1/planner/assumptions", headers=headers)
    assert ca.status_code == 200, ca.text
    ca_upd = client.put("/api/v1/planner/assumptions", headers=headers, json={"shortage_penalty_per_unit": 30.0})
    assert ca_upd.status_code == 200, ca_upd.text
    assert ca_upd.json()["shortage_penalty_per_unit"] == 30.0

    # 5. Generating a plan with < 21 days of manual history returns a clear 400 (not 500)
    gen = client.post(
        "/api/v1/planner/generate",
        headers=headers,
        json={"plan_date": "2026-12-16", "policy_name": "Balanced"},
    )
    assert gen.status_code == 400, gen.text
    assert "21 service days" in gen.json()["detail"]
    _clear_rate_limits()
