from __future__ import annotations

import asyncio
import json
import logging
from typing import AsyncIterator

import openai
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from ...core.config import settings
from ...rag.engine import RAGEngine
from ...schemas.chat import ChatCompletionsNonStreamResponse, ChatCompletionsRequest

logger = logging.getLogger(__name__)


router = APIRouter(tags=["chat"])


def get_engine(request: Request) -> RAGEngine:
    engine = getattr(request.app.state, "rag_engine", None)
    if engine is None:
        raise HTTPException(status_code=500, detail="RAG engine no inicializado.")
    return engine

@router.post("/chat/completions")
async def chat_completions(payload: ChatCompletionsRequest, request: Request):
    """
    Endpoint "OpenAI-like" para el dashboard.
    - Si `stream=true`: devuelve SSE con tokens + evento final de `sources`/`thoughtTraces`.
    - Si `stream=false`: JSON con answer + fuentes.
    """
    engine = get_engine(request)

    try:
        retrieved = engine.hybrid_retrieve(
            query=payload.query,
            top_k=8,
            folder_prefixes=payload.folderPrefixes,
        )

        generation = engine.generate_answer(
            model=payload.model,
            query=payload.query,
            retrieved=retrieved,
            temperature=payload.temperature,
            top_p=payload.topP,
            max_tokens=payload.maxTokens,
        )
    except openai.AuthenticationError:
        raise HTTPException(
            status_code=401,
            detail="OpenAI rechazó la API key. Revisa OPENAI_API_KEY en el `.env` de la raíz del repo (no uses el valor de ejemplo).",
        )
    except openai.PermissionDeniedError:
        raise HTTPException(
            status_code=403,
            detail="OpenAI denegó el acceso (permisos o proyecto). Comprueba la key y el uso de la API.",
        )
    except openai.RateLimitError:
        raise HTTPException(status_code=429, detail="Cuota/Rate limit del proveedor excedida. Reintenta más tarde.")
    except (openai.APIConnectionError, openai.APITimeoutError):
        raise HTTPException(
            status_code=503,
            detail="No se pudo conectar con OpenAI (red, firewall o caída del servicio).",
        )
    except openai.BadRequestError as e:
        # Manejo de límites de tokens (y otros 400 comunes).
        msg = str(e).lower()
        if "maximum context" in msg or "context length" in msg or "tokens" in msg:
            raise HTTPException(status_code=400, detail="Límite de tokens excedido. Ajusta `maxTokens` o el tamaño de contexto.")
        raise HTTPException(status_code=400, detail="Solicitud inválida para el proveedor LLM.")
    except Exception as e:
        logger.exception("chat_completions falló")
        detail = "Error interno al generar respuesta."
        if settings.env == "dev":
            detail = f"{detail} [{type(e).__name__}] {e}"
        raise HTTPException(status_code=500, detail=detail)

    answer = generation.get("answer") or ""
    thought_traces = generation.get("thoughtTraces") or []
    sources = generation.get("sources") or []

    if not payload.stream:
        return ChatCompletionsNonStreamResponse(
            model=payload.model,
            answer=answer,
            thoughtTraces=thought_traces,
            sources=sources,
        )

    # SSE streaming
    async def sse() -> AsyncIterator[bytes]:
        # tokens
        parts = answer.split(" ")
        for idx, p in enumerate(parts):
            suffix = " " if idx < len(parts) - 1 else ""
            event = {"type": "token", "text": p + suffix}
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode("utf-8")
            await asyncio.sleep(0)

        final = {
            "type": "final",
            "thoughtTraces": thought_traces,
            "sources": sources,
        }
        yield f"data: {json.dumps(final, ensure_ascii=False)}\n\n".encode("utf-8")
        yield b"data: [DONE]\n\n"

    return StreamingResponse(sse(), media_type="text/event-stream")

