from __future__ import annotations

import time
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from ...connectors.google_drive import credential_store, google_drive_connector
from ...core.config import settings
from ...schemas.auth import AuthCallbackResponse, AuthStartResponse
from ...utils.oauth_state_store import PendingOAuthState, oauth_state_store


router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/google", response_model=AuthStartResponse)
async def auth_google_start(scopes: str | None = None) -> AuthStartResponse:
    """
    Inicia el flujo OAuth2 para Google Drive.
    Responde con `authUrl` para que el frontend redirija el navegador.
    """

    scopes_list = settings.google_scopes if not scopes else [s.strip() for s in scopes.split(",") if s.strip()]
    connection_id = str(uuid.uuid4())
    redirect_uri = settings.resolved_google_redirect_uri

    state = connection_id
    pending = PendingOAuthState(
        provider="google-drive",
        scopes=scopes_list,
        redirect_uri=redirect_uri,
        created_at=time.time(),
    )
    oauth_state_store.put(state, pending)

    auth_url = google_drive_connector.build_auth_url(
        connection_id=connection_id,
        redirect_uri=redirect_uri,
        scopes=scopes_list,
    )

    return AuthStartResponse(
        provider="google-drive",
        connectionId=connection_id,
        authUrl=auth_url,
        redirectUri=redirect_uri,
        scopes=scopes_list,
    )


@router.get("/google/callback", response_model=AuthCallbackResponse)
async def auth_google_callback(request: Request) -> AuthCallbackResponse:
    """
    Callback OAuth2 de Google Drive.
    Recibe query params `code` y `state` y guarda token en memoria (prototipo).
    """

    params = request.query_params
    code = params.get("code")
    state = params.get("state")
    if not code or not state:
        raise HTTPException(status_code=400, detail="Faltan parámetros OAuth2 `code` y/o `state`.")

    pending = oauth_state_store.pop(state)
    if pending is None or pending.is_expired(time.time()):
        raise HTTPException(status_code=400, detail="Estado OAuth2 inválido o expirado.")

    authorization_response_url = str(request.url)
    token_json: dict[str, Any] = google_drive_connector.handle_oauth_callback(
        authorization_response_url=authorization_response_url,
        redirect_uri=pending.redirect_uri,
        scopes=pending.scopes,
    )

    credential_store.set(state, token_json=token_json, scopes=pending.scopes)

    return AuthCallbackResponse(provider="google-drive", connectionId=state, connected=True)

