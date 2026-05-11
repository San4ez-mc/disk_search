from typing import Optional, List
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, EmailStr


# ── Auth ─────────────────────────────────────────────────────────────────────

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ── Workspace ─────────────────────────────────────────────────────────────────

class WorkspaceOut(BaseModel):
    id: UUID
    name: str
    google_email: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


# ── User ──────────────────────────────────────────────────────────────────────

class UserOut(BaseModel):
    id: UUID
    email: str
    role: str
    created_at: datetime

    class Config:
        from_attributes = True


class InviteUserIn(BaseModel):
    email: EmailStr
    role: str = "viewer"


# ── Search ────────────────────────────────────────────────────────────────────

class SearchRequest(BaseModel):
    query: str
    top_k: int = 5


class SearchResultItem(BaseModel):
    file_name: str
    drive_file_id: str
    folder_path: Optional[str]
    snippet: str
    similarity: float


class SearchResponse(BaseModel):
    answer: str
    results: List[SearchResultItem]
    query_log_id: UUID


# ── Ingest ────────────────────────────────────────────────────────────────────

class IngestTextRequest(BaseModel):
    content: str


class ClassifyResponse(BaseModel):
    type: str
    client: Optional[str]
    topic: Optional[str]
    suggested_folder: str
    suggested_doc_name: str


class ConfirmIngestRequest(BaseModel):
    content: str
    target_doc_id: str


# ── Index ─────────────────────────────────────────────────────────────────────

class IndexChunk(BaseModel):
    drive_file_id: str
    name: str
    mime_type: str
    folder_path: str
    content: str


class IndexChunksRequest(BaseModel):
    chunks: List[IndexChunk]
    job_id: UUID


class IndexJobStatus(BaseModel):
    id: UUID
    status: str
    files_total: int
    files_done: int
    errors: List[str]
    created_at: datetime

    class Config:
        from_attributes = True


# ── Analytics ─────────────────────────────────────────────────────────────────

class QueryLogOut(BaseModel):
    id: UUID
    query_text: str
    result_file_name: Optional[str]
    result_snippet: Optional[str]
    rating: Optional[str]
    response_time_ms: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


class RateRequest(BaseModel):
    rating: str  # "up" or "down"


# ── Structure ─────────────────────────────────────────────────────────────────

class TemplateUpdateRequest(BaseModel):
    template_json: dict


class TemplateOut(BaseModel):
    id: UUID
    template_json: dict
    updated_at: datetime

    class Config:
        from_attributes = True


# ── Drive files ───────────────────────────────────────────────────────────────

class DriveFileOut(BaseModel):
    id: UUID
    drive_file_id: str
    name: str
    mime_type: Optional[str]
    folder_path: Optional[str]
    privacy_excluded: bool
    indexed_at: Optional[datetime]

    class Config:
        from_attributes = True


class PrivacyToggleRequest(BaseModel):
    privacy_excluded: bool
