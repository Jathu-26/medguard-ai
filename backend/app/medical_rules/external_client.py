"""Optional pluggable external drug-interaction API connector.

Uses DRUG_INTERACTION_API_KEY (and optional DRUG_INTERACTION_API_URL) when configured.
Fails safely back to the deterministic local clinical rule set when unset or unreachable.
"""
from __future__ import annotations

import logging
import time
import httpx
from app.core.config import get_settings

logger = logging.getLogger(__name__)

_CACHE: dict[tuple[str, str], tuple[float, dict | None]] = {}
_CACHE_TTL_SECONDS = 3600
_CACHE_MAX = 512


def lookup_external_interaction(drug_a: str, drug_b: str) -> dict | None:
    """Query a configured external drug-interaction service for a pair of normalised drug names.

    Returns dict(risk, description, rule_id, source) or None if unconfigured/not found/offline.
    """
    settings = get_settings()
    if not settings.drug_interaction_api_key or not settings.drug_interaction_api_url:
        return None

    pair = tuple(sorted((drug_a.strip().lower(), drug_b.strip().lower())))
    if not pair[0] or not pair[1] or pair[0] == pair[1]:
        return None

    now = time.monotonic()
    cached = _CACHE.get(pair)
    if cached and now - cached[0] < _CACHE_TTL_SECONDS:
        return cached[1]

    try:
        with httpx.Client(timeout=httpx.Timeout(4.0, connect=2.0)) as client:
            resp = client.get(
                settings.drug_interaction_api_url,
                params={"drug_a": pair[0], "drug_b": pair[1]},
                headers={"Authorization": f"Bearer {settings.drug_interaction_api_key}"},
            )
            resp.raise_for_status()
            payload = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("External drug interaction API unavailable (%s); using local knowledge base", type(exc).__name__)
        return None

    result = None
    if isinstance(payload, dict) and payload.get("interaction"):
        item = payload["interaction"]
        if isinstance(item, dict) and item.get("description"):
            result = {
                "risk": str(item.get("risk") or "Medium"),
                "description": str(item["description"]),
                "rule_id": str(item.get("rule_id") or f"external.interaction.{pair[0]}_{pair[1]}"),
                "rule_version": str(item.get("version") or "external"),
                "rule_verification": "external_api",
                "source": str(item.get("source") or "External Clinical API"),
            }

    if len(_CACHE) >= _CACHE_MAX:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[pair] = (now, result)
    return result
