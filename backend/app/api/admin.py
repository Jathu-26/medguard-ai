"""Administrator-only identity and legacy-record assignment operations."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.core.auth import audit, current_user
from app.database import get_db
from app.models.auth import User, RefreshToken
from app.models.patient import Patient
from app.models.document import ProcessingJob, WorkerHeartbeat
from datetime import datetime, timedelta

router = APIRouter(prefix="/api/admin", tags=["administration"])
ROLES = {"administrator", "healthcare_professional", "clinical_reviewer"}


def admin_user(user: User = Depends(current_user)) -> User:
    if user.role != "administrator":
        raise HTTPException(403, "Administrator access required")
    return user


class UserChange(BaseModel):
    role: str | None = None
    active: bool | None = None


class PatientAssignment(BaseModel):
    owner_id: str


@router.get("/users")
def list_users(db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    return [{"id": u.id, "email": u.email, "role": u.role, "active": u.active} for u in db.query(User).order_by(User.email).all()]


@router.patch("/users/{user_id}")
def update_user(user_id: str, payload: UserChange, request: Request, db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    if payload.role is not None and payload.role not in ROLES:
        raise HTTPException(422, "Invalid role")
    if target.id == admin.id and (payload.active is False or (payload.role is not None and payload.role != "administrator")):
        raise HTTPException(400, "An administrator cannot disable or demote their own account")
    if payload.role is not None:
        target.role = payload.role
    if payload.active is not None:
        target.active = payload.active
    target.token_version += 1
    db.query(RefreshToken).filter(RefreshToken.user_id == target.id).update({RefreshToken.revoked: True})
    audit(db, request, "user_change", admin.id, "user", target.id)
    return {"id": target.id, "email": target.email, "role": target.role, "active": target.active}


@router.patch("/patients/{patient_id}/owner")
def assign_patient(patient_id: str, payload: PatientAssignment, request: Request, db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    patient = db.get(Patient, patient_id)
    owner = db.get(User, payload.owner_id)
    if patient is None or owner is None or not owner.active:
        raise HTTPException(404, "Patient or active user not found")
    patient.owner_id = owner.id
    audit(db, request, "patient_assignment", admin.id, "patient", patient.id)
    return {"patient_id": patient.id, "owner_id": owner.id}


@router.get("/unassigned-patients")
def unassigned_patients(db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    rows = db.query(Patient).filter(Patient.owner_id.is_(None)).order_by(Patient.created_at).limit(100).all()
    return [{"id": patient.id, "name": patient.name, "created_at": patient.created_at} for patient in rows]


@router.get("/worker-health")
def worker_health(db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    recent = datetime.utcnow() - timedelta(seconds=30)
    workers = db.query(WorkerHeartbeat).filter(WorkerHeartbeat.last_seen >= recent).all()
    return {"healthy": bool(workers), "active_workers": len(workers),
            "queued_jobs": db.query(ProcessingJob).filter(ProcessingJob.status == "queued").count()}
