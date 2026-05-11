from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_admin, get_workspace
from app.models.workspace import User, Workspace
from app.views.api_views import WorkspaceOut, UserOut, InviteUserIn

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


@router.get("/me", response_model=WorkspaceOut)
async def get_current_workspace(
    workspace: Workspace = Depends(get_workspace),
):
    return workspace


@router.get("/members", response_model=list[UserOut])
async def list_members(
    user: User = Depends(get_current_user),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User).where(User.workspace_id == workspace.id)
    )
    return result.scalars().all()


@router.post("/invite")
async def invite_member(
    req: InviteUserIn,
    user: User = Depends(require_admin),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    # Check if user already exists
    existing = await db.execute(
        select(User).where(User.email == req.email, User.workspace_id == workspace.id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="User already in workspace")

    invited = User(
        workspace_id=workspace.id,
        email=req.email,
        role=req.role,
    )
    db.add(invited)
    await db.commit()
    # TODO: send invitation email
    return {"ok": True, "message": f"Запрошення надіслано на {req.email}"}


@router.patch("/members/{member_id}/role")
async def update_role(
    member_id: str,
    role: str,
    admin: User = Depends(require_admin),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    if role not in ("admin", "editor", "viewer"):
        raise HTTPException(status_code=400, detail="Invalid role")
    from uuid import UUID
    result = await db.execute(
        select(User).where(User.id == UUID(member_id), User.workspace_id == workspace.id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    member.role = role
    await db.commit()
    return {"ok": True}


@router.delete("/members/{member_id}")
async def remove_member(
    member_id: str,
    admin: User = Depends(require_admin),
    workspace: Workspace = Depends(get_workspace),
    db: AsyncSession = Depends(get_db),
):
    from uuid import UUID
    result = await db.execute(
        select(User).where(User.id == UUID(member_id), User.workspace_id == workspace.id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    if member.id == admin.id:
        raise HTTPException(status_code=400, detail="Cannot remove yourself")
    await db.delete(member)
    await db.commit()
    return {"ok": True}
