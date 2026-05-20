from fastapi import APIRouter

from app.schemas.api import IngestConfirmRequest, IngestRequest, IngestResponse

router = APIRouter(prefix="/api/ingest", tags=["ingest"])


@router.post("", response_model=IngestResponse)
async def ingest(payload: IngestRequest) -> IngestResponse:
    return IngestResponse(
        ingest_id="local-ingest-id",
        classified_as="other",
        suggested_folder="Inbox",
        suggested_document="New Document",
        transcription=payload.content or "",
    )


@router.post("/confirm")
async def confirm(payload: IngestConfirmRequest) -> dict[str, str | bool | None]:
    return {"status": "ok", "ingest_id": payload.ingest_id, "confirmed": payload.confirmed, "custom_folder": payload.custom_folder}
