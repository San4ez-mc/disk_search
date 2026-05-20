from fastapi import APIRouter

router = APIRouter(prefix="/api/index", tags=["index"])


@router.post("/start")
async def start_index() -> dict[str, str]:
    return {"status": "started"}


@router.get("/status")
async def status() -> dict[str, str]:
    return {"status": "idle"}


@router.post("/chunks")
async def chunks() -> dict[str, str]:
    return {"status": "accepted"}


@router.post("/reindex/{file_id}")
async def reindex(file_id: str) -> dict[str, str]:
    return {"status": "queued", "file_id": file_id}
