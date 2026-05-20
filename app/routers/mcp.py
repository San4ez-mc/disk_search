from fastapi import APIRouter

router = APIRouter(prefix="/mcp", tags=["mcp"])


@router.get("/sse")
async def sse() -> dict[str, str]:
    return {"status": "not_implemented", "message": "MCP SSE endpoint will be implemented later."}
