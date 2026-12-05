"""Account registration and rotating sessions."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.core.auth import audit, current_user, hash_password, make_access_token, verify_password
from app.database import get_db
from app.models.auth import RefreshToken, User, LoginAttempt
from app.core.config import get_settings

router = APIRouter(prefix="/api/auth", tags=["authentication"])


class Credentials(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=12, max_length=128)


def _email(value: str) -> str:
    value = value.strip().lower()
    if "@" not in value or value.startswith("@") or value.endswith("@"):
        raise HTTPException(422, "Invalid email address")
    return value


def _client_hash(request: Request) -> str:
    # Use the directly connected address. Forwarded headers are untrusted unless a
    # reverse proxy has been explicitly configured by the server operator.
    address = request.client.host if request.client else "unknown"
    return hmac.new(get_settings().auth_secret.encode(), address.encode(), hashlib.sha256).hexdigest()


def _check_ip_limit(db: Session, request: Request) -> None:
    since = datetime.utcnow() - timedelta(minutes=15)
    count = db.query(LoginAttempt).filter(LoginAttempt.client_hash == _client_hash(request), LoginAttempt.created_at >= since).count()
    if count >= 20:
        raise HTTPException(429, "Too many authentication attempts; try again later")


def _record_failure(db: Session, request: Request) -> None:
    db.add(LoginAttempt(client_hash=_client_hash(request)))
    db.commit()


def _issue(db: Session, response: Response, user: User) -> dict:
    raw = secrets.token_urlsafe(48)
    db.add(RefreshToken(user_id=user.id, token_hash=hashlib.sha256(raw.encode()).hexdigest(), expires_at=datetime.utcnow() + timedelta(days=7)))
    db.commit()
    from app.core.config import get_settings
    response.set_cookie("medguard_refresh", raw, httponly=True, secure=get_settings().auth_cookie_secure, samesite="lax", max_age=604800, path="/api/auth")
    return {"access_token": make_access_token(user), "token_type": "bearer", "user": {"id": user.id, "email": user.email, "role": user.role}}


@router.post("/register", status_code=201)
def register(payload: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    _check_ip_limit(db, request)
    email = _email(payload.email)
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "Account already exists")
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
    now = datetime.utcnow()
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
    raw = request.cookies.get("medguard_refresh", "")
    row = db.query(RefreshToken).filter(RefreshToken.token_hash == hashlib.sha256(raw.encode()).hexdigest()).first() if raw else None
    if row and row.revoked:
        user = db.get(User, row.user_id)
        if user:
            user.token_version += 1
            db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update({RefreshToken.revoked: True})
            audit(db, request, "refresh_reuse", user.id, "user", user.id, "denied")
        raise HTTPException(401, "Invalid refresh token")
    if not row or row.expires_at <= datetime.utcnow():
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
        row = db.query(RefreshToken).filter(RefreshToken.token_hash == hashlib.sha256(raw.encode()).hexdigest(), RefreshToken.user_id == user.id).first()
        if row:
            row.revoked = True
    user.token_version += 1
    db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update({RefreshToken.revoked: True})
    audit(db, request, "logout", user.id, "user", user.id)
    response.delete_cookie("medguard_refresh", path="/api/auth")
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email, "role": user.role}
