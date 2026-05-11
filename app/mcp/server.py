"""
MCP Server — реєстрація та опис інструментів.
Транспорт: SSE (Server-Sent Events).
Endpoint: GET /mcp/sse  (реалізований у controllers/mcp.py)
"""

from typing import Any, Dict, List

# Повний маніфест MCP-інструментів (відповідає MCP spec)
MCP_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "search_drive",
        "description": "Семантичний пошук по документах Google Drive за змістом",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Пошуковий запит природною мовою",
                },
                "top_k": {
                    "type": "integer",
                    "description": "Кількість результатів (за замовчуванням 5)",
                    "default": 5,
                },
                "workspace_id": {
                    "type": "string",
                    "description": "UUID workspace",
                },
            },
            "required": ["query", "workspace_id"],
        },
    },
    {
        "name": "get_document",
        "description": "Отримати повний текст документа за file_id",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_id": {
                    "type": "string",
                    "description": "drive_file_id документа",
                },
                "workspace_id": {
                    "type": "string",
                    "description": "UUID workspace",
                },
            },
            "required": ["file_id", "workspace_id"],
        },
    },
    {
        "name": "list_files",
        "description": "Список файлів у вказаній папці Drive",
        "inputSchema": {
            "type": "object",
            "properties": {
                "folder_path": {
                    "type": "string",
                    "description": "Шлях до папки (наприклад 'Кейси/Email-маркетинг')",
                },
                "workspace_id": {
                    "type": "string",
                    "description": "UUID workspace",
                },
            },
            "required": ["workspace_id"],
        },
    },
    {
        "name": "add_note",
        "description": "Дописати текст до існуючого Google Doc",
        "inputSchema": {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "Текст для додавання",
                },
                "target_doc_id": {
                    "type": "string",
                    "description": "drive_file_id цільового документа",
                },
                "workspace_id": {
                    "type": "string",
                    "description": "UUID workspace",
                },
            },
            "required": ["content", "target_doc_id", "workspace_id"],
        },
    },
    {
        "name": "classify_content",
        "description": "Класифікувати текст за допомогою Claude і запропонувати місце в структурі Drive",
        "inputSchema": {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "Текст для класифікації",
                },
                "workspace_id": {
                    "type": "string",
                    "description": "UUID workspace",
                },
            },
            "required": ["content", "workspace_id"],
        },
    },
    {
        "name": "get_structure",
        "description": "Отримати дерево папок Google Drive (кешується 1 год)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "workspace_id": {
                    "type": "string",
                    "description": "UUID workspace",
                },
            },
            "required": ["workspace_id"],
        },
    },
    {
        "name": "reindex_file",
        "description": "Переіндексувати конкретний файл Drive",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_id": {
                    "type": "string",
                    "description": "drive_file_id файлу",
                },
                "workspace_id": {
                    "type": "string",
                    "description": "UUID workspace",
                },
            },
            "required": ["file_id", "workspace_id"],
        },
    },
]


def get_tools_manifest() -> Dict[str, Any]:
    """Повертає маніфест інструментів у форматі MCP JSON-RPC."""
    return {
        "jsonrpc": "2.0",
        "method": "notifications/tools/list_changed",
        "params": {"tools": MCP_TOOLS},
    }


def get_initialize_response(request_id: Any) -> Dict[str, Any]:
    """Відповідь на initialize-запит MCP клієнта."""
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "result": {
            "protocolVersion": "2024-11-05",
            "capabilities": {
                "tools": {},
            },
            "serverInfo": {
                "name": "drive-ai",
                "version": "1.0.0",
            },
        },
    }


def get_tools_list_response(request_id: Any) -> Dict[str, Any]:
    """Відповідь на tools/list запит."""
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "result": {"tools": MCP_TOOLS},
    }
