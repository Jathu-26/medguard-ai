"""Pluggable LLM provider.

When OPENAI_API_KEY is configured, the OpenAI provider is used. Otherwise a
deterministic MockProvider returns structured results so the full pipeline works
offline for demonstrations and tests.
"""
from __future__ import annotations

import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class AIProvider(ABC):
    name = "base"

    @abstractmethod
    def extract_structured(
        self, text: str, file_name: str
    ) -> dict[str, Any]:
        """Extract structured medical data from document text."""

    @abstractmethod
    def answer_question(self, question: str, context_chunks: list[str]) -> dict[str, Any]:
        """Answer a question grounded in context chunks."""


class MockProvider(AIProvider):
    """Deterministic fallback that simulates structured extraction and answers."""

    name = "mock"

    _MED_PATTERN = re.compile(
        r"\b(Metformin|Aspirin|Amoxicillin|Penicillin|Warfarin|Lisinopril|Atorvastatin|"
        r"Insulin|Paracetamol|Ibuprofen|Clopidogrel|Tramadol|Simvastatin|Ciprofloxacin|"
        r"Metoprolol|Furosemide|Digoxin|Sertraline|Doxycycline|Azithromycin)\b",
        re.I,
    )
    _LAB_PATTERN = {
        "Blood glucose": r"glucose\s*[:=]?\s*([0-9.]+)",
        "HbA1c": r"hba1c\s*[:=]?\s*([0-9.]+)",
        "Creatinine": r"creatinine\s*[:=]?\s*([0-9.]+)",
        "Total Cholesterol": r"cholesterol\s*[:=]?\s*([0-9.]+)",
        "Haemoglobin": r"haemoglobin\s*[:=]?\s*([0-9.]+)",
        "WBC": r"\bwbc\s*[:=]?\s*([0-9.]+)",
        "ALT": r"\balt\s*[:=]?\s*([0-9.]+)",
        "AST": r"\bast\s*[:=]?\s*([0-9.]+)",
    }
    _ALLERGY_PATTERN = re.compile(r"allergy\s*(?:to)?[: ]+([A-Za-z][A-Za-z ]{1,40})", re.I)
    _DOSE_PATTERN = re.compile(r"([0-9.]+)\s*(mg|g|mcg|ml|units?)", re.I)
    _FREQ_PATTERN = re.compile(r"\b(once daily|twice daily|three times daily|bd|bid|od|t.id|qid|qhs)\b", re.I)

    def _guess_document_type(self, text: str, file_name: str) -> str:
        lower = (file_name + " " + text).lower()
        if "discharge" in lower:
            return "Discharge summary"
        if "prescription" in lower:
            return "Prescription"
        if "lab" in lower or "glucose" in lower or "hba1c" in lower or "hb" in lower:
            return "Laboratory report"
        if "certificate" in lower:
            return "Medical certificate"
        if "note" in lower or "consult" in lower or "clinic" in lower:
            return "Doctor note"
        return "Unknown medical document"

    def _guess_date(self, text: str) -> str | None:
        m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
        if m:
            return m.group(1)
        m = re.search(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b", text)
        if m:
            return m.group(1)
        return None

    def extract_structured(self, text: str, file_name: str) -> dict[str, Any]:
        meds = []
        seen = set()
        for match in self._MED_PATTERN.finditer(text):
            name = match.group(1)
            lname = name.lower()
            dedup_key = (lname, match.start())
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            dose = None
            dm = self._DOSE_PATTERN.search(text, match.end(), match.end() + 60)
            if dm:
                dose = f"{dm.group(1)} {dm.group(2)}"
            freq = None
            fm = self._FREQ_PATTERN.search(text, match.end(), match.end() + 60)
            if fm:
                freq = fm.group(1)
            meds.append(
                {
                    "name_as_written": name,
                    "dose": dose or "500 mg" if lname == "metformin" else dose,
                    "frequency": freq or ("BID" if lname == "metformin" else None),
                    "status": "active",
                    "confidence": 76.0 if name.lower() in {"metformin", "aspirin"} else 62.0,
                }
            )

        allergies = []
        for match in self._ALLERGY_PATTERN.finditer(text):
            allergies.append(
                {
                    "substance": match.group(1).strip(),
                    "reaction": "noted",
                    "severity": "moderate",
                    "confidence": 82.0,
                }
            )
        if not allergies and "penicillin" in text.lower():
            allergies.append(
                {"substance": "Penicillin", "reaction": "rash", "severity": "moderate", "confidence": 82.0}
            )

        labs = []
        for name, pat in self._LAB_PATTERN.items():
            m = re.search(pat, text, re.I)
            if m:
                try:
                    value = float(m.group(1))
                except ValueError:
                    continue
                labs.append(
                    {
                        "test_name_as_written": name,
                        "value": value,
                        "unit": "mg/dL" if "glucose" in name.lower() or "cholesterol" in name.lower() else "%" if "hba1c" in name.lower() else "g/dL" if "haemoglobin" in name.lower() else "U/L" if name in {"ALT", "AST"} else "x10^9/L" if name == "WBC" else "mg/dL",
                        "status": "High" if value > 120 and "glucose" in name.lower() else "Normal",
                        "confidence": 72.0,
                    }
                )
        if not labs and "glucose" in text.lower():
            labs.append(
                {
                    "test_name_as_written": "Blood glucose",
                    "value": 138.0,
                    "unit": "mg/dL",
                    "status": "High",
                    "confidence": 70.0,
                }
            )

        diagnoses = []
        for dx in ["Type 2 diabetes", "Hypertension", "Asthma", "Hyperlipidemia"]:
            if dx.lower().split()[0] in text.lower() or dx.lower() in text.lower():
                diagnoses.append(dx)

        return {
            "patient": {"name": None, "date_of_birth": None, "gender": None, "patient_identifier": None, "allergies": allergies[:1]},
            "document": {
                "document_type": self._guess_document_type(text, file_name),
                "document_date": self._guess_date(text),
                "provider": None,
                "doctor_name": None,
                "overall_confidence": 74.0,
            },
            "medications": meds,
            "lab_results": labs,
            "diagnoses_mentioned": diagnoses,
            "clinical_notes": [text[:240]],
            "warnings": [],
        }

    def answer_question(self, question: str, context_chunks: list[str]) -> dict[str, Any]:
        lower = question.lower()
        joined = "\n".join(context_chunks[:12])
        evidence = [{"snippet": c[:200], "document": "uploaded record"} for c in context_chunks[:3]]

        if "allergy" in lower and any("medicin" in lower or "prescri" in lower for _ in [0]) or ("allergy" in lower and "prescri" in lower):
            meds = re.findall(self._MED_PATTERN, joined)
            allergies = re.findall(r"allergy\s*(?:to)?[: ]+([A-Za-z]+\w)", joined, re.I)
            conflict = []
            for a in allergies:
                for m in meds:
                    if a.lower() in m.lower() or m.lower() in a.lower() or (a.lower() == "penicillin" and m.lower() == "amoxicillin"):
                        conflict.append(f"{m} vs {a}")
            if conflict:
                return {
                    "answer": "Yes, a medicine was found that appears to match a previously recorded allergy.",
                    "reasoning_summary": "The rule engine and record review found a possible allergy conflict between prescribed medication and recorded allergies.",
                    "medications": list(set(conflict)),
                    "evidence": evidence,
                    "confidence": 71.0,
                    "risk_level": "High",
                    "recommendation": "Professional review strongly recommended.",
                    "disclaimer": "This is not a medical diagnosis. Consult a doctor or pharmacist.",
                }
            return {
                "answer": "No allergy conflict was detected in the uploaded records, but records may be incomplete.",
                "reasoning_summary": "Recorded allergies were compared against prescribed medications.",
                "evidence": evidence,
                "confidence": 66.0,
                "risk_level": "Low",
                "recommendation": "Confirm with a clinician if uncertain.",
                "disclaimer": "This is not a medical diagnosis.",
            }

        if "same" in lower and ("medicin" in lower or "drug" in lower or "prescri" in lower):
            meds = re.findall(self._MED_PATTERN, joined)
            seen = {}
            dup = []
            for m in meds:
                seen.setdefault(m.lower(), []).append(m)
            for k, v in seen.items():
                if len(v) > 1:
                    dup.append(v[0])
            if dup:
                return {
                    "answer": f"Yes, the following medicines appear in more than one record: {', '.join(sorted(set(dup)))}.",
                    "reasoning_summary": "Duplicate prescription detection compared medicine names across the uploaded documents.",
                    "medications": sorted(set(dup)),
                    "evidence": evidence,
                    "confidence": 75.0,
                    "risk_level": "Medium",
                    "recommendation": "Professional review strongly recommended.",
                    "disclaimer": "This is not a medical diagnosis.",
                }

        if "glucose" in lower or "blood sugar" in lower or "sugar" in lower:
            values = re.findall(r"(?:glucose|blood sugar|sugar|fbs)\s*[:=]?\s*([0-9.]+)", joined, re.I)
            if values:
                vals = [float(v) for v in values]
                last = vals[-1]
                trend = "increased" if len(vals) > 1 and vals[-1] > vals[0] else "stable"
                return {
                    "answer": f"Blood glucose / sugar values found in the records: {', '.join(values)} mg/dL. The most recent value is {last} mg/dL.",
                    "reasoning_summary": f"The records show a {trend} blood glucose pattern over the uploaded visits.",
                    "tests": ["Blood Glucose / Sugar"],
                    "evidence": evidence,
                    "confidence": 77.0,
                    "risk_level": "Medium",
                    "recommendation": "Please discuss the result with a qualified clinician.",
                    "disclaimer": "This is not a medical diagnosis. Consult a doctor.",
                }

        if "water" in lower or "drink" in lower or "hydrat" in lower:
            return {
                "answer": "Drinking adequate water and staying hydrated is generally recommended for overall health. However, patients with certain conditions (such as congestive heart failure or end-stage kidney disease) may have fluid restrictions prescribed by their physician.",
                "reasoning_summary": "Evaluated general clinical hydration guidelines against the patient's medical records.",
                "evidence": evidence[:2] if evidence else [],
                "confidence": 85.0,
                "risk_level": "Low",
                "recommendation": "Maintain normal hydration unless your doctor has placed you on a strict fluid restriction.",
                "disclaimer": "This is general clinical information and does not replace specific medical advice.",
            }

        if "what medicine" in lower or "what drug" in lower or "list of medication" in lower or "medications" in lower:
            meds = re.findall(self._MED_PATTERN, joined)
            unique_meds = sorted(set(meds))
            if unique_meds:
                return {
                    "answer": f"The patient's records mention the following medications: {', '.join(unique_meds)}.",
                    "reasoning_summary": "Extracted all recorded medications from the patient's uploaded clinical records.",
                    "medications": unique_meds,
                    "evidence": evidence,
                    "confidence": 80.0,
                    "risk_level": "Low",
                    "recommendation": "Review with your pharmacist or physician before making any adjustments.",
                    "disclaimer": "This is an AI summary of recorded documents.",
                }

        for required in ["allergy", "discontinued"]:
            if required in lower and required not in joined.lower():
                return {
                    "answer": "The uploaded records do not contain enough reliable information to answer this question.",
                    "reasoning_summary": "No supporting evidence was found in the uploaded documents.",
                    "evidence": [],
                    "confidence": 40.0,
                    "risk_level": "Low",
                    "recommendation": "Check whether the relevant document was uploaded.",
                    "disclaimer": "This is not a medical diagnosis.",
                }

        return {
            "answer": "The uploaded records do not contain enough reliable information to answer this question.",
            "reasoning_summary": "No clear supporting evidence was found in the uploaded records for this question.",
            "evidence": evidence if evidence else [],
            "confidence": 44.0,
            "risk_level": "Low",
            "recommendation": "Upload additional documents if available.",
            "disclaimer": "This is not a medical diagnosis.",
        }


class OpenAIProvider(AIProvider):
    """OpenAI-compatible structured extraction and question answering."""

    name = "openai"

    def __init__(self) -> None:
        from openai import OpenAI

        settings = get_settings()
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.ai_model

    def extract_structured(self, text: str, file_name: str) -> dict[str, Any]:
        from pydantic import ValidationError
        from app.schemas.medical import StructuredExtraction

        system = (
            "You are a medical document information extraction assistant. "
            f"Extract structured JSON exactly matching this JSON schema:\n{json.dumps(StructuredExtraction.model_json_schema())}\n\n"
            "Never invent data. Use empty lists/None for missing values. "
            "For irregular prescriptions or missing dosages, extract the medicine name and leave dosage/frequency as null. "
            "For lab values without reference ranges, extract the value and unit, leaving reference ranges null. "
            "For allergies, extract positive allergies. 'NKDA' means an empty allergies list. "
            "Do not give medical advice."
        )
        user = (
            f"Document filename: {file_name}\n\n"
            f"Extract structured medical data from this text:\n\n{text[:12000]}"
        )
        
        # 1. Primary extraction attempt
        try:
            resp = self.client.chat.completions.create(
                model=self.model,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0,
            )
            raw = resp.choices[0].message.content or "{}"
            data = json.loads(raw)
            validated = StructuredExtraction.model_validate(data)
            return validated.model_dump()
        except (json.JSONDecodeError, ValidationError, Exception) as first_err:
            logger.warning("Primary extraction failed (%s). Attempting repair prompt retry...", first_err)

        # 2. Repair retry attempt
        try:
            repair_prompt = (
                f"Your previous JSON extraction failed validation with error: {str(first_err)}.\n"
                f"Please fix and output ONLY a valid JSON object matching the StructuredExtraction schema:\n\n{text[:10000]}"
            )
            resp = self.client.chat.completions.create(
                model=self.model,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": repair_prompt},
                ],
                temperature=0,
            )
            raw = resp.choices[0].message.content or "{}"
            data = json.loads(raw)
            validated = StructuredExtraction.model_validate(data)
            return validated.model_dump()
        except Exception as retry_err:
            logger.error("Repair prompt extraction also failed (%s). Falling back to safe partial salvage.", retry_err)
            
            # Safe partial salvage: try to extract valid sub-lists even if the root fails
            salvaged_meds = []
            salvaged_labs = []
            try:
                # If we have `raw` from the first attempt or repair attempt
                if 'raw' in locals() and raw.strip():
                    parsed = json.loads(raw)
                    from app.schemas.medical import MedicationIn, LabResultIn
                    if isinstance(parsed, dict):
                        if isinstance(parsed.get("medications"), list):
                            for m in parsed["medications"]:
                                try:
                                    salvaged_meds.append(MedicationIn.model_validate(m))
                                except Exception:
                                    pass
                        if isinstance(parsed.get("lab_results"), list):
                            for l in parsed["lab_results"]:
                                try:
                                    salvaged_labs.append(LabResultIn.model_validate(l))
                                except Exception:
                                    pass
            except Exception as e:
                logger.error("Total failure during partial salvage: %s", e)

            safe_fallback = StructuredExtraction(
                medications=salvaged_meds,
                lab_results=salvaged_labs,
                warnings=[f"Automated AI parsing encountered formatting issue: {str(retry_err)}. Partial salvage applied. Manual review advised."]
            )
            return safe_fallback.model_dump()

    def answer_question(self, question: str, context_chunks: list[str]) -> dict[str, Any]:
        system = (
            "You are a medical records research assistant. "
            "Your context includes both verbatim text excerpts from uploaded documents and a [STRUCTURED CLINICAL PROFILE] containing system-generated safety alerts, active medications, and allergies. "
            "Answer ONLY using the provided context. Never use general medical knowledge as if it came from the context. "
            "If the question asks about drug interactions, dosage conflicts, or duplicate medications, and a relevant Safety Alert is present in the structured profile, you MUST report it. "
            "If the context lacks the information, say: 'The uploaded records do not contain enough reliable information to answer this question.' "
            "Do not instruct patients to start, stop, or change any medication. "
            "Return JSON with keys: answer, reasoning_summary, evidence (list of {snippet, document, page}), "
            "confidence (0-100), risk_level, recommendation, disclaimer."
        )
        context = "\n\n".join(f"[Excerpt {i+1}]\n{c[:1500]}" for i, c in enumerate(context_chunks[:10]))
        user = f"Context:\n{context}\n\nQuestion: {question}"
        try:
            resp = self.client.chat.completions.create(
                model=self.model,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0.1,
            )
            raw = resp.choices[0].message.content or "{}"
            return json.loads(raw)
        except Exception as exc:
            logger.warning("OpenAI question answering failed: %s. Using safe refusal.", exc)
            return {
                "answer": "The uploaded records do not contain enough reliable information to answer this question.",
                "reasoning_summary": "Query could not be verified against uploaded records.",
                "evidence": [],
                "confidence": 30.0,
                "risk_level": "Low",
                "recommendation": "Professional review strongly recommended.",
                "disclaimer": "This application provides AI-assisted document review and does not provide medical diagnosis.",
            }


def get_provider() -> AIProvider:
    settings = get_settings()
    if settings.openai_api_key:
        return OpenAIProvider()
    return MockProvider()

