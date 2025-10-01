"""
Pipeline module - Pipeline orchestrator per workflow RAG.

Fornisce pipeline per enrichment, indexing e query con composizione modulare.
"""

from .enrichment_pipeline import EnrichmentPipeline
from .indexing_pipeline import IndexingPipeline
from .query_pipeline import QueryPipeline

__all__ = [
    "EnrichmentPipeline",
    "IndexingPipeline",
    "QueryPipeline",
]
