from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, Request

from ...connectors.google_drive import credential_store as google_store
from ...connectors.google_drive import google_drive_connector
from ...connectors.onedrive import onedrive_connector, onedrive_credential_store
from ...rag.engine import RAGEngine
from ...schemas.ingest import CloudIngestRequest, CloudIngestResponse


router = APIRouter(prefix="/ingest", tags=["ingest"])


def get_engine(request: Request) -> RAGEngine:
    engine = getattr(request.app.state, "rag_engine", None)
    if engine is None:
        raise HTTPException(status_code=500, detail="RAG engine no inicializado.")
    return engine


@router.post("/cloud", response_model=CloudIngestResponse)
async def ingest_cloud(payload: CloudIngestRequest, request: Request) -> CloudIngestResponse:
    engine = get_engine(request)

    if payload.provider == "google-drive":
        stored = google_store.get(payload.connectionId)
        if stored is None:
            raise HTTPException(status_code=401, detail="Conexión no encontrada o expiró. Reintenta el OAuth.")

        token_json = json.loads(stored.token_json)

        files = await google_drive_connector.list_files(
            token_json=token_json,
            folder_prefixes=payload.folderPrefixes,
            file_types=payload.fileTypes,
        )

        indexed = 0
        skipped = 0

        for f in files:
            file_id = f.get("id")
            file_name = f.get("name") or "unknown"
            web_view_link = f.get("webViewLink")
            drive_path = str(f.get("drivePath") or "")
            if not file_id:
                skipped += 1
                continue

            bytes_data = await google_drive_connector.download_file_bytes(
                token_json=token_json, file_id=str(file_id)
            )

            res = engine.ingest_document_bytes(
                provider="google-drive",
                connection_id=payload.connectionId,
                file_id=str(file_id),
                file_name=str(file_name),
                source_url=web_view_link,
                bytes_data=bytes_data,
                folder_prefixes=payload.folderPrefixes,
                drive_path=drive_path or None,
            )

            chunk_count = int(res.get("chunkCount") or 0)
            if chunk_count > 0:
                indexed += 1
            else:
                skipped += 1

        return CloudIngestResponse(
            provider=payload.provider,
            connectionId=payload.connectionId,
            indexedDocumentCount=indexed,
            skippedDocumentCount=skipped,
        )

    if payload.provider == "one-drive":
        stored = onedrive_credential_store.get(payload.connectionId)
        if stored is None:
            raise HTTPException(status_code=401, detail="Conexión OneDrive no encontrada o expiró.")

        token_json = json.loads(stored.token_json)

        files = await onedrive_connector.list_files(
            token_json=token_json,
            folder_prefixes=payload.folderPrefixes,
            file_types=payload.fileTypes,
        )

        indexed = 0
        skipped = 0

        for f in files:
            file_id = f.get("id")
            file_name = f.get("name") or "unknown"
            web_url = f.get("webUrl")
            drive_path = str(f.get("drivePath") or "")
            if not file_id:
                skipped += 1
                continue

            bytes_data = await onedrive_connector.download_file_bytes(token_json=token_json, file_id=str(file_id))

            res = engine.ingest_document_bytes(
                provider="one-drive",
                connection_id=payload.connectionId,
                file_id=str(file_id),
                file_name=str(file_name),
                source_url=web_url,
                bytes_data=bytes_data,
                folder_prefixes=payload.folderPrefixes,
                drive_path=drive_path or None,
            )

            chunk_count = int(res.get("chunkCount") or 0)
            if chunk_count > 0:
                indexed += 1
            else:
                skipped += 1

        return CloudIngestResponse(
            provider=payload.provider,
            connectionId=payload.connectionId,
            indexedDocumentCount=indexed,
            skippedDocumentCount=skipped,
        )

    raise HTTPException(status_code=400, detail=f"Proveedor no implementado: {payload.provider}")
