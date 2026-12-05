"""Account registration and rotating sessions."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.auth import audit, current_user, hash_password, make_access_token, verify_password
from app.core.config import get_settings
from app.core.rate_limit import check_rate_limit, extract_client_ip
from app.database import get_db
from app.models.auth import LoginAttempt, RefreshToken, User

router = APIRouter(prefix="/api/auth", tags=["authentication"])

_EMAIL_RE = re.compile(r"^[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+$")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Credentials(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=12, max_length=128)
    invite_code: str | None = Field(default=None, max_length=128)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


def _verify_refresh_origin(request: Request) -> None:
    """Validate browser Origin/Referer on cookie-authenticated refresh calls against allowed CORS origins."""
    origin = request.headers.get("origin", "").strip()
    if not origin:
        referer = request.headers.get("referer", "").strip()
        if referer:
            parts = urlsplit(referer)
            if parts.scheme and parts.netloc:
                origin = f"{parts.scheme}://{parts.netloc}"
    if not origin:
        return
    allowed = {item.rstrip("/").lower() for item in get_settings().allowed_origins}
    if origin.rstrip("/").lower() not in allowed:
        raise HTTPException(403, "Cross-origin refresh request rejected")


def _email(value: str) -> str:
    value = value.strip().lower()
    if not _EMAIL_RE.match(value):
        raise HTTPException(422, "Invalid email address")
    return value


def _client_hash(request: Request) -> str:
    address = extract_client_ip(request)
    return hmac.new(get_settings().auth_secret.encode(), address.encode(), hashlib.sha256).hexdigest()


def _prune_old_attempts(db: Session, cutoff: datetime) -> None:
    db.query(LoginAttempt).filter(LoginAttempt.created_at < cutoff).delete(synchronize_session=False)


def _check_ip_limit(db: Session, request: Request) -> None:
    since = _utcnow() - timedelta(minutes=15)
    _prune_old_attempts(db, since)
    count = (
        db.query(LoginAttempt)
        .filter(LoginAttempt.client_hash == _client_hash(request), LoginAttempt.created_at >= since)
        .count()
    )
    if count >= 20:
        raise HTTPException(429, "Too many authentication attempts; try again later")


def _record_failure(db: Session, request: Request) -> None:
    cutoff = _utcnow() - timedelta(minutes=15)
    _prune_old_attempts(db, cutoff)
    db.add(LoginAttempt(client_hash=_client_hash(request)))
    db.commit()


def _issue(db: Session, response: Response, user: User) -> dict:
    raw = secrets.token_urlsafe(48)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hashlib.sha256(raw.encode()).hexdigest(),
            expires_at=_utcnow() + timedelta(days=7),
        )
    )
    db.commit()
    response.set_cookie(
        "medguard_refresh",
        raw,
        httponly=True,
        secure=get_settings().auth_cookie_secure,
        samesite="lax",
        max_age=604800,
        path="/api/auth",
    )
    return {
        "access_token": make_access_token(user),
        "token_type": "bearer",
        "user": {"id": user.id, "email": user.email, "role": user.role},
    }


@router.post("/register", status_code=201)
def register(payload: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    settings = get_settings()
    if not settings.public_registration_enabled:
        audit(db, request, "register", None, "user", None, "disabled")
        raise HTTPException(403, "Self-registration is disabled; contact an administrator")
    if settings.registration_invite_code:
        provided = (payload.invite_code or "").strip()
        if not provided or not hmac.compare_digest(provided, settings.registration_invite_code):
            _record_failure(db, request)
            audit(db, request, "register", None, "user", None, "invalid_invite")
            raise HTTPException(403, "A valid registration invite code is required")

    _check_ip_limit(db, request)
    email = _email(payload.email)
    if db.query(User).filter(User.email == email).first():
        # Equalize response timing and avoid explicit account enumeration
        hash_password(payload.password)
        _record_failure(db, request)
        audit(db, request, "register", None, "user", None, "rejected")
        raise HTTPException(400, "Unable to complete registration with the provided details")

    user = User(email=email, password_hash=hash_password(payload.password), role="healthcare_professional")
    db.add(user)
    db.commit()
    db.refresh(user)
    audit(db, request, "register", user.id, "user", user.id)
    return _issue(db, response, user)


@router.post("/login")
def login(payload: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    _check_ip_limit(db, request)
    user = db.query(User).filter(User.email == _email(payload.email)).first()
    now = _utcnow()
    if user and user.locked_until and user.locked_until > now:
        audit(db, request, "login", user.id, "user", user.id, "locked")
        raise HTTPException(429, "Too many login attempts; try again later")
    if not user or not verify_password(payload.password, user.password_hash) or not user.active:
        _record_failure(db, request)
        if user:
            user.failed_logins += 1
            if user.failed_logins >= 5:
                user.locked_until = now + timedelta(minutes=15)
                user.failed_logins = 0
        audit(db, request, "login", user.id if user else None, "user", user.id if user else None, "failed")
        raise HTTPException(401, "Invalid credentials")
    user.failed_logins = 0
    user.locked_until = None
    audit(db, request, "login", user.id, "user", user.id)
    return _issue(db, response, user)


@router.post("/refresh")
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    _verify_refresh_origin(request)
    check_rate_limit("auth_refresh", _client_hash(request), limit=30, window_seconds=60)
    raw = request.cookies.get("medguard_refresh", "")
    row = (
        db.query(RefreshToken)
        .filter(RefreshToken.token_hash == hashlib.sha256(raw.encode()).hexdigest())
        .first()
        if raw
        else None
    )
    if row and row.revoked:
        user = db.get(User, row.user_id)
        if user:
            user.token_version += 1
            db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update({RefreshToken.revoked: True})
            audit(db, request, "refresh_reuse", user.id, "user", user.id, "denied")
        raise HTTPException(401, "Invalid refresh token")
    if not row or row.expires_at <= _utcnow():
        raise HTTPException(401, "Invalid refresh token")
    user = db.get(User, row.user_id)
    if not user or not user.active:
        raise HTTPException(401, "Invalid refresh token")
    row.revoked = True
    db.commit()
    return _issue(db, response, user)


@router.post("/logout")
def logout(request: Request, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    raw = request.cookies.get("medguard_refresh", "")
    if raw:
        row = (
            db.query(RefreshToken)
            .filter(
                RefreshToken.token_hash == hashlib.sha256(raw.encode()).hexdigest(),
                RefreshToken.user_id == user.id,
            )
            .first()
        )
        if row:
            row.revoked = True
    user.token_version += 1
    db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update({RefreshToken.revoked: True})
    audit(db, request, "logout", user.id, "user", user.id)
    response.delete_cookie("medguard_refresh", path="/api/auth")
    return {"ok": True}


@router.post("/change-password")
def change_password(
    payload: PasswordChange,
    request: Request,
    response: Response,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    check_rate_limit("auth_password_change", user.id, limit=10, window_seconds=300)
    if not verify_password(payload.current_password, user.password_hash):
        audit(db, request, "password_change", user.id, "user", user.id, "failed")
        raise HTTPException(401, "Current password is incorrect")
    if payload.current_password == payload.new_password:
        raise HTTPException(422, "New password must differ from your current password")
    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    user.failed_logins = 0
    user.locked_until = None
    db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update({RefreshToken.revoked: True})
    audit(db, request, "password_change", user.id, "user", user.id)
    return _issue(db, response, user)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email, "role": user.role}
