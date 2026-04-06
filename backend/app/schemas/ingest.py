from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Provider = Literal["google-drive", "one-drive"]
DocType = Literal["pdf", "docx", "txt", "other"]


class CloudIngestRequest(BaseModel):
    provider: Provider
    connectionId: str = Field(description="Identificador de conexión (estado OAuth) almacenado por el backend.")

    # Filtros de metadata para que el usuario elija qué carpetas/archivos consultar.
    # Ejemplo: ["folderA/", "folderB/sub/"]
    folderPrefixes: list[str] = Field(default_factory=list)
    fileTypes: list[DocType] = Field(default_factory=list)

    # Si es true, asume que el conector detectó cambios (o usará webhook en futuro).
    sync: bool = False


class CloudIngestResponse(BaseModel):
    provider: Provider
    connectionId: str
    indexedDocumentCount: int
    skippedDocumentCount: int = 0

