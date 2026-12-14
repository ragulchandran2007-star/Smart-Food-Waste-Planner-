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
