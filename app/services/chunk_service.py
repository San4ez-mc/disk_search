from typing import List


def split_into_chunks(text: str, max_tokens: int = 500, overlap_tokens: int = 50) -> List[str]:
    """Split text into overlapping chunks based on approximate token count.
    Uses whitespace splitting as approximation (1 word ≈ 1.3 tokens).
    """
    words = text.split()
    if not words:
        return []

    approx_words_per_chunk = int(max_tokens / 1.3)
    overlap_words = int(overlap_tokens / 1.3)

    chunks = []
    start = 0
    while start < len(words):
        end = min(start + approx_words_per_chunk, len(words))
        chunk_words = words[start:end]
        chunks.append(" ".join(chunk_words))
        if end >= len(words):
            break
        start = end - overlap_words

    return chunks


def count_tokens_approx(text: str) -> int:
    """Approximate token count."""
    return int(len(text.split()) * 1.3)
