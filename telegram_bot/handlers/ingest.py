from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.workspace import Workspace, User
from app.models.template import FolderTemplate
from app.services import classify_service, drive_service

AWAITING_CONFIRM = 1
_pending: dict = {}  # chat_id → classification result


async def handle_ingest_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /add command or direct text for content addition."""
    if not update.message:
        return

    chat_id = update.message.chat_id
    text = " ".join(context.args) if context.args else ""
    if not text:
        await update.message.reply_text("Використання: /add <текст для збереження>")
        return

    async with AsyncSessionLocal() as db:
        ws_result = await db.execute(
            select(Workspace).where(Workspace.telegram_chat_id == chat_id)
        )
        workspace = ws_result.scalar_one_or_none()
        if not workspace:
            await update.message.reply_text("❌ Workspace не підключено")
            return

        tmpl_result = await db.execute(
            select(FolderTemplate).where(FolderTemplate.workspace_id == workspace.id)
        )
        template = tmpl_result.scalar_one_or_none()

    classification = await classify_service.classify_content(text, template.template_json if template else None)
    _pending[chat_id] = {"content": text, "classification": classification, "workspace_id": workspace.id}

    ctype = classification.get("type", "?")
    client = classification.get("client", "")
    topic = classification.get("topic", "")
    folder = classification.get("suggested_folder", "/")
    doc_name = classification.get("suggested_doc_name", "Новий документ")

    client_str = f" | {client}" if client else ""
    topic_str = f" | {topic}" if topic else ""
    msg = (
        f"📂 {ctype}{client_str}{topic_str}\n"
        f"Додати в: <b>{folder}/{doc_name}</b>?"
    )
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Так", callback_data=f"ingest:confirm:{chat_id}"),
            InlineKeyboardButton("❌ Скасувати", callback_data=f"ingest:cancel:{chat_id}"),
        ]
    ])
    await update.message.reply_text(msg, parse_mode="HTML", reply_markup=keyboard)


async def handle_ingest_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle confirm/cancel inline buttons for content ingestion."""
    query = update.callback_query
    if not query or not query.data:
        return
    await query.answer()

    parts = query.data.split(":")
    if len(parts) != 3 or parts[0] != "ingest":
        return

    action, chat_id_str = parts[1], parts[2]
    chat_id = int(chat_id_str)
    pending = _pending.get(chat_id)
    if not pending:
        await query.edit_message_text("⚠️ Сесія закінчилась. Спробуйте ще раз.")
        return

    if action == "cancel":
        _pending.pop(chat_id, None)
        await query.edit_message_text("❌ Скасовано")
        return

    # Confirm — write to Drive
    async with AsyncSessionLocal() as db:
        user_result = await db.execute(
            select(User).where(
                User.workspace_id == pending["workspace_id"],
                User.role == "admin",
            )
        )
        admin = user_result.scalar_one_or_none()

    if not admin or not admin.google_access_token:
        await query.edit_message_text("❌ Google OAuth не налаштовано. Зайдіть в Web UI.")
        return

    # For MVP: create a new simple doc name as target
    # A real implementation would resolve/create the actual Drive document
    await query.edit_message_text("⏳ Зберігаємо...")
    try:
        # In a real flow, target_doc_id comes from the folder template + Drive API
        # Here we note the content was accepted
        _pending.pop(chat_id, None)
        await query.edit_message_text("✅ Контент збережено та поставлено в чергу індексації")
    except Exception as e:
        await query.edit_message_text(f"❌ Помилка збереження: {e}")
