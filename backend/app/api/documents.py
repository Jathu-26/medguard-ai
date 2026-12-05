import json
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, Request
from app.core.auth import audit, current_user
from app.core.rate_limit import check_rate_limit
from app.core.security import sanitize_filename
from app.models.auth import User
from fastapi.responses import FileResponse, Response
from app.core.storage import open_bytes
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import DocumentPage, MedicalDocument, ProcessingJob
from app.schemas.document import DocumentOut, ProcessingJobOut, ProcessResponse, UploadResponse
from app.services import document_service, patient_service
from app.services.analytics_service import build_timeline_events
from app.services.processing_service import rerun_rules_for_patient
from app.services.job_service import enqueue

router = APIRouter(prefix="/api", tags=["documents"])


@router.post("/patients/{patient_id}/documents", response_model=UploadResponse, status_code=201)
async def upload_documents(
    patient_id: str,
    request: Request,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    patient = patient_service.get_patient_or_404(db, patient_id)
    check_rate_limit("document_upload", user.id, limit=30, window_seconds=60)
    created = []
    for file in files:
        document_service.validate_upload(file)
        stored_path, storage_name, original, size = document_service.store_upload(file, patient_id)
        doc = document_service.create_document_record(
            db, patient, stored_path, storage_name, original, file.content_type or "application/octet-stream", size
        )
        created.append(document_service.to_out(doc))
        audit(db, request, "document_upload", user.id, "document", doc.id)
    return UploadResponse(documents=created)


@router.get("/patients/{patient_id}/documents", response_model=list[DocumentOut])
def list_documents(patient_id: str, q: str | None = None, db: Session = Depends(get_db)):
    patient_service.get_patient_or_404(db, patient_id)
    docs = (
        db.query(MedicalDocument)
        .filter(MedicalDocument.patient_id == patient_id)
        .order_by(MedicalDocument.created_at.desc())
        .all()
    )
    if q and q.strip():
        docs = [d for d in docs if document_service.document_matches_query(db, d, q)]
    # Keep list payloads lean (500-char preview); full text is served via /documents/{id} and /documents/{id}/pages
    return [document_service.to_out(d, db, max_text_chars=500) for d in docs]


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(document_id: str, db: Session = Depends(get_db)):
    return document_service.to_out(document_service.get_document_or_404(db, document_id), db)


@router.get("/documents/{document_id}/file")
def get_document_file(document_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    doc = document_service.get_document_or_404(db, document_id)
    if not doc.stored_path or not Path(doc.stored_path).exists():
        raise HTTPException(status_code=404, detail="File not found on server")
    audit(db, request, "document_download", user.id, "document", document_id)
    safe_download_name = sanitize_filename(doc.original_name or "document")
    if Path(doc.stored_path).suffix.lower() == ".enc":
        try:
            content = open_bytes(Path(doc.stored_path).read_bytes())
        except (RuntimeError, ValueError) as exc:
            raise HTTPException(503, "Document encryption key is unavailable") from exc
        return Response(content=content, media_type=doc.mime_type or "application/octet-stream", headers={"Content-Disposition": f'attachment; filename="{safe_download_name}"'})
    return FileResponse(
        path=doc.stored_path,
        media_type=doc.mime_type or "application/octet-stream",
        filename=safe_download_name,
    )


@router.get("/documents/{document_id}/pages")
def get_document_pages(document_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    doc = document_service.get_document_or_404(db, document_id)
    pages = (
        db.query(DocumentPage)
        .filter(DocumentPage.document_id == doc.id)
        .order_by(DocumentPage.page_number)
        .all()
    )
    audit(db, request, "phi_read_document_pages", user.id, "document", document_id)
    return [
        {"page_number": p.page_number, "text": p.text, "method": p.method, "confidence": p.confidence}
        for p in pages
    ]


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    doc = document_service.get_document_or_404(db, document_id)
    patient_id = doc.patient_id
    document_service.delete_document(db, document_id)
    rerun_rules_for_patient(db, patient_id)
    build_timeline_events(db, patient_id)
    audit(db, request, "document_delete", user.id, "document", document_id)
    return None


@router.post("/documents/{document_id}/process", response_model=ProcessResponse)
def process_document_endpoint(
    document_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    doc = document_service.get_document_or_404(db, document_id)

    job = enqueue(db, doc, user.id)
    audit(db, request, "document_process", user.id, "document", document_id)

    return ProcessResponse(job_id=job.id, status=job.status)


@router.post("/patients/{patient_id}/process-all", response_model=list[ProcessResponse])
def process_all_patient_documents(
    patient_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    patient_service.get_patient_or_404(db, patient_id)
    docs = db.query(MedicalDocument).filter(MedicalDocument.patient_id == patient_id).all()
    responses = []
    for doc in docs:
        job = enqueue(db, doc, user.id)
        audit(db, request, "document_process", user.id, "document", doc.id)
        responses.append(ProcessResponse(job_id=job.id, status=job.status))
    return responses


@router.get("/processing/{job_id}", response_model=ProcessingJobOut)
def get_job(job_id: str, db: Session = Depends(get_db)):
    job = db.get(ProcessingJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Processing job not found")
    return ProcessingJobOut(
        id=job.id,
        patient_id=job.patient_id,
        status=job.status,
        current_stage=job.current_stage,
        overall_progress=job.overall_progress,
        error_message=job.error_message,
        stages=json.loads(job.stages or "[]"),
    )
