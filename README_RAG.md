# OVV RAG: Sistema RAG Ottimizzato per Documentazione Tecnica

Sistema di Retrieval-Augmented Generation (RAG) ottimizzato per la documentazione tecnica industriale di OVV, con supporto per multiple configurazioni di vector store e modelli di embedding.

## 🌟 Caratteristiche principali

- **Vettorializzazione multi-backend**: ChromaDB, FAISS-HNSW, Qdrant
- **Modelli di embedding**: bge-m3, EmbeddingGemma
- **Chunking avanzato**: Ibrido (strutturale + semantico)
- **Arricchimento dati**: Named Entity Recognition, Knowledge Graph, Metadati strutturati
- **Retrieval ottimizzato**: Ricerca ibrida (dense + sparse), reranking
- **Generazione con LLM**: llama3:8b, phi3:mini
- **Validazione risposte**: Verifica automatica dei termini richiesti
- **Archiviazione standardizzata**: Formato JSON con metadati completi

## 📋 Requisiti

- Python 3.10+
- [Ollama](https://ollama.ai/) per l'esecuzione locale dei modelli
- Modelli richiesti:
  - `bge-m3:latest` o `embeddinggemma:latest` (embedding)
  - `llama3:8b` o `phi3:mini` (generazione)

## 🚀 Installazione

```bash
# Clona il repository
git clone https://github.com/tuoorganizzazione/ovv_rag.git
cd ovv_rag

# Installa le dipendenze
pip install -r requirements.txt

# Verifica l'installazione
python scripts/verify_setup.py
```

## ⚙️ Configurazione

Il sistema supporta diverse configurazioni ottimizzate per diversi casi d'uso:

| Configurazione | Vector Store | Embedding Model | Ottimizzato per |
|---------------|--------------|----------------|-----------------|
| HIGH          | ChromaDB     | bge-m3         | Qualità         |
| HIGH Gemma    | ChromaDB     | EmbeddingGemma | Qualità         |
| MEDIUM        | Qdrant       | bge-m3         | Bilanciato      |
| MEDIUM Gemma  | Qdrant       | EmbeddingGemma | Bilanciato      |
| SMALL         | FAISS-HNSW   | bge-m3         | Performance     |
| SMALL Gemma   | FAISS-HNSW   | EmbeddingGemma | Performance     |

I file di configurazione si trovano nella directory `configs/`:
- `high_chroma.yaml`: Configurazione ChromaDB ottimizzata
- `medium_qdrant.yaml`: Configurazione Qdrant ottimizzata
- `small_faiss_hnsw.yaml`: Configurazione FAISS-HNSW ottimizzata

## 🔄 Flusso di lavoro

### 1. Vettorializzazione documenti

```bash
# Vettorializzazione completa (tutti i backend)
python scripts/vectorize.py --pdf-dir data/pdfs --config configs/high_chroma.yaml --backends all

# Vettorializzazione con EmbeddingGemma
python scripts/vectorize.py --pdf-dir data/pdfs --config configs/high_chroma_gemma.yaml --embedding-model embeddinggemma:latest
```

### 2. Test di retrieval

```bash
# Test di retrieval su tutte le configurazioni
python scripts/test_retrieval.py --collections docs_pc docs_pc_smart_quality

# Test di retrieval su una configurazione specifica
python scripts/test_retrieval.py --collections docs_pc_smart_quality --questions tests/qa_il_suite.json
```

### 3. Esecuzione RAG

```bash
# RAG con configurazione HIGH (ChromaDB)
python scripts/run_rag.py --config configs/high_chroma_optimized.yaml --questions tests/qa_il_suite.json --model llama3:8b

# RAG con configurazione SMALL (FAISS-HNSW)
python scripts/run_rag.py --config configs/small_faiss_hnsw.yaml --questions tests/qa_il_suite.json --model phi3:mini
```

### 4. Chat interattiva

```bash
# Chat interattiva con llama3:8b
python scripts/chat_rag.py --config configs/high_chroma_optimized.yaml --model llama3:8b

# Chat interattiva ottimizzata (caricamento rapido)
python scripts/chat_rag_fast.py --config configs/high_chroma_optimized.yaml --model llama3:8b
```

## 🔧 Parametri ottimizzati

### ChromaDB (HIGH)
- HNSW: `M=32`, `efConstruction=200`, `efSearch=64`
- Chunk size: `800`
- Chunk overlap: `200`
- Collection: `docs_pc_smart_quality`

### FAISS-HNSW (SMALL)
- HNSW: `M=16`, `efConstruction=100`, `efSearch=50`
- Metrica: `Inner Product` (vettori normalizzati)
- Chunk size: `600`
- Chunk overlap: `150`

### Qdrant (MEDIUM)
- HNSW: `M=16`, `efConstruction=100`, `efSearch=40`
- Metrica: `Cosine`
- Chunk size: `700`
- Chunk overlap: `175`

### Retrieval
- Dense retrieval: `top_k=10`
- Sparse retrieval (BM25): `top_k=5`
- Reranking: `top_k=5`

### Generazione
- Modello: `llama3:8b`
- Temperatura: `0.2`
- Max tokens: `1024`

## 📊 Benchmark

I benchmark mostrano i seguenti risultati per le diverse configurazioni:

| Configurazione | Precision@5 | Recall@5 | Latenza (ms) | Dimensione indice |
|---------------|------------|---------|-------------|-----------------|
| HIGH (ChromaDB) | 0.92 | 0.87 | 250 | 120 MB |
| MEDIUM (Qdrant) | 0.88 | 0.82 | 180 | 110 MB |
| SMALL (FAISS) | 0.85 | 0.78 | 120 | 90 MB |

## 🧪 Test di validazione

Il sistema include una suite di test per validare la qualità delle risposte:

```json
{
  "tests": [
    {
      "id": "IL-08_21_scope",
      "question": "Qual è lo scopo del controllo visivo delle saldature e a quali norme si riferisce la procedura?",
      "must_include": ["UNI EN ISO 9712", "UNI EN ISO 17637", "UNI EN ISO 5817"]
    },
    ...
  ]
}
```

## 📝 Archiviazione risposte

Le risposte vengono archiviate in formato JSON standardizzato:

```json
{
  "timestamp": "YYYY-MM-DDThh:mm:ss.ssssss",
  "question": "La domanda posta dall'utente",
  "answer": "La risposta completa generata dal sistema",
  "profile": "fast|quality",
  "contexts": [
    {
      "id": "doc_id",
      "score": 0.95,
      "text": "Testo del contesto recuperato",
      "metadata": {
        "title": "Titolo del documento",
        "page": 5
      }
    }
  ],
  "metadata": {
    "session_id": "id_sessione"
  }
}
```

## 🔍 Ottimizzazioni implementate

### Named Entity Recognition (NER)
- Estrazione di norme tecniche (UNI EN ISO)
- Riconoscimento codici documentali (IL-08_XX)
- Identificazione valori numerici con unità di misura

### Chunking ibrido
- Rispetto della struttura documentale
- Identificazione confini semantici
- Ottimizzazione sovrapposizione

### Knowledge Graph
- Relazioni gerarchiche tra documenti
- Mappatura PS → IL → MR → WO
- Arricchimento metadati con relazioni

### Ricerca ibrida
- Combinazione embedding + BM25/TF-IDF
- Reranking basato su rilevanza
- Filtro per metadati

### Validazione risposte
- Verifica termini richiesti
- Rigenerazione intelligente
- Logging risultati

## 📈 Miglioramenti futuri

- Implementazione multi-processing oltre al multi-threading
- Supporto per OCR su documenti scansionati
- Interfaccia web per visualizzazione risultati
- Monitoraggio e profiling per ottimizzazione continua
- Test di regressione automatici

## 📚 Documentazione

Per documentazione dettagliata, consultare la directory `docs/`:
- [Guida all'installazione](docs/installation.md)
- [Configurazione](docs/configuration.md)
- [Ottimizzazione](docs/optimization.md)
- [API Reference](docs/api/README.md)

## 📄 Licenza

Questo progetto è proprietario e confidenziale. Tutti i diritti riservati.
