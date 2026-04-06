from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass
from typing import Any

import httpx
import msal
from fastapi import HTTPException

from ..core.config import settings

from .base import BaseCloudConnector
from .path_utils import file_path_matches_folder_prefixes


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


onedrive_credential_store = InMemoryCredentialStore()

GRAPH_BASE = "https://graph.microsoft.com/v1.0"


class OneDriveConnector(BaseCloudConnector):
    provider = "one-drive"

    def _require_env(self) -> None:
        if not settings.microsoft_client_id or not settings.microsoft_client_secret or not settings.microsoft_tenant_id:
            raise HTTPException(
                status_code=500,
                detail="Faltan MICROSOFT_CLIENT_ID / MICROSOFT_CLIENT_SECRET / MICROSOFT_TENANT_ID.",
            )

    def _msal_app(self) -> msal.ConfidentialClientApplication:
        self._require_env()
        authority = f"https://login.microsoftonline.com/{settings.microsoft_tenant_id}"
        return msal.ConfidentialClientApplication(
            client_id=settings.microsoft_client_id,
            client_credential=settings.microsoft_client_secret,
            authority=authority,
        )

    def build_auth_url(self, *, connection_id: str, redirect_uri: str, scopes: list[str]) -> str:
        app = self._msal_app()
        return app.get_authorization_request_url(
            scopes=scopes,
            state=connection_id,
            redirect_uri=redirect_uri,
            prompt="consent",
        )

    def handle_oauth_callback(
        self, *, code: str, redirect_uri: str, scopes: list[str]
    ) -> dict[str, Any]:
        app = self._msal_app()
        result = app.acquire_token_by_authorization_code(code, scopes=scopes, redirect_uri=redirect_uri)
        if "access_token" not in result:
            raise HTTPException(
                status_code=400,
                detail=result.get("error_description") or result.get("error") or "Error al obtener token de Microsoft.",
            )
        return result

    def _token_dict(self, token_json: dict[str, Any]) -> dict[str, Any]:
        return token_json

    def _auth_header(self, token_json: dict[str, Any]) -> dict[str, str]:
        access = token_json.get("access_token")
        if not access:
            raise HTTPException(status_code=401, detail="Token OneDrive inválido (sin access_token).")
        return {"Authorization": f"Bearer {access}"}

    def _graph_item_path(self, item: dict[str, Any]) -> str:
        """
        Ruta lógica para metadata filtering (prefijos de carpeta).
        Graph devuelve `parentReference.path` tipo `/drive/root:/Carpeta` y `name` del ítem.
        """
        name = item.get("name") or "unknown"
        pr = item.get("parentReference") or {}
        parent_path = (pr.get("path") or "").strip()
        if not parent_path:
            return "/" + name
        # Raíz: `/drive/root:` + `archivo.txt` -> `/drive/root:/archivo.txt`
        if parent_path.endswith(":"):
            return f"{parent_path}{name}"
        return f"{parent_path}/{name}"

    def _list_children(self, client: httpx.Client, headers: dict[str, str], item_id: str) -> list[dict[str, Any]]:
        url = f"{GRAPH_BASE}/me/drive/items/{item_id}/children"
        out: list[dict[str, Any]] = []
        while url:
            r = client.get(url, headers=headers)
            if r.status_code >= 400:
                raise HTTPException(status_code=r.status_code, detail=r.text)
            data = r.json()
            out.extend(data.get("value", []))
            url = data.get("@odata.nextLink")
        return out

    def _walk_drive_dfs(
        self,
        client: httpx.Client,
        headers: dict[str, str],
        *,
        root_id: str,
        files_out: list[dict[str, Any]],
    ) -> None:
        for item in self._list_children(client, headers, root_id):
            if "folder" in item:
                self._walk_drive_dfs(client, headers, root_id=item["id"], files_out=files_out)
            elif "file" in item:
                # Misma clave que Google para metadata / RAG filtering.
                item["drivePath"] = self._graph_item_path(item)
                files_out.append(item)

    def _doc_type_from_name(self, name: str) -> str:
        lower = name.lower()
        if lower.endswith(".pdf"):
            return "pdf"
        if lower.endswith(".docx"):
            return "docx"
        if lower.endswith(".txt"):
            return "txt"
        return "other"

    async def list_files(
        self,
        *,
        token_json: dict[str, Any],
        folder_prefixes: list[str],
        file_types: list[str],
    ) -> list[dict[str, Any]]:
        headers = self._auth_header(token_json)
        files_out: list[dict[str, Any]] = []

        with httpx.Client(timeout=120.0) as client:
            # Raíz del OneDrive del usuario
            r = client.get(f"{GRAPH_BASE}/me/drive/root", headers=headers)
            if r.status_code >= 400:
                raise HTTPException(status_code=r.status_code, detail=r.text)
            root = r.json()
            root_id = root.get("id")
            if not root_id:
                raise HTTPException(status_code=500, detail="No se pudo obtener id de la raíz de OneDrive.")

            self._walk_drive_dfs(client, headers, root_id=root_id, files_out=files_out)

        filtered: list[dict[str, Any]] = []
        for f in files_out:
            path = f.get("drivePath") or ""
            if not file_path_matches_folder_prefixes(path, folder_prefixes):
                continue
            name = f.get("name") or ""
            doc_type = self._doc_type_from_name(name)
            if file_types and doc_type not in file_types:
                continue
            f["webUrl"] = f.get("webUrl")
            f["id"] = f.get("id")
            filtered.append(f)

        return filtered

    async def download_file_bytes(self, *, token_json: dict[str, Any], file_id: str) -> bytes:
        headers = self._auth_header(token_json)
        url = f"{GRAPH_BASE}/me/drive/items/{file_id}/content"
        with httpx.Client(timeout=120.0, follow_redirects=True) as client:
            r = client.get(url, headers=headers)
            if r.status_code >= 400:
                raise HTTPException(status_code=r.status_code, detail=r.text)
            return r.content


onedrive_connector = OneDriveConnector()
