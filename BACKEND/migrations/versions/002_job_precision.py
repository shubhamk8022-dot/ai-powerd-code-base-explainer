"""Order successive jobs within the same second on MySQL."""

from alembic import op
from sqlalchemy.dialects.mysql import DATETIME

revision = "002"
down_revision = "001"


def upgrade():
    op.alter_column(
        "indexing_jobs", "created_at", type_=DATETIME(fsp=6), existing_nullable=False
    )


def downgrade():
    op.alter_column(
        "indexing_jobs", "created_at", type_=DATETIME(), existing_nullable=False
    )
