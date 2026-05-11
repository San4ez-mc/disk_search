from telegram import Update
from telegram.ext import ContextTypes
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.workspace import Workspace
from app.services import classify_service
import pdfplumber
import io


async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle uploaded documents (PDF, DOCX, TXT)."""
    if not update.message or not update.message.document:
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

    doc = update.message.document
    file = await context.bot.get_file(doc.file_id)

    import httpx
    async with httpx.AsyncClient() as client:
        resp = await client.get(file.file_path)
        content_bytes = resp.content

    filename = doc.file_name or "file"
    mime = doc.mime_type or ""
    text = ""

    try:
        if "pdf" in mime or filename.endswith(".pdf"):
            with pdfplumber.open(io.BytesIO(content_bytes)) as pdf:
                text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        elif "docx" in mime or filename.endswith(".docx"):
            from docx import Document
            doc_obj = Document(io.BytesIO(content_bytes))
            text = "\n".join(p.text for p in doc_obj.paragraphs)
        else:
            text = content_bytes.decode("utf-8", errors="replace")
    except Exception as e:
        await update.message.reply_text(f"❌ Не вдалося обробити файл: {e}")
        return

    if not text.strip():
        await update.message.reply_text("⚠️ Файл порожній або не підтримується")
        return

    await update.message.reply_text(f"📄 Файл отримано: {filename}\nКласифікую...")

    classification = await classify_service.classify_content(text[:2000])
    ctype = classification.get("type", "?")
    folder = classification.get("suggested_folder", "/")
    doc_name = classification.get("suggested_doc_name", filename)

    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Зберегти на Drive", callback_data=f"file:confirm:{chat_id}"),
            InlineKeyboardButton("❌ Скасувати", callback_data=f"file:cancel:{chat_id}"),
        ]
    ])
    await update.message.reply_text(
        f"📂 Тип: {ctype}\nЗберегти в: <b>{folder}/{doc_name}</b>?",
        parse_mode="HTML",
        reply_markup=keyboard,
    )
