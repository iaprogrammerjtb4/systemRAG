from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ThoughtTrace(BaseModel):
    stage: str = Field(description="Fase interna en la orquestación (para 'traceability').")
    details: dict[str, Any] = Field(default_factory=dict)


class SourceCitation(BaseModel):
    provider: str
    connectionId: str
    fileId: str
    fileName: str
    drivePath: str | None = None
    fragment: str
    # URL/link al archivo en la nube si aplica
    sourceUrl: str | None = None
    # Opcional para debug ranking
    score: float | None = None


class ChatCompletionsRequest(BaseModel):
    model: str = Field(default="gpt-4o", description="Modelo LLM a utilizar.")
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    topP: float = Field(default=1.0, ge=0.0, le=1.0)
    maxTokens: int = Field(default=800, ge=1, le=4000)

    query: str

    provider: Literal["google-drive", "one-drive"] = "google-drive"
    connectionId: str | None = None

    folderPrefixes: list[str] = Field(default_factory=list)

    stream: bool = True


class ChatCompletionsNonStreamResponse(BaseModel):
    model: str
    answer: str
    thoughtTraces: list[ThoughtTrace] = Field(default_factory=list)
    sources: list[SourceCitation] = Field(default_factory=list)

