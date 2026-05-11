from typing import List
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text


class SearchResult:
    def __init__(self, content: str, file_name: str, drive_file_id: str, folder_path: str, similarity: float):
        self.content = content
        self.file_name = file_name
        self.drive_file_id = drive_file_id
        self.folder_path = folder_path
        self.similarity = similarity


async def vector_search(
    db: AsyncSession,
    embedding: List[float],
    workspace_id: UUID,
    top_k: int = 5,
) -> List[SearchResult]:
    """Perform cosine similarity search using pgvector."""
    vector_str = "[" + ",".join(str(v) for v in embedding) + "]"
    sql = text("""
        SELECT
            c.content,
            f.name,
            f.drive_file_id,
            f.folder_path,
            1 - (c.embedding <=> :embedding::vector) AS similarity
        FROM chunks c
        JOIN drive_files f ON c.file_id = f.id
        WHERE c.workspace_id = :workspace_id
          AND f.privacy_excluded = false
        ORDER BY c.embedding <=> :embedding::vector
        LIMIT :top_k
    """)
    result = await db.execute(sql, {
        "embedding": vector_str,
        "workspace_id": str(workspace_id),
        "top_k": top_k,
    })
    rows = result.fetchall()
    return [
        SearchResult(
            content=row[0],
            file_name=row[1],
            drive_file_id=row[2],
            folder_path=row[3],
            similarity=float(row[4]),
        )
        for row in rows
    ]
