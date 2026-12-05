"""Patient CRUD and care-team reviewer assignment endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.auth import audit, current_user
from app.database import get_db
from app.models.auth import User
from app.models.patient import PatientReviewer
from app.schemas.patient import PatientCreate, PatientOut
from app.services import patient_service

router = APIRouter(prefix="/api/patients", tags=["patients"])


class ReviewerAssignmentRequest(BaseModel):
    reviewer_id: str | None = None
    reviewer_email: str | None = None


@router.post("", response_model=PatientOut, status_code=201)
def create_patient(payload: PatientCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    patient = patient_service.create_patient(db, payload, user.id)
    audit(db, request, "patient_create", user.id, "patient", patient.id)
    return patient


@router.get("", response_model=list[PatientOut])
def list_patients(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return patient_service.list_patients(db, user)


@router.get("/{patient_id}", response_model=PatientOut)
def get_patient(patient_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    out = patient_service.to_out(db, patient_service.get_patient_or_404(db, patient_id))
    audit(db, request, "patient_read", user.id, "patient", patient_id)
    return out


@router.put("/{patient_id}", response_model=PatientOut)
def update_patient(patient_id: str, payload: PatientCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    patient = patient_service.update_patient(db, patient_id, payload)
    audit(db, request, "patient_update", user.id, "patient", patient_id)
    return patient


@router.delete("/{patient_id}", status_code=204)
def delete_patient(patient_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    patient_service.delete_patient(db, patient_id)
    audit(db, request, "patient_delete", user.id, "patient", patient_id)
    return None


@router.get("/{patient_id}/reviewers")
def list_patient_reviewers(patient_id: str, db: Session = Depends(get_db)):
    patient_service.get_patient_or_404(db, patient_id)
    rows = (
        db.query(PatientReviewer, User)
        .join(User, User.id == PatientReviewer.reviewer_id)
        .filter(PatientReviewer.patient_id == patient_id)
        .order_by(User.email)
        .all()
    )
    return [
        {
            "reviewer_id": user_row.id,
            "email": user_row.email,
            "role": user_row.role,
            "active": user_row.active,
            "assigned_at": link.created_at,
        }
        for link, user_row in rows
    ]


@router.post("/{patient_id}/reviewers", status_code=201)
def assign_patient_reviewer(
    patient_id: str,
    payload: ReviewerAssignmentRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    patient_service.get_patient_or_404(db, patient_id)
    reviewer: User | None = None
    if payload.reviewer_id:
        reviewer = db.get(User, payload.reviewer_id)
    elif payload.reviewer_email:
        reviewer = db.query(User).filter(User.email == payload.reviewer_email.strip().lower()).first()
    else:
        raise HTTPException(422, "Provide reviewer_id or reviewer_email")

    if reviewer is None or not reviewer.active:
        raise HTTPException(404, "Active reviewer account not found")
    if reviewer.role != "clinical_reviewer":
        raise HTTPException(422, "Assigned user must have the clinical_reviewer role")

    existing = (
        db.query(PatientReviewer)
        .filter(PatientReviewer.patient_id == patient_id, PatientReviewer.reviewer_id == reviewer.id)
        .first()
    )
    if existing is None:
        link = PatientReviewer(patient_id=patient_id, reviewer_id=reviewer.id, assigned_by=user.id)
        db.add(link)
        db.commit()
    audit(db, request, "patient_reviewer_assign", user.id, "patient", patient_id)
    return {"patient_id": patient_id, "reviewer_id": reviewer.id, "email": reviewer.email}


@router.delete("/{patient_id}/reviewers/{reviewer_id}", status_code=204)
def remove_patient_reviewer(
    patient_id: str,
    reviewer_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    patient_service.get_patient_or_404(db, patient_id)
    link = (
        db.query(PatientReviewer)
        .filter(PatientReviewer.patient_id == patient_id, PatientReviewer.reviewer_id == reviewer_id)
        .first()
    )
    if link is None:
        raise HTTPException(404, "Reviewer assignment not found")
    db.delete(link)
    db.commit()
    audit(db, request, "patient_reviewer_remove", user.id, "patient", patient_id)
    return None
