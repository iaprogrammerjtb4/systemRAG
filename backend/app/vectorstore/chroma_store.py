from __future__ import annotations

import os
import uuid
from typing import Any

import chromadb


class ChromaVectorStore:
    """
    Vector store local con ChromaDB.
    Soporta:
    - Inserción de documentos con embeddings + metadatos
    - Búsqueda semántica por embeddings
    """

    def __init__(self, *, persist_dir: str) -> None:
        os.makedirs(persist_dir, exist_ok=True)

        self._client = chromadb.PersistentClient(path=persist_dir)
        self._collection = self._client.get_or_create_collection(
            name="systemrag_documents",
            metadata={"hnsw:space": "cosine"},
        )

    def upsert_texts(
        self,
        *,
        texts: list[str],
        metadatas: list[dict[str, Any]],
        ids: list[str] | None = None,
        embeddings: list[list[float]] | None = None,
    ) -> list[str]:
        if ids is None:
            ids = [str(uuid.uuid4()) for _ in texts]

        if embeddings is None:
            raise ValueError("Se requiere `embeddings` para upsert_texts (modo inicial).")

        self._collection.add(
            ids=ids,
            documents=texts,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        return ids

    def semantic_search(
        self,
        *,
        query_embedding: list[float],
        top_k: int,
    ) -> list[dict[str, Any]]:
        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )

        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        items: list[dict[str, Any]] = []
        for doc, meta, dist in zip(docs, metas, distances):
            items.append({"text": doc, "metadata": meta, "score": float(dist)})
        return items

