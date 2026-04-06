from __future__ import annotations

import json
import threading
import uuid
from dataclasses import dataclass

from fastapi import HTTPException
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials

from ..core.config import settings


@dataclass(frozen=True)
class ProviderConfig:
    provider: str
    scopes: list[str]
    redirect_uri: str


class InMemoryTokenStore:
    """
    Almacenamiento en memoria (para prototipo).
    En producción deberías persistir tokens en un datastore cifrado por usuario/proyecto.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        # key: (provider, connection_id)
        self._tokens: dict[tuple[str, str], dict[str, object]] = {}

    def set(self, provider: str, connection_id: str, *, token_json: str, scopes: list[str]) -> None:
        with self._lock:
            self._tokens[(provider, connection_id)] = {"token_json": token_json, "scopes": scopes}

    def get(self, provider: str, connection_id: str) -> dict[str, object] | None:
        with self._lock:
            return self._tokens.get((provider, connection_id))

    def connected(self, provider: str, connection_id: str) -> bool:
        return self.get(provider, connection_id) is not None


class GoogleDriveOAuthConnector:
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

    def authorization_url(self, *, connection_id: str, redirect_uri: str, scopes: list[str]) -> str:
        flow = self.build_flow(redirect_uri=redirect_uri, scopes=scopes)

        # `access_type=offline` intenta conseguir refresh_token para sincronización posterior.
        # `state` se usa como id de conexión (connection_id).
        auth_url, _ = flow.authorization_url(
            prompt="consent",
            access_type="offline",
            include_granted_scopes="true",
            state=connection_id,
        )
        return auth_url

    def exchange_code_for_token(self, *, authorization_response_url: str, redirect_uri: str, scopes: list[str]) -> str:
        flow = self.build_flow(redirect_uri=redirect_uri, scopes=scopes)

        # `authorization_response_url` contiene el query con `code` y `state`.
        flow.fetch_token(authorization_response=authorization_response_url)
        credentials = flow.credentials

        # Token JSON incluye refresh_token si Google lo otorgó.
        return credentials.to_json()

    def credentials_from_token_json(self, token_json: str, *, scopes: list[str]) -> Credentials:
        info = json.loads(token_json)
        return Credentials.from_authorized_user_info(info, scopes=scopes)


class OAuthManager:
    """
    OAuth2 centralizado para múltiples proveedores.
    Por ahora implementa Google Drive.
    """

    def __init__(self) -> None:
        self._store = InMemoryTokenStore()
        self._google = GoogleDriveOAuthConnector()
        # state/connection_id -> scopes esperadas para reconstruir flujo en callback
        self._pending_scopes: dict[str, ProviderConfig] = {}
        self._lock = threading.Lock()

    def start(self, provider: str, *, scopes: list[str], connection_id: str | None = None) -> tuple[str, str, ProviderConfig]:
        if provider != self._google.provider:
            raise HTTPException(status_code=400, detail=f"Proveedor no soportado: {provider}")

        connection_id = connection_id or str(uuid.uuid4())
        redirect_uri = settings.google_redirect_uri_resolved
        cfg = ProviderConfig(provider=self._google.provider, scopes=scopes, redirect_uri=redirect_uri)

        auth_url = self._google.authorization_url(connection_id=connection_id, redirect_uri=redirect_uri, scopes=scopes)
        with self._lock:
            self._pending_scopes[connection_id] = cfg
        return connection_id, auth_url, cfg

    def handle_callback(
        self,
        *,
        provider: str,
        connection_id: str,
        authorization_response_url: str,
    ) -> None:
        if provider != self._google.provider:
            raise HTTPException(status_code=400, detail=f"Proveedor no soportado: {provider}")

        with self._lock:
            cfg = self._pending_scopes.pop(connection_id, None)

        # Si no tenemos scopes previas, usamos defaults (evita caer duro por falta de estado).
        scopes = cfg.scopes if cfg else settings.google_scopes
        redirect_uri = cfg.redirect_uri if cfg else settings.google_redirect_uri_resolved

        token_json = self._google.exchange_code_for_token(
            authorization_response_url=authorization_response_url,
            redirect_uri=redirect_uri,
            scopes=scopes,
        )
        self._store.set(provider, connection_id, token_json=token_json, scopes=scopes)

    def status(self, provider: str, connection_id: str) -> bool:
        if provider != self._google.provider:
            return False
        return self._store.connected(provider, connection_id)


oauth_manager = OAuthManager()

