from datetime import UTC, datetime
from typing import ClassVar
from uuid import uuid4

from sqlalchemy import (
    JSON,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    select,
)
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from .config import settings


def now():
    return datetime.now(UTC).replace(tzinfo=None)


def uid():
    return uuid4().hex


class Base(DeclarativeBase):
    type_annotation_map: ClassVar = {str: String(255)}


class Record(Base):
    __abstract__ = True
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    created_at: Mapped[datetime] = mapped_column(default=now)


class Project(Record):
    __tablename__ = "projects"
    name: Mapped[str] = mapped_column(String(100))
    original_filename: Mapped[str | None]
    location: Mapped[str | None]
    collection: Mapped[str | None]
    model: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="empty")
    indexed_at: Mapped[datetime | None]
    file_count: Mapped[int] = mapped_column(default=0)
    chunk_count: Mapped[int] = mapped_column(default=0)
    languages: Mapped[dict] = mapped_column(JSON, default=dict)


def project_fk():
    return mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)


class Source(Record):
    __tablename__ = "files"
    __table_args__ = (UniqueConstraint("project_id", "path_hash"),)
    project_id: Mapped[str] = project_fk()
    path: Mapped[str] = mapped_column(String(1024))
    path_hash: Mapped[str] = mapped_column(String(64))
    language: Mapped[str]
    size: Mapped[int]
    digest: Mapped[str] = mapped_column(String(64))
    chunks: Mapped[int]


class Job(Record):
    __tablename__ = "indexing_jobs"
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), default=now)
    project_id: Mapped[str] = project_fk()
    status: Mapped[str] = mapped_column(default="queued")
    progress: Mapped[int] = mapped_column(default=0)
    stage: Mapped[str] = mapped_column(default="Queued")
    started_at: Mapped[datetime | None]
    completed_at: Mapped[datetime | None]
    error: Mapped[str | None] = mapped_column(Text)


class Conversation(Record):
    __tablename__ = "conversations"
    project_id: Mapped[str] = project_fk()
    title: Mapped[str]
    updated_at: Mapped[datetime] = mapped_column(default=now, index=True)


class Message(Record):
    __tablename__ = "messages"
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(12))
    content: Mapped[str] = mapped_column(Text)
    citations: Mapped[list] = mapped_column(JSON, default=list)
    sequence: Mapped[int]
    __table_args__ = (UniqueConstraint("conversation_id", "sequence"),)


engine = create_engine(settings.url, pool_pre_ping=True, hide_parameters=True)
Sessions = sessionmaker(engine, expire_on_commit=False)


def latest_job(db: Session, pid: str):
    return db.scalar(
        select(Job)
        .where(Job.project_id == pid)
        .order_by(Job.created_at.desc(), Job.id.desc())
        .limit(1)
    )


def history(db: Session, cid: str, limit: int | None = None):
    query = (
        select(Message)
        .where(Message.conversation_id == cid)
        .order_by(Message.sequence.desc())
    )
    return list(reversed(db.scalars(query.limit(limit)).all()))
