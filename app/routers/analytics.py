from fastapi import APIRouter

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/queries")
async def queries() -> dict[str, list[dict[str, str]]]:
    return {"items": []}


@router.get("/summary")
async def summary() -> dict[str, int]:
    return {"queries_7d": 0, "useful_rate": 0, "no_result": 0}
