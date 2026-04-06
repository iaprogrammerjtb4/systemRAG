from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi.middleware import SlowAPIMiddleware
from slowapi.errors import RateLimitExceeded

from .api.routes.auth_google import router as auth_google_router
from .api.routes.auth_microsoft import router as auth_microsoft_router
from .api.routes.ingest_cloud import router as ingest_router
from .api.routes.chat import router as chat_router
from .core.config import settings
from .core.rate_limit import limiter
from .rag.engine import RAGEngine
from .vectorstore.chroma_store import ChromaVectorStore


def create_app() -> FastAPI:
    app = FastAPI(title="systemRAG - Backend", version="0.1.0")

    # CORS para consumo desde Next.js local.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.backend_cors_origins],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Rate limiting
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(_: Request, __: RateLimitExceeded):
        return {"detail": "Rate limit excedido. Intenta de nuevo más tarde."}

    # Routers
    app.include_router(auth_google_router)
    app.include_router(auth_microsoft_router)
    app.include_router(ingest_router)
    app.include_router(chat_router)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    # Inicialización del motor RAG
    if settings.openai_api_key:
        vector_store = ChromaVectorStore(persist_dir=settings.chroma_persist_dir)
        rag_engine = RAGEngine(
            vector_store=vector_store,
            openai_api_key=settings.openai_api_key,
            embedding_model=settings.embedding_model,
        )
        app.state.rag_engine = rag_engine
    else:
        # Permite levantar el server para probar ingesta/conectores sin LLM.
        app.state.rag_engine = None

    return app


app = create_app()

