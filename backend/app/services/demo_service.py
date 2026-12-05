"""Demo patient and synthetic document loading.

The demo works without an AI API by using pre-baked synthetic documents that
exercise duplicate, interaction, dosage, allergy, and lab-trend scenarios.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import generate_storage_name, safe_path
from app.core.storage import seal
from app.document_processing.classifier import classify_document
from app.medical_rules.normalisation import normalise_lab_test, normalise_medicine
from app.models import (
    DocumentPage,
    MedicalDocument,
    Patient,
)
from app.schemas.medical import StructuredExtraction
from app.services.analytics_service import build_timeline_events
from app.services.chat_service import index_document_chunks
from app.services.processing_service import persist_extraction, rerun_rules_for_patient

# Synthetic documents for the demo patient. Each is a .txt file so text extraction
# is deterministic and no OCR is required.
DEMO_DOCUMENTS = [
    {
        "name": "visit1_prescription.txt",
        "date": "2024-03-10",
        "provider": "City General Hospital",
        "doctor": "Dr. A. Patel",
        "text": (
            "PRESCRIPTION\n"
            "Patient: Demo Patient\n"
            "Date: 2024-03-10\n\n"
            "1. Metformin 500 mg twice daily (BID) - active\n"
            "2. Lisinopril 10 mg once daily - active\n"
            "3. Aspirin 81 mg once daily - active\n\n"
            "Allergy to Penicillin (rash) noted. Follow-up in 2 weeks.\n"
            "Diagnosis: Type 2 diabetes, Hypertension.\n"
        ),
    },
    {
        "name": "visit2_doctor_note.txt",
        "date": "2024-04-05",
        "provider": "City General Hospital",
        "doctor": "Dr. A. Patel",
        "text": (
            "DOCTOR NOTE\n"
            "Date: 2024-04-05\n\n"
            "Change Metformin to 850 mg twice daily (BID). "
            "Add Amoxicillin 500 mg three times daily for 7 days for respiratory infection.\n"
            "Continue Lisinopril. Aspirin 81 mg continues.\n"
            "Blood glucose 152 mg/dL. HbA1c 7.4%.\n"
            "Diagnosis: Type 2 diabetes, Hypertension, Respiratory infection.\n"
        ),
    },
    {
        "name": "visit3_lab_report.txt",
        "date": "2024-05-20",
        "provider": "Metro Diagnostic Lab",
        "doctor": None,
        "text": (
            "LABORATORY REPORT\n"
            "Date: 2024-05-20\n\n"
            "Blood glucose 168 mg/dL (High)\n"
            "HbA1c 7.8%\n"
            "Creatinine 1.1 mg/dL\n"
            "Total Cholesterol 210 mg/dL (High)\n"
            "Haemoglobin 12.5 g/dL\n"
            "WBC 9.2 x10^9/L\n"
        ),
    },
    {
        "name": "visit4_discharge.txt",
        "date": "2024-06-15",
        "provider": "City General Hospital",
        "doctor": "Dr. M. Chen",
        "text": (
            "DISCHARGE SUMMARY\n"
            "Date: 2024-06-15\n\n"
            "Admitted for unstable blood pressure. "
            "Discharge medications: Metformin 500 mg BID, Lisinopril 10 mg once daily, "
            "Atorvastatin 20 mg once daily.\n"
            "Warfarin 5 mg once daily added for anticoagulation.\n"
            "Discontinue Aspirin to reduce bleeding risk.\n"
            "Blood glucose 175 mg/dL. Creatinine 1.2 mg/dL.\n"
        ),
    },
]


def _store_demo_file(patient_id: str, doc: dict) -> tuple[Path, str, int]:
    """Store an isolated per-patient copy of a demo document (encrypted when configured)."""
    settings = get_settings()
    raw_bytes = doc["text"].encode("utf-8")
    storage_name = generate_storage_name(doc["name"], ".txt")
    if settings.storage_encryption_key:
        storage_name += ".enc"
    patient_dir = settings.upload_path / patient_id
    patient_dir.mkdir(parents=True, exist_ok=True)
    stored_path = safe_path(patient_dir, storage_name)
    stored_path.write_bytes(seal(raw_bytes))
    try:
        os.chmod(stored_path, 0o600)
    except OSError:
        pass
    return stored_path, storage_name, len(raw_bytes)


def load_demo_patient(db: Session) -> str:
    """Create the demo patient and process all synthetic documents. Returns patient id."""
    patient = Patient(
        name="Demo Patient",
        date_of_birth="1982-04-12",
        gender="Female",
        reference_number="YGC-001",
        known_allergies=json.dumps(["Penicillin"]),
    )
    db.add(patient)
    db.commit()
    db.refresh(patient)

    for doc in DEMO_DOCUMENTS:
        stored_path, storage_name, size_bytes = _store_demo_file(patient.id, doc)
        text = doc["text"]
        pages = [text]

        md = MedicalDocument(
            patient_id=patient.id,
            file_name=storage_name,
            original_name=doc["name"],
            mime_type="text/plain",
            size_bytes=size_bytes,
            stored_path=str(stored_path),
            page_count=len(pages),
            classification=classify_document(text, doc["name"])[0],
            document_date=doc["date"],
            provider=doc["provider"],
            doctor_name=doc["doctor"],
            processing_status="completed",
            overall_confidence=82.0 if "lab" not in doc["name"] else 77.0,
            text_extraction_method="plaintext",
            ocr_used=False,
        )
        db.add(md)
        db.flush()

        for idx, page_text in enumerate(pages, start=1):
            db.add(
                DocumentPage(
                    document_id=md.id,
                    page_number=idx,
                    text=page_text,
                    method="plaintext",
                    confidence=85.0,
                )
            )

        extraction = _build_demo_extraction(doc, text)
        # Normalise demo medications & lab tests so all analytics, trends, and alerts match real processing
        meds = []
        for m in extraction.medications:
            md_item = m.model_dump() if hasattr(m, "model_dump") else dict(m)
            norm = normalise_medicine(md_item.get("name_as_written", ""))
            meds.append({**md_item, **norm})
        extraction.medications = meds  # type: ignore[assignment]

        labs = []
        for lab in extraction.lab_results:
            ld = lab.model_dump() if hasattr(lab, "model_dump") else dict(lab)
            norm = normalise_lab_test(ld.get("test_name_as_written", ""))
            ld["normalised_test_name"] = norm["normalised_test_name"]
            if ld.get("reference_min") is None and norm.get("ref_min") is not None:
                ld["reference_min"] = float(norm["ref_min"])
            if ld.get("reference_max") is None and norm.get("ref_max") is not None:
                ld["reference_max"] = float(norm["ref_max"])
            labs.append(ld)
        extraction.lab_results = labs  # type: ignore[assignment]

        persist_extraction(db, md, extraction, pages)
        index_document_chunks(db, md, pages)
        db.commit()

    rerun_rules_for_patient(db, patient.id)
    build_timeline_events(db, patient.id)
    return patient.id


def _build_demo_extraction(doc: dict, text: str) -> StructuredExtraction:
    """Build a deterministic StructuredExtraction for a demo document."""
    extraction = StructuredExtraction(
        patient={"name": "Demo Patient", "date_of_birth": "1982-04-12", "gender": "Female"},
        document={
            "file_name": doc["name"],
            "document_type": doc["name"].split("_")[0].title(),
            "document_date": doc["date"],
            "provider": doc["provider"],
            "doctor_name": doc["doctor"],
            "overall_confidence": 82.0,
        },
        diagnoses_mentioned=[],
        clinical_notes=[text[:200]],
        warnings=[],
    )

    if "prescription" in doc["name"]:
        extraction.patient.allergies.append(
            {"substance": "Penicillin", "reaction": "rash", "severity": "moderate", "confidence": 82.0}
        )
        extraction.medications = [
            {"name_as_written": "Metformin", "dose": "500 mg", "frequency": "BID", "status": "active", "confidence": 82.0},
            {"name_as_written": "Lisinopril", "dose": "10 mg", "frequency": "once daily", "status": "active", "confidence": 82.0},
            {"name_as_written": "Aspirin", "dose": "81 mg", "frequency": "once daily", "status": "active", "confidence": 82.0},
        ]
        extraction.diagnoses_mentioned = ["Type 2 diabetes", "Hypertension"]
    elif "doctor_note" in doc["name"]:
        extraction.medications = [
            {"name_as_written": "Metformin", "dose": "850 mg", "frequency": "BID", "status": "active", "confidence": 82.0},
            {"name_as_written": "Amoxicillin", "dose": "500 mg", "frequency": "three times daily", "duration": "7 days", "status": "active", "confidence": 82.0},
            {"name_as_written": "Lisinopril", "dose": "10 mg", "frequency": "once daily", "status": "active", "confidence": 82.0},
            {"name_as_written": "Aspirin", "dose": "81 mg", "frequency": "once daily", "status": "active", "confidence": 82.0},
        ]
        extraction.lab_results = [
            {"test_name_as_written": "Blood glucose", "value": 152.0, "unit": "mg/dL", "status": "High", "confidence": 78.0},
            {"test_name_as_written": "HbA1c", "value": 7.4, "unit": "%", "status": "High", "confidence": 78.0},
        ]
        extraction.diagnoses_mentioned = ["Type 2 diabetes", "Hypertension", "Respiratory infection"]
    elif "lab_report" in doc["name"]:
        extraction.lab_results = [
            {"test_name_as_written": "Blood glucose", "value": 168.0, "unit": "mg/dL", "status": "High", "confidence": 80.0},
            {"test_name_as_written": "HbA1c", "value": 7.8, "unit": "%", "status": "High", "confidence": 80.0},
            {"test_name_as_written": "Creatinine", "value": 1.1, "unit": "mg/dL", "status": "Normal", "confidence": 80.0},
            {"test_name_as_written": "Total Cholesterol", "value": 210.0, "unit": "mg/dL", "status": "High", "confidence": 80.0},
            {"test_name_as_written": "Haemoglobin", "value": 12.5, "unit": "g/dL", "status": "Normal", "confidence": 80.0},
            {"test_name_as_written": "WBC", "value": 9.2, "unit": "x10^9/L", "status": "Normal", "confidence": 80.0},
        ]
    elif "discharge" in doc["name"]:
        extraction.medications = [
            {"name_as_written": "Metformin", "dose": "500 mg", "frequency": "BID", "status": "active", "confidence": 82.0},
            {"name_as_written": "Lisinopril", "dose": "10 mg", "frequency": "once daily", "status": "active", "confidence": 82.0},
            {"name_as_written": "Atorvastatin", "dose": "20 mg", "frequency": "once daily", "status": "active", "confidence": 82.0},
            {"name_as_written": "Warfarin", "dose": "5 mg", "frequency": "once daily", "status": "active", "confidence": 82.0},
            {"name_as_written": "Aspirin", "dose": "81 mg", "frequency": "once daily", "status": "discontinued", "confidence": 82.0},
        ]
        extraction.lab_results = [
            {"test_name_as_written": "Blood glucose", "value": 175.0, "unit": "mg/dL", "status": "High", "confidence": 80.0},
            {"test_name_as_written": "Creatinine", "value": 1.2, "unit": "mg/dL", "status": "Normal", "confidence": 80.0},
        ]
        extraction.diagnoses_mentioned = ["Hypertension"]
    return extraction
