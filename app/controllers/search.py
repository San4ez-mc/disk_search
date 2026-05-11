import time
from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.dependencies import get_current_user, get_workspace
from app.models.workspace import User, Workspace
from app.models.file import DriveFile
from app.models.query_log import QueryLog
from app.services import embedding_service, search_service, classify_service
from app.views.api_views import SearchRequest, SearchResponse, SearchResultItem, RateRequest

router = APIRouter(prefix="/api/search", tags=["search"])


@router.post("", response_model=SearchResponse)
async def search(
    req: SearchRequest,
    user: User = Depends(get_current_user),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    start = time.monotonic()
    embedding = await embedding_service.embed_query(req.query)
    chunks = await search_service.vector_search(db, embedding, workspace.id, top_k=req.top_k)

    answer = ""
    result_file_id = None
    snippet = ""

    if chunks:
        answer = await classify_service.answer_with_context(req.query, chunks)
        top = chunks[0]
        snippet = top.content[:300]

        result = await db.execute(
            select(DriveFile).where(
                DriveFile.workspace_id == workspace.id,
                DriveFile.drive_file_id == top.drive_file_id,
            )
        )
        file_obj = result.scalar_one_or_none()
        result_file_id = file_obj.id if file_obj else None
    else:
        answer = "За вашим запитом нічого не знайдено. Спробуйте переіндексувати документи або додати новий контент."

    elapsed_ms = int((time.monotonic() - start) * 1000)

    log = QueryLog(
        workspace_id=workspace.id,
        user_id=user.id,
        query_text=req.query,
        result_file_id=result_file_id,
        result_snippet=snippet,
        response_time_ms=elapsed_ms,
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)

    return SearchResponse(
        answer=answer,
        results=[
            SearchResultItem(
                file_name=c.file_name,
                drive_file_id=c.drive_file_id,
                folder_path=c.folder_path,
                snippet=c.content[:300],
                similarity=c.similarity,
            )
            for c in chunks
        ],
        query_log_id=log.id,
    )


@router.post("/{log_id}/rate")
async def rate_result(
    log_id: UUID,
    req: RateRequest,
    user: User = Depends(get_current_user),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    if req.rating not in ("up", "down"):
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="rating must be 'up' or 'down'")

    result = await db.execute(
        select(QueryLog).where(QueryLog.id == log_id, QueryLog.workspace_id == workspace.id)
    )
    log = result.scalar_one_or_none()
    if not log:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Log not found")

    log.rating = req.rating
    await db.commit()
    return {"ok": True}
