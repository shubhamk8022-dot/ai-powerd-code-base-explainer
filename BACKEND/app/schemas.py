from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class Name(BaseModel):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]


class Question(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]
    conversation_id: str | None = None


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    created_at: datetime


class ProjectView(Record):
    name: str
    original_filename: str | None
    status: str
    indexed_at: datetime | None
    model: str | None
    file_count: int
    chunk_count: int
    languages: dict[str, int]


class JobView(Record):
    project_id: str
    progress: int
    status: str
    stage: str
    error: str | None
    started_at: datetime | None
    completed_at: datetime | None


class ConversationView(Record):
    project_id: str
    title: str
    updated_at: datetime


class Citation(BaseModel):
    id: str
    path: str
    start: int
    end: int
    language: str
    symbol: str
    text: str
    revision: str


class MessageView(Record):
    role: str
    content: str
    citations: list[Citation]
    conversation_id: str


class FileView(Record):
    path: str
    language: str
    size: int
    chunks: int
