"""Create the complete schema on new databases and baseline legacy installations.

Revision ID: 0001
Revises:
"""
from alembic import op
from app.models import Base

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Existing prototype databases contain a subset of these tables. SQLAlchemy
    # orders FK dependencies and creates only tables that are missing.
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade():
    raise RuntimeError("Downgrading the clinical schema is intentionally unsupported")
