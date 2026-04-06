from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


Provider = Literal["google-drive", "one-drive"]


class AuthStartResponse(BaseModel):
    provider: Provider
    connectionId: str = Field(description="Se usa como `state` OAuth2.")
    authUrl: str
    redirectUri: str
    scopes: list[str]


class AuthCallbackResponse(BaseModel):
    provider: Provider
    connectionId: str
    connected: bool

