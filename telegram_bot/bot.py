from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)
from app.core.config import settings


def build_application() -> Application:
    app = Application.builder().token(settings.telegram_bot_token).build()

    from telegram_bot.handlers.search import handle_search, handle_rating_callback
    from telegram_bot.handlers.ingest import handle_ingest_text, handle_ingest_callback
    from telegram_bot.handlers.voice import handle_voice
    from telegram_bot.handlers.file import handle_file

    # Commands
    app.add_handler(CommandHandler("start", _start))
    app.add_handler(CommandHandler("help", _help))
    app.add_handler(CommandHandler("add", handle_ingest_text))
    app.add_handler(CommandHandler("index", _index_command))

    # Messages
    app.add_handler(MessageHandler(filters.VOICE, handle_voice))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_file))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_search))

    # Callbacks
    app.add_handler(CallbackQueryHandler(handle_rating_callback, pattern=r"^rate:"))
    app.add_handler(CallbackQueryHandler(handle_ingest_callback, pattern=r"^ingest:"))

    return app


async def _start(update: Update, context) -> None:
    await update.message.reply_text(
        "👋 Привіт! Я Drive AI Assistant.\n\n"
        "Просто напишіть запит і я знайду потрібний документ на вашому Google Drive.\n\n"
        "Команди:\n"
        "/add <текст> — додати контент до Drive\n"
        "/index — запустити переіндексацію\n"
        "/help — допомога\n\n"
        "Для підключення workspace зайдіть у Web UI → Налаштування."
    )


async def _help(update: Update, context) -> None:
    await update.message.reply_text(
        "🔍 <b>Пошук:</b> просто напишіть будь-який текстовий запит\n"
        "📝 <b>Додати текст:</b> /add <текст>\n"
        "🎤 <b>Голос:</b> надішліть голосове повідомлення\n"
        "📄 <b>Файл:</b> надішліть PDF, DOCX або TXT\n"
        "🔄 <b>Індексація:</b> /index\n",
        parse_mode="HTML",
    )


async def _index_command(update: Update, context) -> None:
    from app.core.config import settings
    await update.message.reply_text(
        f"🔄 Щоб запустити індексацію, перейдіть у Web UI:\n"
        f"{settings.frontend_url}/app/index"
    )


async def process_update(data: dict) -> None:
    """Process an incoming Telegram update (webhook mode)."""
    app = build_application()
    await app.initialize()
    update = Update.de_json(data, app.bot)
    await app.process_update(update)
    await app.shutdown()


async def run_polling() -> None:
    """Run the bot in polling mode (local development)."""
    app = build_application()
    await app.run_polling()
