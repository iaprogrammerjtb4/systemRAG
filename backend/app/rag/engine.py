from __future__ import annotations

import io
import os
import re
import uuid
from dataclasses import dataclass
from typing import Any, Literal

import openai
from openai import OpenAI
from rank_bm25 import BM25Okapi

from langchain_text_splitters import RecursiveCharacterTextSplitter

from ..vectorstore.chroma_store import ChromaVectorStore

from ..connectors.path_utils import file_path_matches_folder_prefixes


Provider = Literal["google-drive", "one-drive"]


def _simple_normalize(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _tokenize_for_bm25(text: str) -> list[str]:
    # Tokenizer simple for initial hybrid retrieval.
    return re.findall(r"\w+", text.lower())


@dataclass
class RetrievedChunk:
    text: str
    metadata: dict[str, Any]
    semantic_score: float
    bm25_score: float | None = None


class RAGEngine:
    """
    Motor RAG inicial con:
    - Chunking recursivo (overlap)
    - Embeddings via OpenAI `text-embedding-3-small`
    - Hybrid retrieval (semantic + BM25 over candidatos)
    """

    def __init__(self, *, vector_store: ChromaVectorStore, openai_api_key: str, embedding_model: str) -> None:
        self._vector_store = vector_store
        self._embedding_model = embedding_model
        self._llm = OpenAI(api_key=openai_api_key)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        # Nota: en producción conviene batch/async y caché para reducir latencia/costos.
        resp = self._llm.embeddings.create(model=self._embedding_model, input=texts)
        return [d.embedding for d in resp.data]

    def chunk_text(self, text: str) -> list[str]:
        splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
        return splitter.split_text(text)

    def parse_bytes_to_text(self, data: bytes, *, file_name: str) -> str:
        # Implementación inicial:
        # - Intentamos decode utf-8/latin-1.
        # - Si más adelante deseas soporte real de PDF/DOCX, integra `unstructured`.
        for enc in ("utf-8", "utf-16", "latin-1"):
            try:
                return _simple_normalize(data.decode(enc))
            except Exception:
                continue
        # Fallback: bytes -> iso-8859-1 (no ideal, pero evita romper)
        return _simple_normalize(data.decode("latin-1", errors="ignore"))

    def ingest_document_bytes(
        self,
        *,
        provider: Provider,
        connection_id: str,
        file_id: str,
        file_name: str,
        source_url: str | None,
        bytes_data: bytes,
        folder_prefixes: list[str],
        drive_path: str | None = None,
    ) -> dict[str, Any]:
        text = self.parse_bytes_to_text(bytes_data, file_name=file_name)
        if not text or len(text) < 20:
            return {"chunkCount": 0}

        chunks = self.chunk_text(text)
        # Comentario: embeddings sobre *cada chunk* para recuperar granularidad por fragmento.
        embeddings = self.embed_texts(chunks)

        ids = [str(uuid.uuid4()) for _ in chunks]
        metadatas = [
            {
                "provider": provider,
                "connectionId": connection_id,
                "fileId": file_id,
                "fileName": file_name,
                "sourceUrl": source_url,
                "folderPrefixesMatched": folder_prefixes,
                "drivePath": drive_path or "",
            }
            for _ in chunks
        ]

        self._vector_store.upsert_texts(
            texts=chunks,
            metadatas=metadatas,
            ids=ids,
            embeddings=embeddings,
        )
        return {"chunkCount": len(chunks)}

    def _apply_folder_prefix_filter(
        self, *, candidates: list[RetrievedChunk], folder_prefixes: list[str]
    ) -> list[RetrievedChunk]:
        if not folder_prefixes:
            return candidates

        filtered: list[RetrievedChunk] = []
        for c in candidates:
            drive_path = str(c.metadata.get("drivePath") or "")
            if drive_path and file_path_matches_folder_prefixes(drive_path, folder_prefixes):
                filtered.append(c)
                continue
            # Compatibilidad con índices antiguos sin drivePath: fallback por nombre de archivo.
            name = str(c.metadata.get("fileName") or "").lower()
            lowered = [p.lower() for p in folder_prefixes]
            if any(prefix in name for prefix in lowered):
                filtered.append(c)
        return filtered

    def hybrid_retrieve(
        self,
        *,
        query: str,
        top_k: int,
        folder_prefixes: list[str],
    ) -> list[RetrievedChunk]:
        query_emb = self.embed_texts([query])[0]
        semantic_items = self._vector_store.semantic_search(query_embedding=query_emb, top_k=top_k)

        candidates: list[RetrievedChunk] = []
        for item in semantic_items:
            candidates.append(
                RetrievedChunk(
                    text=item["text"],
                    metadata=item["metadata"],
                    semantic_score=item["score"],
                    bm25_score=None,
                )
            )

        # Metadata filtering antes del BM25.
        candidates = self._apply_folder_prefix_filter(candidates=candidates, folder_prefixes=folder_prefixes)
        if not candidates:
            return []

        # Hybrid: BM25 re-ranquea sobre candidatos para capturar keyword matches.
        corpus_tokens = [_tokenize_for_bm25(c.text) for c in candidates]
        bm25 = BM25Okapi(corpus_tokens)
        q_tokens = _tokenize_for_bm25(query)
        bm25_scores = bm25.get_scores(q_tokens)

        for c, bm25_s in zip(candidates, bm25_scores):
            c.bm25_score = float(bm25_s)

        # Score combinado simple (sem + keyword).
        # Nota: Ajustable con pesos (ej. 0.7 semantic + 0.3 bm25).
        def combined_score(x: RetrievedChunk) -> float:
            sem = float(x.semantic_score) if x.semantic_score is not None else 0.0
            bm = float(x.bm25_score) if x.bm25_score is not None else 0.0
            return (1.0 * (1.0 / (1.0 + sem))) + (0.5 * bm)

        candidates.sort(key=combined_score, reverse=True)
        return candidates[:top_k]

    def generate_answer(
        self,
        *,
        model: str,
        query: str,
        retrieved: list[RetrievedChunk],
        temperature: float,
        top_p: float,
        max_tokens: int,
    ) -> dict[str, Any]:
        # Construimos contexto con fragmentos citables.
        sources_for_prompt = []
        for i, c in enumerate(retrieved, start=1):
            file_name = c.metadata.get("fileName") or "unknown"
            sources_for_prompt.append(f"[{i}] ({file_name}) {c.text}")

        context = "\n\n".join(sources_for_prompt) if sources_for_prompt else ""
        system = (
            "Eres un asistente que responde usando exclusivamente la evidencia provista. "
            "Si no hay evidencia suficiente, dilo explícitamente."
        )
        user_msg = (
            f"Pregunta:\n{query}\n\n"
            f"Evidencia:\n{context}\n\n"
            "Instrucción: responde con una respuesta clara y al final lista las fuentes como [n]."
        )

        try:
            resp = self._llm.chat.completions.create(
                model=model,
                temperature=temperature,
                top_p=top_p,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user_msg},
                ],
            )
        except openai.BadRequestError as e:
            # Manejo inicial: token limit y otros errores del proveedor.
            # El router traducirá esto a un formato estándar.
            raise e

        answer = resp.choices[0].message.content or ""
        thought_traces = [
            {"stage": "retrieve", "details": {"retrievedCount": len(retrieved), "folderPrefixesApplied": True}}
        ]

        sources: list[dict[str, Any]] = []
        for c in retrieved[:6]:
            sources.append(
                {
                    "provider": c.metadata.get("provider"),
                    "connectionId": c.metadata.get("connectionId"),
                    "fileId": c.metadata.get("fileId"),
                    "fileName": c.metadata.get("fileName"),
                    "drivePath": c.metadata.get("drivePath"),
                    "fragment": c.text[:8000],
                    "sourceUrl": c.metadata.get("sourceUrl"),
                    "score": c.bm25_score,
                }
            )

        return {"answer": answer, "thoughtTraces": thought_traces, "sources": sources}

