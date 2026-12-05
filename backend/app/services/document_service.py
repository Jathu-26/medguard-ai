"""Document upload and storage service."""
from __future__ import annotations

import io
import os
import subprocess
from pathlib import Path
from PIL import Image, UnidentifiedImageError

from fastapi import HTTPException, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.storage import seal, scan
from app.core.security import (
    generate_storage_name,
    is_allowed_content_type,
    is_allowed_extension,
    sanitize_filename,
    safe_path,
)
from app.models import DocumentPage, MedicalDocument, Patient
from app.schemas.document import DocumentOut


def validate_upload(file: UploadFile) -> None:
    """Validate file type and size, raising friendly HTTP errors."""
    original = file.filename or "untitled"
    if not is_allowed_extension(original):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{Path(original).suffix}'. Please upload PDF, JPG, JPEG, PNG, or TXT.",
        )
    if not is_allowed_content_type(file.content_type):
        # Some browsers send application/octet-stream; accept if extension is allowed
        if file.content_type not in {None, "", "application/octet-stream"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported content type '{file.content_type}'.",
            )


def store_upload(file: UploadFile, patient_id: str) -> tuple[Path, str, str, int]:
    """Save the uploaded file using a generated storage name.

    Returns (stored_path, storage_name, original_name, size_bytes).
    """
    settings = get_settings()
    content = file.file.read(settings.max_upload_bytes + 1)
    size = len(content)
    if size > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum allowed size is {settings.max_upload_size_mb} MB.",
        )
    if size == 0:
        raise HTTPException(status_code=400, detail="Empty file. Please upload a non-empty document.")

    ext = Path(file.filename or "").suffix.lower()
    if ext == ".pdf":
        valid = content.startswith(b"%PDF-") and b"%%EOF" in content[-1024:]
    elif ext in {".png", ".jpg", ".jpeg"}:
        try:
            with Image.open(io.BytesIO(content)) as image:
                valid = image.format == ("PNG" if ext == ".png" else "JPEG")
                image.verify()
        except (UnidentifiedImageError, OSError, ValueError):
            valid = False
    else:
        try:
            decoded = content.decode("utf-8-sig")
            valid = "\x00" not in decoded
        except UnicodeDecodeError:
            valid = False
    if not valid:
        raise HTTPException(status_code=400, detail="File content does not match a supported format")

    try:
        scan(content, ext)
    except (ValueError, OSError, subprocess.SubprocessError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail="Upload failed security scanning") from exc

    original = sanitize_filename(file.filename or "untitled")
    storage_name = generate_storage_name(original, ext)
    if settings.storage_encryption_key:
        storage_name += ".enc"
    upload_dir = settings.upload_path / patient_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_path = safe_path(upload_dir, storage_name)
    with stored_path.open("xb") as destination:
        destination.write(seal(content))
    try:
        os.chmod(stored_path, 0o600)
    except OSError:
        pass
    return stored_path, storage_name, original, size


def create_document_record(
    db: Session,
    patient: Patient,
    stored_path: Path,
    storage_name: str,
    original: str,
    mime: str,
    size: int,
) -> MedicalDocument:
    doc = MedicalDocument(
        patient_id=patient.id,
        file_name=storage_name,
        original_name=original,
        mime_type=mime,
        size_bytes=size,
        stored_path=str(stored_path),
        processing_status="uploaded",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def get_document_or_404(db: Session, document_id: str) -> MedicalDocument:
    doc = db.get(MedicalDocument, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


def delete_document(db: Session, document_id: str) -> None:
    doc = get_document_or_404(db, document_id)
    if doc.stored_path:
        try:
            os.remove(doc.stored_path)
        except OSError:
            pass
    db.delete(doc)
    db.commit()


def _get_extracted_text(db: Session | None, doc: MedicalDocument, max_chars: int = 20000) -> str | None:
    if db is None:
        return None
    pages = (
        db.query(DocumentPage.text)
        .filter(DocumentPage.document_id == doc.id)
        .order_by(DocumentPage.page_number)
        .all()
    )
    combined = "\n\n".join(text.strip() for (text,) in pages if text and text.strip()).strip()
    if not combined:
        return None
    return combined[:max_chars]


def document_matches_query(db: Session, doc: MedicalDocument, needle: str) -> bool:
    """Case-insensitive match against metadata or full extracted page text."""
    lower = needle.strip().lower()
    if not lower:
        return True
    if lower in (doc.original_name or "").lower() or lower in (doc.classification or "").lower():
        return True
    matched_page = (
        db.query(DocumentPage.id)
        .filter(
            DocumentPage.document_id == doc.id,
            func.lower(DocumentPage.text).contains(lower),
        )
        .first()
    )
    return matched_page is not None


def to_out(doc: MedicalDocument, db: Session | None = None, max_text_chars: int = 20000) -> DocumentOut:
    return DocumentOut(
        id=doc.id,
        patient_id=doc.patient_id,
        file_name=doc.file_name,
        original_name=doc.original_name,
        mime_type=doc.mime_type,
        size_bytes=doc.size_bytes,
        page_count=doc.page_count,
        classification=doc.classification,
        document_date=doc.document_date,
        provider=doc.provider,
        doctor_name=doc.doctor_name,
        overall_confidence=doc.overall_confidence,
        processing_status=doc.processing_status,
        error_message=doc.error_message,
        text_extraction_method=doc.text_extraction_method,
        ocr_used=doc.ocr_used,
        extracted_text=_get_extracted_text(db, doc, max_chars=max_text_chars),
        created_at=doc.created_at,
    )
