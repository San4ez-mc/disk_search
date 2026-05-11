from typing import Any, Dict
from uuid import UUID
from sqlalchemy import select, text

from app.core.database import AsyncSessionLocal
from app.models.file import DriveFile, Chunk
from app.models.template import FolderTemplate
from app.services import embedding_service, search_service, classify_service


async def handle_tool_call(tool_name: str, params: Dict[str, Any]) -> Any:
    workspace_id = UUID(params["workspace_id"])

    if tool_name == "search_drive":
        return await _search_drive(
            query=params["query"],
            top_k=params.get("top_k", 5),
            workspace_id=workspace_id,
        )
    elif tool_name == "get_document":
        return await _get_document(params["file_id"], workspace_id)
    elif tool_name == "list_files":
        return await _list_files(params.get("folder_path", ""), workspace_id)
    elif tool_name == "add_note":
        return await _add_note(params["content"], params["target_doc_id"], workspace_id)
    elif tool_name == "classify_content":
        return await _classify_content(params["content"], workspace_id)
    elif tool_name == "get_structure":
        return await _get_structure(workspace_id)
    elif tool_name == "reindex_file":
        return await _reindex_file(params["file_id"], workspace_id)
    else:
        return {"error": f"Unknown tool: {tool_name}"}


async def _search_drive(query: str, top_k: int, workspace_id: UUID) -> dict:
    embedding = await embedding_service.embed_query(query)
    async with AsyncSessionLocal() as db:
        results = await search_service.vector_search(db, embedding, workspace_id, top_k=top_k)
    return {
        "results": [
            {
                "file_name": r.file_name,
                "drive_file_id": r.drive_file_id,
                "folder_path": r.folder_path,
                "snippet": r.content[:500],
                "similarity": r.similarity,
            }
            for r in results
        ]
    }


async def _get_document(file_id: str, workspace_id: UUID) -> dict:
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(DriveFile).where(
                DriveFile.drive_file_id == file_id,
                DriveFile.workspace_id == workspace_id,
                DriveFile.privacy_excluded == False,
            )
        )
        f = result.scalar_one_or_none()
        if not f:
            return {"error": "File not found or excluded"}

        chunks_result = await db.execute(
            select(Chunk).where(Chunk.file_id == f.id).order_by(Chunk.chunk_index)
        )
        chunks = chunks_result.scalars().all()
        full_text = "\n".join(c.content for c in chunks)
        return {"file_name": f.name, "folder_path": f.folder_path, "content": full_text}


async def _list_files(folder_path: str, workspace_id: UUID) -> dict:
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(DriveFile).where(
                DriveFile.workspace_id == workspace_id,
                DriveFile.folder_path.ilike(f"%{folder_path}%"),
            )
        )
        files = result.scalars().all()
        return {
            "files": [
                {"name": f.name, "drive_file_id": f.drive_file_id, "folder_path": f.folder_path}
                for f in files
            ]
        }


async def _add_note(content: str, target_doc_id: str, workspace_id: UUID) -> dict:
    from app.models.workspace import User
    async with AsyncSessionLocal() as db:
        # Get workspace owner's tokens
        result = await db.execute(
            select(User).where(
                User.workspace_id == workspace_id,
                User.role == "admin",
            )
        )
        admin = result.scalar_one_or_none()
        if not admin or not admin.google_access_token:
            return {"error": "No admin Google credentials found"}

        from app.services import drive_service
        await drive_service.append_to_doc(
            doc_id=target_doc_id,
            text=content,
            access_token=admin.google_access_token,
            refresh_token=admin.google_refresh_token,
        )
    return {"ok": True}


async def _classify_content(content: str, workspace_id: UUID) -> dict:
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(FolderTemplate).where(FolderTemplate.workspace_id == workspace_id)
        )
        tmpl = result.scalar_one_or_none()
    return await classify_service.classify_content(content, tmpl.template_json if tmpl else None)


async def _get_structure(workspace_id: UUID) -> dict:
    import json
    from app.core.config import settings
    import redis.asyncio as aioredis

    redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    tree_json = await redis.get(f"drive_tree:{workspace_id}")
    await redis.aclose()
    if tree_json:
        return {"tree": json.loads(tree_json)}
    return {"tree": None, "message": "Drive tree not yet synced. Run indexation first."}


async def _reindex_file(file_id: str, workspace_id: UUID) -> dict:
    # Trigger re-indexation for a single file by marking it for re-index
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(DriveFile).where(
                DriveFile.drive_file_id == file_id,
                DriveFile.workspace_id == workspace_id,
            )
        )
        f = result.scalar_one_or_none()
        if not f:
            return {"error": "File not found"}
        f.indexed_at = None
        await db.commit()
    return {"ok": True, "message": "File marked for reindexation"}
