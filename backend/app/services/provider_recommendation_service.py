"""Deterministic specialty matching and real OpenStreetMap provider lookup."""
from __future__ import annotations

import math
import time

import httpx
from fastapi import HTTPException

from app.core.config import get_settings
from app.services.provider_ranking_service import ranking_score
from app.services.specialty_matching_service import match_specialty

from app.schemas.provider_recommendation import (
    ProviderOut, ProviderSearchOut, ProviderSearchRequest, SpecialtyMatchOut, SpecialtyMatchRequest,
)

HEADERS = {"User-Agent": "MedGuard-AI-Competition-Demo/1.0 (provider-search)"}
_cache: dict[str, tuple[float, object]] = {}
_CACHE_SECONDS = 600


def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    a = math.sin(math.radians(lat2-lat1)/2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(math.radians(lon2-lon1)/2) ** 2
    return radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))


def _geocode(client: httpx.Client, location: str) -> dict:
    cached = _cache.get(f"geo:{location.lower()}")
    if cached and time.monotonic() - cached[0] < _CACHE_SECONDS:
        return cached[1]  # type: ignore[return-value]
    try:
        response = client.get(get_settings().nominatim_base_url, params={"q": location, "format": "jsonv2", "limit": 1}, headers=HEADERS)
        response.raise_for_status()
        rows = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(503, "We could not reach the provider directory right now. Please try again.") from exc
    if not rows:
        raise HTTPException(422, "We could not find that location. Try a nearby city or area.")
    _cache[f"geo:{location.lower()}"] = (time.monotonic(), rows[0])
    return rows[0]


import logging
logger = logging.getLogger(__name__)

def _query_providers(client: httpx.Client, specialty: str, lat: float, lon: float, radius_km: int) -> list[dict]:
    # OSM does not consistently model clinical specialty; query real healthcare, doctor, clinic and pharmacy places.
    radius_m = radius_km * 1000
    query = f'''[out:json][timeout:20];(nwr["healthcare"~"doctor|clinic|pharmacy"](around:{radius_m},{lat},{lon});nwr["amenity"="doctors"](around:{radius_m},{lat},{lon}););out center tags;'''
    
    endpoints = [
        get_settings().overpass_api_url,
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.osm.ch/api/interpreter"
    ]
    
    last_exc = None
    for attempt in range(3):
        endpoint = endpoints[attempt % len(endpoints)]
        try:
            client.timeout = httpx.Timeout(20.0 + attempt * 10.0, connect=5.0)
            response = client.post(endpoint, data={"data": query}, headers=HEADERS)
            response.raise_for_status()
            return response.json().get("elements", [])
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Overpass query failed (attempt %d/3) at %s: %s", attempt + 1, endpoint, exc)
            last_exc = exc
            if attempt < 2:
                time.sleep(1.5 ** attempt) # Exponential backoff
                
    raise HTTPException(503, "We could not reach the provider directory right now. Please try again.") from last_exc


def search_providers(request: ProviderSearchRequest) -> ProviderSearchOut:
    specialty = SpecialtyMatchOut(primary_specialty=request.specialty, fallback_specialty=request.fallback_specialty or "General practitioner", explanation="", reason="", matching_confidence=0, search_keywords=[request.specialty], search_terms=[request.specialty])
    with httpx.Client(timeout=httpx.Timeout(15.0, connect=5.0), follow_redirects=True) as client:
        place = _geocode(client, request.location)
        lat, lon = float(place["lat"]), float(place["lon"])
        used_radius, elements = request.radius_km, []
        actual_specialty, fallback_used = request.specialty, False
        for radius in [request.radius_km, *[r for r in (10, 25) if r > request.radius_km]]:
            cache_key = f"search:{request.specialty}:{round(lat,3)}:{round(lon,3)}:{radius}"
            cached = _cache.get(cache_key)
            elements = cached[1] if cached and time.monotonic() - cached[0] < _CACHE_SECONDS else _query_providers(client, request.specialty, lat, lon, radius)
            _cache[cache_key] = (time.monotonic(), elements)
            if elements:
                used_radius = radius
                break
        if not elements and request.fallback_specialty:
            actual_specialty, fallback_used = request.fallback_specialty, True
            for radius in [request.radius_km, *[r for r in (10, 25) if r > request.radius_km]]:
                elements = _query_providers(client, actual_specialty, lat, lon, radius)
                if elements:
                    used_radius = radius
                    break
    providers: list[ProviderOut] = []
    for item in elements:
        tags = item.get("tags", {})
        item_lat, item_lon = item.get("lat") or item.get("center", {}).get("lat"), item.get("lon") or item.get("center", {}).get("lon")
        if item_lat is None or item_lon is None or not tags.get("name"):
            continue
        distance = round(_distance_km(lat, lon, float(item_lat), float(item_lon)), 2)
        address = ", ".join(filter(None, [tags.get("addr:housenumber"), tags.get("addr:street"), tags.get("addr:city")] )) or None
        exact = actual_specialty.lower() in (tags.get("speciality", "") + " " + tags.get("healthcare", "") + " " + tags.get("amenity", "")).lower()
        score, ranking_reason = ranking_score(distance, used_radius, exact, tags)
        providers.append(ProviderOut(name=tags["name"], specialty=tags.get("healthcare") or tags.get("amenity"), address=address,
            distance_km=distance, phone=tags.get("phone") or tags.get("contact:phone"), website=tags.get("website") or tags.get("contact:website"),
            open_status="Hours listed; verify before visiting" if tags.get("opening_hours") else None,
            map_url=f"https://www.openstreetmap.org/?mlat={item_lat}&mlon={item_lon}#map=18/{item_lat}/{item_lon}", score=score,
            ranking_explanation=ranking_reason))
    providers.sort(key=lambda provider: (-provider.score, provider.distance_km or 999))
    return ProviderSearchOut(specialty_match=specialty, location_label=place.get("display_name", request.location), latitude=lat, longitude=lon,
        radius_used_km=used_radius, requested_specialty=request.specialty, actual_search_specialty=actual_specialty, fallback_used=fallback_used,
        availability_note=f"{request.availability_preference} is a preference only; live appointment availability is not provided by OpenStreetMap. Please contact the provider to confirm.", providers=providers[:20])
