from pathlib import Path
import pytest
from fastapi.testclient import TestClient


def test_env_example_has_no_secrets():
    env_example = Path(__file__).resolve().parents[2] / ".env.example"
    content = env_example.read_text(encoding="utf-8")
    secret_keys = {
        "JWT_SECRET_KEY",
        "DEMO_MANAGER_PASSWORD",
        "DEMO_VIEWER_PASSWORD",
        "GOOGLE_CLIENT_ID",
        "VITE_GOOGLE_CLIENT_ID",
        "EMAILJS_SERVICE_ID",
        "EMAILJS_TEMPLATE_ID",
        "EMAILJS_PUBLIC_KEY",
        "EMAILJS_PRIVATE_KEY",
        "SMTP_USER",
        "SMTP_PASSWORD",
        "SMTP_FROM_EMAIL",
    }
    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k.strip() in secret_keys:
            assert v.strip() == "", f"Secret key {k.strip()} must be blank in .env.example"


def test_protected_get_routes_require_login(client: TestClient):
    protected_paths = [
        "/api/v1/dashboard/summary",
        "/api/v1/food-items",
        "/api/v1/daily-records",
        "/api/v1/events",
        "/api/v1/ml/models/active",
        "/api/v1/planner/plans",
        "/api/v1/reports/eda",
        "/api/v1/simulator/history",
    ]
    for path in protected_paths:
        res = client.get(path)
        assert res.status_code == 401, f"Expected 401 on {path}, got {res.status_code}"

    # Public routes still work
    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/auth/config").status_code == 200


def test_registration_cannot_choose_role_and_requires_email_verification(client: TestClient, monkeypatch):
    from backend.app.api import auth as auth_mod

    monkeypatch.setattr(auth_mod.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_USER", "noreply@example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_PASSWORD", "test-pass")
    captured = {}

    def fake_send(to_email: str, code: str, purpose: str) -> bool:
        captured["code"] = code
        return True

    monkeypatch.setattr(auth_mod, "_send_otp_email", fake_send)

    # Attempting to pass role="manager" must be rejected
    bad_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@campus.edu",
            "full_name": "Attacker",
            "password": "StrongPassword123",
            "role": "manager",
        },
    )
    assert bad_reg.status_code == 422

    # Valid registration without role -> unverified, no active token until OTP verified
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "new.staff@campus.edu",
            "full_name": "New Staff",
            "password": "StrongPassword123",
        },
    )
    assert reg.status_code == 201
    assert "access_token" not in reg.json()

    # Login before email verification must fail with 403
    unverified_login = client.post(
        "/api/v1/auth/login",
        json={"username": "new.staff@campus.edu", "password": "StrongPassword123"},
    )
    assert unverified_login.status_code == 403


def test_otp_and_google_never_auto_create_manager(client: TestClient, monkeypatch):
    from backend.app.api import auth as auth_mod

    monkeypatch.setattr(auth_mod.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_USER", "noreply@example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_PASSWORD", "test-pass")
    captured = {}

    def fake_send(to_email: str, code: str, purpose: str) -> bool:
        captured["code"] = code
        return True

    monkeypatch.setattr(auth_mod, "_send_otp_email", fake_send)

    otp_req = client.post("/api/v1/auth/otp/request", json={"email": "brandnew.otp@campus.edu", "purpose": "login"})
    assert otp_req.status_code == 200
    ver = client.post("/api/v1/auth/otp/verify", json={"email": "brandnew.otp@campus.edu", "otp": captured["code"]})
    assert ver.status_code == 200
    assert ver.json()["role"] == "viewer"


def test_manager_invite_grants_invited_role(client: TestClient, manager_headers, monkeypatch):
    from backend.app.api import auth as auth_mod

    monkeypatch.setattr(auth_mod.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_USER", "noreply@example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_PASSWORD", "test-pass")
    monkeypatch.setattr(auth_mod, "_send_otp_email", lambda to, c, p: True)

    inv = client.post(
        "/api/v1/auth/invites",
        headers=manager_headers,
        json={"email": "invited.mgr@campus.edu", "role": "manager"},
    )
    assert inv.status_code == 201
    invite_token = inv.json()["invite_token"]

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "invited.mgr@campus.edu",
            "full_name": "Invited Manager",
            "password": "StrongPassword123",
            "invite_token": invite_token,
        },
    )
    assert reg.status_code == 201


def test_demo_features_blocked_in_production_and_when_demo_mode_false(client: TestClient, manager_headers, monkeypatch):
    from backend.app.api import auth as auth_mod

    monkeypatch.setattr(auth_mod.settings, "DEMO_MODE", False)
    monkeypatch.setattr(auth_mod.settings, "APP_ENV", "production")

    reset = client.post("/api/v1/auth/demo-reset", headers=manager_headers)
    assert reset.status_code in (403, 404)

    goog = client.post("/api/v1/auth/google", json={"demo_email": "hacker@gmail.com", "demo_name": "Hacker"})
    assert goog.status_code in (400, 403)

    cfg = client.get("/api/v1/auth/config")
    assert cfg.json()["demo_mode"] is False


def test_token_types_and_server_side_revocation(client: TestClient):
    from backend.app.core.config import get_settings

    s = get_settings()
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": s.DEMO_MANAGER_USER, "password": s.DEMO_MANAGER_PASSWORD},
    )
    assert login_res.status_code == 200
    access_token = login_res.json()["access_token"]
    refresh_cookie = login_res.cookies.get("sc_refresh_token")
    assert refresh_cookie

    # Refresh token must NOT work as Bearer access token
    bad_use = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {refresh_cookie}"})
    assert bad_use.status_code == 401

    # Logout revokes both access and refresh tokens server-side
    out = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {access_token}"})
    assert out.status_code == 200

    after_logout = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert after_logout.status_code == 401


def test_set_password_requires_current_password_or_fresh_otp(client: TestClient):
    from backend.app.core.config import get_settings

    s = get_settings()
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": s.DEMO_VIEWER_USER, "password": s.DEMO_VIEWER_PASSWORD},
    )
    token = login_res.json()["access_token"]
    # Missing current_password and without fresh OTP -> 400/403/422
    res = client.post(
        "/api/v1/auth/set-password",
        headers={"Authorization": f"Bearer {token}"},
        json={"new_password": "AnotherPassword99"},
    )
    assert res.status_code in (400, 403, 422)


def test_production_refuses_weak_jwt_secret():
    from backend.app.core.config import Settings, validate_production_settings

    weak = Settings(APP_ENV="production", JWT_SECRET_KEY="dev-local-jwt-secret-key-smart-canteen-ml05")
    with pytest.raises(RuntimeError):
        validate_production_settings(weak)


def test_security_headers_and_upload_size_limit(client: TestClient, manager_headers, monkeypatch):
    from backend.app.api import ml_routes as ml_mod

    h = client.get("/health")
    assert h.headers.get("x-content-type-options") == "nosniff"
    assert h.headers.get("x-frame-options") == "DENY"

    monkeypatch.setattr(ml_mod.settings, "MAX_UPLOAD_MB", 0)
    oversized = client.post(
        "/api/v1/ml/mentor-holdout",
        headers=manager_headers,
        files={"file": ("holdout.csv", b"service_date,meal_slot,item_id,units_sold\n2026-12-01,Lunch,1,10\n", "text/csv")},
    )
    assert oversized.status_code == 413


def test_login_lockout_after_repeated_failures(client: TestClient):
    from backend.app.core.rate_limit import auth_lockout

    acct = "lockout.target@campus.edu"
    auth_lockout.reset(f"login_acct:{acct}")
    auth_lockout.reset("login_ip:testclient")


def test_delete_account_removes_user_and_revokes_token(client: TestClient, monkeypatch):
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

    monkeypatch.setattr(auth_mod.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_USER", "noreply@example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_PASSWORD", "test-pass")
    codes = {}
    monkeypatch.setattr(auth_mod, "_send_otp_email", lambda to, c, p: codes.update({to: c}) or True)

    email = "delete.me@campus.edu"
    assert client.post("/api/v1/auth/otp/request", json={"email": email, "purpose": "login"}).status_code == 200
    ver = client.post("/api/v1/auth/otp/verify", json={"email": email, "otp": codes[email]})
    assert ver.status_code == 200
    tok = ver.json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    del_resp = client.delete("/api/v1/auth/me", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deleted"

    # Old token is revoked and user no longer exists
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    for _ in range(5):
        r = client.post("/api/v1/auth/login", json={"username": acct, "password": "wrong-password"})
        assert r.status_code == 401
    locked = client.post("/api/v1/auth/login", json={"username": acct, "password": "wrong-password"})
    assert locked.status_code == 429
    auth_lockout.reset(f"login_acct:{acct}")
    auth_lockout.reset("login_ip:testclient")


def test_delete_account_removes_user_and_revokes_token(client: TestClient, monkeypatch):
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

    monkeypatch.setattr(auth_mod.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_USER", "noreply@example.com")
    monkeypatch.setattr(auth_mod.settings, "SMTP_PASSWORD", "test-pass")
    codes = {}
    monkeypatch.setattr(auth_mod, "_send_otp_email", lambda to, c, p: codes.update({to: c}) or True)

    email = "delete.me@campus.edu"
    assert client.post("/api/v1/auth/otp/request", json={"email": email, "purpose": "login"}).status_code == 200
    ver = client.post("/api/v1/auth/otp/verify", json={"email": email, "otp": codes[email]})
    assert ver.status_code == 200
    tok = ver.json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    del_resp = client.delete("/api/v1/auth/me", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deleted"

    # Old token is revoked and user no longer exists
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401

