import hashlib
import re
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr
from typing import Optional

import httpx
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.logging_config import logger
from backend.app.core.rate_limit import (
    SlidingWindowRateLimiter,
    auth_lockout,
    get_client_ip,
    rate_limit_auth_ip,
)
from backend.app.core.security import (
    bearer_scheme,
    create_access_token,
    create_refresh_token,
    decode_and_verify_token,
    get_current_user,
    hash_password,
    require_manager,
    revoke_raw_token,
    user_can_manage_org,
    verify_password,
)
from backend.app.database.init_db import seed_items_and_records
from backend.app.database.session import get_db
from backend.app.ml.feature_cache import invalidate_feature_cache
from backend.app.models.entities import (
    CostAssumption,
    DailyRecord,
    Event,
    FoodItem,
    ManagerOverride,
    ModelVersion,
    Organization,
    OtpCode,
    PreparationPlan,
    Prediction,
    SimulationResult,
    StaffInvite,
    User,
)

settings = get_settings()
router = APIRouter(prefix="/auth", tags=["Authentication"])
otp_email_limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=300)
REFRESH_COOKIE_NAME = "sc_refresh_token"


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(..., min_length=1, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = True


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(..., min_length=5, max_length=160)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    invite_token: Optional[str] = Field(default=None, min_length=16, max_length=256)

    @field_validator("password")
    @classmethod
    def check_strength(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must include at least one letter and one number.")
        return v


class InviteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(..., min_length=5, max_length=160)
    role: str = Field(default="viewer", pattern="^(manager|viewer)$")


class OtpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(..., min_length=5, max_length=160)
    purpose: str = Field(default="login", pattern="^(login|register|reset_password)$")


class OtpVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(..., min_length=5, max_length=160)
    otp: str = Field(..., min_length=6, max_length=6)


class SetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: Optional[str] = Field(default=None, min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_strength(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must include at least one letter and one number.")
        return v


class GoogleAuthRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id_token: Optional[str] = None
    demo_email: Optional[str] = None
    demo_name: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    email: Optional[str] = None
    full_name: Optional[str] = None
    role: str
    organization_id: int = 1
    can_manage: bool = False
    auth_provider: str = "local"


def _normalize_email(raw: str) -> str:
    email = raw.strip().lower()
    if "@" not in email or "." not in email.split("@", 1)[1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    return email


def _hash_otp(email: str, code: str) -> str:
    return hashlib.sha256(f"{email}:{code}:{settings.JWT_SECRET_KEY}".encode("utf-8")).hexdigest()


def _hash_invite(token: str) -> str:
    return hashlib.sha256(f"invite:{token}:{settings.JWT_SECRET_KEY}".encode("utf-8")).hexdigest()


def _emailjs_configured() -> bool:
    return bool(settings.EMAILJS_SERVICE_ID and settings.EMAILJS_TEMPLATE_ID and settings.EMAILJS_PUBLIC_KEY)


def _smtp_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD)


def _send_otp_via_emailjs(to_email: str, code: str, purpose: str) -> None:
    payload: dict = {
        "service_id": settings.EMAILJS_SERVICE_ID,
        "template_id": settings.EMAILJS_TEMPLATE_ID,
        "user_id": settings.EMAILJS_PUBLIC_KEY,
        "template_params": {
            "to_email": to_email,
            "email": to_email,
            "passcode": code,
            "otp_code": code,
            "purpose": purpose,
            "time": "10 minutes",
            "from_name": settings.APP_NAME,
            "reply_to": settings.SMTP_FROM_EMAIL if "@" in settings.SMTP_FROM_EMAIL else "",
        },
    }
    if settings.EMAILJS_PRIVATE_KEY:
        payload["accessToken"] = settings.EMAILJS_PRIVATE_KEY

    resp = httpx.post(
        "https://api.emailjs.com/api/v1.0/email/send",
        json=payload,
        headers={"Content-Type": "application/json"},
        timeout=10.0,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"EmailJS returned HTTP {resp.status_code}: {resp.text}")


def _send_otp_email(to_email: str, code: str, purpose: str) -> bool:
    if _emailjs_configured():
        _send_otp_via_emailjs(to_email, code, purpose)
        return True
    if not _smtp_configured():
        return False
    from_email = settings.SMTP_FROM_EMAIL
    if (not from_email or from_email == "noreply@smartcanteen.local") and "@" in settings.SMTP_USER:
        from_email = settings.SMTP_USER
    msg = EmailMessage()
    msg["Subject"] = f"Smart Canteen Verification Code ({code})"
    msg["From"] = from_email if "<" in from_email else formataddr((settings.APP_NAME, from_email))
    msg["To"] = to_email
    msg.set_content(
        f"Your Smart Canteen Food Waste Planner verification code for {purpose} is: {code}\n"
        "This code expires in 10 minutes. Do not share it with anyone."
    )
    smtp_password = (
        settings.SMTP_PASSWORD.replace(" ", "")
        if "gmail" in settings.SMTP_HOST.lower()
        else settings.SMTP_PASSWORD
    )
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
        server.starttls()
        server.login(settings.SMTP_USER, smtp_password)
        server.send_message(msg)
    return True


def _create_personal_organization(db: Session, email: str, full_name: str) -> int:
    """Provision an isolated organization and default cost profile for a new individual account."""
    local_part = email.split("@")[0] if "@" in email else email
    base_slug = re.sub(r"[^a-z0-9]+", "-", local_part.lower()).strip("-") or "canteen"
    slug = f"{base_slug[:40]}-{secrets.token_hex(4)}"
    org_name = f"{(full_name or local_part).strip()[:80]} Canteen"
    org = Organization(name=org_name, slug=slug)
    db.add(org)
    db.flush()
    db.add(
        CostAssumption(
            organization_id=org.id,
            name=f"Default Policy ({slug})"[:64],
            shortage_penalty_per_unit=25.0,
            waste_disposal_cost_per_unit=3.0,
            conservative_service_level=0.50,
            balanced_service_level=0.72,
            high_demand_service_level=0.90,
            time_horizon_days=30,
            is_active=True,
        )
    )
    db.flush()
    try:
        with db.begin_nested():
            seed_items_and_records(db, organization_id=int(org.id), commit=False)
    except Exception as exc:
        logger.warning("Default template seeding skipped for org %s: %s", org.id, exc)
    return int(org.id)


def _token_for_user(
    user: User,
    response: Optional[Response] = None,
    remember_me: bool = True,
    db: Optional[Session] = None,
) -> TokenResponse:
    access_token = create_access_token(subject=user.username, role=user.role, expires_delta=timedelta(minutes=30))
    if response is not None:
        refresh_token = create_refresh_token(
            subject=user.username, role=user.role, expires_delta=timedelta(hours=8)
        )
        # Omit max_age so the refresh cookie is a browser-session cookie (auto-clears on browser close)
        response.set_cookie(
            key=REFRESH_COOKIE_NAME,
            value=refresh_token,
            httponly=True,
            samesite="lax",
            secure=(settings.APP_ENV == "production"),
            path="/",
        )
    can_manage = user_can_manage_org(user, db) if db is not None else (user.role == "manager")
    return TokenResponse(
        access_token=access_token,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        organization_id=user.organization_id,
        can_manage=can_manage,
        auth_provider=user.auth_provider,
    )


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(rate_limit_auth_ip)])
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    ident = payload.username.strip()
    ip_key = f"login_ip:{get_client_ip(request)}"
    acct_key = f"login_acct:{ident.lower()}"
    auth_lockout.ensure_not_locked(ip_key)
    auth_lockout.ensure_not_locked(acct_key)

    user = (
        db.query(User)
        .filter(((User.username == ident) | (User.email == ident.lower())), User.is_active == True)
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        auth_lockout.record_failure(ip_key)
        auth_lockout.record_failure(acct_key)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    if not user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your email address before signing in.",
        )

    auth_lockout.reset(ip_key)
    auth_lockout.reset(acct_key)
    return _token_for_user(user, response, remember_me=payload.remember_me, db=db)


@router.post("/refresh", response_model=TokenResponse)
def refresh_session(
    response: Response,
    sc_refresh_token: Optional[str] = Cookie(default=None),
    db: Session = Depends(get_db),
):
    if not sc_refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No refresh cookie present.")
    _, user = decode_and_verify_token(sc_refresh_token, expected_type="refresh", db=db)
    revoke_raw_token(db, sc_refresh_token)
    return _token_for_user(user, response, remember_me=True, db=db)


@router.post("/logout")
def logout_session(
    response: Response,
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    sc_refresh_token: Optional[str] = Cookie(default=None),
    db: Session = Depends(get_db),
):
    if creds and creds.credentials:
        revoke_raw_token(db, creds.credentials)
    if sc_refresh_token:
        revoke_raw_token(db, sc_refresh_token)
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/")
    return {"status": "ok"}


@router.post("/invites", status_code=status.HTTP_201_CREATED)
def create_staff_invite(
    payload: InviteRequest,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    email = _normalize_email(payload.email)
    raw_token = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=48)
    db.query(StaffInvite).filter(StaffInvite.email == email, StaffInvite.used == False).update({StaffInvite.used: True})
    db.add(
        StaffInvite(
            organization_id=manager.organization_id,
            email=email,
            role=payload.role,
            token_hash=_hash_invite(raw_token),
            invited_by=manager.username,
            expires_at=expires,
        )
    )
    db.commit()
    return {
        "status": "invited",
        "email": email,
        "role": payload.role,
        "invite_token": raw_token,
        "expires_in_hours": 48,
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_with_password(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = _normalize_email(payload.email)
    if db.query(User).filter((User.email == email) | (User.username == email)).first():
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    assigned_role = "viewer"
    if payload.invite_token:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        invite = (
            db.query(StaffInvite)
            .filter(
                StaffInvite.token_hash == _hash_invite(payload.invite_token.strip()),
                StaffInvite.email == email,
                StaffInvite.used == False,
            )
            .first()
        )
        if not invite or invite.expires_at < now:
            raise HTTPException(status_code=400, detail="Invalid or expired staff invite token.")
        assigned_role = invite.role
        assigned_org_id = invite.organization_id
        invite.used = True
    else:
        assigned_org_id = _create_personal_organization(db, email, payload.full_name)

    user = User(
        organization_id=assigned_org_id,
        username=email,
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=assigned_role,
        auth_provider="local",
        email_verified=False,
        is_active=True,
    )
    db.add(user)
    db.commit()
    return {
        "status": "verification_required",
        "email": email,
        "role": assigned_role,
        "message": "Account created. Verify your email via OTP before signing in.",
    }


@router.post("/otp/request", dependencies=[Depends(rate_limit_auth_ip)])
def request_email_otp(payload: OtpRequest, request: Request, db: Session = Depends(get_db)):
    email = _normalize_email(payload.email)
    ip_key = f"otp_req_ip:{get_client_ip(request)}"
    otp_email_limiter.check(ip_key)
    otp_email_limiter.check(f"otp:{email}")
    code = f"{secrets.randbelow(1_000_000):06d}"
    expires = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=10)

    db.query(OtpCode).filter(OtpCode.email == email, OtpCode.used == False).update({OtpCode.used: True})
    db.add(OtpCode(email=email, code_hash=_hash_otp(email, code), purpose=payload.purpose, expires_at=expires))
    db.commit()

    if not _emailjs_configured() and not _smtp_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email service not configured. Set EMAILJS_* or SMTP_* in .env.",
        )

    try:
        _send_otp_email(email, code, payload.purpose)
    except Exception:
        logger.exception("OTP email send failed for %s", email)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to send OTP email. Check your EmailJS or SMTP credentials.",
        )

    return {
        "status": "sent",
        "email": email,
        "expires_in_seconds": 600,
        "message": f"A 6-digit verification code was sent to {email}. Check your inbox.",
    }


@router.post("/otp/verify", response_model=TokenResponse, dependencies=[Depends(rate_limit_auth_ip)])
def verify_email_otp(payload: OtpVerifyRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    email = _normalize_email(payload.email)
    ip_key = f"otp_ver_ip:{get_client_ip(request)}"
    acct_key = f"otp_ver_acct:{email}"
    auth_lockout.ensure_not_locked(ip_key)
    auth_lockout.ensure_not_locked(acct_key)

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    otp_row = (
        db.query(OtpCode)
        .filter(OtpCode.email == email, OtpCode.used == False)
        .order_by(OtpCode.created_at.desc())
        .first()
    )
    if not otp_row:
        auth_lockout.record_failure(ip_key)
        auth_lockout.record_failure(acct_key)
        raise HTTPException(status_code=400, detail="No active OTP found. Please request a new code.")
    if otp_row.expires_at < now:
        otp_row.used = True
        db.commit()
        raise HTTPException(status_code=400, detail="OTP has expired. Please request a new code.")
    if otp_row.attempts >= 5:
        otp_row.used = True
        db.commit()
        auth_lockout.record_failure(acct_key)
        raise HTTPException(status_code=429, detail="Too many invalid OTP attempts. Please request a new code.")

    if otp_row.code_hash != _hash_otp(email, payload.otp.strip()):
        otp_row.attempts += 1
        db.commit()
        auth_lockout.record_failure(ip_key)
        auth_lockout.record_failure(acct_key)
        raise HTTPException(status_code=400, detail="Invalid OTP code.")

    otp_row.used = True
    auth_lockout.reset(ip_key)
    auth_lockout.reset(acct_key)

    user = db.query(User).filter((User.email == email) | (User.username == email)).first()
    if not user:
        display_name = email.split("@")[0].replace(".", " ").title()
        org_id = _create_personal_organization(db, email, display_name)
        user = User(
            organization_id=org_id,
            username=email,
            email=email,
            full_name=display_name,
            password_hash=hash_password(secrets.token_urlsafe(24)),
            role="viewer",
            auth_provider="otp",
            email_verified=True,
            otp_verified_at=now,
            is_active=True,
        )
        db.add(user)
    else:
        user.email_verified = True
        user.otp_verified_at = now
    db.commit()
    db.refresh(user)
    return _token_for_user(user, response, db=db)


@router.post("/set-password", response_model=TokenResponse)
def set_password(
    payload: SetPasswordRequest,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    has_fresh_otp = (
        user.otp_verified_at is not None
        and (now - user.otp_verified_at) <= timedelta(minutes=10)
    )
    if payload.current_password:
        if not verify_password(payload.current_password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Current password is incorrect.")
    elif not has_fresh_otp:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Changing password requires your current password or a fresh OTP verification.",
        )

    user.password_hash = hash_password(payload.new_password)
    user.otp_verified_at = None
    user.token_valid_after = now
    db.commit()
    db.refresh(user)
    return _token_for_user(user, response, db=db)


@router.post("/google", response_model=TokenResponse, dependencies=[Depends(rate_limit_auth_ip)])
def google_sign_in(payload: GoogleAuthRequest, response: Response, db: Session = Depends(get_db)):
    if payload.id_token:
        try:
            resp = httpx.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": payload.id_token},
                timeout=10.0,
            )
        except Exception:
            raise HTTPException(status_code=502, detail="Unable to reach Google token verification service.")
        if resp.status_code != 200:
            raise HTTPException(status_code=401, detail="Invalid Google ID token.")
        try:
            info = resp.json()
        except Exception:
            raise HTTPException(status_code=502, detail="Invalid response from Google token verification service.")
        if settings.GOOGLE_CLIENT_ID and info.get("aud") != settings.GOOGLE_CLIENT_ID:
            raise HTTPException(status_code=401, detail="Google token audience mismatch.")
        if str(info.get("email_verified", "false")).lower() != "true":
            raise HTTPException(status_code=401, detail="Google email is not verified.")
        email = _normalize_email(info.get("email", ""))
        full_name = info.get("name") or email.split("@")[0]
    elif payload.demo_email and not settings.GOOGLE_CLIENT_ID and settings.is_demo_enabled:
        email = _normalize_email(payload.demo_email)
        full_name = (payload.demo_name or email.split("@")[0]).strip()
    else:
        raise HTTPException(
            status_code=400,
            detail="Google ID token is required (configure GOOGLE_CLIENT_ID for Google Sign-In).",
        )

    user = db.query(User).filter((func.lower(User.email) == email) | (func.lower(User.username) == email)).first()
    if user and not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")
    if not user:
        safe_name = str(full_name or "").strip()[:120] or email.split("@")[0][:120]
        org_id = _create_personal_organization(db, email, safe_name)
        user = User(
            organization_id=org_id,
            username=email[:64],
            email=email,
            full_name=safe_name,
            password_hash=hash_password(secrets.token_urlsafe(24)),
            role="viewer",
            auth_provider="google",
            email_verified=True,
            is_active=True,
        )
        db.add(user)
        try:
            db.commit()
            db.refresh(user)
        except IntegrityError:
            db.rollback()
            user = db.query(User).filter((func.lower(User.email) == email) | (func.lower(User.username) == email)).first()
            if not user:
                raise HTTPException(status_code=500, detail="Could not complete Google sign-in.")
    return _token_for_user(user, response, db=db)


@router.get("/config")
def get_auth_config():
    """Public auth capabilities for the login UI (never exposes secrets)."""
    return {
        "google_client_id": settings.GOOGLE_CLIENT_ID,
        "demo_mode": settings.is_demo_enabled,
    }


@router.get("/me")
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "organization_id": user.organization_id,
        "can_manage": user_can_manage_org(user, db),
        "auth_provider": user.auth_provider,
        "email_verified": user.email_verified,
        "is_active": user.is_active,
    }


@router.delete("/me")
def delete_my_account(
    response: Response,
    user: User = Depends(get_current_user),
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    sc_refresh_token: Optional[str] = Cookie(default=None),
    db: Session = Depends(get_db),
):
    """Permanently delete the authenticated user's account and revoke active tokens."""
    if creds and creds.credentials:
        revoke_raw_token(db, creds.credentials)
    if sc_refresh_token:
        revoke_raw_token(db, sc_refresh_token)

    org_id = user.organization_id
    db.delete(user)
    db.flush()

    if org_id and org_id != 1:
        remaining = db.query(User).filter(User.organization_id == org_id).count()
        if remaining == 0:
            org = db.query(Organization).filter(Organization.id == org_id).first()
            if org:
                db.delete(org)

    db.commit()
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/")
    return {"status": "deleted", "message": "Your account has been permanently deleted."}


@router.post("/load-sample-data")
def load_sample_data_for_workspace(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Populate the signed-in user's organization with labelled sample + observed spot-count data and train its model."""
    from backend.app.ml.forecaster import train_and_evaluate_models

    org_id = user.organization_id
    existing_items = db.query(FoodItem).filter(FoodItem.organization_id == org_id).count()
    if existing_items > 0:
        has_model = (
            db.query(ModelVersion.id)
            .filter(ModelVersion.organization_id == org_id, ModelVersion.is_active == True)
            .first()
            is not None
        )
        if not has_model:
            rec_days = (
                db.query(DailyRecord.service_date)
                .filter(DailyRecord.organization_id == org_id)
                .distinct()
                .count()
            )
            if rec_days >= 21:
                mv = train_and_evaluate_models(db, organization_id=org_id)
                return {
                    "status": "ok",
                    "already_populated": True,
                    "model_version": mv.version_tag,
                    "message": "Workspace dataset is ready and your forecast model has been trained.",
                }
        return {
            "status": "ok",
            "already_populated": True,
            "message": "Your workspace already contains menu items and records.",
        }

    seed_items_and_records(db, organization_id=org_id)
    invalidate_feature_cache(org_id)
    mv = train_and_evaluate_models(db, organization_id=org_id)
    return {
        "status": "ok",
        "already_populated": False,
        "model_version": mv.version_tag,
        "message": "Loaded 8 menu items, 56 days of labelled sample + spot-count records, events, and trained your forecast model.",
    }


@router.post("/demo-reset")
def reset_demo_data(
    db: Session = Depends(get_db),
    _manager: User = Depends(require_manager),
):
    """Demo-only one-click reset of demo synthetic + observed records."""
    if not settings.is_demo_enabled:
        raise HTTPException(status_code=404, detail="Demo reset is disabled.")
    db.query(ManagerOverride).delete()
    db.query(PreparationPlan).delete()
    db.query(Prediction).delete()
    db.query(SimulationResult).delete()
    db.query(DailyRecord).delete()
    db.query(Event).delete()
    db.query(FoodItem).delete()
    db.commit()
    seed_items_and_records(db)
    invalidate_feature_cache()
    return {"status": "ok", "message": "Demo dataset reset to seeded baseline."}
