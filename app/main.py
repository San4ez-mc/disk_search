from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.controllers import auth, search, ingest, index, workspace, structure, analytics, mcp

app = FastAPI(
    title="Drive AI Assistant",
    version="2.0.0",
    description="Semantic search and content management for Google Drive via Telegram bot and Web UI",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url, settings.app_base_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth.router)
app.include_router(search.router)
app.include_router(ingest.router)
app.include_router(index.router)
app.include_router(workspace.router)
app.include_router(structure.router)
app.include_router(analytics.router)
app.include_router(mcp.router)


@app.get("/health")
async def health():
    return {"status": "ok", "version": "2.0.0"}


# Telegram webhook endpoint
from fastapi import Request

@app.post("/telegram/webhook")
async def telegram_webhook(request: Request):
    from telegram_bot.bot import process_update
    data = await request.json()
    await process_update(data)
    return {"ok": True}
