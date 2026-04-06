from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


Provider = Literal["google-drive"]


class ConnectAuthUrlResponse(BaseModel):
    provider: Provider
    connectionId: str = Field(description="Identificador del vínculo (usado como `state` OAuth2).")
    authUrl: str = Field(description="URL para redirigir el navegador al proveedor OAuth2.")
    redirectUri: str
    scopes: list[str]


class ConnectCallbackResponse(BaseModel):
    provider: Provider
    connectionId: str
    status: Literal["connected"]


class ConnectStatusResponse(BaseModel):
    provider: Provider
    connectionId: str
    connected: bool

