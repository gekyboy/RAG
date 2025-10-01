"""
Core module - Componenti fondamentali del sistema RAG.

Fornisce configurazione, logging, client Ollama e gestione eccezioni.
Include anche logging strutturato, cache, sessioni e queue.
"""

from .config import PipelineConfig, load_config, save_config, create_default_config
from .logger import get_logger, setup_logging
from .ollama_client import OllamaClient
from .exceptions import (
    RAGException,
    ConfigurationError,
    OllamaError,
    RetrievalError,
    EnrichmentError,
    GenerationError,
)
from .logging_system import (
    StructuredLogger,
    CorrelationContext,
    get_structured_logger,
    get_current_correlation_id,
    log_conversation,
)
from .log_storage import (
    LogStorage,
    get_log_storage,
)
from .cache import (
    Cache,
    get_embedding_cache,
    get_query_cache,
    cache_embeddings,
    cache_query_results,
    cached,
)
from .session import (
    Message,
    Session,
    SessionManager,
    get_session_manager,
)
from .queue import (
    Priority,
    QueuedRequest,
    RateLimiter,
    RequestQueue,
    get_request_queue,
)

__all__ = [
    # Config
    "PipelineConfig",
    "load_config",
    "save_config",
    "create_default_config",
    # Logger
    "get_logger",
    "setup_logging",
    # Ollama
    "OllamaClient",
    # Exceptions
    "RAGException",
    "ConfigurationError",
    "OllamaError",
    "RetrievalError",
    "EnrichmentError",
    "GenerationError",
    # Structured Logging
    "StructuredLogger",
    "CorrelationContext",
    "get_structured_logger",
    "get_current_correlation_id",
    "log_conversation",
    # Log Storage
    "LogStorage",
    "get_log_storage",
    # Cache
    "Cache",
    "get_embedding_cache",
    "get_query_cache",
    "cache_embeddings",
    "cache_query_results",
    "cached",
    # Session
    "Message",
    "Session",
    "SessionManager",
    "get_session_manager",
    # Queue
    "Priority",
    "QueuedRequest",
    "RateLimiter",
    "RequestQueue",
    "get_request_queue",
]
