from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.dependencies import get_current_user, get_workspace, require_editor
from app.models.workspace import User, Workspace
from app.models.file import DriveFile
from app.models.template import FolderTemplate
from app.services import classify_service, whisper_service, drive_service
from app.services.chunk_service import split_into_chunks
from app.views.api_views import (
    IngestTextRequest, ClassifyResponse, ConfirmIngestRequest
)

router = APIRouter(prefix="/api/ingest", tags=["ingest"])


@router.post("/classify", response_model=ClassifyResponse)
async def classify_text(
    req: IngestTextRequest,
    user: User = Depends(require_editor),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(FolderTemplate).where(FolderTemplate.workspace_id == workspace.id)
    )
    template = result.scalar_one_or_none()
    template_json = template.template_json if template else None

    classification = await classify_service.classify_content(req.content, template_json)
    return ClassifyResponse(
        type=classification.get("type", "unknown"),
        client=classification.get("client"),
        topic=classification.get("topic"),
        suggested_folder=classification.get("suggested_folder", "/"),
        suggested_doc_name=classification.get("suggested_doc_name", "Новий документ"),
    )


@router.post("/confirm")
async def confirm_ingest(
    req: ConfirmIngestRequest,
    user: User = Depends(require_editor),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    """Append classified content to the target Google Doc."""
    if not user.google_access_token or not user.google_refresh_token:
        raise HTTPException(status_code=400, detail="Google OAuth not connected")

    await drive_service.append_to_doc(
        doc_id=req.target_doc_id,
        text=req.content,
        access_token=user.google_access_token,
        refresh_token=user.google_refresh_token,
    )
    return {"ok": True, "message": "Контент додано до документу"}


@router.post("/voice")
async def transcribe_voice(
    audio: UploadFile = File(...),
    user: User = Depends(require_editor),
):
    """Transcribe a voice message using Whisper."""
    audio_bytes = await audio.read()
    text = await whisper_service.transcribe(audio_bytes, filename=audio.filename or "audio.ogg")
    return {"transcription": text}


@router.post("/file")
async def ingest_file(
    file: UploadFile = File(...),
    user: User = Depends(require_editor),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    """Parse uploaded file and classify it."""
    content_bytes = await file.read()
    mime = file.content_type or ""
    text = ""

    if "pdf" in mime:
        import pdfplumber, io
        with pdfplumber.open(io.BytesIO(content_bytes)) as pdf:
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    elif "docx" in mime or file.filename.endswith(".docx"):
        from docx import Document
        import io
        doc = Document(io.BytesIO(content_bytes))
        text = "\n".join(p.text for p in doc.paragraphs)
    else:
        text = content_bytes.decode("utf-8", errors="replace")

    result = await db.execute(
        select(FolderTemplate).where(FolderTemplate.workspace_id == workspace.id)
    )
    template = result.scalar_one_or_none()
    classification = await classify_service.classify_content(text[:2000], template.template_json if template else None)

    return {
        "text_preview": text[:500],
        "classification": classification,
    }
