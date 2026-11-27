from app.schemas.provider_recommendation import ProviderSearchRequest, SpecialtyMatchRequest
from app.services import provider_recommendation_service as service


def test_deterministic_specialty_matching():
    result = service.match_specialty(SpecialtyMatchRequest(alert_category="Drug Interaction", medicines=["Warfarin"]))
    assert result.primary_specialty == "Pharmacist"
    assert result.fallback_specialty == "General practitioner"


def test_specialty_mapping_categories_are_deterministic():
    cases = [("Dosage Conflict", "Pharmacist"), ("Allergy Contradiction", "Allergist"), ("Cardiac flag", "Cardiologist"),
             ("Glucose trend", "Endocrinologist"), ("Kidney finding", "Nephrologist"), ("Respiratory finding", "Pulmonologist"),
             ("Unclear issue", "General practitioner")]
    for category, expected in cases:
        assert service.match_specialty(SpecialtyMatchRequest(alert_category=category)).primary_specialty == expected


def test_haversine_and_ranking_are_stable():
    assert service._distance_km(9.66, 80.01, 9.66, 80.01) == 0
    from app.services.provider_ranking_service import ranking_score
    near, _ = ranking_score(1, 5, True, {"phone": "x"})
    far, _ = ranking_score(4, 5, True, {})
    assert 0 <= far <= 100 and near > far


def test_real_directory_response_is_ranked_without_fake_fields(monkeypatch):
    monkeypatch.setattr(service, "_geocode", lambda client, location: {"lat": "9.66", "lon": "80.01", "display_name": "Jaffna"})
    monkeypatch.setattr(service, "_query_providers", lambda client, specialty, lat, lon, radius: [
        {"lat": 9.661, "lon": 80.011, "tags": {"name": "Real Clinic", "healthcare": "clinic", "phone": "+941234"}}
    ])
    result = service.search_providers(ProviderSearchRequest(specialty="Pharmacist", location="Jaffna", availability_preference="Today"))
    assert result.location_label == "Jaffna"
    assert result.providers[0].name == "Real Clinic"
    assert result.providers[0].phone == "+941234"
    assert result.providers[0].website is None
    assert "distance" in result.providers[0].ranking_explanation
