"""
Enrichment Pipeline orchestrator.
"""

from pathlib import Path
from typing import List, Dict, Any, Optional
import json

from ..core.logger import get_logger
from ..core.config import EnrichmentConfig, OllamaConfig
from ..enrichment.metadata_enricher import MetadataEnricher

logger = get_logger(__name__)


class EnrichmentPipeline:
    """
    Pipeline per arricchimento corpus.

    Input: corpus JSONL
    Steps: structural metadata → NER → graph
    Output: enriched corpus JSONL
    """

    def __init__(
        self,
        enrichment_config: Optional[EnrichmentConfig] = None,
        ollama_config: Optional[OllamaConfig] = None,
    ):
        """Inizializza enrichment pipeline."""
        self.enricher = MetadataEnricher(enrichment_config, ollama_config)
        logger.info("Enrichment pipeline inizializzata")

    def run(
        self,
        input_path: Path,
        output_path: Path,
        max_workers: Optional[int] = None,
    ) -> int:
        """
        Esegue enrichment pipeline.

        Args:
            input_path: Corpus input JSONL
            output_path: Corpus output JSONL
            max_workers: Worker paralleli

        Returns:
            Numero documenti elaborati
        """
        logger.info(f"Enrichment pipeline: {input_path} -> {output_path}")

        count = self.enricher.enrich_corpus_jsonl(
            input_path,
            output_path,
            max_workers,
        )

        logger.info(f"Enrichment pipeline completata: {count} documenti")
        return count
