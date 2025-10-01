# RAG Clean - Sistema Modulare per Retrieval-Augmented Generation

Sistema RAG con architettura pulita e modulare per documenti tecnici industriali.

## Caratteristiche

- ✅ **Architettura Modulare**: Componenti intercambiabili con interfacce chiare
- ✅ **KISS Principle**: Semplicità e manutenibilità come priorità
- ✅ **Type Safety**: Type hints completi + validazione Pydantic
- ✅ **Testabilità**: Unit test completi per ogni modulo
- ✅ **Configurabilità**: YAML per tutte le configurazioni
- ✅ **Cross-platform**: Python puro, niente script .bat
- ✅ **Logging Centralizzato**: Debug e monitoraggio facili
- ✅ **Documentazione Completa**: Docstring, API reference, user guide

## Struttura

```
rag_clean/
├── rag/                    # Package principale
│   ├── core/              # Config, logging, Ollama client, exceptions
│   ├── ingest/            # PDF processor, chunker
│   ├── enrichment/        # NER, graph builder, metadata enricher
│   ├── retrieval/         # TF-IDF, BM25, embedding, hybrid retriever
│   ├── generation/        # Prompt builder, LLM generator, validator
│   ├── vectorstores/      # ChromaDB, FAISS, Qdrant
│   ├── chat/              # Session manager, archiver
│   └── pipeline/          # Enrichment, indexing, query pipelines
├── configs/               # Configurazioni YAML
├── scripts/               # CLI tools
├── tests/                 # Unit e integration tests
├── examples/              # Esempi di utilizzo
└── docs/                  # Documentazione
```

## Installazione

```bash
cd rag_clean
pip install -e .
```

## Quick Start

### 1. Arricchire un corpus

```bash
rag-enrich --input data/corpus/corpus.quality.jsonl --output data/enriched/corpus.enriched.jsonl
```

### 2. Costruire indice vettoriale

```bash
rag-index --corpus data/enriched/corpus.enriched.jsonl --vectorstore chroma --output data/indices/chroma_index
```

### 3. Query RAG

```bash
rag-query --index data/indices/chroma_index --question "Qual è il limite di luminosità per il controllo visivo?"
```

### 4. Menu interattivo

```bash
rag-menu
```

## Sviluppo

### Setup ambiente

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
```

### Test

```bash
pytest tests/ -v --cov=rag
```

### Lint

```bash
black rag/
isort rag/
flake8 rag/
mypy rag/
```

## Configurazione

Vedere `configs/` per esempi di configurazione YAML per:
- Enrichment (NER, grafo)
- Retrieval (pesi, top_k)
- Generation (modello LLM, temperature)
- Pipeline complete

## Documentazione

- [Architecture](docs/architecture.md)
- [API Reference](docs/api_reference.md)
- [User Guide](docs/user_guide.md)

## Licenza

MIT
