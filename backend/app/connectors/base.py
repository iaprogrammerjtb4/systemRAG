from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseCloudConnector(ABC):
    provider: str

    @abstractmethod
    def build_auth_url(self, *, connection_id: str, redirect_uri: str, scopes: list[str]) -> str:
        raise NotImplementedError

    @abstractmethod
    def handle_oauth_callback(
        self, *, authorization_response_url: str, redirect_uri: str, scopes: list[str]
    ) -> dict[str, Any]:
        """
        Intercambia `code` por token. Retorna token JSON.
        """
        raise NotImplementedError

    @abstractmethod
    async def list_files(self, *, token_json: dict[str, Any], folder_prefixes: list[str], file_types: list[str]) -> list[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    async def download_file_bytes(self, *, token_json: dict[str, Any], file_id: str) -> bytes:
        """
        Descarga y retorna bytes en memoria para evitar saturar almacenamiento local.
        """
        raise NotImplementedError

