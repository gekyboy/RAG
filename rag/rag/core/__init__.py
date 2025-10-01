"""
Core module - Componenti fondamentali del sistema RAG.

Fornisce configurazione, logging, client Ollama e gestione eccezioni.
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

__all__ = [
    "PipelineConfig",
    "load_config",
    "save_config",
    "create_default_config",
    "get_logger",
    "setup_logging",
    "OllamaClient",
    "RAGException",
    "ConfigurationError",
    "OllamaError",
    "RetrievalError",
    "EnrichmentError",
    "GenerationError",
]
