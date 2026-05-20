from fastapi import APIRouter

from app.schemas.api import WorkspaceResponse

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


@router.get("", response_model=WorkspaceResponse)
async def get_workspace() -> WorkspaceResponse:
    return WorkspaceResponse(id="local-workspace", name="Local Workspace")


@router.put("")
async def update_workspace() -> dict[str, str]:
    return {"status": "updated"}


@router.get("/members")
async def members() -> dict[str, list[dict[str, str]]]:
    return {"items": []}


@router.post("/invite")
async def invite() -> dict[str, str]:
    return {"status": "invited"}


@router.put("/members/{member_id}/role")
async def change_role(member_id: str) -> dict[str, str]:
    return {"status": "updated", "member_id": member_id}


@router.delete("/members/{member_id}")
async def delete_member(member_id: str) -> dict[str, str]:
    return {"status": "deleted", "member_id": member_id}


@router.get("/mcp-token")
async def get_mcp_token() -> dict[str, str]:
    return {"token": "local-mcp-token"}


@router.post("/mcp-token")
async def regenerate_mcp_token() -> dict[str, str]:
    return {"token": "local-mcp-token"}
