import hashlib
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr
from typing import Optional

import jwt
import httpx
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.logging_config import logger
from backend.app.core.rate_limit import SlidingWindowRateLimiter, rate_limit_upload
from backend.app.core.security import (
    ALGORITHM,
    create_access_token,
    get_current_user,
    hash_password,
    require_manager,
    verify_password,
)
from backend.app.database.init_db import seed_items_and_records
from backend.app.database.session import get_db
from backend.app.ml.feature_cache import invalidate_feature_cache
from backend.app.models.entities import (
    DailyRecord,
    Event,
    FoodItem,
    ManagerOverride,
    OtpCode,
    Prediction,
    PreparationPlan,
    SimulationResult,
    User,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()
otp_email_limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=600)
REFRESH_COOKIE_NAME = "sc_refresh_token"


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(..., description="Username or email address", examples=["manager"])
    password: str = Field(..., examples=["canteen-manager-demo"])
    remember_me: bool = True


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(..., min_length=5, max_length=160)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(default="manager", pattern="^(manager|viewer)$")

    @field_validator("password")
    @classmethod
    def check_strength(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must include at least one letter and one number.")
        return v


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
    auth_provider: str = "local"


def _normalize_email(raw: str) -> str:
    email = raw.strip().lower()
    if "@" not in email or "." not in email.split("@", 1)[1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    return email


def _hash_otp(email: str, code: str) -> str:
    return hashlib.sha256(f"{email}:{code}:{settings.JWT_SECRET_KEY}".encode("utf-8")).hexdigest()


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


def _token_for_user(user: User, response: Optional[Response] = None, remember_me: bool = True) -> TokenResponse:
    access_token = create_access_token(subject=user.username, role=user.role, expires_delta=timedelta(minutes=30))
    if response is not None:
        refresh_days = 14 if remember_me else 1
        refresh_token = create_access_token(
            subject=user.username, role=user.role, expires_delta=timedelta(days=refresh_days)
        )
        response.set_cookie(
            key=REFRESH_COOKIE_NAME,
            value=refresh_token,
            httponly=True,
            samesite="lax",
            secure=(settings.APP_ENV == "production"),
            max_age=refresh_days * 86400,
        )
    return TokenResponse(
        access_token=access_token,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        auth_provider=user.auth_provider,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    ident = payload.username.strip()
    user = (
        db.query(User)
        .filter(((User.username == ident) | (User.email == ident.lower())), User.is_active == True)
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")
    return _token_for_user(user, response, remember_me=payload.remember_me)


@router.post("/refresh", response_model=TokenResponse)
def refresh_session(
    response: Response,
    sc_refresh_token: Optional[str] = Cookie(default=None),
    db: Session = Depends(get_db),
):
    if not sc_refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No refresh cookie present.")
    try:
        payload = jwt.decode(sc_refresh_token, settings.JWT_SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if not username:
            raise HTTPException(status_code=401, detail="Invalid refresh token.")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Expired or invalid refresh token.")
    user = db.query(User).filter(User.username == username, User.is_active == True).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found.")
    return _token_for_user(user, response, remember_me=True)


@router.post("/logout")
def logout_session(response: Response):
    response.delete_cookie(key=REFRESH_COOKIE_NAME)
    return {"status": "ok"}


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_with_password(payload: RegisterRequest, response: Response, db: Session = Depends(get_db)):
    email = _normalize_email(payload.email)
    if db.query(User).filter((User.email == email) | (User.username == email)).first():
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    user = User(
        username=email,
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        auth_provider="local",
        email_verified=False,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _token_for_user(user, response)


@router.post("/otp/request", dependencies=[Depends(rate_limit_upload)])
def request_email_otp(payload: OtpRequest, db: Session = Depends(get_db)):
    email = _normalize_email(payload.email)
    otp_email_limiter.check(f"otp:{email}")
    code = f"{secrets.randbelow(1_000_000):06d}"
    expires = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=10)

    # Invalidate previous unused OTPs for this email
    db.query(OtpCode).filter(OtpCode.email == email, OtpCode.used == False).update({OtpCode.used: True})
    db.add(OtpCode(email=email, code_hash=_hash_otp(email, code), purpose=payload.purpose, expires_at=expires))
    db.commit()

    if not _emailjs_configured() and not _smtp_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email service not configured. Set EMAILJS_* (recommended for Render) or SMTP_* in .env.",
        )

    try:
        _send_otp_email(email, code, payload.purpose)
    except Exception as exc:
        logger.exception("OTP email send failed for %s: %s", email, exc)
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


@router.post("/otp/verify", response_model=TokenResponse)
def verify_email_otp(payload: OtpVerifyRequest, response: Response, db: Session = Depends(get_db)):
    email = _normalize_email(payload.email)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    otp_row = (
        db.query(OtpCode)
        .filter(OtpCode.email == email, OtpCode.used == False)
        .order_by(OtpCode.created_at.desc())
        .first()
    )
    if not otp_row:
        raise HTTPException(status_code=400, detail="No active OTP found. Please request a new code.")
    if otp_row.expires_at < now:
        otp_row.used = True
        db.commit()
        raise HTTPException(status_code=400, detail="OTP has expired. Please request a new code.")
    if otp_row.attempts >= 5:
        otp_row.used = True
        db.commit()
        raise HTTPException(status_code=429, detail="Too many invalid OTP attempts. Please request a new code.")

    if otp_row.code_hash != _hash_otp(email, payload.otp.strip()):
        otp_row.attempts += 1
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid 6-digit OTP code.")

    otp_row.used = True
    user = db.query(User).filter((User.email == email) | (User.username == email)).first()
    if not user:
        user = User(
            username=email,
            email=email,
            full_name=email.split("@")[0].replace(".", " ").title(),
            password_hash=hash_password(secrets.token_urlsafe(24)),
            role="manager",
            auth_provider="otp",
            email_verified=True,
            is_active=True,
        )
        db.add(user)
    else:
        user.email_verified = True
    db.commit()
    db.refresh(user)
    return _token_for_user(user, response)


@router.post("/set-password")
def set_or_create_password(
    payload: SetPasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"status": "ok", "message": "Password updated successfully."}


@router.post("/google", response_model=TokenResponse)
def google_sign_in(payload: GoogleAuthRequest, response: Response, db: Session = Depends(get_db)):
    """
    Verify Google Identity Services ID token (or local dev Google simulation when
    GOOGLE_CLIENT_ID is unset in development mode).
    """
    email: Optional[str] = None
    full_name: Optional[str] = None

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
        info = resp.json()
        if settings.GOOGLE_CLIENT_ID and info.get("aud") != settings.GOOGLE_CLIENT_ID:
            raise HTTPException(status_code=401, detail="Google token audience mismatch.")
        if str(info.get("email_verified", "false")).lower() != "true":
            raise HTTPException(status_code=401, detail="Google email is not verified.")
        email = _normalize_email(info.get("email", ""))
        full_name = info.get("name") or email.split("@")[0]
    elif payload.demo_email and not settings.GOOGLE_CLIENT_ID and settings.APP_ENV != "production":
        email = _normalize_email(payload.demo_email)
        full_name = (payload.demo_name or email.split("@")[0]).strip()
    else:
        raise HTTPException(
            status_code=400,
            detail="Google ID token is required (configure GOOGLE_CLIENT_ID for production Google Sign-In).",
        )

    user = db.query(User).filter((User.email == email) | (User.username == email)).first()
    if not user:
        user = User(
            username=email,
            email=email,
            full_name=full_name,
            password_hash=hash_password(secrets.token_urlsafe(24)),
            role="manager",
            auth_provider="google",
            email_verified=True,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return _token_for_user(user, response)


@router.get("/config")
def get_auth_config():
    """Public auth capabilities for the login UI (never exposes secrets)."""
    return {
        "google_client_id": settings.GOOGLE_CLIENT_ID,
    }


@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    return {
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "auth_provider": user.auth_provider,
        "email_verified": user.email_verified,
        "is_active": user.is_active,
    }


@router.post("/demo-reset")
def reset_demo_data(
    db: Session = Depends(get_db),
    _manager: User = Depends(require_manager),
):
    """Manager-only one-click reset of demo synthetic + observed records."""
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
