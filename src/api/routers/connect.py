from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Request

from ..connectors.oauth import oauth_manager
from ..core.config import settings
from ..schemas.connect import ConnectAuthUrlResponse, ConnectCallbackResponse, ConnectStatusResponse, Provider


router = APIRouter()


def parse_scopes(scopes_param: str | None) -> list[str]:
    if not scopes_param:
        return settings.google_scopes
    # Permite pasar scopes como `a,b,c` en querystring.
    parts = [p.strip() for p in scopes_param.split(",") if p.strip()]
    return parts or settings.google_scopes


@router.get("/connect/{provider}", response_model=ConnectAuthUrlResponse)
async def connect_start(provider: Provider, request: Request, scopes: str | None = None) -> ConnectAuthUrlResponse:
    scopes_list = parse_scopes(scopes)
    connection_id, auth_url, cfg = oauth_manager.start(provider, scopes=scopes_list)

    return ConnectAuthUrlResponse(
        provider=provider,
        connectionId=connection_id,
        authUrl=auth_url,
        redirectUri=cfg.redirect_uri,
        scopes=scopes_list,
    )


@router.get("/connect/{provider}/callback", response_model=ConnectCallbackResponse)
async def connect_callback(
    provider: Provider,
    request: Request,
    code: str | None = None,
    state: str | None = None,
) -> ConnectCallbackResponse:
    if not code or not state:
        raise HTTPException(status_code=400, detail="Faltan parámetros OAuth2 `code` y/o `state`.")

    oauth_manager.handle_callback(
        provider=provider,
        connection_id=state,
        authorization_response_url=str(request.url),
    )

    return ConnectCallbackResponse(provider=provider, connectionId=state, status="connected")


@router.get("/connect/{provider}/status", response_model=ConnectStatusResponse)
async def connect_status(provider: Provider, connectionId: str) -> ConnectStatusResponse:
    connected = oauth_manager.status(provider, connectionId)
    return ConnectStatusResponse(provider=provider, connectionId=connectionId, connected=connected)

