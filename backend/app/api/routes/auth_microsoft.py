from __future__ import annotations

import time
import uuid

from fastapi import APIRouter, HTTPException, Request

from ...connectors.onedrive import onedrive_connector, onedrive_credential_store
from ...core.config import settings
from ...schemas.auth import AuthCallbackResponse, AuthStartResponse
from ...utils.oauth_state_store import PendingOAuthState, oauth_state_store


router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/microsoft", response_model=AuthStartResponse)
async def auth_microsoft_start(scopes: str | None = None) -> AuthStartResponse:
    """
    Inicia OAuth2 para Microsoft Graph (OneDrive / archivos).
    """
    scopes_list = settings.microsoft_scopes if not scopes else [s.strip() for s in scopes.split(",") if s.strip()]
    connection_id = str(uuid.uuid4())
    redirect_uri = settings.resolved_microsoft_redirect_uri

    oauth_state_store.put(
        connection_id,
        PendingOAuthState(
            provider="one-drive",
            scopes=scopes_list,
            redirect_uri=redirect_uri,
            created_at=time.time(),
        ),
    )

    auth_url = onedrive_connector.build_auth_url(
        connection_id=connection_id,
        redirect_uri=redirect_uri,
        scopes=scopes_list,
    )

    return AuthStartResponse(
        provider="one-drive",
        connectionId=connection_id,
        authUrl=auth_url,
        redirectUri=redirect_uri,
        scopes=scopes_list,
    )


@router.get("/microsoft/callback", response_model=AuthCallbackResponse)
async def auth_microsoft_callback(request: Request) -> AuthCallbackResponse:
    params = request.query_params
    code = params.get("code")
    state = params.get("state")
    if not code or not state:
        raise HTTPException(status_code=400, detail="Faltan parámetros OAuth2 `code` y/o `state`.")

    pending = oauth_state_store.pop(state)
    if pending is None or pending.is_expired(time.time()):
        raise HTTPException(status_code=400, detail="Estado OAuth2 inválido o expirado.")

    token_json = onedrive_connector.handle_oauth_callback(
        code=code,
        redirect_uri=pending.redirect_uri,
        scopes=pending.scopes,
    )

    onedrive_credential_store.set(state, token_json=token_json, scopes=pending.scopes)

    return AuthCallbackResponse(provider="one-drive", connectionId=state, connected=True)
