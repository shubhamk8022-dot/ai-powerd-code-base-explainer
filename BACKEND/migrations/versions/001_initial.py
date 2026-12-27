"""Initial CodeLens schema."""

import sqlalchemy as sa
from alembic import op

revision = "001"
down_revision = None


def base():
    return [
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    ]


def ref(table, name="project_id"):
    return sa.Column(
        name,
        sa.String(32),
        sa.ForeignKey(table + ".id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


def col(name, kind=None, optional=False):
    if kind is None:
        kind = sa.String(255)
    return sa.Column(name, kind, nullable=optional)


def upgrade():
    op.create_table(
        "projects",
        *base(),
        col("name", sa.String(100)),
        col("original_filename", optional=True),
        col("location", optional=True),
        col("collection", optional=True),
        col("model", optional=True),
        col("status"),
        col("indexed_at", sa.DateTime, True),
        col("file_count", sa.Integer),
        col("chunk_count", sa.Integer),
        col("languages", sa.JSON),
    )
    op.create_table(
        "files",
        *base(),
        ref("projects"),
        col("path", sa.String(1024)),
        col("path_hash", sa.String(64)),
        col("language"),
        col("size", sa.Integer),
        col("digest", sa.String(64)),
        col("chunks", sa.Integer),
        sa.UniqueConstraint("project_id", "path_hash"),
    )
    op.create_table(
        "indexing_jobs",
        *base(),
        ref("projects"),
        col("status"),
        col("progress", sa.Integer),
        col("stage"),
        col("started_at", sa.DateTime, True),
        col("completed_at", sa.DateTime, True),
        col("error", sa.Text, True),
    )
    op.create_table(
        "conversations",
        *base(),
        ref("projects"),
        col("title"),
        sa.Column("updated_at", sa.DateTime, index=True, nullable=False),
    )
    op.create_table(
        "messages",
        *base(),
        ref("conversations", "conversation_id"),
        col("role", sa.String(12)),
        col("content", sa.Text),
        col("citations", sa.JSON),
        col("sequence", sa.Integer),
        sa.UniqueConstraint("conversation_id", "sequence"),
    )


def downgrade():
    for name in ["messages", "conversations", "indexing_jobs", "files", "projects"]:
        op.drop_table(name)
