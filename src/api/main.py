from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .routers.connect import router as connect_router


app = FastAPI(title="systemRAG API", version="0.1.0")

# Para dashboard Next.js en desarrollo.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(connect_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


# Placeholders: se completarán cuando implementemos ingest/query RAG.
@app.post("/ingest")
async def ingest_placeholder() -> dict[str, str]:
    raise HTTPException(status_code=501, detail="Endpoint /ingest pendiente (RAG).")


@app.post("/query")
async def query_placeholder() -> dict[str, str]:
    raise HTTPException(status_code=501, detail="Endpoint /query pendiente (RAG).")

