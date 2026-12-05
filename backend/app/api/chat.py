"""Cross-document chat endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.auth import audit, current_user
from app.core.rate_limit import check_rate_limit
from app.database import get_db
from app.models.auth import User
from app.schemas.analytics import ChatAnswerOut
from app.schemas.chat import ChatHistoryOut, ChatMessageOut, ChatRequest
from app.services import patient_service
from app.services.chat_service import answer_question, get_history

router = APIRouter(prefix="/api/patients", tags=["chat"])


@router.post("/{patient_id}/chat", response_model=ChatAnswerOut)
def chat(
    patient_id: str,
    payload: ChatRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    patient_service.get_patient_or_404(db, patient_id)
    check_rate_limit("chat", user.id, limit=20, window_seconds=60)
    try:
        answer, _session_id = answer_question(db, patient_id, payload.question, payload.session_id)
    except RuntimeError as exc:
        raise HTTPException(503, "AI provider is unavailable; no answer was generated") from exc
    audit(db, request, "chat_question", user.id, "patient", patient_id)
    return answer


@router.get("/{patient_id}/chat/history", response_model=ChatHistoryOut)
def chat_history(
    patient_id: str,
    request: Request,
    session_id: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    patient_service.get_patient_or_404(db, patient_id)
    resolved_session_id, messages = get_history(db, patient_id, session_id)
    audit(db, request, "phi_read_chat_history", user.id, "patient", patient_id)
    return ChatHistoryOut(
        session_id=resolved_session_id,
        messages=[
            ChatMessageOut(
                id=m.id,
                session_id=m.session_id,
                role=m.role,
                content=m.content,
                created_at=m.created_at,
            )
            for m in messages
        ],
    )
