"""Track whether each document has semantic embeddings.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("medical_documents")}
    if "semantic_status" not in columns:
        op.add_column("medical_documents", sa.Column("semantic_status", sa.String(24), nullable=False, server_default="keyword_only"))


def downgrade():
    raise RuntimeError("Downgrading clinical migrations is intentionally unsupported")
