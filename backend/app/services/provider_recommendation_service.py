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
_CACHE_MAX_SIZE = 256

_SPECIALTY_OSM_REGEX: dict[str, str] = {
    "pharmacist": "pharmacy",
    "cardiologist": "cardiology|cardiac|heart",
    "endocrinologist": "endocrinology|diabetes",
    "nephrologist": "nephrology|renal|kidney",
    "gastroenterologist": "gastroenterology|hepatology",
    "allergist": "allergology|allergy|immunology",
    "pulmonologist": "pulmonology|respiratory|pneumology",
    "neurologist": "neurology",
    "dermatologist": "dermatology",
    "internal medicine": "internal",
    "general practitioner": "general|family|gp",
}


def _cache_get(key: str):
    entry = _cache.get(key)
    if entry and time.monotonic() - entry[0] < _CACHE_SECONDS:
        return entry[1]
    if entry:
        _cache.pop(key, None)
    return None


def _cache_set(key: str, value: object) -> None:
    now = time.monotonic()
    if len(_cache) >= _CACHE_MAX_SIZE:
        expired = [k for k, (ts, _) in _cache.items() if now - ts >= _CACHE_SECONDS]
        for k in expired:
            _cache.pop(k, None)
        while len(_cache) >= _CACHE_MAX_SIZE:
            _cache.pop(next(iter(_cache)))
    _cache[key] = (now, value)


def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    a = math.sin(math.radians(lat2-lat1)/2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(math.radians(lon2-lon1)/2) ** 2
    return radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))


def _geocode(client: httpx.Client, location: str) -> dict:
    cached = _cache_get(f"geo:{location.lower()}")
    if cached is not None:
        return cached  # type: ignore[return-value]
    try:
        response = client.get(get_settings().nominatim_base_url, params={"q": location, "format": "jsonv2", "limit": 1}, headers=HEADERS)
        response.raise_for_status()
        rows = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(503, "We could not reach the provider directory right now. Please try again.") from exc
    if not rows:
        raise HTTPException(422, "We could not find that location. Try a nearby city or area.")
    _cache_set(f"geo:{location.lower()}", rows[0])
    return rows[0]


import logging
logger = logging.getLogger(__name__)


def _build_overpass_query(specialty: str, lat: float, lon: float, radius_km: int) -> str:
    radius_m = radius_km * 1000
    spec_l = (specialty or "").strip().lower()
    if spec_l == "pharmacist":
        return (
            f'[out:json][timeout:20];('
            f'nwr["amenity"="pharmacy"](around:{radius_m},{lat},{lon});'
            f'nwr["healthcare"="pharmacy"](around:{radius_m},{lat},{lon});'
            f'nwr["healthcare"~"clinic|doctor"](around:{radius_m},{lat},{lon});'
            f');out center tags;'
        )
    osm_spec = _SPECIALTY_OSM_REGEX.get(spec_l)
    if osm_spec:
        return (
            f'[out:json][timeout:20];('
            f'nwr["healthcare:speciality"~"{osm_spec}",i](around:{radius_m},{lat},{lon});'
            f'nwr["speciality"~"{osm_spec}",i](around:{radius_m},{lat},{lon});'
            f'nwr["healthcare"~"doctor|clinic|hospital"](around:{radius_m},{lat},{lon});'
            f'nwr["amenity"~"doctors|clinic"](around:{radius_m},{lat},{lon});'
            f');out center tags;'
        )
    return (
        f'[out:json][timeout:20];('
        f'nwr["healthcare"~"doctor|clinic|pharmacy"](around:{radius_m},{lat},{lon});'
        f'nwr["amenity"~"doctors|clinic|pharmacy"](around:{radius_m},{lat},{lon});'
        f');out center tags;'
    )


def _query_providers(client: httpx.Client, specialty: str, lat: float, lon: float, radius_km: int) -> list[dict]:
    query = _build_overpass_query(specialty, lat, lon, radius_km)
    
    endpoints = [
        get_settings().overpass_api_url,
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.osm.ch/api/interpreter"
    ]
    
    last_exc = None
    for attempt in range(3):
        endpoint = endpoints[attempt % len(endpoints)]
        try:
            client.timeout = httpx.Timeout(6.0, connect=3.0)
            response = client.post(endpoint, data={"data": query}, headers=HEADERS)
            response.raise_for_status()
            return response.json().get("elements", [])
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Overpass query failed (attempt %d/3) at %s: %s", attempt + 1, endpoint, exc)
            last_exc = exc
            if attempt < 2:
                time.sleep(0.5 * (attempt + 1))
                
    raise HTTPException(503, "We could not reach the provider directory right now. Please try again.") from last_exc


def search_providers(request: ProviderSearchRequest) -> ProviderSearchOut:
    specialty = SpecialtyMatchOut(primary_specialty=request.specialty, fallback_specialty=request.fallback_specialty or "General practitioner", explanation="", reason="", matching_confidence=0, search_keywords=[request.specialty], search_terms=[request.specialty])
    with httpx.Client(timeout=httpx.Timeout(15.0, connect=5.0), follow_redirects=True) as client:
        place = _geocode(client, request.location)
        lat, lon = float(place["lat"]), float(place["lon"])
        used_radius, elements = request.radius_km, []
        actual_specialty, fallback_used = request.specialty, False
        for radius in [request.radius_km, *[r for r in (10, 25) if r > request.radius_km]]:
            cache_key = f"search:{request.specialty.lower()}:{round(lat,3)}:{round(lon,3)}:{radius}"
            cached = _cache_get(cache_key)
            elements = cached if cached is not None else _query_providers(client, request.specialty, lat, lon, radius)
            _cache_set(cache_key, elements)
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
    seen_providers: set[tuple[str, float, float]] = set()
    spec_tokens = _SPECIALTY_OSM_REGEX.get(actual_specialty.lower(), actual_specialty.lower()).split("|")
    for item in elements:
        tags = item.get("tags", {})
        item_lat, item_lon = item.get("lat") or item.get("center", {}).get("lat"), item.get("lon") or item.get("center", {}).get("lon")
        if item_lat is None or item_lon is None or not tags.get("name"):
            continue
        dedup = (tags["name"].strip().lower(), round(float(item_lat), 4), round(float(item_lon), 4))
        if dedup in seen_providers:
            continue
        seen_providers.add(dedup)
        distance = round(_distance_km(lat, lon, float(item_lat), float(item_lon)), 2)
        address = ", ".join(filter(None, [tags.get("addr:housenumber"), tags.get("addr:street"), tags.get("addr:city")] )) or None
        tag_blob = " ".join(
            str(tags.get(k, "")) for k in ("healthcare:speciality", "speciality", "healthcare", "amenity", "name")
        ).lower()
        exact = actual_specialty.lower() in tag_blob or any(tok and tok in tag_blob for tok in spec_tokens)
        score, ranking_reason = ranking_score(distance, used_radius, exact, tags)
        website = tags.get("website") or tags.get("contact:website")
        if website and not website.strip().lower().startswith(("http://", "https://")):
            website = None
        providers.append(ProviderOut(name=tags["name"], specialty=tags.get("healthcare:speciality") or tags.get("speciality") or tags.get("healthcare") or tags.get("amenity"), address=address,
            distance_km=distance, phone=tags.get("phone") or tags.get("contact:phone"), website=website,
            open_status="Hours listed; verify before visiting" if tags.get("opening_hours") else None,
            map_url=f"https://www.openstreetmap.org/?mlat={item_lat}&mlon={item_lon}#map=18/{item_lat}/{item_lon}", score=score,
            ranking_explanation=ranking_reason))
    providers.sort(key=lambda provider: (-provider.score, provider.distance_km or 999))
    return ProviderSearchOut(specialty_match=specialty, location_label=place.get("display_name", request.location), latitude=lat, longitude=lon,
        radius_used_km=used_radius, requested_specialty=request.specialty, actual_search_specialty=actual_specialty, fallback_used=fallback_used,
        availability_note=f"{request.availability_preference} is a preference only; live appointment availability is not provided by OpenStreetMap. Please contact the provider to confirm.", providers=providers[:20])
