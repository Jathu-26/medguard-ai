"""Document processing orchestration.

Handles text extraction, classification, structured extraction, normalisation,
rule-engine checks, and persistence of all extracted entities.
"""
from __future__ import annotations

import json
import hashlib
import logging
from pathlib import Path

from sqlalchemy.orm import Session

from app.ai.provider import get_provider
from app.core.storage import readable_path
from app.document_processing.classifier import classify_document, compute_confidence
from app.document_processing.extractor import extract_text
from app.medical_rules.engine import run_all_checks
from app.medical_rules.normalisation import (
    confidence_from_date,
    convert_lab_value,
    normalise_lab_test,
    normalise_medicine,
    parse_date,
)
from app.models import (
    Allergy,
    DiagnosisMention,
    DocumentPage,
    LabResult,
    MedicalDocument,
    MedicalVisit,
    Medication,
    Patient,
    SafetyAlert,
    DocumentChunk,
    Prescription,
    ClinicalNote,
)
from app.schemas.medical import StructuredExtraction

logger = logging.getLogger(__name__)

PROCESSING_STAGES = [
    "Reading document",
    "Extracting text",
    "Detecting document type",
    "Detecting patient information",
    "Extracting prescriptions",
    "Extracting allergies",
    "Extracting lab results",
    "Normalising medicine names",
    "Checking medication risks",
    "Analysing lab trends",
    "Building patient timeline",
    "Preparing dashboard",
]


def _find_entity_page(pages: list[str], search_terms: list[str | None]) -> int:
    """Find the 1-indexed page where any of the search terms appear."""
    for idx, page_text in enumerate(pages, start=1):
        lower_page = page_text.lower()
        for term in search_terms:
            if term and len(term.strip()) >= 3 and term.lower() in lower_page:
                return idx
    return 1


def _find_source_snippet(pages: list[str], search_terms: list[str | None]) -> str | None:
    """Return the first line containing any search term as verifiable source_text."""
    for page_text in pages:
        for line in page_text.splitlines():
            clean = line.strip()
            if not clean:
                continue
            lower_line = clean.lower()
            for term in search_terms:
                if term and len(term.strip()) >= 3 and term.lower() in lower_line:
                    return clean[:240]
    return None


def _parse_patient_known_allergies(raw: str | None) -> list[str]:
    if not raw or not raw.strip():
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(item).strip() for item in parsed if str(item).strip()]
    except (ValueError, TypeError):
        pass
    return [part.strip() for part in raw.split(",") if part.strip()]


def process_document(
    db: Session,
    doc: MedicalDocument,
    run_rules: bool = True,
    progress_callback=None,
) -> MedicalDocument:
    """Run the full extraction pipeline for a single document with optional real stage updates."""
    doc.processing_status = "processing"
    db.commit()

    def update_stage(stage_name: str, pct: float):
        if progress_callback:
            try:
                progress_callback(stage_name, pct)
            except Exception as e:
                logger.warning("Stage callback error: %s", e)

    try:
        update_stage("Reading document", 10.0)
        stored = Path(doc.stored_path) if doc.stored_path else None
        if stored is None or not stored.exists():
            raise FileNotFoundError("Stored file missing")

        # 1. Extract text
        update_stage("Extracting text", 25.0)
        with readable_path(stored, doc.original_name) as processing_path:
            pages, method, ocr_used = extract_text(processing_path, doc.mime_type)
        text = "\n".join(pages).strip()
        doc.text_extraction_method = method
        doc.ocr_used = ocr_used
        doc.page_count = max(1, len(pages))
        db.commit()

        # Save page-level text
        db.query(DocumentPage).filter(DocumentPage.document_id == doc.id).delete()
        for idx, page_text in enumerate(pages, start=1):
            db.add(
                DocumentPage(
                    document_id=doc.id,
                    page_number=idx,
                    text=page_text,
                    method=method,
                    confidence=80.0 if not ocr_used else 60.0,
                )
            )
        db.commit()

        if not text.strip():
            doc.processing_status = "needs_review"
            doc.error_message = "No text could be extracted. The document may be empty, scanned poorly, or password-protected."
            db.commit()
            update_stage("Completed with review needed", 100.0)
            return doc

        # 2. Classify
        update_stage("Detecting document type", 40.0)
        classification, _ = classify_document(text, doc.original_name)
        doc.classification = classification

        # 3. Structured extraction via AI provider
        update_stage("Extracting clinical entities", 60.0)
        provider = get_provider()
        raw = provider.extract_structured(text, doc.original_name)
        extraction = StructuredExtraction.model_validate(raw)

        # 4. Normalise medications and labs
        update_stage("Normalising medicine & lab names", 75.0)
        meds = []
        for m in extraction.medications:
            norm = normalise_medicine(m.name_as_written)
            meds.append({**m.model_dump(), **norm})
        extraction.medications = meds  # type: ignore[assignment]

        labs = []
        for lab in extraction.lab_results:
            lab_dict = lab.model_dump()
            norm = normalise_lab_test(lab.test_name_as_written)
            norm_name = norm["normalised_test_name"]
            target_unit = norm.get("unit")
            conv_val, conv_unit, unit_compatible = convert_lab_value(
                norm_name,
                lab_dict.get("value"),
                lab_dict.get("unit"),
                target_unit,
            )
            ref_min = lab_dict.get("reference_min")
            ref_max = lab_dict.get("reference_max")
            if unit_compatible:
                if ref_min is None and norm.get("ref_min") is not None:
                    ref_min = float(norm["ref_min"])
                if ref_max is None and norm.get("ref_max") is not None:
                    ref_max = float(norm["ref_max"])
            status = lab_dict.get("status")
            if not status and conv_val is not None and ref_min is not None and ref_max is not None:
                if conv_val > ref_max:
                    status = "High"
                elif conv_val < ref_min:
                    status = "Low"
                else:
                    status = "Normal"
            lab_dict["normalised_test_name"] = norm_name
            lab_dict["value"] = conv_val
            lab_dict["unit"] = conv_unit
            lab_dict["reference_min"] = ref_min
            lab_dict["reference_max"] = ref_max
            lab_dict["status"] = status
            if not lab_dict.get("confidence"):
                lab_dict["confidence"] = norm.get("confidence", 0.0)
            labs.append(lab_dict)
        extraction.lab_results = labs  # type: ignore[assignment]

        # 5. Compute document-level confidence
        date_conf = confidence_from_date(extraction.document.document_date)
        overall = compute_confidence(
            ocr_used=ocr_used,
            text_length=len(text),
            structured={"medications": meds, "lab_results": labs},
            date_confidence=date_conf,
        )
        doc.overall_confidence = overall
        if extraction.document.document_date:
            doc.document_date = parse_date(extraction.document.document_date)
        else:
            doc.document_date = None
        doc.provider = extraction.document.provider
        doc.doctor_name = extraction.document.doctor_name

        # 6. Persist structured entities with accurate page tracking
        update_stage("Persisting entities & cross-referencing", 85.0)
        _clear_existing_entities(db, doc.id)
        persist_extraction(db, doc, extraction, pages)
        from app.services.chat_service import index_document_chunks
        index_document_chunks(db, doc, pages)

        if run_rules:
            update_stage("Checking medication risks & lab trends", 92.0)
            rerun_rules_for_patient(db, doc.patient_id)

        doc.processing_status = "completed"
        doc.error_message = None
        db.commit()
        update_stage("Completed", 100.0)
        return doc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Processing failed for document %s", doc.id)
        doc.processing_status = "failed"
        doc.error_message = friendly_error(exc)
        db.commit()
        update_stage(f"Failed: {friendly_error(exc)}", 100.0)
        return doc


def friendly_error(exc: Exception) -> str:
    """Map technical exceptions to user-friendly messages."""
    msg = str(exc).lower()
    if "invalid structured output" in msg:
        return "AI extraction returned invalid data. Please try again."
    if "password" in msg or "encrypted" in msg:
        return "The PDF is password-protected. Please upload an unlocked copy."
    if "corrupt" in msg or "damaged" in msg or "file was not found" in msg:
        return "The document appears to be corrupted. Please upload it again."
    if "empty" in msg or "no text" in msg:
        return "No text could be extracted from this document. It may need manual review."
    if "timeout" in msg or "timed out" in msg:
        return "Processing timed out. Please try again."
    if "api" in msg or "openai" in msg or "network" in msg:
        return "The AI service is unavailable. Please try again later."
    return "Processing failed. Please try again or upload a clearer document."


def _clear_existing_entities(db: Session, document_id: str) -> None:
    """Remove an earlier extraction before retrying the same document."""
    for model in (Prescription, Medication, LabResult, Allergy, DiagnosisMention, ClinicalNote, MedicalVisit, DocumentChunk):
        db.query(model).filter(model.document_id == document_id).delete(synchronize_session=False)
    db.flush()


def persist_extraction(
    db: Session,
    doc: MedicalDocument,
    extraction: StructuredExtraction,
    pages: list[str] | None = None,
) -> None:
    """Store extracted medications, labs, allergies, diagnoses, visit, and evidence with page tracking."""
    pages_list = pages or []

    # Visit
    visit = MedicalVisit(
        patient_id=doc.patient_id,
        document_id=doc.id,
        visit_date=parse_date(extraction.document.document_date),
        provider=extraction.document.provider,
        doctor_name=extraction.document.doctor_name,
        visit_summary="; ".join(extraction.clinical_notes[:3]),
        confidence=extraction.document.overall_confidence,
    )
    db.add(visit)
    db.flush()

    for m in extraction.medications:
        md = m.model_dump() if hasattr(m, "model_dump") else m
        page_num = md.get("page_number")
        if not page_num and pages_list:
            page_num = _find_entity_page(pages_list, [md.get("name_as_written"), md.get("generic_name"), md.get("source_text")])

        source_text = md.get("source_text") or (
            _find_source_snippet(pages_list, [md.get("name_as_written"), md.get("generic_name")]) if pages_list else None
        )
        med = Medication(
            patient_id=doc.patient_id,
            document_id=doc.id,
            visit_id=visit.id,
            name_as_written=md.get("name_as_written") or "",
            normalised_name=md.get("normalised_name"),
            generic_name=md.get("generic_name"),
            brand_name=md.get("brand_name"),
            active_ingredient=md.get("active_ingredient"),
            strength=md.get("strength"),
            dose=md.get("dose"),
            frequency=md.get("frequency"),
            duration=md.get("duration"),
            route=md.get("route"),
            start_date=parse_date(md.get("start_date")),
            end_date=parse_date(md.get("end_date")),
            status=md.get("status"),
            instructions=md.get("instructions"),
            match_confidence=md.get("match_confidence", 0.0),
            confidence=md.get("confidence", 0.0),
            source_text=source_text,
            page_number=page_num or 1,
        )
        db.add(med)

    for lab in extraction.lab_results:
        ld = lab.model_dump() if hasattr(lab, "model_dump") else lab
        page_num = ld.get("page_number")
        if not page_num and pages_list:
            page_num = _find_entity_page(pages_list, [ld.get("test_name_as_written"), ld.get("normalised_test_name"), ld.get("source_text")])
        source_text = ld.get("source_text") or (
            _find_source_snippet(pages_list, [ld.get("test_name_as_written"), ld.get("normalised_test_name")]) if pages_list else None
        )

        lab_res = LabResult(
            patient_id=doc.patient_id,
            document_id=doc.id,
            test_name_as_written=ld.get("test_name_as_written") or "",
            normalised_test_name=ld.get("normalised_test_name"),
            value=ld.get("value"),
            text_value=ld.get("text_value"),
            unit=ld.get("unit"),
            reference_min=ld.get("reference_min"),
            reference_max=ld.get("reference_max"),
            reference_text=ld.get("reference_text"),
            status=ld.get("status"),
            date=parse_date(ld.get("date")) or parse_date(doc.document_date),
            confidence=ld.get("confidence", 0.0),
            source_text=source_text,
            page_number=page_num or 1,
        )
        db.add(lab_res)

    for a in extraction.patient.allergies:
        ad = a.model_dump() if hasattr(a, "model_dump") else a
        page_num = ad.get("page_number")
        if not page_num and pages_list:
            page_num = _find_entity_page(pages_list, [ad.get("substance"), ad.get("source_text")])
        source_text = ad.get("source_text") or (
            _find_source_snippet(pages_list, [ad.get("substance")]) if pages_list else None
        )

        allergy = Allergy(
            patient_id=doc.patient_id,
            document_id=doc.id,
            substance=ad.get("substance"),
            reaction=ad.get("reaction"),
            severity=ad.get("severity"),
            date_recorded=parse_date(ad.get("date_recorded")),
            confidence=ad.get("confidence", 0.0),
            source_text=source_text,
            page_number=page_num or 1,
        )
        db.add(allergy)

    for dx in extraction.diagnoses_mentioned:
        page_num = _find_entity_page(pages_list, [dx]) if pages_list else 1
        db.add(
            DiagnosisMention(
                patient_id=doc.patient_id,
                visit_id=visit.id,
                document_id=doc.id,
                diagnosis=dx,
                confidence=extraction.document.overall_confidence,
                page_number=page_num,
            )
        )

    db.commit()


def rerun_rules_for_patient(db: Session, patient_id: str) -> None:
    """Reconcile findings while retaining alert identity and review history."""
    old_alerts = db.query(SafetyAlert).filter(SafetyAlert.patient_id == patient_id).all()
    def fingerprint(title, category, medications, documents):
        payload = json.dumps([title, category, sorted(medications), sorted(documents)], sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()
    by_fingerprint = {}
    for old in old_alerts:
        old.fingerprint = old.fingerprint or fingerprint(old.title, old.category, json.loads(old.medications_involved or "[]"), json.loads(old.source_documents or "[]"))
        old.active = False
        by_fingerprint[old.fingerprint] = old

    meds = (
        db.query(Medication)
        .filter(Medication.patient_id == patient_id)
        .all()
    )
    allergies = (
        db.query(Allergy)
        .filter(Allergy.patient_id == patient_id)
        .all()
    )

    def _get_unique_doc_label(doc_id: str | None) -> str:
        if not doc_id:
            return ""
        doc = db.get(MedicalDocument, doc_id)
        if not doc:
            return ""
        # document_date is often a string from parse_date
        date_str = str(doc.document_date)[:10] if doc.document_date else "Unknown Date"
        classification = doc.classification or "Document"
        return f"{classification} ({date_str}) [{doc.original_name}]"

    def _get_doc_date(doc_id: str | None) -> str | None:
        if not doc_id:
            return None
        doc = db.get(MedicalDocument, doc_id)
        return str(doc.document_date)[:10] if doc and doc.document_date else None

    med_dicts = [
        {
            "name_as_written": m.name_as_written,
            "normalised_name": m.normalised_name,
            "dose": m.dose,
            "frequency": m.frequency,
            "duration": m.duration,
            "route": m.route,
            "status": m.status,
            "start_date": m.start_date,
            "end_date": m.end_date,
            "date": _get_doc_date(m.document_id),
            "confidence": m.confidence,
            "source_document": _get_unique_doc_label(m.document_id),
            "page_number": getattr(m, "page_number", 1) or 1,
        }
        for m in meds
    ]
    allergy_dicts = [
        {
            "substance": a.substance,
            "reaction": a.reaction,
            "severity": a.severity,
            "source_document": _get_unique_doc_label(a.document_id),
            "page_number": getattr(a, "page_number", 1) or 1,
        }
        for a in allergies
    ]
    # Also include manually documented allergies from the Patient profile
    patient = db.get(Patient, patient_id)
    recorded_substances = {(a.get("substance") or "").strip().lower() for a in allergy_dicts}
    if patient and patient.known_allergies:
        for substance in _parse_patient_known_allergies(patient.known_allergies):
            if substance.lower() not in recorded_substances:
                recorded_substances.add(substance.lower())
                allergy_dicts.append(
                    {
                        "substance": substance,
                        "reaction": "documented on patient profile",
                        "severity": "unspecified",
                        "source_document": "Patient Profile",
                        "page_number": 1,
                    }
                )

    alerts = run_all_checks(med_dicts, allergy_dicts)
    for a in alerts:
        fp = fingerprint(a["title"], a["category"], a.get("medications_involved", []), a.get("source_documents", []))
        row = by_fingerprint.get(fp)
        if row is None:
            row = SafetyAlert(patient_id=patient_id, fingerprint=fp, review_status="pending_review")
            db.add(row)
        row.active = True
        row.title = a["title"]
        row.category = a["category"]
        row.risk_level = a["risk_level"]
        row.medications_involved = json.dumps(a.get("medications_involved", []))
        row.relevant_dates = json.dumps(a.get("relevant_dates", []))
        row.explanation = a.get("explanation")
        row.evidence = json.dumps(a.get("evidence", []))
        row.source_documents = json.dumps(a.get("source_documents", []))
        row.page_numbers = json.dumps(a.get("page_numbers", []))
        row.confidence = a.get("confidence", 0.0)
        row.recommended_action = a.get("recommended_action")
        row.rule_id = a.get("rule_id") or ("mg." + a["category"].lower().replace(" ", "_"))
        row.rule_version = str(a.get("rule_version") or "2.0")
        row.rule_verification = str(a.get("rule_verification") or "deterministic")
    db.commit()

