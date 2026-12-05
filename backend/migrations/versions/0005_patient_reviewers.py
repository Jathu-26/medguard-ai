"""Add explicit care-team patient_reviewers assignment table.

Revision ID: 0005
Revises: 0004
"""
from app.models.patient import PatientReviewer

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    bind = __import__("alembic").op.get_bind()
    PatientReviewer.__table__.create(bind=bind, checkfirst=True)


def downgrade():
    raise RuntimeError("Downgrading clinical migrations is intentionally unsupported")
