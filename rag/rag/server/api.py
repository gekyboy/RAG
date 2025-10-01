"""
FastAPI application with REST endpoints for RAG system.
"""

from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, status, WebSocket
from fastapi.responses import JSONResponse
import uuid

from .models import (
    QueryRequest,
    QueryResponse,
    HealthResponse,
    ErrorResponse,
    DocumentContext,
    QueryMetadata,
)
from .middleware import setup_middleware
from .websocket import handle_websocket_chat
from ..core.config import load_config, PipelineConfig
from ..core.logger import get_logger
from ..core.exceptions import RAGException, OllamaError
from ..pipeline.query_pipeline import QueryPipeline

logger = get_logger(__name__)

# ============================================================================
# Application Setup
# ============================================================================

app = FastAPI(
    title="RAG System API",
    description="Production-ready RAG system with retrieval, generation, and validation",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Setup CORS and error handling middleware
setup_middleware(app)

# Global state
_pipeline: Optional[QueryPipeline] = None
_config: Optional[PipelineConfig] = None


# ============================================================================
# Lifecycle Events
# ============================================================================


@app.on_event("startup")
async def startup_event():
    """Initialize RAG pipeline on startup."""
    global _pipeline, _config

    try:
        logger.info("Initializing RAG system...")

        # Load configuration
        config_path = Path("configs/default.yaml")
        if not config_path.exists():
            logger.warning(f"Config not found at {config_path}, using defaults")
            _config = PipelineConfig()
        else:
            _config = load_config(config_path)

        # Initialize pipeline
        _pipeline = QueryPipeline(config=_config)

        logger.info("RAG system initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize RAG system: {e}")
        # Don't fail startup, but endpoints will return errors
        _pipeline = None
        _config = None


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    global _pipeline
    logger.info("Shutting down RAG system...")
    _pipeline = None


# ============================================================================
# Helper Functions
# ============================================================================


def get_pipeline() -> QueryPipeline:
    """
    Get initialized pipeline or raise error.

    Returns:
        QueryPipeline instance

    Raises:
        HTTPException: If pipeline not initialized
    """
    if _pipeline is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG pipeline not initialized. Check server logs.",
        )
    return _pipeline


def get_config() -> PipelineConfig:
    """
    Get configuration or raise error.

    Returns:
        PipelineConfig instance

    Raises:
        HTTPException: If config not loaded
    """
    if _config is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Configuration not loaded. Check server logs.",
        )
    return _config


# ============================================================================
# REST Endpoints
# ============================================================================


@app.get("/", tags=["general"])
async def root():
    """Root endpoint with API information."""
    return {
        "service": "RAG System API",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "health": "/health",
            "query": "/api/query",
            "metadata": "/api/metadata",
            "chat": "/ws/chat",
            "docs": "/docs",
        },
    }


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["monitoring"],
    summary="Health check endpoint",
)
async def health_check():
    """
    Check system health and Ollama connectivity.

    Returns health status, Ollama connection status, and available models.
    """
    try:
        config = get_config()
        pipeline = get_pipeline()

        # Check Ollama connectivity
        try:
            models = pipeline.llm_generator.client.list_models()
            ollama_connected = True
        except Exception as e:
            logger.warning(f"Ollama health check failed: {e}")
            models = []
            ollama_connected = False

        return HealthResponse(
            status="ok" if ollama_connected else "degraded",
            ollama_connected=ollama_connected,
            models_available=models,
            config={
                "embedding_model": config.ollama.embedding_model,
                "generation_model": config.ollama.generation_model,
                "top_k": config.retrieval.top_k,
                "temperature": config.generation.llm.temperature,
            },
        )
    except HTTPException:
        # Pipeline not initialized
        return HealthResponse(
            status="error",
            ollama_connected=False,
            models_available=[],
            config={},
        )


@app.post(
    "/api/query",
    response_model=QueryResponse,
    tags=["rag"],
    summary="Query RAG system",
    responses={
        200: {"description": "Successful query response"},
        400: {"model": ErrorResponse, "description": "Invalid request"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
        503: {"model": ErrorResponse, "description": "Service unavailable"},
    },
)
async def query_rag(request: QueryRequest):
    """
    Execute RAG query and return answer with contexts.

    The query pipeline performs:
    1. Document retrieval using hybrid search
    2. Prompt construction with contexts
    3. LLM generation
    4. Response validation and optional regeneration

    Args:
        request: Query request with question and parameters

    Returns:
        QueryResponse with answer, contexts, and metadata

    Raises:
        HTTPException: If query fails
    """
    pipeline = get_pipeline()
    config = get_config()

    try:
        logger.info(f"Processing query: {request.question[:100]}...")

        # Update config if temperature override provided
        if request.temperature is not None:
            pipeline.llm_generator.config.temperature = request.temperature

        # Update retrieval top_k if different from default
        if request.top_k != config.retrieval.top_k:
            pipeline.retriever.top_k = request.top_k

        # Execute pipeline
        result = pipeline.run(request.question)

        # Transform contexts to response model
        contexts = None
        if request.include_contexts and result.get("contexts"):
            contexts = [
                DocumentContext(
                    content=ctx.get("content", ""),
                    score=ctx.get("score", 0.0),
                    metadata=ctx.get("metadata", {}),
                )
                for ctx in result["contexts"]
            ]

        # Transform metadata
        metadata = QueryMetadata(
            num_contexts=result["metadata"]["num_contexts"],
            was_regenerated=result["metadata"]["was_regenerated"],
            regeneration_attempts=result["metadata"]["regeneration_attempts"],
            retriever_config=result["metadata"]["retriever_config"],
        )

        response = QueryResponse(
            question=result["question"],
            answer=result["answer"],
            contexts=contexts,
            metadata=metadata,
        )

        logger.info(f"Query completed successfully")
        return response

    except OllamaError as e:
        logger.error(f"Ollama error: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Ollama service error: {str(e)}",
        )
    except RAGException as e:
        logger.error(f"RAG error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"RAG pipeline error: {str(e)}",
        )
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}",
        )


@app.get(
    "/api/metadata",
    tags=["configuration"],
    summary="Get system metadata",
)
async def get_metadata():
    """
    Get current system configuration and metadata.

    Returns configuration details, retriever settings, and model information.
    """
    try:
        config = get_config()
        pipeline = get_pipeline()

        return {
            "ollama": {
                "host": config.ollama.host,
                "embedding_model": config.ollama.embedding_model,
                "generation_model": config.ollama.generation_model,
                "timeout": config.ollama.timeout,
                "max_retries": config.ollama.max_retries,
            },
            "retrieval": {
                "top_k": config.retrieval.top_k,
                "weights": {
                    "tfidf": config.retrieval.weights.tfidf,
                    "bm25": config.retrieval.weights.bm25,
                    "embedding": config.retrieval.weights.embedding,
                },
                "use_reranker": config.retrieval.use_reranker,
            },
            "generation": {
                "temperature": config.generation.llm.temperature,
                "top_p": config.generation.llm.top_p,
                "max_tokens": config.generation.llm.max_tokens,
                "stream": config.generation.llm.stream,
                "validation_enabled": config.generation.validation.enabled,
                "max_regenerations": config.generation.validation.max_regenerations,
            },
            "prompt": {
                "template": config.generation.prompt.template,
                "include_citations": config.generation.prompt.include_citations,
                "max_context_length": config.generation.prompt.max_context_length,
            },
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving metadata: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


# ============================================================================
# WebSocket Endpoint
# ============================================================================


@app.websocket("/ws/chat")
async def websocket_chat_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for streaming RAG chat.

    Clients can send JSON messages:
    ```json
    {
        "message": "What is the luminosity limit?",
        "session_id": "optional-session-id"
    }
    ```

    Server streams back chunks:
    - type="status": Status updates
    - type="contexts": Retrieved contexts
    - type="token": Individual response tokens
    - type="done": Query complete with metadata
    - type="error": Error occurred
    """
    pipeline = get_pipeline()
    client_id = str(uuid.uuid4())

    await handle_websocket_chat(websocket, pipeline, client_id)


# ============================================================================
# Error Handlers
# ============================================================================


@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handle HTTP exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=exc.detail,
            details=None,
            status_code=exc.status_code,
        ).model_dump(),
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle unexpected exceptions."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            error="Internal server error",
            details={"message": str(exc)},
            status_code=500,
        ).model_dump(),
    )
