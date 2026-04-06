from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> parents[2] = backend/, parents[3] = raíz del monorepo
_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    # Carga primero el .env de la raíz del repo y luego backend/.env (si existe).
    model_config = SettingsConfigDict(
        env_file=(str(_REPO_ROOT / ".env"), str(_BACKEND_ROOT / ".env")),
        extra="ignore",
    )

    env: Literal["dev", "prod"] = Field(default="dev", alias="ENV")

    # CORS
    backend_cors_origins: str = Field(default="*", alias="BACKEND_CORS_ORIGINS")

    # Base URL usada para construir redirect URIs
    systemrag_base_url: str = Field(default="http://localhost:8000", alias="SYSTEMRAG_BASE_URL")

    # LLM / embeddings
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    embedding_model: str = Field(default="text-embedding-3-small", alias="EMBEDDING_MODEL")

    @field_validator("openai_api_key", mode="before")
    @classmethod
    def normalize_openai_api_key(cls, v: object) -> str | None:
        """Quita espacios, comillas y BOM (común al pegar desde .env en Windows)."""
        if v is None:
            return None
        if not isinstance(v, str):
            return str(v).strip() or None
        s = v.strip().strip("\ufeff").strip()
        if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
            s = s[1:-1].strip()
        return s or None

    # Chroma local persistencia
    chroma_persist_dir: str = Field(default="chroma_data", alias="CHROMA_PERSIST_DIR")

    # OAuth Google Drive (conector a la nube de datos)
    google_client_id: str | None = Field(default=None, alias="GOOGLE_CLIENT_ID")
    google_client_secret: str | None = Field(default=None, alias="GOOGLE_CLIENT_SECRET")
    # str en .env: un scope, varios separados por coma, o JSON array (pydantic-settings no parsea list desde .env bien).
    google_scopes_env: str = Field(
        default="https://www.googleapis.com/auth/drive.readonly",
        alias="GOOGLE_SCOPES",
    )
    google_redirect_uri: str | None = Field(default=None, alias="GOOGLE_REDIRECT_URI")

    # OAuth Microsoft Graph (OneDrive / Files)
    microsoft_tenant_id: str | None = Field(default=None, alias="MICROSOFT_TENANT_ID")
    microsoft_client_id: str | None = Field(default=None, alias="MICROSOFT_CLIENT_ID")
    microsoft_client_secret: str | None = Field(default=None, alias="MICROSOFT_CLIENT_SECRET")
    microsoft_redirect_uri: str | None = Field(default=None, alias="MICROSOFT_REDIRECT_URI")
    microsoft_scopes_env: str = Field(
        default="https://graph.microsoft.com/Files.Read.All",
        alias="MICROSOFT_SCOPES",
    )

    @staticmethod
    def _parse_scope_list(value: Any) -> list[str]:
        """
        Acepta en .env:
        - un solo scope: https://...
        - varios separados por coma
        - JSON array: ["https://a","https://b"]
        """
        if value is None:
            return []
        if isinstance(value, list):
            return [str(x).strip() for x in value if str(x).strip()]
        if not isinstance(value, str):
            return []
        s = value.strip()
        if not s:
            return []
        if s.startswith("["):
            return [str(x).strip() for x in json.loads(s) if str(x).strip()]
        return [p.strip() for p in s.split(",") if p.strip()]

    @property
    def google_scopes(self) -> list[str]:
        return Settings._parse_scope_list(self.google_scopes_env)

    @property
    def microsoft_scopes(self) -> list[str]:
        return Settings._parse_scope_list(self.microsoft_scopes_env)

    @property
    def resolved_google_redirect_uri(self) -> str:
        if self.google_redirect_uri:
            return self.google_redirect_uri
        # Default para este endpoint.
        return self.systemrag_base_url.rstrip("/") + "/auth/google/callback"

    @property
    def resolved_microsoft_redirect_uri(self) -> str:
        if self.microsoft_redirect_uri:
            return self.microsoft_redirect_uri
        return self.systemrag_base_url.rstrip("/") + "/auth/microsoft/callback"


settings = Settings()

