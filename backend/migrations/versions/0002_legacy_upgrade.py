"""Add current security, queue, and review columns to legacy tables.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

ADDITIONS = {
    "patients": [sa.Column("owner_id", sa.String(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)],
    "users": [sa.Column("token_version", sa.Integer(), nullable=False, server_default="0")],
    "processing_jobs": [
        sa.Column("document_id", sa.String(), sa.ForeignKey("medical_documents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("lease_until", sa.DateTime(), nullable=True),
        sa.Column("next_run_at", sa.DateTime(), nullable=True),
        sa.Column("worker_id", sa.String(), nullable=True),
    ],
    "medical_documents": [sa.Column("semantic_status", sa.String(24), nullable=False, server_default="keyword_only")],
    "safety_alerts": [
        sa.Column("fingerprint", sa.String(64), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("review_status", sa.String(24), nullable=False, server_default="pending_review"),
        sa.Column("rule_id", sa.String(120), nullable=True),
        sa.Column("rule_version", sa.String(20), nullable=False, server_default="1"),
        sa.Column("rule_verification", sa.String(20), nullable=False, server_default="unverified"),
    ],
}

LEGACY_PAGE_TABLES = ("allergies", "medications", "prescriptions", "lab_results", "diagnosis_mentions", "clinical_notes")


def upgrade():
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    for table, columns in ADDITIONS.items():
        if table not in tables:
            continue
        existing = {c["name"] for c in inspector.get_columns(table)}
        for column in columns:
            if column.name not in existing:
                # SQLite cannot add a FK to an existing table with batch ALTER;
                # the application enforces ownership, and fresh DBs get the FK.
                if op.get_bind().dialect.name == "sqlite" and column.foreign_keys:
                    column = sa.Column(column.name, column.type, nullable=True)
                op.add_column(table, column)
    for table in LEGACY_PAGE_TABLES:
        if table in tables and "page_number" not in {c["name"] for c in inspector.get_columns(table)}:
            op.add_column(table, sa.Column("page_number", sa.Integer(), nullable=True, server_default="1"))


def downgrade():
    raise RuntimeError("Downgrading clinical data migrations is intentionally unsupported")
