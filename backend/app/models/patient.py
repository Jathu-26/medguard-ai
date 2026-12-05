"""Patient and care-team reviewer assignment models."""
from __future__ import annotations

import uuid
from typing import List

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


def _uuid() -> str:
    return str(uuid.uuid4())


class Patient(Base, TimestampMixin):
    __tablename__ = "patients"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    date_of_birth: Mapped[str | None] = mapped_column(String, nullable=True)
    gender: Mapped[str | None] = mapped_column(String, nullable=True)
    reference_number: Mapped[str | None] = mapped_column(String, nullable=True)
    known_allergies: Mapped[str | None] = mapped_column(Text, nullable=True)

    documents: Mapped[List["MedicalDocument"]] = relationship(  # noqa: F821
        back_populates="patient", cascade="all, delete-orphan"
    )
    visits: Mapped[List["MedicalVisit"]] = relationship(  # noqa: F821
        back_populates="patient", cascade="all, delete-orphan"
    )
    allergies: Mapped[List["Allergy"]] = relationship(  # noqa: F821
        back_populates="patient", cascade="all, delete-orphan"
    )
    lab_results: Mapped[List["LabResult"]] = relationship(  # noqa: F821
        back_populates="patient", cascade="all, delete-orphan"
    )
    alerts: Mapped[List["SafetyAlert"]] = relationship(  # noqa: F821
        back_populates="patient", cascade="all, delete-orphan"
    )
    timeline_events: Mapped[List["TimelineEvent"]] = relationship(  # noqa: F821
        back_populates="patient", cascade="all, delete-orphan"
    )
    chat_sessions: Mapped[List["ChatSession"]] = relationship(  # noqa: F821
        back_populates="patient", cascade="all, delete-orphan"
    )
    reviewers: Mapped[List["PatientReviewer"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )


class PatientReviewer(Base, TimestampMixin):
    """Explicit care-team assignment granting a clinical reviewer access to a patient."""

    __tablename__ = "patient_reviewers"
    __table_args__ = (UniqueConstraint("patient_id", "reviewer_id", name="uq_patient_reviewer"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    reviewer_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    assigned_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    patient: Mapped["Patient"] = relationship(back_populates="reviewers")
