import httpx
from telegram import Update
from telegram.ext import ContextTypes
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.workspace import Workspace
from app.services import whisper_service
from app.core.config import settings


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Transcribe voice message, then route to ingest flow."""
    if not update.message or not update.message.voice:
        return

    chat_id = update.message.chat_id

    async with AsyncSessionLocal() as db:
        ws_result = await db.execute(
            select(Workspace).where(Workspace.telegram_chat_id == chat_id)
        )
        workspace = ws_result.scalar_one_or_none()
        if not workspace:
            await update.message.reply_text("❌ Workspace не підключено")
            return

    voice = update.message.voice
    file = await context.bot.get_file(voice.file_id)

    async with httpx.AsyncClient() as client:
        resp = await client.get(file.file_path)
        audio_bytes = resp.content

    await update.message.reply_text("🎤 Розпізнаю голосове повідомлення...")

    try:
        text = await whisper_service.transcribe(audio_bytes, filename="audio.ogg")
    except Exception as e:
        await update.message.reply_text(f"❌ Помилка розпізнавання: {e}")
        return

    from app.views.telegram_views import format_voice_transcription
    await update.message.reply_text(format_voice_transcription(text), parse_mode="HTML")

    # Simulate /add command with transcribed text
    context.args = text.split()
    from telegram_bot.handlers.ingest import handle_ingest_text
    await handle_ingest_text(update, context)
