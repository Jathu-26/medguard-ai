"""Privacy-safe endpoints for the Final Round provider recommendation flow."""
import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import SafetyAlert
from app.schemas.provider_recommendation import ProviderSearchOut, ProviderSearchRequest, SpecialtyMatchOut, SpecialtyMatchRequest
from app.services.provider_recommendation_service import match_specialty, search_providers

router = APIRouter(prefix="/api/provider-recommendations", tags=["provider recommendations"])

@router.post("/specialty", response_model=SpecialtyMatchOut)
def specialty(request: SpecialtyMatchRequest, db: Session = Depends(get_db)):
    # Resolve alert context internally. No medical details are subsequently sent to public services.
    if request.alert_id:
        alert = db.get(SafetyAlert, request.alert_id)
        if not alert or (request.patient_id and alert.patient_id != request.patient_id):
            raise HTTPException(404, "The requested safety alert was not found.")
        request.alert_type = request.alert_type or alert.title
        request.alert_category = request.alert_category or alert.category
        request.risk_level = request.risk_level or alert.risk_level
        request.confidence = alert.confidence
        request.medicines = request.medicines or json.loads(alert.medications_involved or "[]")
    return match_specialty(request)

@router.post("/search", response_model=ProviderSearchOut)
def search(request: ProviderSearchRequest):
    return search_providers(request)
