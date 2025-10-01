"""
Esempio 1: Uso basico RAG Clean
"""

from pathlib import Path
from rag.core.config import PipelineConfig
from rag.pipeline.enrichment_pipeline import EnrichmentPipeline
from rag.pipeline.indexing_pipeline import IndexingPipeline
from rag.pipeline.query_pipeline import QueryPipeline


def main():
    # 1. Configurazione
    print("1. Caricamento configurazione...")
    config = PipelineConfig()  # Default config

    # 2. Enrichment (solo prima volta)
    print("\n2. Enrichment corpus...")
    enrichment = EnrichmentPipeline(config.enrichment, config.ollama)

    input_corpus = Path("data/corpus/corpus.quality.jsonl")
    enriched_corpus = Path("data/enriched/corpus.enriched.jsonl")

    if not enriched_corpus.exists():
        enrichment.run(input_corpus, enriched_corpus)
    else:
        print("   Corpus già arricchito, skip")

    # 3. Indexing
    print("\n3. Indexing corpus...")
    indexing = IndexingPipeline(config.retrieval, config.ollama)
    retriever = indexing.run(enriched_corpus)

    # 4. Query
    print("\n4. Query RAG...")
    query_pipeline = QueryPipeline(config, retriever)

    question = "Qual è il limite di luminosità per il controllo visivo?"
    result = query_pipeline.run(question)

    # 5. Risultati
    print("\n" + "=" * 60)
    print(f"Domanda: {result['question']}")
    print(f"\nRisposta:\n{result['answer']}")
    print(f"\nContesti utilizzati: {result['metadata']['num_contexts']}")
    print("=" * 60)


if __name__ == "__main__":
    main()
