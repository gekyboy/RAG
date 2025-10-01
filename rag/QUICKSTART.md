# RAG Clean - Quick Start Guide

## 1. Installazione

```bash
cd rag_clean
pip install -e .
```

## 2. Prerequisiti

- **Ollama** in esecuzione su `http://localhost:11434`
- Modelli richiesti:
  ```bash
  ollama pull bge-m3:latest
  ollama pull llama3:8b
  ```

## 3. Preparazione Dati

Crea un corpus in formato JSONL. Ogni riga è un documento JSON:

```json
{"text": "Contenuto documento...", "metadata": {"source": "path/to/file.pdf"}}
```

Esempio: `data/corpus/corpus.quality.jsonl`

## 4. Workflow Completo

### Opzione A: CLI Scripts (Consigliato)

#### Step 1: Arricchimento Corpus

```bash
python scripts/enrich_corpus.py \
  --input data/corpus/corpus.quality.jsonl \
  --output data/enriched/corpus.enriched.jsonl \
  --workers 4
```

Questo aggiunge:
- Metadati strutturali (tipo doc, capitolo, revisione)
- Entità NER (norme, codici, valori)
- Relazioni grafo (PS → IL → MR → WO)

#### Step 2: Query RAG

```bash
python scripts/query_rag.py \
  --corpus data/enriched/corpus.enriched.jsonl \
  --question "Qual è il limite di luminosità per il controllo visivo?"
```

**Batch queries:**

```bash
python scripts/query_rag.py \
  --corpus data/enriched/corpus.enriched.jsonl \
  --questions-file tests/qa_test_suite.json \
  --output results/answers.json
```

### Opzione B: Menu Interattivo

```bash
python scripts/interactive_menu.py
```

Segui il wizard per:
1. Arricchire corpus
2. Query singola
3. Query batch
4. Generare config default

### Opzione C: Python API

```python
from pathlib import Path
from rag.core.config import PipelineConfig, load_config
from rag.pipeline import EnrichmentPipeline, IndexingPipeline, QueryPipeline

# 1. Config
config = load_config("configs/default.yaml")

# 2. Enrichment (una volta sola)
enrichment = EnrichmentPipeline(config.enrichment, config.ollama)
enrichment.run(
    Path("data/corpus/corpus.quality.jsonl"),
    Path("data/enriched/corpus.enriched.jsonl")
)

# 3. Indexing
indexing = IndexingPipeline(config.retrieval, config.ollama)
retriever = indexing.run(Path("data/enriched/corpus.enriched.jsonl"))

# 4. Query
query_pipeline = QueryPipeline(config, retriever)
result = query_pipeline.run("Tua domanda qui")

print(result['answer'])
```

## 5. Configurazioni Predefinite

### Default (bilanciato)
```bash
--config configs/default.yaml
```

### Fast (velocità > qualità)
```bash
--config configs/fast.yaml
```
- No LLM NER
- No embedding retrieval
- Risposte più brevi

### Quality (qualità > velocità)
```bash
--config configs/quality.yaml
```
- LLM NER completo
- Embedding + reranking
- Validazione risposte
- Più contesto

## 6. Personalizzazione Config

Crea `my_config.yaml`:

```yaml
ollama:
  host: http://localhost:11434
  embedding_model: bge-m3:latest
  generation_model: llama3:8b

retrieval:
  top_k: 5
  weights:
    tfidf: 0.3
    bm25: 0.3
    embedding: 0.4

generation:
  prompt:
    template: detailed
    include_citations: true
  llm:
    temperature: 0.1
    max_tokens: 500
```

Usa:
```bash
python scripts/query_rag.py --config my_config.yaml ...
```

## 7. Struttura Output

### Enriched Corpus

```json
{
  "text": "...",
  "metadata": {
    "source": "IL-08_21.pdf",
    "enhanced": {
      "structural": {
        "doc_id": "IL-08-21",
        "doc_type": "Istruzione Lavoro",
        "chapter": "08",
        "revision": "01"
      },
      "entities": {
        "norme_tecniche": ["UNI EN ISO 9712"],
        "valori_numerici": ["500 lx"],
        "codici_documento": ["MR-08_45"]
      },
      "domain": {
        "category": "Istruzione Lavoro",
        "keywords": ["controllo", "saldatura"]
      }
    },
    "graph": {
      "references_to": ["MR-08_45"],
      "referenced_by": ["PS-08_06"]
    }
  }
}
```

### Query Result

```json
{
  "question": "Qual è il limite di luminosità?",
  "answer": "Secondo IL-08_21, il limite minimo è 500 lx...",
  "contexts": [
    {
      "text": "...",
      "score": 0.95,
      "retriever": "hybrid_rrf",
      "metadata": {"source": "IL-08_21.pdf"}
    }
  ],
  "metadata": {
    "num_contexts": 5,
    "was_regenerated": false,
    "regeneration_attempts": 0
  }
}
```

## 8. Testing

```bash
# Run all tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=rag --cov-report=html

# Specific test
pytest tests/unit/test_ner.py -v
```

## 9. Troubleshooting

**Ollama non raggiungibile:**
```bash
# Verifica Ollama
curl http://localhost:11434/api/tags

# Avvia Ollama se necessario
ollama serve
```

**Modelli mancanti:**
```bash
ollama list
ollama pull bge-m3:latest
ollama pull llama3:8b
```

**Import errors:**
```bash
# Reinstalla in modalità editable
pip install -e .
```

**Memory errors con grandi corpus:**
- Riduci `parallel_workers` in config
- Usa configurazione `fast.yaml`
- Processa in batch più piccoli

## 10. Best Practices

1. **Enrichment una volta sola** - Salva corpus enriched, riutilizza per query multiple
2. **Config per use case** - Fast per sperimentazione, Quality per produzione
3. **Logging** - Imposta `level: DEBUG` in config per troubleshooting
4. **Validazione** - Testa con domande note prima del deployment
5. **Versioning** - Traccia quale config/corpus/modello per ogni risultato

## Prossimi Passi

- Leggi [Architecture](docs/architecture.md) per capire il design
- Esplora `examples/` per pattern avanzati
- Personalizza prompt in `rag/generation/prompt_builder.py`
- Estendi con custom retrievers/enrichers

Buon RAG! 🚀
