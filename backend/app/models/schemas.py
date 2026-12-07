from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class DocumentStatus(str, Enum):
    UPLOADED = "Uploaded"
    PROCESSING = "Processing"
    COMPLETED = "Completed"
    FAILED = "Failed"


# -------------------- AUTH SCHEMAS --------------------
class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=100)


class UserProfileResponse(BaseModel):
    id: str
    full_name: str
    email: EmailStr
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfileResponse


# -------------------- DOCUMENT SCHEMAS --------------------
class DocumentResponse(BaseModel):
    id: str
    user_id: str
    document_name: str
    vehicle_model: str
    file_size_bytes: int
    page_count: int = 0
    chunk_count: int = 0
    processing_status: DocumentStatus
    error_message: Optional[str] = None
    uploaded_at: datetime
    processed_at: Optional[datetime] = None


class DocumentListResponse(BaseModel):
    documents: list[DocumentResponse]
    total: int


# -------------------- CHAT & RAG SCHEMAS --------------------
class SourceCitation(BaseModel):
    document_id: str
    document_name: str
    vehicle_model: str
    page_number: int
    excerpt: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=3000)
    session_id: Optional[str] = None
    vehicle_model_filter: Optional[str] = None


class ChatMessageResponse(BaseModel):
    id: str
    session_id: str
    role: str  # "user" or "assistant"
    content: str
    sources: list[SourceCitation] = []
    created_at: datetime


class ChatResponse(BaseModel):
    session_id: str
    session_title: str
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse


class ChatSessionResponse(BaseModel):
    id: str
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime


class ChatSessionDetailResponse(BaseModel):
    session: ChatSessionResponse
    messages: list[ChatMessageResponse]


# -------------------- COMPARISON SCHEMAS --------------------
class CompareRequest(BaseModel):
    vehicle_a: str = Field(..., min_length=2, max_length=120)
    vehicle_b: str = Field(..., min_length=2, max_length=120)
    comparison_type: str = Field(default="models", pattern="^(models|variants)$")
    focus_area: Optional[str] = Field(default=None, max_length=300)


class CompareResponse(BaseModel):
    vehicle_a: str
    vehicle_b: str
    comparison_markdown: str
    sources: list[SourceCitation] = []


# -------------------- RECOMMENDATION SCHEMAS --------------------
class RecommendationRequest(BaseModel):
    budget: str = Field(..., min_length=1, max_length=100)
    passengers: int = Field(..., ge=1, le=12)
    fuel_preference: str = Field(..., min_length=1, max_length=60)
    daily_usage: str = Field(..., min_length=1, max_length=200)
    performance_expectation: str = Field(..., min_length=1, max_length=200)
    safety_requirements: str = Field(..., min_length=1, max_length=200)
    comfort_tech_preferences: str = Field(..., min_length=1, max_length=300)


class RecommendationResponse(BaseModel):
    recommendation_markdown: str
    sources: list[SourceCitation] = []


# -------------------- DASHBOARD STATS --------------------
class DashboardStatsResponse(BaseModel):
    total_documents: int
    completed_documents: int
    processing_documents: int
    failed_documents: int
    total_chunks_indexed: int
    total_chat_sessions: int
    total_messages: int
    available_models: list[str]
