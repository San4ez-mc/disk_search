from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str
    top_k: int = Field(default=3, ge=1, le=20)


class SearchRateRequest(BaseModel):
    query_log_id: str
    rating: str


class SearchResponse(BaseModel):
    found: bool
    query_log_id: str
    file_name: str | None = None
    file_url: str | None = None
    folder_path: str | None = None
    answer: str | None = None
    snippet: str | None = None


class IngestRequest(BaseModel):
    type: str
    content: str | None = None
    telegram_file_id: str | None = None


class IngestConfirmRequest(BaseModel):
    ingest_id: str
    confirmed: bool
    custom_folder: str | None = None


class IngestResponse(BaseModel):
    ingest_id: str
    classified_as: str
    suggested_folder: str
    suggested_document: str
    suggested_doc_id: str | None = None
    transcription: str | None = None


class WorkspaceResponse(BaseModel):
    id: str
    name: str


class NotifyRequest(BaseModel):
    workspace_id: str
    message: str
