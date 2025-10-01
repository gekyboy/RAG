#!/usr/bin/env python
"""
CLI per arricchimento corpus JSONL.
"""

import sys
from pathlib import Path
import argparse

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from rag.core.logger import setup_logging, get_logger
from rag.core.config import load_config, PipelineConfig
from rag.pipeline.enrichment_pipeline import EnrichmentPipeline

logger = get_logger(__name__)


def main():
    parser = argparse.ArgumentParser(
        description="Arricchisce corpus JSONL con metadati, NER e grafo"
    )
    parser.add_argument(
        "--input", "-i",
        type=Path,
        required=True,
        help="Path corpus input JSONL"
    )
    parser.add_argument(
        "--output", "-o",
        type=Path,
        required=True,
        help="Path corpus output JSONL"
    )
    parser.add_argument(
        "--config", "-c",
        type=Path,
        help="Path configurazione YAML (opzionale)"
    )
    parser.add_argument(
        "--workers", "-w",
        type=int,
        default=4,
        help="Numero worker paralleli (default: 4)"
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Livello log (default: INFO)"
    )

    args = parser.parse_args()

    # Setup logging
    setup_logging(level=args.log_level, console=True)

    # Carica config
    if args.config:
        config = load_config(args.config)
    else:
        config = PipelineConfig()

    logger.info("=" * 60)
    logger.info("RAG Clean - Enrichment Corpus")
    logger.info("=" * 60)
    logger.info(f"Input:  {args.input}")
    logger.info(f"Output: {args.output}")
    logger.info(f"Workers: {args.workers}")

    # Verifica input
    if not args.input.exists():
        logger.error(f"File input non trovato: {args.input}")
        return 1

    # Run pipeline
    try:
        pipeline = EnrichmentPipeline(
            config.enrichment,
            config.ollama,
        )

        count = pipeline.run(
            args.input,
            args.output,
            max_workers=args.workers,
        )

        logger.info("=" * 60)
        logger.info(f"✓ Completato: {count} documenti arricchiti")
        logger.info("=" * 60)

        return 0

    except Exception as e:
        logger.error(f"Errore: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
