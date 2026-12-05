"""Demo mode endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.demo_service import load_demo_patient
from app.core.auth import current_user
from app.models.auth import User
from app.models.patient import Patient

router = APIRouter(prefix="/api/demo", tags=["demo"])


@router.post("/patient")
def load_demo(patient_id: str | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)):
    new_id = load_demo_patient(db)
    db.get(Patient, new_id).owner_id = user.id
    db.commit()
    return {"id": new_id, "message": "Demo patient loaded successfully"}
