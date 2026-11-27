"""Internal deterministic mapping from a review trigger to provider specialties."""
from app.schemas.provider_recommendation import SpecialtyMatchOut, SpecialtyMatchRequest


def match_specialty(request: SpecialtyMatchRequest) -> SpecialtyMatchOut:
    text = " ".join([request.alert_type, request.alert_category, request.lab_category, request.medical_context, *request.medicines]).lower()
    rules = [
        (("interaction",), "Pharmacist", "General practitioner"),
        (("duplicate",), "Pharmacist", "General practitioner"),
        (("dosage",), "Pharmacist", "General practitioner"),
        (("allergy", "allergic"), "Allergist", "Pharmacist"),
        (("glucose", "diabetes", "hba1c"), "Endocrinologist", "General practitioner"),
        (("kidney", "renal", "creatinine"), "Nephrologist", "General practitioner"),
        (("liver", "hepatic", "alt", "ast"), "Gastroenterologist", "General practitioner"),
        (("heart", "cardiac", "cholesterol", "blood pressure"), "Cardiologist", "General practitioner"),
        (("respiratory", "asthma", "lung"), "Pulmonologist", "General practitioner"),
        (("neuro", "seizure", "migraine"), "Neurologist", "General practitioner"),
        (("skin", "rash", "dermat"), "Dermatologist", "General practitioner"),
    ]
    for words, primary, fallback in rules:
        if any(word in text for word in words):
            reason = f"Based on the type of issue identified, a {primary.lower()} may be appropriate for professional review."
            return SpecialtyMatchOut(trigger_type=request.alert_type or request.alert_category or "medical finding", alert_id=request.alert_id,
                risk_level=request.risk_level, confidence=request.confidence, primary_specialty=primary, fallback_specialty=fallback,
                explanation=reason, reason=reason, matching_confidence=90, search_keywords=[primary.lower(), "clinic"], search_terms=[primary.lower(), "clinic"], professional_review_required=True)
    reason = "Based on the type of issue identified, a general practitioner may be appropriate for professional review."
    return SpecialtyMatchOut(trigger_type=request.alert_type or "uncertain finding", alert_id=request.alert_id, risk_level=request.risk_level, confidence=request.confidence,
        primary_specialty="General practitioner", fallback_specialty="Internal medicine", explanation=reason, reason=reason,
        matching_confidence=65, search_keywords=["general practitioner", "clinic"], search_terms=["general practitioner", "clinic"], professional_review_required=True)
