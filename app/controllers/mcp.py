from fastapi import APIRouter, Request, HTTPException, Header
from fastapi.responses import StreamingResponse
from sqlalchemy import select
import asyncio
import json

from app.core.database import AsyncSessionLocal
from app.models.workspace import Workspace
from app.mcp.tools import handle_tool_call
from app.mcp.server import get_tools_manifest, get_initialize_response, get_tools_list_response

router = APIRouter(prefix="/mcp", tags=["mcp"])


async def _get_workspace_by_token(token: str):
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Workspace).where(Workspace.mcp_token == token)
        )
        return result.scalar_one_or_none()


@router.get("/sse")
async def mcp_sse(request: Request, authorization: str = Header(default="")):
    """MCP Server-Sent Events endpoint."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")

    token = authorization.removeprefix("Bearer ").strip()
    workspace = await _get_workspace_by_token(token)
    if not workspace:
        raise HTTPException(status_code=401, detail="Invalid MCP token")

    async def event_generator():
        yield f"data: {json.dumps(get_tools_manifest())}\n\n"
        while True:
            if await request.is_disconnected():
                break
            yield ": ping\n\n"
            await asyncio.sleep(30)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/call")
async def mcp_call(request: Request, authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")

    token = authorization.removeprefix("Bearer ").strip()
    workspace = await _get_workspace_by_token(token)
    if not workspace:
        raise HTTPException(status_code=401, detail="Invalid MCP token")

    body = await request.json()
    method = body.get("method", "")
    request_id = body.get("id")

    # MCP JSON-RPC protocol handlers
    if method == "initialize":
        return get_initialize_response(request_id)
    if method == "tools/list":
        return get_tools_list_response(request_id)

    # Legacy direct call: {"tool": "...", "params": {...}}
    tool_name = body.get("tool") or (body.get("params", {}).get("name") if method == "tools/call" else None)
    params = body.get("params", {})
    if method == "tools/call":
        tool_name = params.get("name")
        params = params.get("arguments", {})
    params["workspace_id"] = str(workspace.id)

    result = await handle_tool_call(tool_name, params)
    return {"jsonrpc": "2.0", "id": request_id, "result": result}
