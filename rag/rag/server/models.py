"""
Pydantic models for FastAPI request/response validation.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


# ============================================================================
# Request Models
# ============================================================================


class QueryRequest(BaseModel):
    """Request model for RAG query."""

    question: str = Field(
        ...,
        description="User question to query RAG system",
        min_length=1,
        examples=["What is the luminosity limit?"]
    )
    top_k: int = Field(
        default=5,
        description="Number of documents to retrieve",
        ge=1,
        le=20
    )
    temperature: Optional[float] = Field(
        default=None,
        description="LLM temperature (overrides config)",
        ge=0.0,
        le=2.0
    )
    include_contexts: bool = Field(
        default=True,
        description="Include retrieved contexts in response"
    )
    session_id: Optional[str] = Field(
        default=None,
        description="Optional session ID for analytics tracking"
    )
    user_id: Optional[str] = Field(
        default=None,
        description="Optional user ID for analytics tracking"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "question": "What is the luminosity limit?",
                "top_k": 5,
                "temperature": 0.1,
                "include_contexts": True,
                "session_id": "session_123",
                "user_id": "user_456"
            }
        }


class ChatMessage(BaseModel):
    """Single chat message for WebSocket."""

    message: str = Field(
        ...,
        description="Chat message content",
        min_length=1
    )
    session_id: Optional[str] = Field(
        default=None,
        description="Optional session ID for context tracking"
    )


# ============================================================================
# Response Models
# ============================================================================


class DocumentContext(BaseModel):
    """Retrieved document context."""

    content: str = Field(..., description="Document content")
    score: float = Field(..., description="Relevance score", ge=0.0, le=1.0)
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Document metadata"
    )


class QueryMetadata(BaseModel):
    """Metadata about query execution."""

    num_contexts: int = Field(..., description="Number of contexts retrieved")
    was_regenerated: bool = Field(
        ...,
        description="Whether answer was regenerated after validation"
    )
    regeneration_attempts: int = Field(
        ...,
        description="Number of regeneration attempts",
        ge=0
    )
    retriever_config: Dict[str, Any] = Field(
        default_factory=dict,
        description="Retriever configuration used"
    )


class QueryResponse(BaseModel):
    """Response model for RAG query."""

    question: str = Field(..., description="Original question")
    answer: str = Field(..., description="Generated answer")
    contexts: Optional[List[DocumentContext]] = Field(
        default=None,
        description="Retrieved contexts (if requested)"
    )
    metadata: QueryMetadata = Field(..., description="Query execution metadata")

    class Config:
        json_schema_extra = {
            "example": {
                "question": "What is the luminosity limit?",
                "answer": "The luminosity limit is approximately 10^38 erg/s...",
                "contexts": [
                    {
                        "content": "The Eddington luminosity limit...",
                        "score": 0.92,
                        "metadata": {"doc_id": "doc_123"}
                    }
                ],
                "metadata": {
                    "num_contexts": 5,
                    "was_regenerated": False,
                    "regeneration_attempts": 0,
                    "retriever_config": {
                        "top_k": 5,
                        "weights": {
                            "tfidf": 0.3,
                            "bm25": 0.3,
                            "embedding": 0.4
                        }
                    }
                }
            }
        }


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = Field(..., description="Service status", examples=["ok", "error"])
    ollama_connected: bool = Field(..., description="Whether Ollama is reachable")
    models_available: List[str] = Field(
        default_factory=list,
        description="Available Ollama models"
    )
    config: Dict[str, Any] = Field(
        default_factory=dict,
        description="Current configuration summary"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "status": "ok",
                "ollama_connected": True,
                "models_available": ["llama3:8b", "bge-m3:latest"],
                "config": {
                    "embedding_model": "bge-m3:latest",
                    "generation_model": "llama3:8b",
                    "top_k": 5
                }
            }
        }


class ErrorResponse(BaseModel):
    """Error response model."""

    error: str = Field(..., description="Error message")
    details: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Additional error details"
    )
    status_code: int = Field(..., description="HTTP status code")

    class Config:
        json_schema_extra = {
            "example": {
                "error": "Query execution failed",
                "details": {"reason": "Ollama connection timeout"},
                "status_code": 500
            }
        }


# ============================================================================
# WebSocket Models
# ============================================================================


class StreamChunk(BaseModel):
    """Streaming response chunk."""

    type: str = Field(
        ...,
        description="Chunk type",
        examples=["token", "context", "metadata", "done"]
    )
    content: str = Field(default="", description="Chunk content")
    data: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Additional chunk data"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "type": "token",
                "content": "The answer ",
                "data": None
            }
        }
