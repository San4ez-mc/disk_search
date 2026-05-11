from fastapi import APIRouter, Request, Response, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import httpx
import uuid

from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token, create_refresh_token
from app.models.workspace import Workspace, User

router = APIRouter(prefix="/api/auth", tags=["auth"])

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"


@router.get("/login")
async def login():
    """Redirect to Google OAuth consent screen."""
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile https://www.googleapis.com/auth/drive",
        "access_type": "offline",
        "prompt": "consent",
    }
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return RedirectResponse(url=f"{GOOGLE_AUTH_URL}?{query}")


@router.get("/callback")
async def callback(code: str, response: Response, db: AsyncSession = Depends(get_db)):
    """Handle Google OAuth callback, create/login user."""
    async with httpx.AsyncClient() as client:
        token_resp = await client.post(GOOGLE_TOKEN_URL, data={
            "code": code,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "redirect_uri": settings.google_redirect_uri,
            "grant_type": "authorization_code",
        })
    if token_resp.status_code != 200:
        raise HTTPException(status_code=400, detail="Failed to exchange code")

    token_data = token_resp.json()
    access_token = token_data["access_token"]
    refresh_token = token_data.get("refresh_token", "")

    async with httpx.AsyncClient() as client:
        userinfo_resp = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
    if userinfo_resp.status_code != 200:
        raise HTTPException(status_code=400, detail="Failed to get user info")

    userinfo = userinfo_resp.json()
    google_id = userinfo["sub"]
    email = userinfo["email"]

    # Find or create user
    result = await db.execute(select(User).where(User.google_id == google_id))
    user = result.scalar_one_or_none()

    if not user:
        # Check if workspace exists for this email (invitation flow)
        result = await db.execute(
            select(User).where(User.email == email, User.google_id.is_(None))
        )
        invited_user = result.scalar_one_or_none()

        if invited_user:
            invited_user.google_id = google_id
            invited_user.google_access_token = access_token
            invited_user.google_refresh_token = refresh_token
            user = invited_user
        else:
            # First user → create workspace + admin
            workspace = Workspace(name=f"{email}'s workspace", google_email=email)
            db.add(workspace)
            await db.flush()

            user = User(
                workspace_id=workspace.id,
                email=email,
                google_id=google_id,
                role="admin",
                google_access_token=access_token,
                google_refresh_token=refresh_token,
            )
            db.add(user)
    else:
        user.google_access_token = access_token
        if refresh_token:
            user.google_refresh_token = refresh_token

    await db.commit()
    await db.refresh(user)

    jwt_token = create_access_token({"sub": str(user.id)})
    response.set_cookie(
        key="access_token",
        value=jwt_token,
        httponly=True,
        max_age=settings.jwt_expire_days * 86400,
        samesite="lax",
    )
    return RedirectResponse(url=f"{settings.frontend_url}/app")


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("access_token")
    return {"ok": True}
