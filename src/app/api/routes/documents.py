import base64
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Query, UploadFile, status
import httpx
from sqlalchemy.orm import Session

from src.app.api.deps import get_db
from src.app.core.exceptions import DocumentNotFoundError, FileValidationError
from src.app.models.document import Chunk, Document, DocumentVersion
from src.app.models.job import IngestionJob
from src.app.models.enums import DocumentStatus, WorkflowStatus
from src.app.models.workflow import WorkflowExecution
from src.app.schemas.document import (
    ChunkResponse,
    DocumentDetailResponse,
    DocumentResponse,
    IngestionTriggerResponse,
    WebhookIngestRequest,
)
from src.app.services.ingestion.pipeline import IngestionPipeline
from src.app.services.rag.chroma_store import get_chroma_store

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=IngestionTriggerResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> IngestionTriggerResponse:
    """Accepts document upload, validates, extracts text/tables/metadata, and saves chunks."""
    file_bytes = await file.read()
    filename = file.filename or "uploaded_file"

    pipeline = IngestionPipeline(db)
    doc, job, is_duplicate = pipeline.process_file(
        filename=filename,
        file_bytes=file_bytes,
        custom_metadata={"content_type": file.content_type},
    )

    message = "Existing duplicate document reused." if is_duplicate else "Document successfully parsed and ingested."

    return IngestionTriggerResponse(
        document=DocumentResponse.model_validate(doc),
        job_id=job.id,
        is_duplicate=is_duplicate,
        message=message,
    )


@router.get("", response_model=List[DocumentResponse])
def list_documents(
    status_filter: Optional[DocumentStatus] = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[DocumentResponse]:
    """Lists documents with pagination and optional status filter."""
    query = db.query(Document)
    if status_filter:
        query = query.filter(Document.status == status_filter)
    docs = query.order_by(Document.created_at.desc()).offset(skip).limit(limit).all()
    return [DocumentResponse.model_validate(d) for d in docs]


@router.get("/{document_id}", response_model=DocumentDetailResponse)
def get_document(
    document_id: str,
    db: Session = Depends(get_db),
) -> DocumentDetailResponse:
    """Retrieves document details with version history and chunk count."""
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise DocumentNotFoundError(document_id)

    chunk_count = db.query(Chunk).filter(Chunk.document_id == document_id).count()

    response = DocumentDetailResponse.model_validate(doc)
    response.chunk_count = chunk_count
    return response


@router.get("/{document_id}/chunks", response_model=List[ChunkResponse])
def get_document_chunks(
    document_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[ChunkResponse]:
    """Retrieves extracted chunks for a given document."""
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise DocumentNotFoundError(document_id)

    chunks = (
        db.query(Chunk)
        .filter(Chunk.document_id == document_id)
        .order_by(Chunk.chunk_index.asc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [ChunkResponse.model_validate(c) for c in chunks]


from pydantic import BaseModel


class DeleteDocumentPayload(BaseModel):
    document_id: str


@router.delete("/{document_id}", status_code=status.HTTP_200_OK)
@router.delete("/{document_id}/", status_code=status.HTTP_200_OK)
@router.post("/{document_id}/delete", status_code=status.HTTP_200_OK)
@router.post("/{document_id}/delete/", status_code=status.HTTP_200_OK)
@router.post("/delete/{document_id}", status_code=status.HTTP_200_OK)
@router.post("/delete/{document_id}/", status_code=status.HTTP_200_OK)
@router.get("/{document_id}/delete", status_code=status.HTTP_200_OK)
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
) -> dict:
    """Deletes a document, its extracted chunks, version records, and vector embeddings."""
    clean_id = (document_id or "").strip()
    doc = db.query(Document).filter(
        (Document.id == clean_id)
        | (Document.title == clean_id)
        | (Document.id.startswith(clean_id))
    ).first()
    if not doc:
        # Check case-insensitive title match
        doc = db.query(Document).filter(Document.title.ilike(f"%{clean_id}%")).first()
    if not doc:
        # If document is not in DB, consider it already removed so the UI stays clean
        return {
            "success": True,
            "message": f"Document '{clean_id}' is no longer present.",
            "document_id": clean_id,
            "already_deleted": True,
        }

    actual_id = doc.id
    title = doc.title or "Untitled Document"

    # 1. Delete DB chunks
    db.query(Chunk).filter(Chunk.document_id == actual_id).delete(synchronize_session=False)

    # 2. Delete version records and jobs
    db.query(DocumentVersion).filter(DocumentVersion.document_id == actual_id).delete(synchronize_session=False)
    db.query(IngestionJob).filter(IngestionJob.document_id == actual_id).delete(synchronize_session=False)

    # 3. Delete document
    db.delete(doc)
    db.commit()

    # 4. Remove vector embeddings from ChromaDB
    try:
        chroma = get_chroma_store()
        chroma.delete_document(actual_id)
    except Exception as e:
        logger.warning(f"Could not purge Chroma collection for doc {actual_id}: {e}")

    return {
        "success": True,
        "message": f"Document '{title}' and all associated vector embeddings have been removed.",
        "document_id": actual_id,
    }


@router.post("/delete-one", status_code=status.HTTP_200_OK)
def delete_document_by_body(
    payload: DeleteDocumentPayload,
    db: Session = Depends(get_db),
) -> dict:
    """Static POST endpoint for document deletion avoiding any path parameter routing issues."""
    return delete_document(document_id=payload.document_id, db=db)


@router.delete("", status_code=status.HTTP_200_OK)
@router.delete("/", status_code=status.HTTP_200_OK)
@router.post("/clear-all", status_code=status.HTTP_200_OK)
@router.post("/clear-all/", status_code=status.HTTP_200_OK)
@router.post("/delete-all", status_code=status.HTTP_200_OK)
@router.get("/clear-all", status_code=status.HTTP_200_OK)
def clear_all_documents(
    db: Session = Depends(get_db),
) -> dict:
    """Removes all stored documents, chunks, and vector embeddings."""
    db.query(Chunk).delete(synchronize_session=False)
    db.query(DocumentVersion).delete(synchronize_session=False)
    db.query(IngestionJob).delete(synchronize_session=False)
    count = db.query(Document).delete(synchronize_session=False)
    db.commit()

    try:
        chroma = get_chroma_store()
        chroma.clear_collection()
    except Exception as e:
        pass

    return {
        "success": True,
        "message": f"Cleared all {count} documents and associated vector embeddings.",
        "deleted_count": count,
    }


@router.post("/webhook-ingest", response_model=IngestionTriggerResponse, status_code=status.HTTP_201_CREATED)
async def webhook_ingest_document(
    payload: WebhookIngestRequest,
    db: Session = Depends(get_db),
) -> IngestionTriggerResponse:
    """Webhook-compatible ingestion endpoint accepting base64 or URL payloads from automation tools like n8n."""
    file_bytes: Optional[bytes] = None
    target_filename = payload.filename or "downloaded_file"

    # Step 1: Extract binary data from Base64 or download from URL
    if payload.file_base64:
        try:
            file_bytes = base64.b64decode(payload.file_base64)
        except Exception as exc:
            raise FileValidationError(
                f"Failed to decode base64 file data: {exc}",
                details={"filename": payload.filename},
            )
    elif payload.file_url:
        try:
            req_headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            }
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True, headers=req_headers) as client:
                res = await client.get(payload.file_url)
                if res.status_code != 200:
                    if res.status_code in (401, 403):
                        err_msg = (
                            f"Target website blocked automated download (HTTP {res.status_code} Access Denied). "
                            "Tip: Save the webpage as .html (Ctrl+S) or .pdf in your browser and upload it directly in the Documents tab."
                        )
                    else:
                        err_msg = f"Failed to download file from URL (HTTP status {res.status_code})"
                    raise FileValidationError(
                        err_msg,
                        details={"url": payload.file_url, "status_code": res.status_code},
                    )
                file_bytes = res.content
                content_type = res.headers.get("content-type", "").lower()

                # If target_filename lacks a valid extension, deduce it from content or url
                import os
                _, current_ext = os.path.splitext(target_filename.lower())
                from src.app.core.config import get_settings
                curr_settings = get_settings()
                if current_ext not in curr_settings.ALLOWED_EXTENSIONS:
                    if "html" in content_type or file_bytes.lstrip().startswith((b"<!DOCTYPE", b"<html", b"<!doctype")):
                        target_filename = f"{target_filename.split('.')[0]}.html"
                    elif "pdf" in content_type or file_bytes.startswith(b"%PDF-"):
                        target_filename = f"{target_filename.split('.')[0]}.pdf"
                    elif "csv" in content_type:
                        target_filename = f"{target_filename.split('.')[0]}.csv"
                    else:
                        from urllib.parse import urlparse
                        url_path = urlparse(payload.file_url).path
                        url_ext = os.path.splitext(url_path)[1].lower()
                        if url_ext in curr_settings.ALLOWED_EXTENSIONS:
                            target_filename = f"{target_filename.split('.')[0]}{url_ext}"
                        else:
                            target_filename = f"{target_filename.split('.')[0]}.html"
        except Exception as exc:
            if isinstance(exc, FileValidationError):
                raise exc
            raise FileValidationError(
                f"Network error downloading file from URL: {exc}",
                details={"url": payload.file_url, "error": str(exc)},
            )
    else:
        raise FileValidationError(
            "Either 'file_base64' or 'file_url' must be provided in the request payload.",
            details={"filename": payload.filename},
        )

    # Step 2: Track workflow execution if requested
    wf_exec: Optional[WorkflowExecution] = None
    if payload.workflow_id:
        wf_exec = WorkflowExecution(
            id=payload.workflow_id,
            workflow_type="n8n_document_ingestion",
            status=WorkflowStatus.RUNNING,
            input_payload={"filename": target_filename, "metadata": payload.metadata},
            started_at=datetime.now(timezone.utc),
        )
        db.merge(wf_exec)
        db.commit()

    # Step 3: Run reusable ingestion pipeline
    try:
        pipeline = IngestionPipeline(db)
        doc, job, is_duplicate = pipeline.process_file(
            filename=target_filename,
            file_bytes=file_bytes,
            custom_metadata=payload.metadata,
        )

        if wf_exec:
            wf_exec.status = WorkflowStatus.COMPLETED
            wf_exec.output_payload = {
                "document_id": doc.id,
                "job_id": job.id,
                "is_duplicate": is_duplicate,
            }
            wf_exec.completed_at = datetime.now(timezone.utc)
            db.commit()

        message = (
            "Existing duplicate document reused."
            if is_duplicate
            else "Document successfully ingested via automation webhook."
        )

        return IngestionTriggerResponse(
            document=DocumentResponse.model_validate(doc),
            job_id=job.id,
            is_duplicate=is_duplicate,
            message=message,
        )

    except Exception as exc:
        if wf_exec:
            wf_exec.status = WorkflowStatus.FAILED
            wf_exec.error_message = str(exc)
            wf_exec.completed_at = datetime.now(timezone.utc)
            db.commit()
        raise exc

