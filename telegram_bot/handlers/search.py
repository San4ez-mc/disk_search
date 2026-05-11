from telegram import Update
from telegram.ext import ContextTypes

from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.models.workspace import Workspace, User
from app.services import embedding_service, search_service, classify_service
from app.views.telegram_views import format_search_answer
from app.models.query_log import QueryLog
from sqlalchemy import select
import time


async def handle_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle text messages as search queries."""
    if not update.message or not update.message.text:
        return

    chat_id = update.message.chat_id
    query = update.message.text.strip()

    async with AsyncSessionLocal() as db:
        ws_result = await db.execute(
            select(Workspace).where(Workspace.telegram_chat_id == chat_id)
        )
        workspace = ws_result.scalar_one_or_none()

        if not workspace:
            await update.message.reply_text(
                "❌ Цей чат не підключено до workspace.\n"
                "Перейдіть у Web UI → Налаштування → Telegram бот"
            )
            return

        user_result = await db.execute(
            select(User).where(User.workspace_id == workspace.id, User.role == "admin")
        )
        user = user_result.scalar_one_or_none()

        start = time.monotonic()
        embedding = await embedding_service.embed_query(query)
        chunks = await search_service.vector_search(db, embedding, workspace.id, top_k=5)
        elapsed_ms = int((time.monotonic() - start) * 1000)

        if not chunks:
            await update.message.reply_text(
                "🔍 За вашим запитом нічого не знайдено.\n"
                "Спробуйте переіндексувати документи або уточніть запит."
            )
            return

        answer = await classify_service.answer_with_context(query, chunks)
        top = chunks[0]

        log = QueryLog(
            workspace_id=workspace.id,
            user_id=user.id if user else None,
            query_text=query,
            result_snippet=top.content[:300],
            response_time_ms=elapsed_ms,
        )
        db.add(log)
        await db.commit()
        await db.refresh(log)

    text = format_search_answer(
        answer=answer,
        file_name=top.file_name,
        drive_file_id=top.drive_file_id,
        folder_path=top.folder_path,
        snippet=top.content[:300],
    )

    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("👍 Корисно", callback_data=f"rate:{log.id}:up"),
            InlineKeyboardButton("👎 Не те", callback_data=f"rate:{log.id}:down"),
        ]
    ])
    await update.message.reply_text(text, parse_mode="HTML", reply_markup=keyboard)


async def handle_rating_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle 👍/👎 inline button presses."""
    query = update.callback_query
    if not query or not query.data:
        return
    await query.answer()

    parts = query.data.split(":")
    if len(parts) != 3 or parts[0] != "rate":
        return

    log_id, rating = parts[1], parts[2]

    from uuid import UUID
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(QueryLog).where(QueryLog.id == UUID(log_id)))
        log = result.scalar_one_or_none()
        if log:
            log.rating = rating
            await db.commit()

    emoji = "👍" if rating == "up" else "👎"
    await query.edit_message_reply_markup(reply_markup=None)
    await query.message.reply_text(f"{emoji} Дякуємо за оцінку!")
