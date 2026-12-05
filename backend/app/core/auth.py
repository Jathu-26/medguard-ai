"""Authentication, authorization and audit helpers."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime, timedelta
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.database import get_db
from app.models.auth import AuditLog, User
from app.models.patient import Patient, PatientReviewer
from app.models.document import MedicalDocument, ProcessingJob
from app.models.medical import SafetyAlert


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return "pbkdf2_sha256$600000$" + salt.hex() + "$" + digest.hex()


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, rounds, salt, digest = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(actual, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


def _key() -> bytes:
    key = get_settings().auth_secret
    if len(key) < 32:
        raise RuntimeError("AUTH_SECRET must contain at least 32 characters")
    return key.encode()


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def make_access_token(user: User) -> str:
    header = _b64(b'{"alg":"HS256","typ":"JWT"}')
    payload = _b64(json.dumps({"sub": user.id, "exp": int(time.time()) + 900, "iat": int(time.time()), "ver": user.token_version, "jti": secrets.token_hex(16)}, separators=(",", ":")).encode())
    signed = f"{header}.{payload}"
    signature = _b64(hmac.new(_key(), signed.encode(), hashlib.sha256).digest())
    return f"{signed}.{signature}"


def decode_access_token(token: str) -> dict:
    try:
        header, payload, signature = token.split(".")
        header_data = json.loads(base64.urlsafe_b64decode(header + "=" * (-len(header) % 4)))
        if (
            not isinstance(header_data, dict)
            or header_data.get("alg") != "HS256"
            or header_data.get("typ") != "JWT"
        ):
            raise ValueError("header")
        signed = f"{header}.{payload}"
        expected = _b64(hmac.new(_key(), signed.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise ValueError("signature")
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if data.get("exp", 0) <= time.time() or not isinstance(data.get("sub"), str):
            raise ValueError("expired")
        return data
    except (ValueError, UnicodeError, json.JSONDecodeError):
        raise HTTPException(401, "Invalid or expired access token")


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    authorization = request.headers.get("authorization", "")
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Authentication required")
    claims = decode_access_token(authorization[7:])
    user = db.get(User, claims["sub"])
    if user is None or not user.active or claims.get("ver") != user.token_version:
        raise HTTPException(401, "Authentication required")
    return user


def require_patient(db: Session, patient_id: str, user: User) -> Patient:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(404, "Patient not found")
    # Administrators can view all records; owners can access their own patients;
    # clinical reviewers require either ownership or an explicit PatientReviewer assignment.
    if user.role == "administrator" or patient.owner_id == user.id:
        return patient
    if user.role == "clinical_reviewer":
        assigned = (
            db.query(PatientReviewer)
            .filter(PatientReviewer.patient_id == patient.id, PatientReviewer.reviewer_id == user.id)
            .first()
        )
        if assigned is not None:
            return patient
    raise HTTPException(404, "Patient not found")


def authorize_resource(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)) -> User:
    method = request.method
    path = request.url.path
    if user.role == "clinical_reviewer":
        review = method == "PATCH" and "/alerts/" in path and path.endswith("/review")
        chat = method == "POST" and path.endswith("/chat")
        directory = method == "POST" and path.startswith("/api/provider-recommendations/")
        if method != "GET" and not (review or chat or directory):
            raise HTTPException(403, "Role does not permit this operation")
    elif user.role not in {"administrator", "healthcare_professional"}:
        raise HTTPException(403, "Role does not permit this operation")
    params = request.path_params
    patient_id = params.get("patient_id")
    if patient_id:
        require_patient(db, patient_id, user)
    doc_id = params.get("document_id")
    if doc_id:
        doc = db.get(MedicalDocument, doc_id)
        if doc is None:
            raise HTTPException(404, "Document not found")
        require_patient(db, doc.patient_id, user)
    job_id = params.get("job_id")
    if job_id:
        job = db.get(ProcessingJob, job_id)
        if job is None:
            raise HTTPException(404, "Job not found")
        require_patient(db, job.patient_id, user)
    alert_id = params.get("alert_id")
    if alert_id:
        alert = db.get(SafetyAlert, alert_id)
        if alert is None:
            raise HTTPException(404, "Alert not found")
        require_patient(db, alert.patient_id, user)
    return user


def audit(db: Session, request: Request, action: str, user_id: str | None, resource_type: str | None = None, resource_id: str | None = None, outcome: str = "success") -> None:
    db.add(AuditLog(user_id=user_id, action=action, resource_type=resource_type, resource_id=resource_id, outcome=outcome, request_id=getattr(request.state, "request_id", None)))
    db.commit()
