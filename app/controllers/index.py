from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.database import get_db
from app.core.dependencies import require_editor, get_workspace
from app.models.workspace import User, Workspace
from app.models.file import DriveFile, Chunk
from app.models.index_job import IndexJob
from app.services import embedding_service
from app.services.chunk_service import split_into_chunks, count_tokens_approx
from app.views.api_views import IndexChunksRequest, IndexJobStatus, DriveFileOut, PrivacyToggleRequest

router = APIRouter(prefix="/api/index", tags=["index"])


async def _process_chunks(job_id: UUID, workspace_id: UUID, req_chunks: list, db_url: str):
    """Background task: embed and store chunks."""
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession as AS
    engine = create_async_engine(db_url)
    session_factory = async_sessionmaker(engine, class_=AS, expire_on_commit=False)

    async with session_factory() as db:
        result = await db.execute(select(IndexJob).where(IndexJob.id == job_id))
        job = result.scalar_one_or_none()
        if not job:
            return

        job.status = "running"
        job.started_at = datetime.utcnow()
        job.files_total = len(req_chunks)
        await db.commit()

        done = 0
        errors = []
        for item in req_chunks:
            try:
                # Upsert DriveFile
                result = await db.execute(
                    select(DriveFile).where(
                        DriveFile.workspace_id == workspace_id,
                        DriveFile.drive_file_id == item.drive_file_id,
                    )
                )
                db_file = result.scalar_one_or_none()
                if not db_file:
                    db_file = DriveFile(
                        workspace_id=workspace_id,
                        drive_file_id=item.drive_file_id,
                        name=item.name,
                        mime_type=item.mime_type,
                        folder_path=item.folder_path,
                    )
                    db.add(db_file)
                    await db.flush()

                if db_file.privacy_excluded:
                    done += 1
                    continue

                # Delete old chunks
                old_chunks = await db.execute(
                    select(Chunk).where(Chunk.file_id == db_file.id)
                )
                for c in old_chunks.scalars():
                    await db.delete(c)

                # Split and embed
                text_chunks = split_into_chunks(item.content)
                if not text_chunks:
                    done += 1
                    continue

                embeddings = await embedding_service.embed_texts(text_chunks)
                for idx, (chunk_text, emb) in enumerate(zip(text_chunks, embeddings)):
                    chunk = Chunk(
                        file_id=db_file.id,
                        workspace_id=workspace_id,
                        content=chunk_text,
                        chunk_index=idx,
                        tokens_count=count_tokens_approx(chunk_text),
                        embedding=emb,
                    )
                    db.add(chunk)

                db_file.indexed_at = datetime.utcnow()
                done += 1

                result2 = await db.execute(select(IndexJob).where(IndexJob.id == job_id))
                job = result2.scalar_one()
                job.files_done = done
                await db.commit()

            except Exception as e:
                errors.append(str(e))

        result3 = await db.execute(select(IndexJob).where(IndexJob.id == job_id))
        job = result3.scalar_one()
        job.status = "done" if not errors else "failed"
        job.files_done = done
        job.errors_json = errors
        job.finished_at = datetime.utcnow()
        await db.commit()

    await engine.dispose()


@router.post("/start", response_model=IndexJobStatus)
async def start_index(
    background_tasks: BackgroundTasks,
    user: User = Depends(require_editor),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    """Create a new indexing job (Apps Script will feed chunks via /chunks)."""
    job = IndexJob(workspace_id=workspace.id, status="pending")
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return IndexJobStatus(
        id=job.id,
        status=job.status,
        files_total=job.files_total,
        files_done=job.files_done,
        errors=[],
        created_at=job.created_at,
    )


@router.post("/chunks")
async def receive_chunks(
    req: IndexChunksRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(require_editor),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    """Receive file chunks from Apps Script and process them in background."""
    from app.core.config import settings
    background_tasks.add_task(
        _process_chunks, req.job_id, workspace.id, req.chunks, settings.database_url
    )
    return {"ok": True, "received": len(req.chunks)}


@router.get("/status", response_model=IndexJobStatus)
async def get_status(
    user: User = Depends(require_editor),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    """Get the status of the latest indexing job."""
    result = await db.execute(
        select(IndexJob)
        .where(IndexJob.workspace_id == workspace.id)
        .order_by(IndexJob.created_at.desc())
        .limit(1)
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="No index job found")
    return IndexJobStatus(
        id=job.id,
        status=job.status,
        files_total=job.files_total,
        files_done=job.files_done,
        errors=job.errors_json or [],
        created_at=job.created_at,
    )


@router.get("/files", response_model=list[DriveFileOut])
async def list_indexed_files(
    user: User = Depends(require_editor),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(DriveFile).where(DriveFile.workspace_id == workspace.id)
    )
    return result.scalars().all()


@router.patch("/files/{file_id}/privacy")
async def toggle_privacy(
    file_id: UUID,
    req: PrivacyToggleRequest,
    user: User = Depends(require_editor),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(DriveFile).where(DriveFile.id == file_id, DriveFile.workspace_id == workspace.id)
    )
    f = result.scalar_one_or_none()
    if not f:
        raise HTTPException(status_code=404, detail="File not found")
    f.privacy_excluded = req.privacy_excluded
    await db.commit()
    return {"ok": True}
