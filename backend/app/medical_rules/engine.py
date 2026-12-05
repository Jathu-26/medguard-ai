"""Deterministic medical safety rule engine.

Kept separate from LLM prompts. The rules operate on normalised structured data.
"""
from __future__ import annotations

import re
from collections import defaultdict

from app.medical_rules.external_client import lookup_external_interaction
from app.medical_rules.knowledge import ALLERGY_CROSS_REACTIVITY, RULE_ENGINE_VERSION, get_interaction
from app.medical_rules.normalisation import normalise_frequency, normalise_medicine

# Risk levels
INFO, LOW, MEDIUM, HIGH, CRITICAL = "Informational", "Low", "Medium", "High", "Critical"

# Formatting helpers
_DOSE_TOKEN = re.compile(r"([0-9.]+)\s*(mg|g|mcg|ml|units|u|%)", re.I)


def _digest_dose(dose: str | None) -> tuple[float | None, str | None]:
    """Extract canonical (numeric value, unit) from a dose string (normalising g/mcg to mg)."""
    if not dose:
        return None, None
    m = _DOSE_TOKEN.search(dose)
    if not m:
        return None, None
    val = float(m.group(1))
    unit = m.group(2).lower()
    if unit == "g":
        return round(val * 1000.0, 4), "mg"
    if unit == "mcg":
        return round(val / 1000.0, 4), "mg"
    return round(val, 4), unit


def _freq_matches(f1: str | None, f2: str | None) -> bool:
    n1, n2 = normalise_frequency(f1), normalise_frequency(f2)
    if not n1 or not n2:
        return False
    return n1 == n2


def _key(med: dict) -> str:
    """Return a stable normalised key for a medication dict."""
    return med.get("normalised_name") or med.get("name_as_written") or med.get("name") or ""


def _display_name(med: dict) -> str:
    return med.get("normalised_name") or med.get("name_as_written") or med.get("name") or "Unknown"


def _status(med: dict) -> str:
    s = (med.get("status") or "").lower()
    return s


def _active(med: dict) -> bool:
    return _status(med) in {"", "active", "current", "ongoing", "continue"}


def detect_duplicate_medications(medications: list[dict]) -> list[dict]:
    """Detect exact duplicates, same active ingredient, and same generic with different brands among active regimens."""
    alerts: list[dict] = []
    active_meds = [m for m in medications if _active(m)]
    grouped: dict[str, list[dict]] = defaultdict(list)
    for med in active_meds:
        grouped[_key(med).lower()].append(med)

    for key, items in grouped.items():
        if len(items) < 2:
            continue
        # Same normalised name => exact/generic duplicate
        alerts.append(
            {
                "title": "Duplicate medication detected",
                "category": "Duplicate Medication",
                "risk_level": MEDIUM,
                "medications_involved": sorted({_display_name(m) for m in items}),
                "explanation": (
                    f"The medication '{_display_name(items[0])}' appears more than once across the "
                    "uploaded records. This may indicate the same medicine was prescribed by multiple "
                    "providers. This should be reviewed by a doctor or pharmacist."
                ),
                "evidence": [f"{_display_name(m)} ({m.get('source_document','')})" for m in items],
                "source_documents": sorted({m.get("source_document", "") for m in items}),
                "page_numbers": sorted({m.get("page_number") or 1 for m in items}),
                "confidence": 78.0,
                "recommended_action": "Professional review strongly recommended.",
                "rule_id": f"mg.duplicate.{key.replace(' ', '_')}",
                "rule_version": RULE_ENGINE_VERSION,
                "rule_verification": "deterministic",
            }
        )

    # Same active ingredient across different names
    active_group: dict[str, list[dict]] = defaultdict(list)
    for med in active_meds:
        resolved = normalise_medicine(_display_name(med))
        if resolved.get("matched_key"):
            active_group[resolved["matched_key"]].append(med)

    for key, items in active_group.items():
        names = {_display_name(m) for m in items}
        if len(names) > 1:
            alerts.append(
                {
                    "title": "Same active ingredient detected",
                    "category": "Duplicate Medication",
                    "risk_level": MEDIUM,
                    "medications_involved": sorted(names),
                    "explanation": (
                        f"Multiple medications with the same active ingredient were found: "
                        f"{', '.join(sorted(names))}. This may result in an unintended double dose."
                    ),
                    "evidence": [f"{_display_name(m)} ({m.get('source_document','')})" for m in items],
                    "source_documents": sorted({m.get("source_document", "") for m in items}),
                    "page_numbers": sorted({m.get("page_number") or 1 for m in items}),
                    "confidence": 72.0,
                    "recommended_action": "Professional review strongly recommended.",
                    "rule_id": f"mg.duplicate_ingredient.{key}",
                    "rule_version": RULE_ENGINE_VERSION,
                    "rule_verification": "deterministic",
                }
            )
    return alerts


def detect_drug_interactions(medications: list[dict]) -> list[dict]:
    """Detect potential drug interactions between active medications."""
    alerts: list[dict] = []
    meds = [m for m in medications if _active(m)]
    for i in range(len(meds)):
        for j in range(i + 1, len(meds)):
            a, b = meds[i], meds[j]
            ra = normalise_medicine(_display_name(a))
            rb = normalise_medicine(_display_name(b))
            key_a = ra.get("matched_key") or _display_name(a).lower()
            key_b = rb.get("matched_key") or _display_name(b).lower()
            if key_a == key_b:
                continue
            info = get_interaction(key_a, key_b) if (ra.get("matched_key") and rb.get("matched_key")) else None
            if info is None:
                info = lookup_external_interaction(key_a, key_b)
            if info:
                pair_id = "_".join(sorted((key_a, key_b)))
                alerts.append(
                    {
                        "title": f"Potential drug interaction: {_display_name(a)} + {_display_name(b)}",
                        "category": "Drug Interaction",
                        "risk_level": info["risk"],
                        "medications_involved": [_display_name(a), _display_name(b)],
                        "explanation": (
                            f"Potential interaction detected between {_display_name(a)} and "
                            f"{_display_name(b)}. {info['description']} This should be reviewed by a "
                            "doctor or pharmacist."
                        ),
                        "evidence": [
                            f"{_display_name(a)} ({a.get('source_document','')})",
                            f"{_display_name(b)} ({b.get('source_document','')})",
                        ],
                        "source_documents": sorted(
                            {a.get("source_document", ""), b.get("source_document", "")}
                        ),
                        "page_numbers": sorted(
                            {(a.get("page_number") or 1), (b.get("page_number") or 1)}
                        ),
                        "confidence": 78.0,
                        "recommended_action": "Professional review strongly recommended.",
                        "rule_id": info.get("rule_id") or f"mg.interaction.{pair_id}",
                        "rule_version": info.get("rule_version") or RULE_ENGINE_VERSION,
                        "rule_verification": info.get("rule_verification") or "reference_sourced",
                    }
                )
    return alerts


def detect_dosage_conflicts(medications: list[dict]) -> list[dict]:
    """Detect conflicting dosage, frequency, duration, or route for the same active medication."""
    alerts: list[dict] = []
    grouped: dict[str, list[dict]] = defaultdict(list)
    for med in medications:
        if _active(med):
            grouped[_key(med).lower()].append(med)

    for key, items in grouped.items():
        if len(items) < 2:
            continue
        doses = {_digest_dose(m.get("dose")) for m in items if _digest_dose(m.get("dose")) != (None, None)}
        freqs = {normalise_frequency(m.get("frequency")) for m in items if normalise_frequency(m.get("frequency"))}
        routes = {(m.get("route") or "").strip().lower() for m in items if (m.get("route") or "").strip()}
        durations = {(m.get("duration") or "").strip().lower() for m in items if (m.get("duration") or "").strip()}

        if len(doses) > 1:
            alerts.append(
                {
                    "title": "Possible dosage conflict detected",
                    "category": "Dosage Conflict",
                    "risk_level": HIGH,
                    "medications_involved": [_display_name(items[0])],
                    "explanation": (
                        f"Different dosages were recorded for '{_display_name(items[0])}' across "
                        "documents. Available records may be incomplete."
                    ),
                    "evidence": [f"{_display_name(m)} dose={m.get('dose')} ({m.get('source_document','')})" for m in items],
                    "source_documents": sorted({m.get("source_document", "") for m in items}),
                    "page_numbers": sorted({m.get("page_number") or 1 for m in items}),
                    "confidence": 66.0,
                    "recommended_action": "Professional review strongly recommended.",
                }
            )
        if len(freqs) > 1:
            alerts.append(
                {
                    "title": "Possible frequency conflict detected",
                    "category": "Dosage Conflict",
                    "risk_level": MEDIUM,
                    "medications_involved": [_display_name(items[0])],
                    "explanation": (
                        f"Different frequency instructions were recorded for '{_display_name(items[0])}'."
                    ),
                    "evidence": [f"{_display_name(m)} frequency={m.get('frequency')} ({m.get('source_document','')})" for m in items],
                    "source_documents": sorted({m.get("source_document", "") for m in items}),
                    "page_numbers": sorted({m.get("page_number") or 1 for m in items}),
                    "confidence": 62.0,
                    "recommended_action": "Professional review strongly recommended.",
                }
            )
        if len(routes) > 1:
            alerts.append(
                {
                    "title": "Possible route conflict detected",
                    "category": "Dosage Conflict",
                    "risk_level": MEDIUM,
                    "medications_involved": [_display_name(items[0])],
                    "explanation": (
                        f"Different routes of administration were recorded for '{_display_name(items[0])}'."
                    ),
                    "evidence": [f"{_display_name(m)} route={m.get('route')} ({m.get('source_document','')})" for m in items],
                    "source_documents": sorted({m.get("source_document", "") for m in items}),
                    "page_numbers": sorted({m.get("page_number") or 1 for m in items}),
                    "confidence": 60.0,
                    "recommended_action": "Professional review strongly recommended.",
                }
            )
        if len(durations) > 1:
            alerts.append(
                {
                    "title": "Possible duration conflict detected",
                    "category": "Dosage Conflict",
                    "risk_level": LOW,
                    "medications_involved": [_display_name(items[0])],
                    "explanation": (
                        f"Different treatment durations were recorded for '{_display_name(items[0])}'."
                    ),
                    "evidence": [f"{_display_name(m)} duration={m.get('duration')} ({m.get('source_document','')})" for m in items],
                    "source_documents": sorted({m.get("source_document", "") for m in items}),
                    "page_numbers": sorted({m.get("page_number") or 1 for m in items}),
                    "confidence": 58.0,
                    "recommended_action": "Professional review strongly recommended.",
                }
            )
    return alerts


def detect_allergy_conflicts(medications: list[dict], allergies: list[dict]) -> list[dict]:
    """Detect active medication that matches a known allergy or a cross-reactive drug class."""
    alerts: list[dict] = []
    for med in medications:
        if not _active(med):
            continue
        resolved = normalise_medicine(_display_name(med))
        drug_class = resolved.get("drug_class")
        med_key = resolved.get("matched_key") or ""
        for allergy in allergies:
            raw_substance = (allergy.get("substance") or "").strip()
            substance = raw_substance.lower()
            if not substance:
                continue
            allergy_resolved = normalise_medicine(raw_substance)
            allergy_class = allergy_resolved.get("drug_class")
            allergy_key = allergy_resolved.get("matched_key") or ""

            # Direct match on allergy substance or normalised active ingredient
            direct_match = (
                substance in _display_name(med).lower()
                or substance in _key(med).lower()
                or (med_key and allergy_key and med_key == allergy_key)
            )
            if direct_match:
                alerts.append(
                    {
                        "title": f"Allergy conflict: {_display_name(med)} vs {allergy.get('substance')}",
                        "category": "Allergy Conflict",
                        "risk_level": CRITICAL,
                        "medications_involved": [_display_name(med), allergy.get("substance", "")],
                        "explanation": (
                            f"A medication ('{_display_name(med)}') appears to match the recorded "
                            f"allergy to '{allergy.get('substance')}'. This must be reviewed by a doctor."
                        ),
                        "evidence": [
                            f"Allergy: {allergy.get('substance')} ({allergy.get('source_document','')})",
                            f"Medication: {_display_name(med)} ({med.get('source_document','')})",
                        ],
                        "source_documents": sorted(
                            {allergy.get("source_document", ""), med.get("source_document", "")}
                        ),
                        "page_numbers": sorted(
                            {(allergy.get("page_number") or 1), (med.get("page_number") or 1)}
                        ),
                        "confidence": 74.0,
                        "recommended_action": "Professional review strongly recommended.",
                        "rule_id": f"mg.allergy_direct.{med_key or _display_name(med).lower().replace(' ', '_')}",
                        "rule_version": RULE_ENGINE_VERSION,
                        "rule_verification": "reference_sourced",
                    }
                )
                continue

            # Related / cross-reactive drug class (e.g. penicillin -> amoxicillin/cephalexin, aspirin -> ibuprofen, sulfa -> bactrim)
            class_match = False
            if drug_class:
                if drug_class in substance or (drug_class == "sulfonamide" and "sulfa" in substance):
                    class_match = True
                elif allergy_class and drug_class in ALLERGY_CROSS_REACTIVITY.get(allergy_class, {allergy_class}):
                    class_match = True
            if class_match:
                alerts.append(
                    {
                        "title": f"Related drug-class allergy conflict: {_display_name(med)}",
                        "category": "Allergy Conflict",
                        "risk_level": HIGH,
                        "medications_involved": [_display_name(med), allergy.get("substance", "")],
                        "explanation": (
                            f"'{_display_name(med)}' belongs to a drug class ({drug_class}) related to "
                            f"the recorded allergy to '{allergy.get('substance')}'. Cross-reactivity is "
                            "possible and should be reviewed."
                        ),
                        "evidence": [
                            f"Allergy: {allergy.get('substance')} ({allergy.get('source_document','')})",
                            f"Medication: {_display_name(med)} ({med.get('source_document','')})",
                        ],
                        "source_documents": sorted(
                            {allergy.get("source_document", ""), med.get("source_document", "")}
                        ),
                        "page_numbers": sorted(
                            {(allergy.get("page_number") or 1), (med.get("page_number") or 1)}
                        ),
                        "confidence": 68.0,
                        "recommended_action": "Professional review strongly recommended.",
                        "rule_id": f"mg.allergy_class.{drug_class}",
                        "rule_version": RULE_ENGINE_VERSION,
                        "rule_verification": "reference_sourced",
                    }
                )
    return alerts


def detect_timing_conflicts(medications: list[dict]) -> list[dict]:
    """Detect overlapping prescriptions, discontinued-then-represcribed, and timing issues."""
    alerts: list[dict] = []
    grouped: dict[str, list[dict]] = defaultdict(list)
    for med in medications:
        grouped[_key(med).lower()].append(med)

    for key, items in grouped.items():
        if len(items) < 2:
            continue
        discontinued_items = [m for m in items if _status(m) in {"discontinued", "stopped"}]
        active_items = [m for m in items if _active(m)]
        if discontinued_items and active_items:
            disc_dates = [d for m in discontinued_items if (d := m.get("date") or m.get("end_date") or m.get("start_date"))]
            act_dates = [d for m in active_items if (d := m.get("date") or m.get("start_date"))]
            # If every dated active prescription strictly precedes a later discontinuation, that is a normal stop.
            if disc_dates and len(act_dates) == len(active_items) and max(disc_dates) > max(act_dates):
                continue
            alerts.append(
                {
                    "title": "Medication marked discontinued but also active",
                    "category": "Prescription Timing Conflict",
                    "risk_level": MEDIUM,
                    "medications_involved": [_display_name(items[0])],
                    "explanation": (
                        f"'{_display_name(items[0])}' is marked discontinued in one document but appears "
                        "active in another. The records may be inconsistent."
                    ),
                    "evidence": [f"{_display_name(m)} status={m.get('status')} ({m.get('source_document','')})" for m in items],
                    "source_documents": sorted({m.get("source_document", "") for m in items}),
                    "page_numbers": sorted({m.get("page_number") or 1 for m in items}),
                    "confidence": 64.0,
                    "recommended_action": "Professional review strongly recommended.",
                }
            )
    return alerts


def detect_missing_info(medications: list[dict]) -> list[dict]:
    """Flag missing dosage, frequency, or date as informational/low-confidence alerts."""
    alerts: list[dict] = []
    for med in medications:
        if not med.get("dose"):
            alerts.append(
                {
                    "title": f"Missing dosage information: {_display_name(med)}",
                    "category": "Missing Information",
                    "risk_level": LOW,
                    "medications_involved": [_display_name(med)],
                    "explanation": (
                        f"No dosage was recorded for '{_display_name(med)}'. The records may be incomplete."
                    ),
                    "evidence": [f"{_display_name(med)} ({med.get('source_document','')})"],
                    "source_documents": [med.get("source_document", "")],
                    "page_numbers": [med.get("page_number") or 1],
                    "confidence": 50.0,
                    "recommended_action": "Available records may be incomplete. Confirm with a clinician.",
                }
            )
        if not med.get("frequency"):
            alerts.append(
                {
                    "title": f"Missing frequency information: {_display_name(med)}",
                    "category": "Missing Information",
                    "risk_level": LOW,
                    "medications_involved": [_display_name(med)],
                    "explanation": (
                        f"No frequency was recorded for '{_display_name(med)}'. The records may be incomplete."
                    ),
                    "evidence": [f"{_display_name(med)} ({med.get('source_document','')})"],
                    "source_documents": [med.get("source_document", "")],
                    "page_numbers": [med.get("page_number") or 1],
                    "confidence": 48.0,
                    "recommended_action": "Available records may be incomplete. Confirm with a clinician.",
                }
            )
        if med.get("confidence", 100) < 55:
            alerts.append(
                {
                    "title": f"Low-confidence extraction: {_display_name(med)}",
                    "category": "Low Confidence",
                    "risk_level": INFO,
                    "medications_involved": [_display_name(med)],
                    "explanation": (
                        f"'{_display_name(med)}' was extracted with low confidence. It may need manual review."
                    ),
                    "evidence": [f"{_display_name(med)} ({med.get('source_document','')})"],
                    "source_documents": [med.get("source_document", "")],
                    "page_numbers": [med.get("page_number") or 1],
                    "confidence": med.get("confidence", 50.0),
                    "recommended_action": "Professional review strongly recommended.",
                }
            )
    return alerts


def run_all_checks(medications: list[dict], allergies: list[dict]) -> list[dict]:
    """Run every safety rule and return the combined alert list."""
    alerts: list[dict] = []
    alerts.extend(detect_duplicate_medications(medications))
    alerts.extend(detect_drug_interactions(medications))
    alerts.extend(detect_dosage_conflicts(medications))
    alerts.extend(detect_allergy_conflicts(medications, allergies))
    alerts.extend(detect_timing_conflicts(medications))
    alerts.extend(detect_missing_info(medications))
    # De-duplicate by title+category
    seen = set()
    unique = []
    for a in alerts:
        a.setdefault("rule_id", "mg." + a["category"].lower().replace(" ", "_"))
        a.setdefault("rule_version", RULE_ENGINE_VERSION)
        a.setdefault(
            "rule_verification",
            "heuristic" if a["category"] in {"Missing Information", "Low Confidence"} else "deterministic",
        )
        key = (a["title"], a["category"])
        if key not in seen:
            seen.add(key)
            unique.append(a)
    return unique
