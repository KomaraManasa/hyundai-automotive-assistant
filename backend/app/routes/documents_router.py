from datetime import datetime, timezone
from pathlib import Path
import uuid
from bson import ObjectId
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile, status

from app.config import settings
from app.database.mongodb import (
    chat_messages_collection,
    chat_sessions_collection,
    documents_collection,
)
from app.models.schemas import (
    DashboardStatsResponse,
    DocumentListResponse,
    DocumentResponse,
    DocumentStatus,
)
from app.rag.pdf_processor import (
    extract_and_chunk_pdf,
    sanitize_filename,
    validate_pdf_bytes,
)
from app.rag.vector_store import vector_store
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/api/documents", tags=["Documents"])


def _serialize_document(doc: dict) -> DocumentResponse:
    return DocumentResponse(
        id=str(doc["_id"]),
        user_id=doc["user_id"],
        document_name=doc["document_name"],
        vehicle_model=doc["vehicle_model"],
        file_size_bytes=doc["file_size_bytes"],
        page_count=doc.get("page_count", 0),
        chunk_count=doc.get("chunk_count", 0),
        processing_status=DocumentStatus(doc["processing_status"]),
        error_message=doc.get("error_message"),
        uploaded_at=doc["uploaded_at"],
        processed_at=doc.get("processed_at"),
    )


def process_document_pipeline(document_id: str) -> None:
    """Background RAG workflow: extract PDF text -> chunk -> embed -> index in FAISS."""
    doc = documents_collection().find_one({"_id": ObjectId(document_id)})
    if not doc:
        return

    documents_collection().update_one(
        {"_id": ObjectId(document_id)},
        {
            "$set": {
                "processing_status": DocumentStatus.PROCESSING.value,
                "error_message": None,
            }
        },
    )

    try:
        pdf_path = Path(doc["file_path"])
        if not pdf_path.exists():
            raise FileNotFoundError("Stored PDF file could not be found on disk.")

        # Remove previous chunks if reprocessing
        vector_store.remove_document(document_id)

        page_count, chunks = extract_and_chunk_pdf(
            pdf_path=pdf_path,
            document_id=document_id,
            document_name=doc["document_name"],
            vehicle_model=doc["vehicle_model"],
            user_id=doc["user_id"],
        )

        chunk_count = vector_store.add_chunks(chunks)

        documents_collection().update_one(
            {"_id": ObjectId(document_id)},
            {
                "$set": {
                    "page_count": page_count,
                    "chunk_count": chunk_count,
                    "processing_status": DocumentStatus.COMPLETED.value,
                    "error_message": None,
                    "processed_at": datetime.now(timezone.utc),
                }
            },
        )
    except Exception as exc:
        documents_collection().update_one(
            {"_id": ObjectId(document_id)},
            {
                "$set": {
                    "processing_status": DocumentStatus.FAILED.value,
                    "error_message": str(exc),
                    "processed_at": datetime.now(timezone.utc),
                }
            },
        )


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    background_tasks: BackgroundTasks,
    vehicle_model: str = Form(..., min_length=2, max_length=100),
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    """Upload a Hyundai PDF brochure and automatically trigger RAG indexing."""
    original_name = file.filename or "brochure.pdf"
    file_bytes = await file.read()

    try:
        validate_pdf_bytes(file_bytes, original_name, settings.MAX_PDF_SIZE_BYTES)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    safe_name = sanitize_filename(original_name)
    unique_disk_name = f"{uuid.uuid4().hex}_{safe_name}"
    dest_path = settings.UPLOAD_DIR / unique_disk_name
    dest_path.write_bytes(file_bytes)

    user_id = str(current_user["_id"])
    now = datetime.now(timezone.utc)

    doc_record = {
        "user_id": user_id,
        "document_name": original_name,
        "vehicle_model": vehicle_model.strip(),
        "file_path": str(dest_path),
        "file_size_bytes": len(file_bytes),
        "page_count": 0,
        "chunk_count": 0,
        "processing_status": DocumentStatus.UPLOADED.value,
        "error_message": None,
        "uploaded_at": now,
        "processed_at": None,
    }

    result = documents_collection().insert_one(doc_record)
    doc_id = str(result.inserted_id)
    doc_record["_id"] = result.inserted_id

    background_tasks.add_task(process_document_pipeline, doc_id)
    return _serialize_document(doc_record)


@router.get("", response_model=DocumentListResponse)
def list_documents(current_user: dict = Depends(get_current_user)):
    """List all uploaded Hyundai brochures for the authenticated user."""
    user_id = str(current_user["_id"])
    cursor = documents_collection().find({"user_id": user_id}).sort("uploaded_at", -1)
    docs = [_serialize_document(d) for d in cursor]
    return DocumentListResponse(documents=docs, total=len(docs))


@router.get("/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(current_user: dict = Depends(get_current_user)):
    """Aggregate dashboard metrics for the authenticated user."""
    user_id = str(current_user["_id"])
    docs = list(documents_collection().find({"user_id": user_id}))

    completed = [d for d in docs if d.get("processing_status") == DocumentStatus.COMPLETED.value]
    processing = [
        d
        for d in docs
        if d.get("processing_status") in {DocumentStatus.UPLOADED.value, DocumentStatus.PROCESSING.value}
    ]
    failed = [d for d in docs if d.get("processing_status") == DocumentStatus.FAILED.value]
    total_chunks = sum(int(d.get("chunk_count", 0)) for d in completed)
    models = sorted({d["vehicle_model"] for d in completed if d.get("vehicle_model")})

    sessions_count = chat_sessions_collection().count_documents({"user_id": user_id})
    messages_count = chat_messages_collection().count_documents({"user_id": user_id})

    return DashboardStatsResponse(
        total_documents=len(docs),
        completed_documents=len(completed),
        processing_documents=len(processing),
        failed_documents=len(failed),
        total_chunks_indexed=total_chunks,
        total_chat_sessions=sessions_count,
        total_messages=messages_count,
        available_models=models,
    )


@router.post("/{doc_id}/process", response_model=DocumentResponse)
def reprocess_document(
    doc_id: str,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
):
    """Manually trigger or retry RAG processing for an uploaded brochure."""
    if not ObjectId.is_valid(doc_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid document ID.")

    user_id = str(current_user["_id"])
    doc = documents_collection().find_one({"_id": ObjectId(doc_id), "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    documents_collection().update_one(
        {"_id": ObjectId(doc_id)},
        {"$set": {"processing_status": DocumentStatus.PROCESSING.value, "error_message": None}},
    )
    doc["processing_status"] = DocumentStatus.PROCESSING.value
    doc["error_message"] = None

    background_tasks.add_task(process_document_pipeline, doc_id)
    return _serialize_document(doc)


@router.delete("/{doc_id}", status_code=status.HTTP_200_OK)
def delete_document(
    doc_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Delete an uploaded brochure from MongoDB, disk storage, and the FAISS vector index."""
    if not ObjectId.is_valid(doc_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid document ID.")

    user_id = str(current_user["_id"])
    doc = documents_collection().find_one({"_id": ObjectId(doc_id), "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    vector_store.remove_document(doc_id)

    pdf_path = Path(doc.get("file_path", ""))
    if pdf_path.exists() and pdf_path.is_file():
        pdf_path.unlink()

    documents_collection().delete_one({"_id": ObjectId(doc_id)})
    return {"message": "Document deleted successfully.", "id": doc_id}
