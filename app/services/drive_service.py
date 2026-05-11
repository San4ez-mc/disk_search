from typing import List, Dict, Any
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload
import io


SCOPES = [
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/documents",
]


def _build_drive_service(access_token: str, refresh_token: str):
    from app.core.config import settings
    creds = Credentials(
        token=access_token,
        refresh_token=refresh_token,
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        token_uri="https://oauth2.googleapis.com/token",
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False)


async def list_files_in_folder(
    folder_id: str,
    access_token: str,
    refresh_token: str,
) -> List[Dict[str, Any]]:
    """List all files recursively in a Drive folder."""
    service = _build_drive_service(access_token, refresh_token)
    results = []

    def _list_recursive(parent_id: str, path: str):
        query = f"'{parent_id}' in parents and trashed=false"
        page_token = None
        while True:
            resp = service.files().list(
                q=query,
                fields="nextPageToken, files(id, name, mimeType, modifiedTime)",
                pageToken=page_token,
            ).execute()
            for f in resp.get("files", []):
                f["folder_path"] = path
                results.append(f)
                if f["mimeType"] == "application/vnd.google-apps.folder":
                    _list_recursive(f["id"], f"{path}/{f['name']}")
            page_token = resp.get("nextPageToken")
            if not page_token:
                break

    _list_recursive(folder_id, "")
    return results


async def export_doc_text(
    file_id: str,
    mime_type: str,
    access_token: str,
    refresh_token: str,
) -> str:
    """Export a Google Doc or Sheet as plain text."""
    service = _build_drive_service(access_token, refresh_token)

    if mime_type == "application/vnd.google-apps.document":
        content = service.files().export(fileId=file_id, mimeType="text/plain").execute()
        return content.decode("utf-8") if isinstance(content, bytes) else content

    if mime_type == "application/vnd.google-apps.spreadsheet":
        content = service.files().export(fileId=file_id, mimeType="text/csv").execute()
        return content.decode("utf-8") if isinstance(content, bytes) else content

    # Binary files: download
    content = service.files().get_media(fileId=file_id).execute()
    return content.decode("utf-8", errors="replace") if isinstance(content, bytes) else str(content)


async def append_to_doc(
    doc_id: str,
    text: str,
    access_token: str,
    refresh_token: str,
) -> None:
    """Append text to a Google Doc."""
    from app.core.config import settings
    creds = Credentials(
        token=access_token,
        refresh_token=refresh_token,
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        token_uri="https://oauth2.googleapis.com/token",
    )
    docs_service = build("docs", "v1", credentials=creds, cache_discovery=False)
    doc = docs_service.documents().get(documentId=doc_id).execute()
    end_index = doc["body"]["content"][-1]["endIndex"] - 1

    requests = [
        {"insertText": {"location": {"index": end_index}, "text": f"\n\n{text}"}}
    ]
    docs_service.documents().batchUpdate(
        documentId=doc_id, body={"requests": requests}
    ).execute()


async def upload_file(
    folder_id: str,
    filename: str,
    content: bytes,
    mime_type: str,
    access_token: str,
    refresh_token: str,
) -> str:
    """Upload a file to a Drive folder. Returns the new file ID."""
    service = _build_drive_service(access_token, refresh_token)
    file_metadata = {"name": filename, "parents": [folder_id]}
    media = MediaIoBaseUpload(io.BytesIO(content), mimetype=mime_type)
    file = service.files().create(
        body=file_metadata, media_body=media, fields="id"
    ).execute()
    return file["id"]
