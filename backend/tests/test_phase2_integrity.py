from datetime import date, timedelta
from pathlib import Path
from fastapi.testclient import TestClient


def test_regenerate_preserves_overridden_plans_and_history(client: TestClient, manager_headers: dict):
    target_date = (date.today() + timedelta(days=1)).isoformat()
    gen1 = client.post(
        "/api/v1/planner/generate",
        headers=manager_headers,
        json={"plan_date": target_date, "policy_name": "Balanced"},
    )
    assert gen1.status_code == 200
    first_plan = gen1.json()[0]

    new_qty = max(first_plan["recommended_qty"], 10)
    ov = client.post(
        f"/api/v1/planner/plans/{first_plan['id']}/override",
        headers=manager_headers,
        json={"final_qty": new_qty, "reason": "Keep override test", "manager_name": "Spoofed Name"},
    )
    assert ov.status_code == 200
    assert ov.json()["is_overridden"] is True

    # Regenerate same date: overridden plan and override history must survive
    gen2 = client.post(
        "/api/v1/planner/generate",
        headers=manager_headers,
        json={"plan_date": target_date, "policy_name": "Conservative"},
    )
    assert gen2.status_code == 200
    matching = [p for p in gen2.json() if p["item_id"] == first_plan["item_id"]]
    assert len(matching) == 1
    assert matching[0]["id"] == first_plan["id"]
    assert matching[0]["is_overridden"] is True
    assert matching[0]["final_qty"] == new_qty

    overrides = client.get("/api/v1/planner/overrides", headers=manager_headers).json()
    assert any(o["preparation_plan_id"] == first_plan["id"] for o in overrides)
    # Override manager_name must come from logged-in user, not payload spoof
    matched_ov = next(o for o in overrides if o["preparation_plan_id"] == first_plan["id"])
    assert matched_ov["manager_name"] != "Spoofed Name"


def test_csv_intra_file_duplicates_skipped_not_500(client: TestClient, manager_headers: dict):
    csv_body = (
        "service_date,meal_slot,item_id,units_prepared,units_sold,leftover_units\n"
        "2026-12-20,Breakfast,ITEM-001,80,75,5\n"
        "2026-12-20,Breakfast,ITEM-001,80,75,5\n"
    ).encode("utf-8")
    res = client.post(
        "/api/v1/daily-records/import/commit",
        headers=manager_headers,
        files={"file": ("dups.csv", csv_body, "text/csv")},
    )
    assert res.status_code == 200
    assert res.json()["inserted_rows"] == 1
    assert res.json()["skipped_duplicates"] == 1


def test_food_item_with_history_cannot_be_hard_deleted(client: TestClient, manager_headers: dict):
    items = client.get("/api/v1/food-items", headers=manager_headers).json()
    item_id = items[0]["id"]
    res = client.delete(f"/api/v1/food-items/{item_id}?hard_delete=true", headers=manager_headers)
    assert res.status_code == 400


def test_override_respects_shelf_life_safety_cap(client: TestClient, manager_headers: dict):
    items = client.get("/api/v1/food-items", headers=manager_headers).json()
    short_item = next(it for it in items if it["shelf_life_hours"] <= 4)
    target_date = (date.today() + timedelta(days=2)).isoformat()
    gen = client.post(
        "/api/v1/planner/generate",
        headers=manager_headers,
        json={"plan_date": target_date, "meal_slot": short_item["meal_slot"], "policy_name": "Balanced"},
    )
    assert gen.status_code == 200
    plan = next(p for p in gen.json() if p["item_id"] == short_item["id"])
    # Attempt to override to max_prep_capacity (above 85% shelf-life safety cap)
    res = client.post(
        f"/api/v1/planner/plans/{plan['id']}/override",
        headers=manager_headers,
        json={"final_qty": short_item["max_prep_capacity"], "reason": "Testing safety cap"},
    )
    assert res.status_code == 400


def test_forecast_limited_to_14_days_ahead(client: TestClient, manager_headers: dict):
    too_far = (date.today() + timedelta(days=20)).isoformat()
    res = client.post(
        "/api/v1/ml/forecast",
        headers=manager_headers,
        json={"target_date": too_far},
    )
    assert res.status_code == 400


def test_ready_reports_not_ready_when_model_file_missing(client: TestClient, manager_headers: dict):
    active = client.get("/api/v1/ml/models/active", headers=manager_headers).json()
    artifact = Path(active["artifact_path"])
    backup = artifact.read_bytes()
    try:
        artifact.unlink()
        ready = client.get("/ready")
        assert ready.status_code == 503
        assert ready.json()["model_ready"] is False
    finally:
        artifact.write_bytes(backup)


def test_accept_plan_persists_in_database(client: TestClient, manager_headers: dict):
    from datetime import date, timedelta

    plan_date = (date.today() + timedelta(days=1)).isoformat()
    gen = client.post(
        "/api/v1/planner/generate",
        headers=manager_headers,
        json={"plan_date": plan_date, "policy_name": "Balanced"},
    )
    assert gen.status_code == 200
    plans = gen.json()
    assert len(plans) >= 1
    target = next(p for p in plans if not p["is_overridden"])
    assert target["is_accepted"] is False

    acc = client.post(f"/api/v1/planner/plans/{target['id']}/accept", headers=manager_headers)
    assert acc.status_code == 200
    assert acc.json()["is_accepted"] is True

    listed = client.get(f"/api/v1/planner/plans?plan_date={plan_date}", headers=manager_headers).json()
    matched = [p for p in listed if p["id"] == target["id"]][0]
    assert matched["is_accepted"] is True
