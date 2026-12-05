"""Patient CRUD service."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import MedicalDocument, Patient, PatientReviewer
from app.schemas.patient import PatientCreate, PatientOut


def create_patient(db: Session, payload: PatientCreate, owner_id: str | None = None) -> PatientOut:
    known = json.dumps(payload.allergies) if payload.allergies else None
    patient = Patient(
        owner_id=owner_id,
        name=payload.name,
        date_of_birth=payload.date_of_birth,
        gender=payload.gender,
        reference_number=payload.reference_number,
        known_allergies=known,
    )
    db.add(patient)
    db.commit()
    db.refresh(patient)
    return to_out(db, patient)


def list_patients(db: Session, user=None) -> list[PatientOut]:
    query = db.query(Patient)
    if user is not None:
        if user.role == "clinical_reviewer":
            assigned_ids = db.query(PatientReviewer.patient_id).filter(PatientReviewer.reviewer_id == user.id)
            query = query.filter(or_(Patient.owner_id == user.id, Patient.id.in_(assigned_ids)))
        elif user.role != "administrator":
            query = query.filter(Patient.owner_id == user.id)
    patients = query.order_by(Patient.created_at.desc()).all()
    return [to_out(db, p) for p in patients]


def get_patient_or_404(db: Session, patient_id: str) -> Patient:
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient


def update_patient(db: Session, patient_id: str, payload: PatientCreate) -> PatientOut:
    patient = get_patient_or_404(db, patient_id)
    patient.name = payload.name
    patient.date_of_birth = payload.date_of_birth
    patient.gender = payload.gender
    patient.reference_number = payload.reference_number
    if payload.allergies is not None:
        patient.known_allergies = json.dumps(payload.allergies) if payload.allergies else None
    db.commit()
    db.refresh(patient)
    return to_out(db, patient)


def delete_patient(db: Session, patient_id: str) -> None:
    patient = get_patient_or_404(db, patient_id)
    docs = db.query(MedicalDocument).filter(MedicalDocument.patient_id == patient_id).all()
    upload_root = get_settings().upload_path.resolve()
    for doc in docs:
        if doc.stored_path:
            try:
                stored = Path(doc.stored_path).resolve()
                if stored.is_relative_to(upload_root) and stored.exists():
                    os.remove(stored)
            except (OSError, ValueError):
                pass
    patient_dir = (upload_root / patient_id).resolve()
    if patient_dir.is_relative_to(upload_root) and patient_dir.exists():
        shutil.rmtree(patient_dir, ignore_errors=True)
    db.delete(patient)
    db.commit()


def to_out(db: Session, patient: Patient) -> PatientOut:
    count = (
        db.query(func.count(MedicalDocument.id))
        .filter(MedicalDocument.patient_id == patient.id)
        .scalar()
        or 0
    )
    return PatientOut(
        id=patient.id,
        name=patient.name,
        date_of_birth=patient.date_of_birth,
        gender=patient.gender,
        reference_number=patient.reference_number,
        known_allergies=patient.known_allergies,
        document_count=count,
        created_at=patient.created_at,
    )
