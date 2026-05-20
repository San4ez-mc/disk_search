from fastapi import APIRouter

from app.schemas.api import NotifyRequest

router = APIRouter(prefix="/api/notify", tags=["notify"])


@router.post("/telegram")
async def telegram(payload: NotifyRequest) -> dict[str, str]:
    return {"status": "queued", "workspace_id": payload.workspace_id}
