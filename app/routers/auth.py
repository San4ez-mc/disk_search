from fastapi import APIRouter

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/google")
async def google_login() -> dict[str, str]:
    return {"status": "not_implemented", "message": "Google OAuth will be wired later."}


@router.get("/callback")
async def callback() -> dict[str, str]:
    return {"status": "not_implemented"}


@router.post("/logout")
async def logout() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/me")
async def me() -> dict[str, dict[str, str]]:
    return {"user": {"id": "local-user", "email": "local@example.com"}, "workspace": {"id": "local-workspace", "name": "Local Workspace"}}
