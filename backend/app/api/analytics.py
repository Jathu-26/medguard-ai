"""Analytics endpoints: overview, timeline, medications, allergies, lab-trends, alerts."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from app.core.auth import audit, current_user
from app.models.auth import User
from app.models.medical import SafetyAlert, AlertReview
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Allergy, LabResult, Medication
from app.schemas.analytics import AlertOut, LabTrendOut, OverviewOut, TimelineEventOut
from app.schemas.medical import AllergyOut, LabResultOut, MedicationOut
from app.services import patient_service
from app.services.analytics_service import get_alerts, get_lab_trends, get_overview, get_timeline

router = APIRouter(prefix="/api/patients", tags=["analytics"])


@router.get("/{patient_id}/overview", response_model=OverviewOut)
def overview(patient_id: str, db: Session = Depends(get_db)):
    patient_service.get_patient_or_404(db, patient_id)
    return get_overview(db, patient_id)


@router.get("/{patient_id}/timeline", response_model=list[TimelineEventOut])
def timeline(patient_id: str, db: Session = Depends(get_db)):
    patient_service.get_patient_or_404(db, patient_id)
    return get_timeline(db, patient_id)


@router.get("/{patient_id}/medications", response_model=list[MedicationOut])
def medications(patient_id: str, db: Session = Depends(get_db)):
    patient_service.get_patient_or_404(db, patient_id)
    meds = db.query(Medication).filter(Medication.patient_id == patient_id).all()
    out = []
    for m in meds:
        out.append(
            MedicationOut(
                id=m.id,
                name_as_written=m.name_as_written,
                normalised_name=m.normalised_name,
                generic_name=m.generic_name,
                brand_name=m.brand_name,
                active_ingredient=m.active_ingredient,
                strength=m.strength,
                dose=m.dose,
                frequency=m.frequency,
                duration=m.duration,
                route=m.route,
                start_date=m.start_date,
                end_date=m.end_date,
                status=m.status,
                instructions=m.instructions,
                confidence=m.confidence,
                match_confidence=m.match_confidence,
                source_text=m.source_text,
                created_at=m.created_at,
            )
        )
    return out


@router.get("/{patient_id}/allergies", response_model=list[AllergyOut])
def allergies(patient_id: str, db: Session = Depends(get_db)):
    patient_service.get_patient_or_404(db, patient_id)
    rows = db.query(Allergy).filter(Allergy.patient_id == patient_id).all()
    return [
        AllergyOut(
            id=a.id,
            substance=a.substance,
            reaction=a.reaction,
            severity=a.severity,
            date_recorded=a.date_recorded,
            confidence=a.confidence,
            source_text=a.source_text,
            created_at=a.created_at,
        )
        for a in rows
    ]


@router.get("/{patient_id}/lab-trends", response_model=list[LabTrendOut])
def lab_trends(patient_id: str, db: Session = Depends(get_db)):
    patient_service.get_patient_or_404(db, patient_id)
    return get_lab_trends(db, patient_id)


@router.get("/{patient_id}/alerts", response_model=list[AlertOut])
def alerts(patient_id: str, include_archived: bool = False, db: Session = Depends(get_db)):
    patient_service.get_patient_or_404(db, patient_id)
    return get_alerts(db, patient_id, include_archived)


class ReviewRequest(BaseModel):
    status: str
    reason: str | None = Field(default=None, max_length=2000)


@router.patch("/{patient_id}/alerts/{alert_id}/review")
def review_alert(patient_id: str, alert_id: str, payload: ReviewRequest, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    alert = db.get(SafetyAlert, alert_id)
    if alert is None or alert.patient_id != patient_id:
        raise HTTPException(404, "Alert not found")
    if payload.status not in {"reviewed", "confirmed", "dismissed", "escalated"}:
        raise HTTPException(422, "Invalid review status")
    if payload.status == "dismissed" and alert.risk_level.lower() in {"high", "critical"} and not (payload.reason or "").strip():
        raise HTTPException(422, "A reason is required to dismiss a high-risk alert")
    alert.review_status = payload.status
    row = AlertReview(patient_id=patient_id, alert_id=alert_id, reviewer_id=user.id, status=payload.status, reason=payload.reason)
    db.add(row)
    audit(db, request, "alert_review", user.id, "alert", alert_id)
    return {"id": row.id, "alert_id": alert_id, "status": row.status, "reason": row.reason}


@router.get("/{patient_id}/alerts/{alert_id}/reviews")
def alert_reviews(patient_id: str, alert_id: str, db: Session = Depends(get_db)):
    alert = db.get(SafetyAlert, alert_id)
    if alert is None or alert.patient_id != patient_id:
        raise HTTPException(404, "Alert not found")
    rows = db.query(AlertReview).filter(AlertReview.alert_id == alert_id).order_by(AlertReview.created_at).all()
    return [{"id": row.id, "status": row.status, "reason": row.reason, "reviewer_id": row.reviewer_id, "created_at": row.created_at} for row in rows]
