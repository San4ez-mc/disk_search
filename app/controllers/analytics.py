from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.database import get_db
from app.core.dependencies import require_editor, get_workspace
from app.models.workspace import User, Workspace
from app.models.query_log import QueryLog
from app.models.file import DriveFile
from app.views.api_views import QueryLogOut

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/queries", response_model=list[QueryLogOut])
async def get_queries(
    search: Optional[str] = Query(default=None),
    no_result: bool = Query(default=False),
    negative: bool = Query(default=False),
    limit: int = Query(default=50, le=500),
    user: User = Depends(require_editor),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(QueryLog).where(QueryLog.workspace_id == workspace.id)
    if search:
        stmt = stmt.where(QueryLog.query_text.ilike(f"%{search}%"))
    if no_result:
        stmt = stmt.where(QueryLog.result_file_id.is_(None))
    if negative:
        stmt = stmt.where(QueryLog.rating == "down")
    stmt = stmt.order_by(QueryLog.created_at.desc()).limit(limit)

    result = await db.execute(stmt)
    logs = result.scalars().all()

    # Attach file names
    output = []
    for log in logs:
        file_name = None
        if log.result_file_id:
            fr = await db.execute(select(DriveFile).where(DriveFile.id == log.result_file_id))
            f = fr.scalar_one_or_none()
            file_name = f.name if f else None

        output.append(QueryLogOut(
            id=log.id,
            query_text=log.query_text,
            result_file_name=file_name,
            result_snippet=log.result_snippet,
            rating=log.rating,
            response_time_ms=log.response_time_ms,
            created_at=log.created_at,
        ))
    return output


@router.get("/stats")
async def get_stats(
    user: User = Depends(require_editor),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    from datetime import datetime, timedelta
    week_ago = datetime.utcnow() - timedelta(days=7)

    total_7d = await db.execute(
        select(func.count()).where(
            QueryLog.workspace_id == workspace.id,
            QueryLog.created_at >= week_ago,
        )
    )
    no_result = await db.execute(
        select(func.count()).where(
            QueryLog.workspace_id == workspace.id,
            QueryLog.result_file_id.is_(None),
        )
    )
    thumbs_up = await db.execute(
        select(func.count()).where(
            QueryLog.workspace_id == workspace.id,
            QueryLog.rating == "up",
        )
    )
    thumbs_all = await db.execute(
        select(func.count()).where(
            QueryLog.workspace_id == workspace.id,
            QueryLog.rating.is_not(None),
        )
    )

    total_7d_val = total_7d.scalar()
    no_result_val = no_result.scalar()
    thumbs_up_val = thumbs_up.scalar()
    thumbs_all_val = thumbs_all.scalar()
    useful_pct = round(thumbs_up_val / thumbs_all_val * 100, 1) if thumbs_all_val else 0.0

    return {
        "queries_7d": total_7d_val,
        "no_result_count": no_result_val,
        "useful_percent": useful_pct,
    }
