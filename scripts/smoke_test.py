"""
Post-deploy / Production Smoke Test (Phase 5)
Hits /health, /ready, SPA root /, logs in as manager, generates a prep plan,
and saves output to documentation/evidence/deploy_smoke_test.txt.
"""
import os
import sys
from datetime import date, timedelta
from pathlib import Path
import httpx


def run_smoke_test(base_url: str = "http://127.0.0.1:8000"):
    username = os.getenv("DEMO_MANAGER_USER", "manager")
    password = os.getenv("DEMO_MANAGER_PASSWORD", "canteen-manager-demo")
    target_date = (date.today() + timedelta(days=1)).isoformat()

    lines = [f"Smoke Test Target: {base_url}"]
    with httpx.Client(base_url=base_url, timeout=20.0) as client:
        r_health = client.get("/health")
        assert r_health.status_code == 200, f"/health failed: {r_health.text}"
        lines.append(f"GET /health -> {r_health.status_code} {r_health.json()}")

        r_ready = client.get("/ready")
        assert r_ready.status_code == 200, f"/ready failed: {r_ready.text}"
        lines.append(f"GET /ready -> {r_ready.status_code} {r_ready.json()}")

        r_spa = client.get("/")
        assert r_spa.status_code == 200 and "Smart Canteen" in r_spa.text
        lines.append(f"GET / (SPA) -> {r_spa.status_code} (HTML served)")

        r_login = client.post("/api/v1/auth/login", json={"username": username, "password": password})
        assert r_login.status_code == 200, f"Login failed: {r_login.text}"
        token = r_login.json()["access_token"]
        lines.append(f"POST /api/v1/auth/login -> 200 (role={r_login.json()['role']})")

        r_plan = client.post(
            "/api/v1/planner/generate",
            headers={"Authorization": f"Bearer {token}"},
            json={"plan_date": target_date, "policy_name": "Balanced"},
        )
        assert r_plan.status_code == 200, f"Plan generation failed: {r_plan.text}"
        plans = r_plan.json()
        assert len(plans) >= 1
        lines.append(f"POST /api/v1/planner/generate ({target_date}) -> 200 ({len(plans)} items planned)")

    out_path = Path("documentation/evidence/deploy_smoke_test.txt")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report = "\n".join(lines) + "\nSTATUS: PASS\n"
    out_path.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    run_smoke_test(url)
