"""
Indexing Pipeline orchestrator.
"""

from pathlib import Path
from typing import List, Dict, Any, Optional
import json

from ..core.logger import get_logger
from ..core.config import RetrievalConfig, OllamaConfig
from ..retrieval.hybrid_retriever import HybridRetriever

logger = get_logger(__name__)


class IndexingPipeline:
    """
    Pipeline per indicizzazione corpus.

    Input: enriched corpus JSONL
    Steps: load → build indices (TF-IDF, BM25, Embedding)
    Output: retriever pronto per query
    """

    def __init__(
        self,
        retrieval_config: Optional[RetrievalConfig] = None,
        ollama_config: Optional[OllamaConfig] = None,
    ):
        """Inizializza indexing pipeline."""
        self.retriever = HybridRetriever(retrieval_config, ollama_config)
        logger.info("Indexing pipeline inizializzata")

    def run(self, corpus_path: Path) -> HybridRetriever:
        """
        Esegue indexing pipeline.

        Args:
            corpus_path: Path corpus enriched JSONL

        Returns:
            Retriever indicizzato
        """
        logger.info(f"Indexing pipeline: {corpus_path}")

        # Carica corpus
        documents = []
        with open(corpus_path, "r", encoding="utf-8") as f:
            for line in f:
                documents.append(json.loads(line.strip()))

        logger.info(f"Caricati {len(documents)} documenti")

        # Costruisci indici
        self.retriever.add_documents(documents)

        logger.info("Indexing pipeline completata")
        return self.retriever
