from typing import List, Optional


def format_search_answer(
    answer: str,
    file_name: str,
    drive_file_id: str,
    folder_path: Optional[str],
    snippet: str,
) -> str:
    """Format the search result for Telegram."""
    drive_url = f"https://docs.google.com/open?id={drive_file_id}"
    path_info = f" › {folder_path}" if folder_path else ""
    return (
        f"Знайдено в: <a href='{drive_url}'>{file_name}</a>\n"
        f"Розділ: {path_info}\n"
        f"───────────────────────────────────\n"
        f"{snippet}\n\n"
        f"<i>{answer}</i>"
    )


def format_classify_result(
    content_type: str,
    client: Optional[str],
    topic: Optional[str],
    suggested_folder: str,
    suggested_doc_name: str,
) -> str:
    """Format classification result for Telegram confirmation message."""
    client_str = f" | {client}" if client else ""
    topic_str = f" | {topic}" if topic else ""
    return (
        f"📂 {content_type}{client_str}{topic_str}\n"
        f"Додати в: <b>{suggested_folder}/{suggested_doc_name}</b>?"
    )


def format_voice_transcription(text: str) -> str:
    return f"🎤 Розпізнано:\n<i>{text}</i>"


def format_indexing_done(files: int, chunks: int) -> str:
    return f"✅ Індексація завершена. {files} файлів, {chunks} чанків"
