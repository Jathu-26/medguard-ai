"""Cross-document chat service with hybrid retrieval, clinical entity boosting, and evidence-grounded answers."""
from __future__ import annotations

import json
import math
import logging
import re
import uuid
from collections import defaultdict
from typing import Any

from sqlalchemy.orm import Session

from app.ai.provider import get_provider
from app.core.config import get_settings
from app.models import (
    Allergy,
    ChatMessage,
    ChatSession,
    DiagnosisMention,
    DocumentPage,
    DocumentChunk,
    LabResult,
    MedicalDocument,
    MedicalVisit,
    Medication,
    Patient,
    SafetyAlert,
)
from app.schemas.analytics import ChatAnswerOut

logger = logging.getLogger(__name__)


def _embeddings(texts: list[str]) -> list[list[float]]:
    from openai import OpenAI
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key, timeout=20.0, max_retries=2)
    response = client.embeddings.create(model=settings.embedding_model, input=texts)
    return [item.embedding for item in sorted(response.data, key=lambda item: item.index)]


def _vector_upsert(patient_id: str, doc: MedicalDocument, chunks: list[tuple[int, str]], embeddings: list[list[float]]) -> bool:
    """Optionally upsert patient-scoped chunk vectors to an external HTTP vector store when VECTOR_DATABASE_URL is configured."""
    url = (get_settings().vector_database_url or "").strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        return False
    try:
        import httpx

        points = [
            {
                "id": f"{doc.id}:{idx}",
                "vector": embeddings[idx],
                "payload": {
                    "patient_id": patient_id,
                    "document_id": doc.id,
                    "document": doc.original_name,
                    "document_date": str(doc.document_date or ""),
                    "doc_type": doc.classification or "Document",
                    "page": page_number,
                    "text": text,
                },
            }
            for idx, (page_number, text) in enumerate(chunks)
        ]
        with httpx.Client(timeout=httpx.Timeout(5.0, connect=2.0)) as client:
            resp = client.post(f"{url}/upsert", json={"points": points})
            resp.raise_for_status()
        return True
    except Exception as exc:
        logger.warning("External vector store upsert unavailable (%s); using SQL chunk vectors", type(exc).__name__)
        return False


def _vector_search(patient_id: str, query_embedding: list[float], top_k: int) -> list[dict[str, Any]]:
    """Optionally query an external HTTP vector store strictly filtered by patient_id."""
    url = (get_settings().vector_database_url or "").strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        return []
    try:
        import httpx

        with httpx.Client(timeout=httpx.Timeout(5.0, connect=2.0)) as client:
            resp = client.post(
                f"{url}/search",
                json={"vector": query_embedding, "limit": top_k, "filter": {"patient_id": patient_id}},
            )
            resp.raise_for_status()
            rows = resp.json().get("results", [])
        out: list[dict[str, Any]] = []
        for row in rows:
            payload = row.get("payload") or {}
            # Enforce strict tenant/patient isolation even on external vector store responses
            if payload.get("patient_id") != patient_id or not payload.get("text"):
                continue
            out.append(
                {
                    "text": payload["text"],
                    "document_id": payload.get("document_id"),
                    "document": payload.get("document", "Document"),
                    "document_date": payload.get("document_date", ""),
                    "doc_type": payload.get("doc_type", "Document"),
                    "page": int(payload.get("page") or 1),
                    "retrieval_method": "vector_store",
                }
            )
        return out
    except Exception as exc:
        logger.warning("External vector store search unavailable (%s); falling back to local retrieval", type(exc).__name__)
        return []


def index_document_chunks(db: Session, doc: MedicalDocument, pages: list[str]) -> None:
    db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete(synchronize_session=False)
    chunks = [(number, chunk) for number, page in enumerate(pages, 1) for chunk in _chunk_document(page)]
    embeddings = None
    settings = get_settings()
    if settings.semantic_retrieval_enabled and settings.openai_api_key and chunks:
        try:
            embeddings = []
            for start in range(0, len(chunks), 32):
                embeddings.extend(_embeddings([text for _, text in chunks[start:start + 32]]))
            if len(embeddings) != len(chunks):
                raise ValueError("Embedding count mismatch")
            _vector_upsert(doc.patient_id, doc, chunks, embeddings)
            doc.semantic_status = "indexed"
        except Exception as exc:
            logger.warning("Semantic indexing unavailable for document %s (%s)", doc.id, type(exc).__name__)
            embeddings = None
            doc.semantic_status = "keyword_only"
    else:
        doc.semantic_status = "keyword_only"
    for index, (page_number, chunk) in enumerate(chunks):
        db.add(DocumentChunk(patient_id=doc.patient_id, document_id=doc.id, page_number=page_number,
                             text=chunk, embedding=json.dumps(embeddings[index]) if embeddings else None))
    db.commit()


def _cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        return 0.0
    denominator = math.sqrt(sum(x * x for x in left)) * math.sqrt(sum(x * x for x in right))
    return sum(x * y for x, y in zip(left, right)) / denominator if denominator else 0.0


def _chunk_document(text: str, size: int = 500, overlap: int = 100) -> list[str]:
    """Split text into overlapping chunks."""
    words = re.split(r"\s+", text.strip())
    if not words or not words[0]:
        return []
    chunks = []
    i = 0
    while i < len(words):
        chunk = " ".join(words[i : i + size])
        if chunk:
            chunks.append(chunk)
        i += max(1, size - overlap)
    return chunks


def _get_patient_clinical_summary(db: Session, patient_id: str) -> str:
    """Compile structured patient clinical context (medications, allergies, labs, active alerts) to enrich RAG."""
    meds = db.query(Medication).filter(Medication.patient_id == patient_id).all()
    allergies = db.query(Allergy).filter(Allergy.patient_id == patient_id).all()
    alerts = (
        db.query(SafetyAlert)
        .filter(SafetyAlert.patient_id == patient_id, SafetyAlert.active.is_(True))
        .all()
    )
    labs = db.query(LabResult).filter(LabResult.patient_id == patient_id).order_by(LabResult.date.desc()).limit(15).all()

    summary_lines = ["[STRUCTURED CLINICAL PROFILE]"]
    if meds:
        med_strs = [f"- {m.name_as_written} ({m.dose or ''} {m.frequency or ''}) [Status: {m.status or 'active'}, Page: {getattr(m, 'page_number', 1)}]" for m in meds]
        summary_lines.append("Active/Recorded Medications:\n" + "\n".join(med_strs))
    allergy_strs = [f"- {a.substance} (Reaction: {a.reaction or 'unknown'}, Severity: {a.severity or 'unspecified'})" for a in allergies]
    seen_allergies = {(a.substance or "").strip().lower() for a in allergies}
    patient = db.get(Patient, patient_id)
    if patient and patient.known_allergies:
        try:
            parsed = json.loads(patient.known_allergies)
            items = parsed if isinstance(parsed, list) else [parsed]
        except (ValueError, TypeError):
            items = [p.strip() for p in patient.known_allergies.split(",")]
        for item in items:
            sub = str(item).strip()
            if sub and sub.lower() not in seen_allergies:
                seen_allergies.add(sub.lower())
                allergy_strs.append(f"- {sub} (Recorded on patient profile)")
    if allergy_strs:
        summary_lines.append("Known Allergies:\n" + "\n".join(allergy_strs))
    if alerts:
        alert_strs = [f"- [{a.risk_level.upper()}] {a.title}: {a.explanation or ''}" for a in alerts]
        summary_lines.append("Active Safety Alerts:\n" + "\n".join(alert_strs))
    if labs:
        lab_strs = [f"- {l.test_name_as_written}: {l.value} {l.unit or ''} ({l.status or 'recorded'}) on {l.date or 'unknown date'}" for l in labs]
        summary_lines.append("Recent Lab Results:\n" + "\n".join(lab_strs))

    return "\n\n".join(summary_lines)


def _hybrid_retrieve_chunks(db: Session, patient_id: str, question: str, top_k: int = 8) -> list[dict[str, Any]]:
    """Hybrid retrieval combining keyword matching, BM25 term weighting, and medical entity boosting."""
    question_terms = set(re.findall(r"[a-z0-9]{2,}", question.lower()))
    docs = db.query(MedicalDocument).filter(MedicalDocument.patient_id == patient_id).all()
    
    # Retrieve all medical entities for boosting
    meds = db.query(Medication).filter(Medication.patient_id == patient_id).all()
    allergies = db.query(Allergy).filter(Allergy.patient_id == patient_id).all()
    clinical_keywords = set()
    for m in meds:
        if m.name_as_written:
            clinical_keywords.update(re.findall(r"[a-z0-9]{3,}", m.name_as_written.lower()))
        if m.normalised_name:
            clinical_keywords.update(re.findall(r"[a-z0-9]{3,}", m.normalised_name.lower()))
    for a in allergies:
        if a.substance:
            clinical_keywords.update(re.findall(r"[a-z0-9]{3,}", a.substance.lower()))

    all_chunks = []
    for doc in docs:
        stored_chunks = db.query(DocumentChunk).filter(DocumentChunk.patient_id == patient_id, DocumentChunk.document_id == doc.id).order_by(DocumentChunk.page_number).all()
        if stored_chunks:
            for chunk in stored_chunks:
                all_chunks.append({"text": chunk.text, "document_id": doc.id, "document": doc.original_name,
                                   "document_date": str(doc.document_date or ""), "doc_type": doc.classification or "Document",
                                   "page": chunk.page_number, "embedding": chunk.embedding})
            continue
        pages = (
            db.query(DocumentPage)
            .filter(DocumentPage.document_id == doc.id)
            .order_by(DocumentPage.page_number)
            .all()
        )
        for page in pages:
            for chunk in _chunk_document(page.text):
                all_chunks.append(
                    {
                        "text": chunk,
                        "document_id": doc.id,
                        "document": doc.original_name,
                        "document_date": str(doc.document_date or ""),
                        "doc_type": doc.classification or "Document",
                        "page": page.page_number,
                    }
                )

    if not all_chunks:
        return []
    if len(all_chunks) <= top_k and not get_settings().semantic_retrieval_enabled:
        return [{**chunk, "retrieval_method": "keyword"} for chunk in all_chunks]
    if not question_terms:
        return all_chunks[:top_k]

    scored = []
    question_embedding = None
    if get_settings().semantic_retrieval_enabled and (any(c.get("embedding") for c in all_chunks) or (get_settings().vector_database_url or "").startswith(("http://", "https://"))):
        try:
            question_embedding = _embeddings([question])[0]
        except Exception as exc:
            logger.warning("Semantic query unavailable; using keyword retrieval (%s)", type(exc).__name__)
    if question_embedding is not None and (get_settings().vector_database_url or "").startswith(("http://", "https://")):
        external_hits = _vector_search(patient_id, question_embedding, top_k)
        if external_hits:
            return external_hits
    avg_len = sum(len(c["text"].split()) for c in all_chunks) / max(len(all_chunks), 1)

    for chunk in all_chunks:
        chunk_words = re.findall(r"[a-z0-9]{2,}", chunk["text"].lower())
        chunk_len = max(len(chunk_words), 1)
        term_freq = defaultdict(int)
        for w in chunk_words:
            term_freq[w] += 1

        bm25_score = 0.0
        for term in question_terms:
            tf = term_freq.get(term, 0)
            if tf > 0:
                # BM25 term saturation formula
                bm25_score += (tf * (1.5 + 1)) / (tf + 1.5 * (1 - 0.75 + 0.75 * (chunk_len / avg_len)))

        # Entity boost: if chunk contains clinical keywords present in the query
        entity_overlap = len(question_terms & clinical_keywords & set(chunk_words))
        boost = 1.0 + (entity_overlap * 2.0)

        # Cross-document metadata context
        semantic_score = _cosine(question_embedding, json.loads(chunk["embedding"])) if question_embedding is not None and chunk.get("embedding") else 0.0
        total_score = bm25_score * boost + max(0.0, semantic_score) * 3.0
        if total_score > 0:
            chunk["retrieval_method"] = "hybrid" if question_embedding is not None else "keyword"
            scored.append((total_score, chunk))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:top_k]]


def create_session(db: Session, patient_id: str) -> ChatSession:
    session = ChatSession(patient_id=patient_id, title="Medical records chat")
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_or_create_session(db: Session, patient_id: str, session_id: str | None) -> ChatSession:
    if session_id:
        session = db.get(ChatSession, session_id)
        if session and session.patient_id == patient_id:
            return session
    return create_session(db, patient_id)


def answer_question(
    db: Session,
    patient_id: str,
    question: str,
    session_id: str | None = None,
) -> tuple[ChatAnswerOut, str]:
    """Answer a question grounded in the patient's documents and structured records. Returns (answer, session_id)."""
    session = get_or_create_session(db, patient_id, session_id)

    # 1. Hybrid chunk retrieval
    chunks = _hybrid_retrieve_chunks(db, patient_id, question, top_k=8)

    # 2. Extract structured clinical profile
    clinical_summary = _get_patient_clinical_summary(db, patient_id)

    # 3. Assemble rich context with source document headers & page numbers
    context_blocks = [clinical_summary]
    for c in chunks:
        header = f"[Document: {c['document']} | Page: {c['page']} | Type: {c.get('doc_type')} | Date: {c.get('document_date')}]"
        context_blocks.append(f"{header}\n{c['text']}")

    provider = get_provider()
    raw = provider.answer_question(question, context_blocks)

    # Reject easily detectable unsupported numerical and named clinical claims.
    # This is a conservative guard; it does not constitute clinical validation.
    evidence_text = " ".join(c["text"].lower() for c in chunks)
    answer_text = str(raw.get("answer", ""))
    clinical_value = r"\b(\d+(?:\.\d+)?)\s*(mg/dl|mmol/l|mcg|mg|ml|g|%)"
    numeric_claims = {(float(value), unit) for value, unit in re.findall(clinical_value, answer_text.lower())}
    numeric_evidence = {(float(value), unit) for value, unit in re.findall(clinical_value, evidence_text)}
    documented_meds = {str(value).lower().strip() for medication in db.query(Medication).filter(Medication.patient_id == patient_id).all()
                       for value in (medication.name_as_written, medication.normalised_name, medication.generic_name) if value}
    medication_claims = [str(item).lower().strip() for item in (raw.get("medications") or []) if isinstance(item, str)]
    unsupported_medication = any(name and name not in evidence_text and name not in documented_meds for name in medication_claims)
    if (not chunks or numeric_claims - numeric_evidence or unsupported_medication):
        raw = {"answer": "The uploaded records do not contain enough reliable information to answer this question.",
               "reasoning_summary": "The generated answer could not be fully supported by retrieved document excerpts.",
               "confidence": 0.0, "missing_information": ["Verified source evidence"]}

    # 4. Build precise evidence citations with authentic page numbers
    evidence = []
    for c in chunks[:5]:
        evidence.append(
            {
                "snippet": c["text"][:260],
                "document": c["document"],
                "page": c["page"],
            }
        )

    # Citations are generated from retrieved document pages, never provider text.

    answer = ChatAnswerOut(
        session_id=session.id,
        answer=raw.get("answer", "The uploaded records do not contain enough reliable information to answer this question."),
        reasoning_summary=raw.get("reasoning_summary"),
        relevant_dates=raw.get("relevant_dates", []),
        medications=raw.get("medications", []),
        tests=raw.get("tests", []),
        evidence=evidence,
        confidence=float(raw.get("confidence", 75.0 if chunks else 30.0)),
        risk_level=raw.get("risk_level", "Low"),
        recommendation=raw.get("recommendation", "Professional review strongly recommended."),
        disclaimer=(
            "This application provides AI-assisted document review and does not provide medical "
            "diagnosis, treatment, or professional medical advice. AI-generated findings may be "
            "incomplete or incorrect. Consult a qualified doctor or pharmacist before making any "
            "healthcare decision."
        ),
        missing_information=raw.get("missing_information", []),
        retrieval_method=chunks[0].get("retrieval_method", "keyword") if chunks else "keyword",
    )

    # Persist messages
    db.add(
        ChatMessage(
            session_id=session.id,
            role="user",
            content=question,
        )
    )
    db.add(
        ChatMessage(
            session_id=session.id,
            role="assistant",
            content=json.dumps(answer.model_dump()),
        )
    )
    db.commit()
    return answer, session.id


def get_history(db: Session, patient_id: str, session_id: str | None) -> tuple[str, list[ChatMessage]]:
    """Return (session_id, messages) for the specified or latest patient session without creating empty sessions."""
    session = None
    if session_id:
        candidate = db.get(ChatSession, session_id)
        if candidate and candidate.patient_id == patient_id:
            session = candidate
    if session is None:
        session = (
            db.query(ChatSession)
            .filter(ChatSession.patient_id == patient_id)
            .order_by(ChatSession.created_at.desc())
            .first()
        )
    if session is None:
        return "", []
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return session.id, messages
