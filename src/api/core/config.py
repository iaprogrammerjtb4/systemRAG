from __future__ import annotations

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Google OAuth2
    # NOTE: Se valida al momento de iniciar el flujo OAuth (para que `import` y tests
    # funcionen aunque no existan variables de entorno todavía).
    google_client_id: str | None = Field(default=None, alias="GOOGLE_CLIENT_ID")
    google_client_secret: str | None = Field(default=None, alias="GOOGLE_CLIENT_SECRET")

    google_scopes: list[str] = Field(
        default_factory=lambda: ["https://www.googleapis.com/auth/drive.readonly"],
        alias="GOOGLE_SCOPES",
    )

    # Base URL usado para construir el redirect URI (si no se provee explícitamente).
    systemrag_base_url: str = Field(default="http://localhost:8000", alias="SYSTEMRAG_BASE_URL")

    # Si se deja vacío, se construye como {base_url}/connect/google-drive/callback
    google_redirect_uri: str | None = Field(default=None, alias="GOOGLE_REDIRECT_URI")

    # Puerto / workers (útil para despliegues; no afecta al OAuth en sí)
    env: Literal["dev", "prod"] = Field(default="dev", alias="ENV")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def google_redirect_uri_resolved(self) -> str:
        if self.google_redirect_uri:
            return self.google_redirect_uri
        return self.systemrag_base_url.rstrip("/") + "/connect/google-drive/callback"


settings = Settings()

