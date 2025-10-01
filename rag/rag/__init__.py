"""
RAG Clean - Sistema modulare per Retrieval-Augmented Generation.

Questo package fornisce un'architettura pulita e modulare per costruire
sistemi RAG con componenti intercambiabili per ingest, enrichment, retrieval,
generation e vectorstore.
"""

__version__ = "0.1.0"
__author__ = "RAG Clean Team"

# Core imports
from .core.config import PipelineConfig, load_config, save_config, create_default_config
from .core.logger import get_logger, setup_logging
from .core.ollama_client import OllamaClient
from .core.exceptions import RAGException, ConfigurationError, OllamaError

# Pipeline imports
from .pipeline.enrichment_pipeline import EnrichmentPipeline
from .pipeline.indexing_pipeline import IndexingPipeline
from .pipeline.query_pipeline import QueryPipeline

__all__ = [
    # Core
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
    # Pipelines
    "EnrichmentPipeline",
    "IndexingPipeline",
    "QueryPipeline",
]
