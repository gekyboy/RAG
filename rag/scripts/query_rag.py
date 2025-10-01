#!/usr/bin/env python
"""
CLI per query RAG.
"""

import sys
import json
from pathlib import Path
import argparse

sys.path.insert(0, str(Path(__file__).parent.parent))

from rag.core.logger import setup_logging, get_logger
from rag.core.config import load_config, PipelineConfig
from rag.pipeline.indexing_pipeline import IndexingPipeline
from rag.pipeline.query_pipeline import QueryPipeline

logger = get_logger(__name__)


def main():
    parser = argparse.ArgumentParser(
        description="Query RAG system"
    )
    parser.add_argument(
        "--corpus", "-c",
        type=Path,
        required=True,
        help="Path corpus enriched JSONL"
    )
    parser.add_argument(
        "--question", "-q",
        type=str,
        help="Singola domanda"
    )
    parser.add_argument(
        "--questions-file", "-f",
        type=Path,
        help="File JSON con lista domande"
    )
    parser.add_argument(
        "--output", "-o",
        type=Path,
        help="Path output risultati JSON"
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Path configurazione YAML"
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
    )

    args = parser.parse_args()

    setup_logging(level=args.log_level, console=True)

    # Verifica input
    if not args.question and not args.questions_file:
        logger.error("Specificare --question o --questions-file")
        return 1

    if not args.corpus.exists():
        logger.error(f"Corpus non trovato: {args.corpus}")
        return 1

    # Carica config
    config = load_config(args.config) if args.config else PipelineConfig()

    logger.info("=" * 60)
    logger.info("RAG Clean - Query System")
    logger.info("=" * 60)

    try:
        # 1. Indexing
        logger.info("Indicizzazione corpus...")
        indexing = IndexingPipeline(config.retrieval, config.ollama)
        retriever = indexing.run(args.corpus)

        # 2. Query pipeline
        query_pipeline = QueryPipeline(config, retriever)

        # 3. Esegui query
        questions = []
        if args.question:
            questions = [args.question]
        elif args.questions_file:
            with open(args.questions_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    questions = data
                elif isinstance(data, dict) and "questions" in data:
                    questions = data["questions"]

        results = []
        for i, q in enumerate(questions, 1):
            logger.info(f"\n[{i}/{len(questions)}] {q}")
            result = query_pipeline.run(q)
            results.append(result)

            print(f"\n{'='*60}")
            print(f"Risposta:")
            print(result['answer'])
            print(f"{'='*60}\n")

        # Salva risultati
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with open(args.output, "w", encoding="utf-8") as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            logger.info(f"Risultati salvati in {args.output}")

        return 0

    except Exception as e:
        logger.error(f"Errore: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
