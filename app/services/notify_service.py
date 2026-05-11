import httpx
from app.core.config import settings


async def send_message(chat_id: int, text: str, parse_mode: str = "HTML") -> None:
    """Send a message via Telegram Bot API."""
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    async with httpx.AsyncClient() as client:
        await client.post(url, json={
            "chat_id": chat_id,
            "text": text,
            "parse_mode": parse_mode,
        })


async def notify_indexing_done(chat_id: int, files_count: int, chunks_count: int) -> None:
    text = f"✅ Індексація завершена. {files_count} файлів, {chunks_count} чанків"
    await send_message(chat_id, text)


async def notify_indexing_failed(chat_id: int, error: str) -> None:
    text = f"❌ Помилка індексації: {error}"
    await send_message(chat_id, text)
