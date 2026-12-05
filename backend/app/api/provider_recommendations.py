"""Privacy-safe endpoints for the Final Round provider recommendation flow."""
from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.auth import audit, current_user, require_patient
from app.core.rate_limit import check_rate_limit
from app.database import get_db
from app.models import SafetyAlert
from app.models.auth import User
from app.schemas.provider_recommendation import (
    ProviderSearchOut,
    ProviderSearchRequest,
    SpecialtyMatchOut,
    SpecialtyMatchRequest,
)
from app.services.provider_recommendation_service import match_specialty, search_providers

router = APIRouter(prefix="/api/provider-recommendations", tags=["provider recommendations"])


@router.post("/specialty", response_model=SpecialtyMatchOut)
def specialty(
    payload: SpecialtyMatchRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    # Resolve alert context internally. No medical details are subsequently sent to public services.
    if payload.alert_id:
        alert = db.get(SafetyAlert, payload.alert_id)
        if not alert or (payload.patient_id and alert.patient_id != payload.patient_id):
            raise HTTPException(404, "The requested safety alert was not found.")
        require_patient(db, alert.patient_id, user)
        payload.alert_type = payload.alert_type or alert.title
        payload.alert_category = payload.alert_category or alert.category
        payload.risk_level = payload.risk_level or alert.risk_level
        payload.confidence = alert.confidence
        payload.medicines = payload.medicines or json.loads(alert.medications_involved or "[]")
    elif payload.patient_id:
        require_patient(db, payload.patient_id, user)
    audit(db, request, "provider_specialty_match", user.id, "patient", payload.patient_id)
    return match_specialty(payload)


@router.post("/search", response_model=ProviderSearchOut)
def search(
    payload: ProviderSearchRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    check_rate_limit("provider_search", user.id, limit=15, window_seconds=60)
    audit(db, request, "provider_directory_search", user.id, "provider_search", payload.specialty)
    return search_providers(payload)
