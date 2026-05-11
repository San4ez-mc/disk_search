from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.dependencies import require_editor, require_admin, get_workspace
from app.models.workspace import User, Workspace
from app.models.template import FolderTemplate
from app.views.api_views import TemplateUpdateRequest, TemplateOut

router = APIRouter(prefix="/api/structure", tags=["structure"])


@router.get("/template", response_model=TemplateOut)
async def get_template(
    user: User = Depends(require_editor),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(FolderTemplate).where(FolderTemplate.workspace_id == workspace.id)
    )
    tmpl = result.scalar_one_or_none()
    if not tmpl:
        raise HTTPException(status_code=404, detail="Template not found")
    return tmpl


@router.post("/template", response_model=TemplateOut)
async def upsert_template(
    req: TemplateUpdateRequest,
    user: User = Depends(require_admin),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(FolderTemplate).where(FolderTemplate.workspace_id == workspace.id)
    )
    tmpl = result.scalar_one_or_none()
    if tmpl:
        tmpl.template_json = req.template_json
    else:
        tmpl = FolderTemplate(workspace_id=workspace.id, template_json=req.template_json)
        db.add(tmpl)
    await db.commit()
    await db.refresh(tmpl)
    return tmpl


@router.get("/drive-tree")
async def get_drive_tree(
    user: User = Depends(require_editor),
    workspace: Workspace = Depends(get_workspace),
):
    """Return cached Drive folder tree (populated via Apps Script)."""
    # The actual tree is fetched by Apps Script and can be cached in Redis.
    # For now, return a placeholder indicating it should come from Apps Script.
    return {
        "message": "Drive tree is populated via Apps Script POST /api/structure/drive-tree",
        "tree": None,
    }


@router.post("/drive-tree")
async def receive_drive_tree(
    tree: dict,
    user: User = Depends(require_editor),
    workspace: Workspace = Depends(get_workspace),
):
    """Receive Drive folder tree from Apps Script and cache it."""
    import json
    from app.core.config import settings
    import redis.asyncio as aioredis

    redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    await redis.set(f"drive_tree:{workspace.id}", json.dumps(tree), ex=3600)
    await redis.aclose()
    return {"ok": True}
