"""Patient CRUD endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from app.core.auth import audit, current_user
from app.models.auth import User
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.patient import PatientCreate, PatientOut
from app.services import patient_service

router = APIRouter(prefix="/api/patients", tags=["patients"])


@router.post("", response_model=PatientOut, status_code=201)
def create_patient(payload: PatientCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    patient = patient_service.create_patient(db, payload, user.id)
    audit(db, request, "patient_create", user.id, "patient", patient.id)
    return patient


@router.get("", response_model=list[PatientOut])
def list_patients(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return patient_service.list_patients(db, user)


@router.get("/{patient_id}", response_model=PatientOut)
def get_patient(patient_id: str, db: Session = Depends(get_db)):
    return patient_service.to_out(db, patient_service.get_patient_or_404(db, patient_id))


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
