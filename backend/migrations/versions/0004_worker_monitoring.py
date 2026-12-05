"""Record processing request ownership and worker heartbeat.

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa
from app.models.document import WorkerHeartbeat

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    WorkerHeartbeat.__table__.create(bind=bind, checkfirst=True)
    columns = {c["name"] for c in sa.inspect(bind).get_columns("processing_jobs")}
    if "requested_by" not in columns:
        column = sa.Column("requested_by", sa.String(), nullable=True)
        op.add_column("processing_jobs", column)


def downgrade():
    raise RuntimeError("Downgrading clinical migrations is intentionally unsupported")
