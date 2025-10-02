"""
FastAPI application with REST endpoints for RAG system.
"""

from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, status, WebSocket
from fastapi.responses import JSONResponse
import uuid
import time
import json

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
from ..analytics.analytics_api import router as analytics_router
from .improvement_api import router as improvement_router
from .visualization_api import router as visualization_router
from ..monitoring.dashboard_api import router as monitoring_router
from ..analytics.conversation_logger import get_conversation_logger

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

# Include analytics router
app.include_router(analytics_router)

# Include improvement router
app.include_router(improvement_router)

# Include visualization router
app.include_router(visualization_router)

# Include monitoring router
app.include_router(monitoring_router)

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

        # Load configuration (use absolute path from this file)
        config_path = Path(__file__).parent.parent.parent / "configs" / "default.yaml"
        if not config_path.exists():
            logger.warning(f"Config not found at {config_path}, using defaults")
            _config = PipelineConfig()
        else:
            _config = load_config(config_path)

        # Initialize pipeline
        _pipeline = QueryPipeline(config=_config)

        # Try to load default corpus (use absolute path from __file__)
        default_corpus = Path(__file__).parent.parent.parent.parent / "data" / "corpus.quality.jsonl"
        if default_corpus.exists():
            try:
                # Check for force rebuild flag from environment
                import os
                force_rebuild = os.getenv("FORCE_REBUILD_INDEX", "0") == "1"

                if force_rebuild:
                    logger.info("⚙️  Force rebuild enabled via FORCE_REBUILD_INDEX")

                logger.info(f"Loading default corpus from {default_corpus}...")
                _pipeline.load_corpus(
                    str(default_corpus),
                    use_cache=True,
                    force_rebuild=force_rebuild
                )
                logger.info(f"✅ Pipeline initialized with {_pipeline.num_documents} documents")
            except Exception as e:
                logger.warning(f"Failed to load default corpus: {e}")
                logger.info("Pipeline initialized but not indexed. Use /api/initialize endpoint.")
        else:
            logger.warning(f"Default corpus not found at {default_corpus}")
            logger.info("Pipeline initialized but not indexed. Use /api/initialize endpoint.")

        # Initialize monitoring if config has monitoring section
        if hasattr(_config, 'monitoring') and _config.monitoring:
            try:
                from ..monitoring.metrics_collector import MetricsCollector
                from ..monitoring.system_monitor import SystemMonitor
                from ..monitoring.performance_tracker import PerformanceTracker
                from ..monitoring.dashboard_api import init_dashboard_api

                metrics = MetricsCollector(_config.monitoring.metrics_collector)
                system_mon = SystemMonitor(
                    metrics_collector=metrics,
                    ollama_host=_config.ollama.host,
                    cpu_threshold=_config.monitoring.system_monitor.cpu_threshold,
                    memory_threshold=_config.monitoring.system_monitor.memory_threshold,
                    gpu_threshold=_config.monitoring.system_monitor.gpu_threshold,
                    disk_threshold=_config.monitoring.system_monitor.disk_threshold,
                    ollama_timeout=_config.monitoring.system_monitor.ollama_timeout,
                )
                perf_tracker = PerformanceTracker(
                    metrics_collector=metrics,
                    max_queries_tracked=_config.monitoring.performance_tracker.max_queries_tracked,
                )

                init_dashboard_api(metrics, system_mon, perf_tracker)
                logger.info("✅ Monitoring system initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize monitoring: {e}")

        # Initialize conversation logger (triggers schema migration if needed)
        try:
            from ..analytics.conversation_logger import get_conversation_logger
            get_conversation_logger()
            logger.info("✅ Conversation logger initialized with schema migration")
        except Exception as e:
            logger.warning(f"Failed to initialize conversation logger: {e}")

        # Initialize visualization if pipeline is indexed
        if _pipeline and _pipeline.is_indexed:
            try:
                from .visualization_api import viz_state
                from ..visualization.embedding_projector import EmbeddingProjector
                from ..visualization.cluster_analyzer import ClusterAnalyzer
                from ..visualization.similarity_mapper import SimilarityMapper
                from ..visualization.viz_data_generator import VizDataGenerator

                # Initialize viz components
                viz_config = viz_state.config

                viz_state.projector = EmbeddingProjector(
                    cache_dir=viz_config.projection.cache_dir if viz_config.projection.cache_enabled else None,
                    cache_ttl_hours=viz_config.projection.cache_ttl_hours,
                    random_state=viz_config.projection.random_state,
                )

                viz_state.cluster_analyzer = ClusterAnalyzer(
                    random_state=viz_config.clustering.random_state,
                )

                viz_state.similarity_mapper = SimilarityMapper(
                    metric=viz_config.similarity.metric,
                )

                viz_state.viz_generator = VizDataGenerator(
                    max_documents=viz_config.max_documents,
                    include_text_preview=viz_config.include_text_preview,
                    preview_length=viz_config.preview_length,
                )

                # Get embeddings and documents from pipeline
                if hasattr(_pipeline.retriever, 'embedding') and _pipeline.retriever.embedding:
                    embedding_retriever = _pipeline.retriever.embedding

                    # Verify embeddings and documents exist
                    if hasattr(embedding_retriever, 'embeddings') and hasattr(embedding_retriever, 'documents'):
                        embeddings = embedding_retriever.embeddings
                        documents = embedding_retriever.documents

                        # Verify they're not empty
                        if embeddings is not None and len(embeddings) > 0 and documents is not None and len(documents) > 0:
                            viz_state.embeddings = embeddings
                            viz_state.documents = documents
                            logger.info(f"✅ Visualization initialized with {len(documents)} documents and embeddings shape {embeddings.shape}")
                        else:
                            logger.warning(f"⚠️ Embeddings or documents are empty: embeddings={len(embeddings) if embeddings is not None else 'None'}, documents={len(documents) if documents is not None else 'None'}")
                    else:
                        logger.warning(f"⚠️ EmbeddingRetriever missing embeddings or documents attributes. Has embeddings: {hasattr(embedding_retriever, 'embeddings')}, Has documents: {hasattr(embedding_retriever, 'documents')}")
                else:
                    logger.warning("⚠️ Pipeline retriever has no 'embedding' attribute or it's None")

            except Exception as e:
                logger.warning(f"Failed to initialize visualization: {e}")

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

    # Check if pipeline is indexed
    if not pipeline.is_indexed:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": "Pipeline not indexed",
                "message": "The RAG pipeline has not been initialized with documents",
                "suggestion": "Call POST /api/initialize to load a corpus",
                "example": 'curl -X POST http://localhost:8000/api/initialize',
            },
        )

    # Generate unique conversation ID and extract analytics fields
    conversation_id = None
    session_id = request.session_id or str(uuid.uuid4())
    user_id = request.user_id or "anonymous"

    # Track timing
    start_time = time.time()
    error_message = None

    # Start performance tracking
    query_id = str(uuid.uuid4())
    try:
        from ..monitoring.dashboard_api import get_performance_tracker
        perf_tracker = get_performance_tracker()
        if perf_tracker:
            perf_tracker.start_query(query_id=query_id, endpoint="/api/query")
    except Exception as perf_error:
        logger.warning(f"Failed to start performance tracking: {perf_error}")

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

        # Calculate latency
        latency_ms = int((time.time() - start_time) * 1000)

        # Log successful conversation to database
        try:
            conv_logger = get_conversation_logger()

            # Serialize contexts with proper type handling
            contexts_json = None
            if result.get("contexts"):
                try:
                    contexts_json = json.dumps([
                        {
                            "content": ctx.get("content", ""),
                            "score": float(ctx.get("score", 0.0)),  # Ensure float
                            "metadata": ctx.get("metadata", {})
                        }
                        for ctx in result.get("contexts", [])
                    ], default=str)  # Fallback to str for non-serializable types
                except Exception as json_err:
                    logger.error(f"Failed to serialize contexts: {json_err}", exc_info=True)
                    contexts_json = None

            # Serialize metadata with proper type handling
            metadata_json = None
            try:
                metadata_json = json.dumps(result.get("metadata", {}), default=str)
            except Exception as json_err:
                logger.error(f"Failed to serialize metadata: {json_err}", exc_info=True)
                metadata_json = "{}"

            conversation_id = conv_logger.log_conversation(
                session_id=session_id,
                user_id=user_id,
                correlation_id=session_id,  # Use session_id as correlation_id for consistent tracking
                question=request.question,
                answer=result["answer"],
                contexts=contexts_json,
                metadata=metadata_json,
                latency_ms=latency_ms,
                error=None,  # No error for successful query
                force_flush=True  # Immediately write to DB for reliability
            )
            logger.info(f"Successfully logged conversation {conversation_id} to analytics database")

            # Start background RAGAS evaluation (non-blocking)
            if conversation_id:
                try:
                    import threading
                    from ..evaluation.ragas_single_query import evaluate_single_query_simple

                    def evaluate_and_update():
                        """Background task to evaluate and update RAGAS scores."""
                        logger.info(f"🔬 Starting RAGAS evaluation for conversation {conversation_id}")
                        try:
                            # Extract context strings (try "content" first, fallback to "text")
                            context_strings = [
                                ctx.get("content", ctx.get("text", ""))
                                for ctx in result.get("contexts", [])
                            ]
                            logger.info(f"📝 Extracted {len(context_strings)} contexts for RAGAS (lengths: {[len(c) for c in context_strings[:3]]})")

                            # Evaluate with simple heuristics
                            scores = evaluate_single_query_simple(
                                question=request.question,
                                answer=result["answer"],
                                contexts=context_strings
                            )
                            logger.info(f"📊 RAGAS evaluation completed: {scores}")

                            # Update database with scores
                            conv_logger.update_ragas_scores(
                                correlation_id=conversation_id,
                                faithfulness=scores.get("faithfulness"),
                                answer_relevancy=scores.get("answer_relevancy"),
                                context_precision=scores.get("context_precision"),
                                context_recall=scores.get("context_recall")
                            )

                            logger.info(f"✅ RAGAS scores updated for conversation {conversation_id}: {scores}")

                        except Exception as eval_error:
                            logger.error(f"❌ Background RAGAS evaluation failed: {eval_error}", exc_info=True)

                    # Run in background thread (daemon so it doesn't block shutdown)
                    eval_thread = threading.Thread(
                        target=evaluate_and_update,
                        name=f"ragas-eval-{conversation_id}",
                        daemon=True
                    )
                    eval_thread.start()
                    logger.info(f"🧵 RAGAS evaluation thread started for conversation {conversation_id}")

                except Exception as thread_error:
                    logger.error(f"Failed to start RAGAS evaluation thread: {thread_error}", exc_info=True)

        except Exception as log_error:
            logger.error(
                f"CRITICAL: Failed to log conversation to analytics database: {log_error}",
                exc_info=True,
                extra={
                    "session_id": session_id,
                    "user_id": user_id,
                    "question_preview": request.question[:100],
                }
            )
            # Don't fail the query if logging fails, but make it very visible

        # Transform contexts to response model
        contexts = None
        if request.include_contexts and result.get("contexts"):
            contexts = [
                DocumentContext(
                    content=ctx.get("content", ctx.get("text", "")),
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

        # Record successful query to performance tracker
        try:
            from ..monitoring.dashboard_api import get_performance_tracker
            perf_tracker = get_performance_tracker()
            if perf_tracker:
                perf_tracker.end_query(
                    query_id=query_id,
                    status="success",
                    error=None
                )
        except Exception as perf_error:
            logger.warning(f"Failed to record successful query to performance tracker: {perf_error}")

        logger.info(f"Query completed successfully")
        return response

    except OllamaError as e:
        error_message = f"Ollama service error: {str(e)}"
        latency_ms = int((time.time() - start_time) * 1000)

        # Log failed query
        try:
            conv_logger = get_conversation_logger()
            conv_logger.log_conversation(
                session_id=session_id,
                user_id=user_id,
                question=request.question,
                answer="",  # No answer due to error
                contexts=None,
                metadata=json.dumps({"error_type": "OllamaError"}),
                latency_ms=latency_ms,
                error=error_message,
                force_flush=True  # Immediately write error to DB
            )
        except Exception as log_error:
            logger.error(f"Failed to log failed query: {log_error}", exc_info=True)

        # Record failed query to performance tracker
        try:
            from ..monitoring.dashboard_api import get_performance_tracker
            perf_tracker = get_performance_tracker()
            if perf_tracker:
                perf_tracker.end_query(
                    query_id=query_id,
                    status="error",
                    error=error_message
                )
        except Exception as perf_error:
            logger.warning(f"Failed to record failed query to performance tracker: {perf_error}")

        logger.error(f"Ollama error: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=error_message,
        )
    except RAGException as e:
        error_message = f"RAG pipeline error: {str(e)}"
        latency_ms = int((time.time() - start_time) * 1000)

        # Log failed query
        try:
            conv_logger = get_conversation_logger()
            conv_logger.log_conversation(
                session_id=session_id,
                user_id=user_id,
                question=request.question,
                answer="",
                contexts=None,
                metadata=json.dumps({"error_type": "RAGException"}),
                latency_ms=latency_ms,
                error=error_message,
                force_flush=True  # Immediately write error to DB
            )
        except Exception as log_error:
            logger.error(f"Failed to log failed query: {log_error}", exc_info=True)

        # Record failed query to performance tracker
        try:
            from ..monitoring.dashboard_api import get_performance_tracker
            perf_tracker = get_performance_tracker()
            if perf_tracker:
                perf_tracker.end_query(
                    query_id=query_id,
                    status="error",
                    error=error_message
                )
        except Exception as perf_error:
            logger.warning(f"Failed to record failed query to performance tracker: {perf_error}")

        logger.error(f"RAG error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_message,
        )
    except Exception as e:
        error_message = f"Internal server error: {str(e)}"
        latency_ms = int((time.time() - start_time) * 1000)

        # Log failed query
        try:
            conv_logger = get_conversation_logger()
            conv_logger.log_conversation(
                session_id=session_id,
                user_id=user_id,
                question=request.question,
                answer="",
                contexts=None,
                metadata=json.dumps({"error_type": "UnexpectedError"}),
                latency_ms=latency_ms,
                error=error_message,
                force_flush=True  # Immediately write error to DB
            )
        except Exception as log_error:
            logger.error(f"Failed to log failed query: {log_error}", exc_info=True)

        # Record failed query to performance tracker
        try:
            from ..monitoring.dashboard_api import get_performance_tracker
            perf_tracker = get_performance_tracker()
            if perf_tracker:
                perf_tracker.end_query(
                    query_id=query_id,
                    status="error",
                    error=error_message
                )
        except Exception as perf_error:
            logger.warning(f"Failed to record failed query to performance tracker: {perf_error}")

        logger.error(f"Unexpected error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_message,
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
            "pipeline": {
                "indexed": pipeline.is_indexed,
                "num_documents": pipeline.num_documents,
            },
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


@app.post(
    "/api/initialize",
    tags=["configuration"],
    summary="Initialize RAG pipeline with corpus",
    responses={
        200: {"description": "Pipeline initialized successfully"},
        400: {"model": ErrorResponse, "description": "Invalid corpus path"},
        500: {"model": ErrorResponse, "description": "Initialization failed"},
    },
)
async def initialize_pipeline(corpus_path: Optional[str] = None):
    """
    Initialize or reinitialize the RAG pipeline with a corpus.

    This endpoint loads documents from a JSONL file and builds the indices
    for TF-IDF, BM25, and embedding retrieval.

    Args:
        corpus_path: Path to .jsonl corpus file (default: ../data/corpus.quality.jsonl)

    Returns:
        Initialization status and statistics

    Example:
        ```bash
        curl -X POST http://localhost:8000/api/initialize \\
          -H "Content-Type: application/json" \\
          -d '{"corpus_path": "../data/corpus.quality.jsonl"}'
        ```
    """
    global _pipeline

    try:
        # Use default corpus if not provided (use absolute path from __file__)
        if corpus_path is None:
            corpus_path = str(Path(__file__).parent.parent.parent.parent / "data" / "corpus.quality.jsonl")

        logger.info(f"Initializing pipeline with corpus: {corpus_path}")

        # Verify pipeline exists
        pipeline = get_pipeline()

        # Load corpus
        pipeline.load_corpus(corpus_path)

        return {
            "status": "ok",
            "message": "Pipeline initialized successfully",
            "corpus_path": corpus_path,
            "num_documents": pipeline.num_documents,
            "indexed": pipeline.is_indexed,
        }

    except RAGException as e:
        logger.error(f"Initialization failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "Failed to initialize pipeline",
                "message": str(e),
                "suggestion": "Verify corpus path exists and is valid JSONL format",
            },
        )
    except Exception as e:
        logger.error(f"Unexpected initialization error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "Initialization failed",
                "message": str(e),
            },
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
# Evaluation Endpoints
# ============================================================================


@app.post(
    "/api/evaluation/generate-test-set",
    tags=["evaluation"],
    summary="Generate synthetic test set from corpus",
)
async def generate_test_set(
    corpus_path: str,
    output_path: str,
    num_questions: Optional[int] = None,
):
    """
    Generate synthetic test set from corpus using LLM.

    Args:
        corpus_path: Path to corpus JSONL file
        output_path: Path to save generated test set
        num_questions: Number of questions to generate (default from config)

    Returns:
        Generation status and validation report
    """
    try:
        from ..evaluation.synthetic_generator import SyntheticTestGenerator

        config = get_config()

        # Override num_questions if provided
        if num_questions:
            config.evaluation.synthetic.num_questions = num_questions

        generator = SyntheticTestGenerator(
            ollama_config=config.ollama,
            synthetic_config=config.evaluation.synthetic,
        )

        try:
            test_set = generator.generate_from_corpus(
                corpus_path=Path(corpus_path),
                output_path=Path(output_path),
            )

            validation_report = generator.validate_test_set(test_set)

            return {
                "status": "ok",
                "message": "Test set generated successfully",
                "output_path": output_path,
                "validation": validation_report,
            }

        finally:
            generator.close()

    except Exception as e:
        logger.error(f"Test set generation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Test set generation failed: {str(e)}",
        )


@app.post(
    "/api/evaluation/evaluate",
    tags=["evaluation"],
    summary="Run evaluation on test set",
)
async def run_evaluation(
    test_set_path: str,
    corpus_path: str,
    config_name: Optional[str] = None,
    output_path: Optional[str] = None,
):
    """
    Run comprehensive evaluation on test set.

    Computes RAGAS metrics (faithfulness, relevancy, precision, recall)
    and performance metrics (latency).

    Args:
        test_set_path: Path to test set JSONL
        corpus_path: Path to corpus JSONL
        config_name: Configuration name for identification
        output_path: Optional path to save results JSON

    Returns:
        Evaluation metrics and summary
    """
    try:
        from ..evaluation.test_pipeline import TestPipeline

        config = get_config()

        # Initialize query pipeline with corpus
        query_pipeline = QueryPipeline(config)
        query_pipeline.load_corpus(corpus_path)

        # Initialize test pipeline
        test_pipeline = TestPipeline(config, query_pipeline)

        try:
            metrics = test_pipeline.run_evaluation(
                test_set_path=Path(test_set_path),
                config_name=config_name or "api-evaluation",
                output_path=Path(output_path) if output_path else None,
            )

            return {
                "status": "ok",
                "message": "Evaluation completed successfully",
                "output_path": output_path,
                "metrics": {
                    "faithfulness": metrics.faithfulness,
                    "answer_relevancy": metrics.answer_relevancy,
                    "context_precision": metrics.context_precision,
                    "context_recall": metrics.context_recall,
                    "avg_latency_ms": metrics.avg_latency_ms,
                    "p95_latency_ms": metrics.p95_latency_ms,
                    "p99_latency_ms": metrics.p99_latency_ms,
                    "num_questions": metrics.num_questions,
                },
            }

        finally:
            test_pipeline.close()

    except Exception as e:
        logger.error(f"Evaluation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Evaluation failed: {str(e)}",
        )


@app.post(
    "/api/evaluation/baseline",
    tags=["evaluation"],
    summary="Create baseline from evaluation",
)
async def create_baseline(
    test_set_path: str,
    corpus_path: str,
    config_name: Optional[str] = None,
    output_path: Optional[str] = None,
):
    """
    Create baseline metrics from current evaluation.

    The baseline can be used for regression testing.

    Args:
        test_set_path: Path to test set JSONL
        corpus_path: Path to corpus JSONL
        config_name: Configuration name
        output_path: Path to save baseline JSON (default from config)

    Returns:
        Baseline metrics
    """
    try:
        from ..evaluation.test_pipeline import TestPipeline

        config = get_config()

        # Initialize pipelines
        query_pipeline = QueryPipeline(config)
        query_pipeline.load_corpus(corpus_path)

        test_pipeline = TestPipeline(config, query_pipeline)

        try:
            baseline = test_pipeline.create_baseline(
                test_set_path=Path(test_set_path),
                config_name=config_name or "api-baseline",
                output_path=Path(output_path) if output_path else None,
            )

            return {
                "status": "ok",
                "message": "Baseline created successfully",
                "output_path": output_path or str(config.evaluation.regression.baseline_path),
                "baseline": {
                    "faithfulness": baseline.faithfulness,
                    "answer_relevancy": baseline.answer_relevancy,
                    "context_precision": baseline.context_precision,
                    "context_recall": baseline.context_recall,
                    "avg_latency_ms": baseline.avg_latency_ms,
                    "num_questions": baseline.num_questions,
                    "git_commit": baseline.git_commit,
                },
            }

        finally:
            test_pipeline.close()

    except Exception as e:
        logger.error(f"Baseline creation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Baseline creation failed: {str(e)}",
        )


@app.post(
    "/api/evaluation/regression",
    tags=["evaluation"],
    summary="Run regression test against baseline",
)
async def run_regression_test(
    test_set_path: str,
    corpus_path: str,
    baseline_path: Optional[str] = None,
    config_name: Optional[str] = None,
):
    """
    Run regression test against baseline metrics.

    Detects quality or performance degradation.

    Args:
        test_set_path: Path to test set JSONL
        corpus_path: Path to corpus JSONL
        baseline_path: Path to baseline JSON (default from config)
        config_name: Configuration name

    Returns:
        Regression test results with alerts
    """
    try:
        from ..evaluation.test_pipeline import TestPipeline

        config = get_config()

        # Initialize pipelines
        query_pipeline = QueryPipeline(config)
        query_pipeline.load_corpus(corpus_path)

        test_pipeline = TestPipeline(config, query_pipeline)

        try:
            result = test_pipeline.run_regression_test(
                test_set_path=Path(test_set_path),
                baseline_path=Path(baseline_path) if baseline_path else None,
                config_name=config_name or "api-regression",
            )

            return {
                "status": "ok",
                "passed": result.passed,
                "message": "Regression test passed" if result.passed else "Regression test failed",
                "deltas": {
                    "faithfulness": result.delta_faithfulness,
                    "answer_relevancy": result.delta_answer_relevancy,
                    "context_precision": result.delta_context_precision,
                    "context_recall": result.delta_context_recall,
                    "latency_percent": result.delta_latency,
                },
                "alerts": result.alerts,
                "current": {
                    "faithfulness": result.current.faithfulness,
                    "answer_relevancy": result.current.answer_relevancy,
                    "context_precision": result.current.context_precision,
                    "context_recall": result.current.context_recall,
                    "avg_latency_ms": result.current.avg_latency_ms,
                },
                "baseline": {
                    "faithfulness": result.baseline.faithfulness,
                    "answer_relevancy": result.baseline.answer_relevancy,
                    "context_precision": result.baseline.context_precision,
                    "context_recall": result.baseline.context_recall,
                    "avg_latency_ms": result.baseline.avg_latency_ms,
                },
            }

        finally:
            test_pipeline.close()

    except Exception as e:
        logger.error(f"Regression test failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Regression test failed: {str(e)}",
        )


# ============================================================================
# Error Handlers
# ============================================================================


@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handle HTTP exceptions with support for both string and dict detail."""
    # Handle both string and dict detail
    if isinstance(exc.detail, dict):
        # Extract error message from dict
        error_msg = exc.detail.get("error") or exc.detail.get("message") or "Unknown error"
        # Use remaining fields as details
        details = {k: v for k, v in exc.detail.items() if k not in ["error", "message"]}
        if not details:
            details = None
    else:
        # String detail
        error_msg = str(exc.detail)
        details = None

    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=error_msg,
            details=details,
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
