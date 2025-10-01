#!/usr/bin/env python
"""
Menu interattivo CLI per RAG Clean (cross-platform).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from rag.core.logger import setup_logging, get_logger

logger = get_logger(__name__)


def print_menu():
    """Stampa menu principale."""
    print("\n" + "=" * 60)
    print(" RAG Clean - Menu Interattivo")
    print("=" * 60)
    print("\n1. Arricchisci corpus (enrichment)")
    print("2. Query singola")
    print("3. Query batch da file")
    print("4. Genera configurazione default")
    print("5. Esci")
    print("\n" + "=" * 60)


def enrich_corpus():
    """Wizard per enrichment."""
    print("\n--- Arricchimento Corpus ---")
    input_path = input("Path corpus input JSONL: ").strip()
    output_path = input("Path corpus output JSONL: ").strip()
    workers = input("Numero worker (default 4): ").strip() or "4"

    cmd = f"python scripts/enrich_corpus.py -i {input_path} -o {output_path} -w {workers}"
    print(f"\nEsecuzione: {cmd}\n")

    import subprocess
    subprocess.run(cmd, shell=True)


def query_single():
    """Wizard per query singola."""
    print("\n--- Query Singola ---")
    corpus_path = input("Path corpus enriched JSONL: ").strip()
    question = input("Domanda: ").strip()

    cmd = f"python scripts/query_rag.py -c {corpus_path} -q \"{question}\""
    print(f"\nEsecuzione: {cmd}\n")

    import subprocess
    subprocess.run(cmd, shell=True)


def query_batch():
    """Wizard per query batch."""
    print("\n--- Query Batch ---")
    corpus_path = input("Path corpus enriched JSONL: ").strip()
    questions_file = input("Path file domande JSON: ").strip()
    output_path = input("Path output risultati JSON: ").strip()

    cmd = f"python scripts/query_rag.py -c {corpus_path} -f {questions_file} -o {output_path}"
    print(f"\nEsecuzione: {cmd}\n")

    import subprocess
    subprocess.run(cmd, shell=True)


def generate_default_config():
    """Genera configurazione default."""
    from rag.core.config import create_default_config

    output_path = input("Path config output (default: configs/default.yaml): ").strip()
    if not output_path:
        output_path = "configs/default.yaml"

    config = create_default_config(output_path)
    print(f"\n✓ Configurazione default salvata in: {output_path}")


def main():
    """Main loop menu."""
    setup_logging(level="INFO", console=True)

    while True:
        print_menu()
        choice = input("Scelta: ").strip()

        if choice == "1":
            enrich_corpus()
        elif choice == "2":
            query_single()
        elif choice == "3":
            query_batch()
        elif choice == "4":
            generate_default_config()
        elif choice == "5":
            print("\nGrazie per aver usato RAG Clean!")
            return 0
        else:
            print("\nScelta non valida. Riprova.")


if __name__ == "__main__":
    sys.exit(main())
