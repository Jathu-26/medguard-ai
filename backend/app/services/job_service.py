"""Durable database-backed document queue with atomic claims and recovery."""
import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy import or_, update
from sqlalchemy.orm import Session
from app.models import MedicalDocument, ProcessingJob, WorkerHeartbeat
from app.models.base import utcnow
from app.models.auth import AuditLog
from app.services.analytics_service import build_timeline_events
from app.services.processing_service import process_document, rerun_rules_for_patient

logger = logging.getLogger(__name__)
LEASE_MINUTES = 15


def enqueue(db: Session, doc: MedicalDocument, requested_by: str | None = None) -> ProcessingJob:
    existing = db.query(ProcessingJob).filter(
        ProcessingJob.document_id == doc.id,
        ProcessingJob.status.in_(("queued", "processing")),
    ).order_by(ProcessingJob.created_at.desc()).first()
    if existing:
        return existing
    job = ProcessingJob(patient_id=doc.patient_id, document_id=doc.id, requested_by=requested_by, status="queued", current_stage="Queued", overall_progress=0, stages="[]")
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def recover_stale(db: Session, now: datetime | None = None) -> int:
    now = now or utcnow()
    stale = db.query(ProcessingJob).filter(ProcessingJob.status == "processing", ProcessingJob.lease_until < now).all()
    for job in stale:
        job.worker_id = None
        job.lease_until = None
        if job.attempts >= job.max_attempts:
            job.status = "failed"
            job.error_message = "Processing timed out after the maximum retry count"
        else:
            job.status = "queued"
            job.next_run_at = now
            job.current_stage = "Recovered after worker interruption"
    db.commit()
    return len(stale)


def claim_next(db: Session, worker_id: str, now: datetime | None = None) -> ProcessingJob | None:
    now = now or utcnow()
    recover_stale(db, now)
    candidates = db.query(ProcessingJob.id).filter(
        ProcessingJob.status == "queued",
        or_(ProcessingJob.next_run_at.is_(None), ProcessingJob.next_run_at <= now),
    ).order_by(ProcessingJob.created_at).limit(20).all()
    for (job_id,) in candidates:
        changed = db.execute(update(ProcessingJob).where(
            ProcessingJob.id == job_id, ProcessingJob.status == "queued"
        ).values(status="processing", worker_id=worker_id, attempts=ProcessingJob.attempts + 1,
                 lease_until=now + timedelta(minutes=LEASE_MINUTES), current_stage="Reading document"))
        db.commit()
        if changed.rowcount == 1:
            return db.get(ProcessingJob, job_id)
    return None


def run_one(db: Session, worker_id: str | None = None) -> ProcessingJob | None:
    worker_id = worker_id or str(uuid.uuid4())
    job = claim_next(db, worker_id)
    if job is None:
        return None
    heartbeat(db, worker_id, job.id)
    try:
        doc = db.get(MedicalDocument, job.document_id) if job.document_id else None
        if doc is None:
            raise FileNotFoundError("Document record no longer exists")

        def progress(stage: str, percent: float) -> None:
            job.current_stage = stage
            job.overall_progress = round(percent, 1)
            job.lease_until = utcnow() + timedelta(minutes=LEASE_MINUTES)
            heartbeat(db, worker_id, job.id, commit=False)
            stages = json.loads(job.stages or "[]")
            if stage not in stages:
                stages.append(stage)
                job.stages = json.dumps(stages)
            db.commit()

        process_document(db, doc, run_rules=False, progress_callback=progress)
        if doc.processing_status == "completed":
            rerun_rules_for_patient(db, doc.patient_id)
            build_timeline_events(db, doc.patient_id)
            job.status = "completed"
            job.overall_progress = 100.0
            job.error_message = None
        elif doc.processing_status == "needs_review":
            job.status = "needs_review"
            job.error_message = doc.error_message
        else:
            raise RuntimeError(doc.error_message or "Document processing failed")
    except Exception as exc:
        logger.exception("Processing job %s failed", job.id)
        db.rollback()
        job = db.get(ProcessingJob, job.id)
        if job.attempts < job.max_attempts:
            job.status = "queued"
            job.next_run_at = utcnow() + timedelta(seconds=min(300, 2 ** job.attempts * 5))
        else:
            job.status = "failed"
        job.error_message = "Document processing failed; review the document or retry later"
    job.lease_until = None
    job.worker_id = None
    db.add(AuditLog(user_id=job.requested_by, action="document_process_result", resource_type="document", resource_id=job.document_id, outcome=job.status))
    heartbeat(db, worker_id, None, commit=False)
    db.commit()
    return job


def heartbeat(db: Session, worker_id: str, job_id: str | None = None, commit: bool = True) -> None:
    row = db.get(WorkerHeartbeat, worker_id)
    if row is None:
        row = WorkerHeartbeat(worker_id=worker_id)
        db.add(row)
    row.last_seen = utcnow()
    row.current_job_id = job_id
    if commit:
        db.commit()
