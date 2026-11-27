"""Transparent relevance ranking; this does not assess clinical quality."""
from __future__ import annotations


def ranking_score(distance_km: float, radius_km: int, exact_specialty: bool, tags: dict) -> tuple[float, str]:
    specialty = 50.0 if exact_specialty else 25.0
    distance = 30.0 * max(0.0, 1 - distance_km / max(radius_km, 1))
    completeness = 2.5 * sum(bool(tags.get(k)) for k in ("addr:street", "phone", "website", "opening_hours"))
    contact = 10.0 if (tags.get("phone") or tags.get("contact:phone")) else 0.0
    score = round(min(100.0, specialty + distance + completeness + contact), 1)
    return score, f"Search relevance: specialty {specialty:.0f}/50, distance {distance:.0f}/30, details {completeness:.0f}/10, contact {contact:.0f}/10. Not a measure of medical quality."
