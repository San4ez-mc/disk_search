from fastapi import APIRouter

router = APIRouter(prefix="/api/structure", tags=["structure"])


@router.get("/tree")
async def tree() -> dict[str, list[dict[str, str]]]:
    return {"nodes": []}


@router.get("/template")
async def template() -> dict[str, list[dict[str, str]]]:
    return {"template": []}


@router.post("/template")
async def save_template() -> dict[str, str]:
    return {"status": "saved"}


@router.get("/mismatches")
async def mismatches() -> dict[str, list[dict[str, str]]]:
    return {"items": []}
