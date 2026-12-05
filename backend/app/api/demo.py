"""Demo mode endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.auth import audit, current_user
from app.core.config import get_settings
from app.core.rate_limit import check_rate_limit
from app.database import get_db
from app.models.auth import User
from app.models.patient import Patient
from app.services.demo_service import load_demo_patient

router = APIRouter(prefix="/api/demo", tags=["demo"])


@router.post("/patient")
def load_demo(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if get_settings().environment.lower() == "production":
        audit(db, request, "demo_patient_load", user.id, "patient", None, "blocked_production")
        raise HTTPException(403, "Demo patient seeding is disabled in production")
    check_rate_limit("demo_seed", user.id, limit=10, window_seconds=60)
    new_id = load_demo_patient(db)
    patient = db.get(Patient, new_id)
    if patient is not None:
        patient.owner_id = user.id
    db.commit()
    audit(db, request, "demo_patient_load", user.id, "patient", new_id)
    return {"id": new_id, "message": "Demo patient loaded successfully"}
