from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass
from io import BytesIO
from typing import Any

from fastapi import HTTPException
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google.oauth2.credentials import Credentials as GoogleCredentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

from ..core.config import settings

from .base import BaseCloudConnector
from .path_utils import file_path_matches_folder_prefixes

GOOGLE_FOLDER_MIME = "application/vnd.google-apps.folder"
GOOGLE_DOC = "application/vnd.google-apps.document"
GOOGLE_SHEET = "application/vnd.google-apps.spreadsheet"
GOOGLE_SLIDE = "application/vnd.google-apps.presentation"


@dataclass(frozen=True)
class StoredCredential:
    token_json: str
    scopes: list[str]
    created_at: float


class InMemoryCredentialStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._store: dict[str, StoredCredential] = {}

    def set(self, connection_id: str, *, token_json: str | dict[str, Any], scopes: list[str]) -> None:
        with self._lock:
            token_json_str = token_json if isinstance(token_json, str) else json.dumps(token_json)
            self._store[connection_id] = StoredCredential(
                token_json=token_json_str, scopes=scopes, created_at=time.time()
            )

    def get(self, connection_id: str) -> StoredCredential | None:
        with self._lock:
            return self._store.get(connection_id)

    def connected(self, connection_id: str) -> bool:
        return self.get(connection_id) is not None


credential_store = InMemoryCredentialStore()


class GoogleDriveConnector(BaseCloudConnector):
    provider = "google-drive"

    def _require_env(self) -> None:
        if not settings.google_client_id or not settings.google_client_secret:
            raise HTTPException(
                status_code=500,
                detail="Faltan GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET en el entorno del backend.",
            )

    def build_flow(self, *, redirect_uri: str, scopes: list[str]) -> Flow:
        self._require_env()
        client_config = {
            "web": {
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        }
        return Flow(client_config=client_config, scopes=scopes, redirect_uri=redirect_uri)

    def build_auth_url(self, *, connection_id: str, redirect_uri: str, scopes: list[str]) -> str:
        flow = self.build_flow(redirect_uri=redirect_uri, scopes=scopes)
        auth_url, _ = flow.authorization_url(
            prompt="consent",
            access_type="offline",
            include_granted_scopes="true",
            state=connection_id,
        )
        return auth_url

    def handle_oauth_callback(
        self, *, authorization_response_url: str, redirect_uri: str, scopes: list[str]
    ) -> dict[str, Any]:
        flow = self.build_flow(redirect_uri=redirect_uri, scopes=scopes)
        flow.fetch_token(authorization_response=authorization_response_url)
        credentials = flow.credentials

        if credentials is None:
            raise HTTPException(status_code=400, detail="No se pudo obtener token desde el callback de Google.")

        return json.loads(credentials.to_json())

    def _credentials_from_token_json(self, token_json: str, scopes: list[str]) -> GoogleCredentials:
        info = json.loads(token_json)
        return Credentials.from_authorized_user_info(info, scopes=scopes)

    def _resolve_folder_path(self, service: Any, folder_id: str, cache: dict[str, str]) -> str:
        """
        Resuelve la ruta absoluta lógica de una carpeta recorriendo `parents` hasta `root`.
        Cache por id de carpeta para evitar llamadas repetidas al API.
        """
        if folder_id in cache:
            return cache[folder_id]
        if folder_id == "root":
            cache[folder_id] = ""
            return ""

        meta = service.files().get(fileId=folder_id, fields="id,name,parents").execute()
        name = meta.get("name") or "unknown"
        parents = meta.get("parents") or []

        if not parents or parents[0] == "root":
            path = "/" + name
        else:
            parent_path = self._resolve_folder_path(service, parents[0], cache)
            path = (parent_path + "/" + name).replace("//", "/")

        cache[folder_id] = path
        return path

    def _compute_file_drive_path(self, service: Any, file_meta: dict[str, Any], cache: dict[str, str]) -> str:
        """
        Ruta lógica del archivo: `/Carpeta/sub/archivo.pdf` (sin prefijo "My Drive" explícito).
        """
        name = file_meta.get("name") or "unknown"
        parents = file_meta.get("parents") or []
        if not parents:
            return "/" + name
        parent_id = parents[0]
        if parent_id == "root":
            return "/" + name
        parent_folder_path = self._resolve_folder_path(service, parent_id, cache)
        return (parent_folder_path + "/" + name).replace("//", "/")

    def _doc_type_from_mime(self, mime_type: str | None) -> str:
        if not mime_type:
            return "other"
        if mime_type == "application/pdf":
            return "pdf"
        if mime_type in (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword",
        ):
            return "docx"
        if mime_type.startswith("text/"):
            return "txt"
        if mime_type == GOOGLE_DOC:
            return "docx"
        if mime_type == GOOGLE_SHEET:
            return "other"
        if mime_type == GOOGLE_SLIDE:
            return "other"
        return "other"

    async def list_files(
        self,
        *,
        token_json: dict[str, Any],
        folder_prefixes: list[str],
        file_types: list[str],
    ) -> list[dict[str, Any]]:
        scopes = settings.google_scopes
        creds = self._credentials_from_token_json(json.dumps(token_json), scopes=scopes)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())

        service = build("drive", "v3", credentials=creds, cache_discovery=False)

        q = "trashed = false"
        fields = "files(id,name,mimeType,webViewLink,parents)"
        page_token: str | None = None
        files: list[dict[str, Any]] = []

        while True:
            resp = (
                service.files()
                .list(q=q, fields=fields, pageSize=100, pageToken=page_token)
                .execute()
            )
            files.extend(resp.get("files", []))
            page_token = resp.get("nextPageToken")
            if not page_token:
                break

        path_cache: dict[str, str] = {}
        filtered: list[dict[str, Any]] = []
        for f in files:
            mime_type = f.get("mimeType")
            if mime_type == GOOGLE_FOLDER_MIME:
                continue

            drive_path = self._compute_file_drive_path(service, f, path_cache)
            f["drivePath"] = drive_path

            if not file_path_matches_folder_prefixes(drive_path, folder_prefixes):
                continue

            doc_type = self._doc_type_from_mime(mime_type)
            if file_types and doc_type not in file_types:
                continue

            filtered.append(f)

        return filtered

    def _download_binary_media(self, service: Any, file_id: str) -> bytes:
        request = service.files().get_media(fileId=file_id)
        fh = BytesIO()
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        fh.seek(0)
        return fh.read()

    def _export_google_workspace(self, service: Any, file_id: str, mime_type: str) -> bytes | None:
        """
        Google Workspace no permite `get_media`; hay que exportar a un MIME descargable.
        """
        if mime_type == GOOGLE_DOC:
            export_mime = "text/plain"
        elif mime_type == GOOGLE_SHEET:
            export_mime = "text/csv"
        elif mime_type == GOOGLE_SLIDE:
            export_mime = "text/plain"
        else:
            return None

        request = service.files().export_media(fileId=file_id, mimeType=export_mime)
        fh = BytesIO()
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        fh.seek(0)
        return fh.read()

    async def download_file_bytes(self, *, token_json: dict[str, Any], file_id: str) -> bytes:
        scopes = settings.google_scopes
        creds = self._credentials_from_token_json(json.dumps(token_json), scopes=scopes)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())

        service = build("drive", "v3", credentials=creds, cache_discovery=False)
        meta = service.files().get(fileId=file_id, fields="id,mimeType").execute()
        mime_type = meta.get("mimeType")

        if mime_type and mime_type.startswith("application/vnd.google-apps."):
            exported = self._export_google_workspace(service, file_id, mime_type)
            if exported is not None:
                return exported
            raise HTTPException(
                status_code=400,
                detail=f"Tipo de Google Workspace no soportado para exportación: {mime_type}",
            )

        return self._download_binary_media(service, file_id)


google_drive_connector = GoogleDriveConnector()
