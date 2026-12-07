from datetime import datetime, timezone
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status

from app.database.mongodb import (
    chat_messages_collection,
    chat_sessions_collection,
    documents_collection,
)
from app.models.schemas import (
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    ChatSessionDetailResponse,
    ChatSessionResponse,
    CompareRequest,
    CompareResponse,
    DocumentStatus,
    RecommendationRequest,
    RecommendationResponse,
    SourceCitation,
)
from app.rag.llm_service import (
    build_citations,
    generate_chat_answer,
    generate_comparison,
    generate_recommendation,
)
from app.rag.vector_store import vector_store
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/api", tags=["AI Assistant"])


def _completed_doc_ids(user_id: str) -> set[str]:
    cursor = documents_collection().find(
        {"user_id": user_id, "processing_status": DocumentStatus.COMPLETED.value},
        {"_id": 1},
    )
    return {str(d["_id"]) for d in cursor}


def _serialize_message(msg: dict) -> ChatMessageResponse:
    return ChatMessageResponse(
        id=str(msg["_id"]),
        session_id=msg["session_id"],
        role=msg["role"],
        content=msg["content"],
        sources=[SourceCitation(**s) for s in msg.get("sources", [])],
        created_at=msg["created_at"],
    )


def _serialize_session(sess: dict) -> ChatSessionResponse:
    return ChatSessionResponse(
        id=str(sess["_id"]),
        title=sess["title"],
        message_count=sess.get("message_count", 0),
        created_at=sess["created_at"],
        updated_at=sess["updated_at"],
    )


@router.post("/chat", response_model=ChatResponse)
def chat_with_assistant(
    payload: ChatRequest,
    current_user: dict = Depends(get_current_user),
):
    """Answer user questions using RAG over uploaded Hyundai PDF brochures and save history."""
    user_id = str(current_user["_id"])
    now = datetime.now(timezone.utc)
    question = payload.message.strip()

    # Load or create chat session
    session_doc = None
    if payload.session_id:
        if not ObjectId.is_valid(payload.session_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid session ID.")
        session_doc = chat_sessions_collection().find_one(
            {"_id": ObjectId(payload.session_id), "user_id": user_id}
        )
        if not session_doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found.")
    else:
        title = question[:60] + ("..." if len(question) > 60 else "")
        new_session = {
            "user_id": user_id,
            "title": title,
            "message_count": 0,
            "created_at": now,
            "updated_at": now,
        }
        res = chat_sessions_collection().insert_one(new_session)
        new_session["_id"] = res.inserted_id
        session_doc = new_session

    session_id = str(session_doc["_id"])

    # Fetch recent session messages for conversational context
    history = list(
        chat_messages_collection()
        .find({"session_id": session_id, "user_id": user_id})
        .sort("created_at", 1)
    )

    # Retrieve relevant chunks across completed brochures
    allowed_ids = _completed_doc_ids(user_id)
    chunks = vector_store.search(
        query=question,
        top_k=7,
        user_id=user_id,
        vehicle_model=payload.vehicle_model_filter,
        allowed_doc_ids=allowed_ids,
    )

    answer_text = generate_chat_answer(
        question=question,
        chunks=chunks,
        chat_history=history,
    )
    citations = build_citations(chunks)

    user_msg_doc = {
        "session_id": session_id,
        "user_id": user_id,
        "role": "user",
        "content": question,
        "sources": [],
        "created_at": now,
    }
    assistant_msg_doc = {
        "session_id": session_id,
        "user_id": user_id,
        "role": "assistant",
        "content": answer_text,
        "sources": citations,
        "created_at": datetime.now(timezone.utc),
    }

    user_res = chat_messages_collection().insert_one(user_msg_doc)
    assistant_res = chat_messages_collection().insert_one(assistant_msg_doc)
    user_msg_doc["_id"] = user_res.inserted_id
    assistant_msg_doc["_id"] = assistant_res.inserted_id

    chat_sessions_collection().update_one(
        {"_id": ObjectId(session_id)},
        {
            "$inc": {"message_count": 2},
            "$set": {"updated_at": datetime.now(timezone.utc)},
        },
    )

    return ChatResponse(
        session_id=session_id,
        session_title=session_doc["title"],
        user_message=_serialize_message(user_msg_doc),
        assistant_message=_serialize_message(assistant_msg_doc),
    )


@router.get("/chat/sessions", response_model=list[ChatSessionResponse])
def list_chat_sessions(current_user: dict = Depends(get_current_user)):
    """List all chat sessions for the authenticated user."""
    user_id = str(current_user["_id"])
    cursor = chat_sessions_collection().find({"user_id": user_id}).sort("updated_at", -1)
    return [_serialize_session(s) for s in cursor]


@router.get("/chat/sessions/{session_id}", response_model=ChatSessionDetailResponse)
def get_chat_session(
    session_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Retrieve a single chat session and all its messages."""
    if not ObjectId.is_valid(session_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid session ID.")

    user_id = str(current_user["_id"])
    session_doc = chat_sessions_collection().find_one(
        {"_id": ObjectId(session_id), "user_id": user_id}
    )
    if not session_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found.")

    messages = list(
        chat_messages_collection()
        .find({"session_id": session_id, "user_id": user_id})
        .sort("created_at", 1)
    )
    return ChatSessionDetailResponse(
        session=_serialize_session(session_doc),
        messages=[_serialize_message(m) for m in messages],
    )


@router.delete("/chat/sessions/{session_id}", status_code=status.HTTP_200_OK)
def delete_chat_session(
    session_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Delete a chat session and its associated messages."""
    if not ObjectId.is_valid(session_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid session ID.")

    user_id = str(current_user["_id"])
    session_doc = chat_sessions_collection().find_one(
        {"_id": ObjectId(session_id), "user_id": user_id}
    )
    if not session_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found.")

    chat_messages_collection().delete_many({"session_id": session_id, "user_id": user_id})
    chat_sessions_collection().delete_one({"_id": ObjectId(session_id)})
    return {"message": "Chat session deleted successfully.", "id": session_id}


@router.post("/compare", response_model=CompareResponse)
def compare_vehicles(
    payload: CompareRequest,
    current_user: dict = Depends(get_current_user),
):
    """Compare two Hyundai models or variants strictly from uploaded brochures."""
    user_id = str(current_user["_id"])
    allowed_ids = _completed_doc_ids(user_id)

    focus = payload.focus_area or "engine performance safety comfort technology specifications"
    chunks_a = vector_store.search(
        query=f"{payload.vehicle_a} {focus}",
        top_k=5,
        user_id=user_id,
        allowed_doc_ids=allowed_ids,
    )
    chunks_b = vector_store.search(
        query=f"{payload.vehicle_b} {focus}",
        top_k=5,
        user_id=user_id,
        allowed_doc_ids=allowed_ids,
    )

    # Deduplicate while preserving balanced coverage of both vehicles
    seen_ids = set()
    combined_chunks = []
    for ch in chunks_a + chunks_b:
        if ch["chunk_id"] not in seen_ids:
            seen_ids.add(ch["chunk_id"])
            combined_chunks.append(ch)

    comparison_md = generate_comparison(
        vehicle_a=payload.vehicle_a.strip(),
        vehicle_b=payload.vehicle_b.strip(),
        comparison_type=payload.comparison_type,
        chunks=combined_chunks,
        focus_area=payload.focus_area,
    )
    citations = build_citations(combined_chunks)

    return CompareResponse(
        vehicle_a=payload.vehicle_a.strip(),
        vehicle_b=payload.vehicle_b.strip(),
        comparison_markdown=comparison_md,
        sources=[SourceCitation(**c) for c in citations],
    )


@router.post("/recommend", response_model=RecommendationResponse)
def recommend_vehicle(
    payload: RecommendationRequest,
    current_user: dict = Depends(get_current_user),
):
    """Recommend a suitable Hyundai vehicle from uploaded brochures based on customer needs."""
    user_id = str(current_user["_id"])
    allowed_ids = _completed_doc_ids(user_id)

    query_text = (
        f"Hyundai vehicle {payload.passengers} seater {payload.fuel_preference} "
        f"{payload.daily_usage} {payload.performance_expectation} "
        f"{payload.safety_requirements} {payload.comfort_tech_preferences} {payload.budget}"
    )

    chunks = vector_store.search(
        query=query_text,
        top_k=8,
        user_id=user_id,
        allowed_doc_ids=allowed_ids,
    )

    # Ensure every uploaded completed brochure contributes context for fair recommendation
    seen_ids = {c["chunk_id"] for c in chunks}
    for doc_id in allowed_ids:
        doc_chunks = vector_store.search(
            query=query_text,
            top_k=2,
            user_id=user_id,
            allowed_doc_ids={doc_id},
        )
        for ch in doc_chunks:
            if ch["chunk_id"] not in seen_ids:
                seen_ids.add(ch["chunk_id"])
                chunks.append(ch)

    rec_md = generate_recommendation(profile=payload.model_dump(), chunks=chunks)
    citations = build_citations(chunks)

    return RecommendationResponse(
        recommendation_markdown=rec_md,
        sources=[SourceCitation(**c) for c in citations],
    )
