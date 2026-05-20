from fastapi import APIRouter

from app.schemas.api import SearchRateRequest, SearchRequest, SearchResponse

router = APIRouter(prefix="/api/search", tags=["search"])


@router.post("", response_model=SearchResponse)
async def search(payload: SearchRequest) -> SearchResponse:
    return SearchResponse(
        found=False,
        query_log_id="local-query-log",
        answer=f"Пошук для запиту '{payload.query}' ще не підключено.",
        snippet=None,
    )


@router.post("/rate")
async def rate(payload: SearchRateRequest) -> dict[str, str]:
    return {"status": "ok", "query_log_id": payload.query_log_id, "rating": payload.rating}
