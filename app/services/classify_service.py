from typing import List, Optional
import anthropic
from app.core.config import settings

_client: anthropic.AsyncAnthropic | None = None


def _get_client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic(api_key=settings.claude_api_key)
    return _client


async def answer_with_context(query: str, chunks: list) -> str:
    """Generate an answer based on retrieved chunks."""
    client = _get_client()
    context_text = "\n\n---\n\n".join(
        f"[{c.file_name}] ({c.folder_path})\n{c.content}" for c in chunks
    )
    message = await client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=1024,
        messages=[
            {
                "role": "user",
                "content": (
                    f"На основі наступних фрагментів документів дай коротку відповідь на запит.\n"
                    f"Запит: {query}\n\n"
                    f"Документи:\n{context_text}\n\n"
                    f"Відповідь має містити: короткий висновок, посилання на документ та цитату. "
                    f"Відповідай українською мовою."
                ),
            }
        ],
    )
    return message.content[0].text


async def classify_content(content: str, template_json: Optional[dict] = None) -> dict:
    """Classify content and suggest folder placement based on template."""
    client = _get_client()
    template_info = ""
    if template_json:
        import json
        template_info = f"\n\nСтруктура папок (шаблон):\n{json.dumps(template_json, ensure_ascii=False, indent=2)}"

    message = await client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=512,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Класифікуй наступний контент і запропонуй папку для збереження.{template_info}\n\n"
                    f"Контент: {content}\n\n"
                    f"Поверни JSON з полями: type (тип документу), client (клієнт якщо є), "
                    f"topic (тема), suggested_folder (шлях папки), suggested_doc_name (назва документу)."
                ),
            }
        ],
    )
    import json
    text = message.content[0].text
    # Extract JSON from response
    start = text.find("{")
    end = text.rfind("}") + 1
    if start >= 0 and end > start:
        return json.loads(text[start:end])
    return {"type": "unknown", "suggested_folder": "/", "suggested_doc_name": "Новий документ"}
