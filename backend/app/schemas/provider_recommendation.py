"""Public-provider recommendation API contracts.

These models deliberately exclude patient identifiers and medical-record text so
the public directory integration cannot receive protected medical information.
"""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class SpecialtyMatchRequest(BaseModel):
    patient_id: str | None = None
    alert_id: str | None = None
    alert_type: str = ""
    alert_category: str = ""
    medicines: list[str] = Field(default_factory=list)
    lab_category: str = ""
    medical_context: str = ""
    risk_level: str = ""
    confidence: float = Field(default=100, ge=0, le=100)


class SpecialtyMatchOut(BaseModel):
    trigger_type: str = ""
    alert_id: str | None = None
    risk_level: str = ""
    confidence: float = 0
    primary_specialty: str
    fallback_specialty: str
    explanation: str
    reason: str
    matching_confidence: float
    search_keywords: list[str]
    search_terms: list[str]
    professional_review_required: bool = True


class ProviderSearchRequest(BaseModel):
    specialty: str = Field(min_length=2, max_length=100)
    fallback_specialty: str | None = Field(default=None, max_length=100)
    location: str = Field(min_length=2, max_length=200)
    availability_preference: str = Field(default="Any time", max_length=50)
    radius_km: int = Field(default=5, ge=1, le=25)

    @field_validator("location")
    @classmethod
    def no_record_text(cls, value: str) -> str:
        # Location is the only user-entered value sent to the public service.
        return " ".join(value.split())


class ProviderOut(BaseModel):
    name: str
    specialty: str | None = None
    address: str | None = None
    distance_km: float | None = None
    phone: str | None = None
    website: str | None = None
    open_status: str | None = None
    map_url: str
    data_source: str = "OpenStreetMap / Overpass"
    ranking_explanation: str
    score: float


class ProviderSearchOut(BaseModel):
    specialty_match: SpecialtyMatchOut
    location_label: str
    latitude: float
    longitude: float
    radius_used_km: int
    requested_specialty: str
    actual_search_specialty: str
    fallback_used: bool = False
    availability_note: str
    providers: list[ProviderOut]
