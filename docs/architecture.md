# Architettura del Sistema RAG

Questo documento descrive l'architettura complessiva del sistema RAG ottimizzato per la documentazione tecnica industriale di OVV.

## Panoramica

Il sistema RAG (Retrieval-Augmented Generation) è progettato per estrarre informazioni da documenti tecnici PDF, vettorializzarli in modo efficiente, e utilizzare modelli di linguaggio per generare risposte accurate a domande specifiche.

![Architettura RAG](../assets/rag_architecture.png)

## Componenti principali

### 1. Ingestione documenti

**Responsabilità**:
- Estrazione testo da documenti PDF
- Chunking intelligente del testo
- Preparazione per la vettorializzazione

**Moduli chiave**:
- `rag.ingest.pdf_processor`: Estrazione testo con PyMuPDF
- `rag.ingest.chunking`: Strategie di chunking base
- `rag.ingest.semantic_chunking`: Chunking semantico con LLM
- `rag.ingest.hybrid_chunking`: Chunking ibrido (strutturale + semantico)

### 2. Arricchimento dati

**Responsabilità**:
- Named Entity Recognition (NER)
- Costruzione grafo di conoscenza
- Arricchimento metadati strutturali

**Moduli chiave**:
- `rag.enrichment.ner`: Estrazione entità con approccio ibrido
- `rag.enrichment.knowledge_graph`: Costruzione grafo relazioni
- `rag.enrichment.metadata`: Gestione metadati avanzata

### 3. Vettorializzazione

**Responsabilità**:
- Calcolo embedding per i chunk di testo
- Normalizzazione vettori
- Gestione cache embedding

**Moduli chiave**:
- `rag.core.embedder`: Interfaccia con modelli di embedding
- `rag.vectorstores`: Implementazioni vector store

### 4. Vector Store

**Responsabilità**:
- Memorizzazione e indicizzazione vettori
- Ricerca per similarità
- Gestione metadati

**Implementazioni**:
- `rag.vectorstores.chroma_store`: ChromaDB ottimizzato
- `rag.vectorstores.faiss_store`: FAISS-HNSW ottimizzato
- `rag.vectorstores.qdrant_store`: Qdrant ottimizzato

### 5. Retrieval

**Responsabilità**:
- Ricerca documenti rilevanti
- Fusione risultati da diverse strategie
- Reranking e filtro

**Moduli chiave**:
- `rag.retrieval.hybrid_search`: Ricerca ibrida (dense + sparse)
- `rag.retrieval.reranker`: Riordinamento risultati
- `rag.retrieval.citation`: Gestione citazioni

### 6. Generazione

**Responsabilità**:
- Costruzione prompt ottimizzati
- Interazione con LLM
- Validazione risposte

**Moduli chiave**:
- `rag.generation.prompt`: Template prompt ottimizzati
- `rag.generation.llm`: Interfaccia con modelli LLM
- `rag.generation.validator`: Validazione risposte

### 7. Interfaccia utente

**Responsabilità**:
- Interfaccia chat interattiva
- Gestione sessione e storico
- Archiviazione risposte

**Moduli chiave**:
- `rag.chat.session`: Gestione sessione chat
- `rag.chat.history`: Gestione storico conversazione
- `rag.chat.archiver`: Archiviazione risposte

## Pipeline RAG

### Pipeline base

```
Documento PDF → Estrazione testo → Chunking → Embedding → Indicizzazione → Ricerca → Generazione → Risposta
```

### Pipeline avanzata

```
Documento PDF → Estrazione testo → Chunking ibrido → NER → Grafo conoscenza → Metadati arricchiti → Embedding → Indicizzazione → Ricerca ibrida → Reranking → Prompt ottimizzato → Generazione → Validazione → Risposta → Archiviazione
```

## Flusso di dati

1. **Ingestione**:
   - Input: Documenti PDF
   - Output: Chunk di testo con metadati base

2. **Arricchimento**:
   - Input: Chunk di testo con metadati base
   - Output: Chunk arricchiti con entità, relazioni, metadati strutturali

3. **Vettorializzazione**:
   - Input: Chunk arricchiti
   - Output: Vettori embedding normalizzati

4. **Indicizzazione**:
   - Input: Vettori embedding e metadati
   - Output: Indici vector store ottimizzati

5. **Retrieval**:
   - Input: Query utente
   - Output: Contesti rilevanti con metadati

6. **Generazione**:
   - Input: Query utente e contesti rilevanti
   - Output: Risposta generata

7. **Validazione**:
   - Input: Risposta generata e requisiti
   - Output: Risposta validata o rigenerata

8. **Archiviazione**:
   - Input: Risposta finale, query, contesti
   - Output: File JSON standardizzato

## Configurazione

Il sistema utilizza file di configurazione YAML per definire i parametri di ogni componente:

```yaml
embedding:
  model: "bge-m3:latest"
  dimension: 1024
  normalize: true

vectorstore:
  type: "chroma"
  collection_name: "docs_pc_smart_quality"
  persist_directory: "data/indices/chroma"
  hnsw_m: 32
  hnsw_ef_construction: 200
  hnsw_ef_search: 64

ingest:
  chunk_size: 800
  chunk_overlap: 200
  semantic_chunking: true

retrieval:
  top_k_dense: 10
  top_k_sparse: 5
  top_k_rerank: 5
  hybrid_alpha: 0.7

generation:
  model: "llama3:8b"
  temperature: 0.2
  max_tokens: 1024
```

## Estensibilità

Il sistema è progettato per essere facilmente estensibile:

1. **Nuovi vector store**: Implementare l'interfaccia `VectorStore` in `rag.core.vectorstore`
2. **Nuovi modelli di embedding**: Estendere `Embedder` in `rag.core.embedder`
3. **Nuove strategie di chunking**: Aggiungere implementazioni in `rag.ingest`
4. **Nuovi metodi di retrieval**: Estendere `Retriever` in `rag.retrieval`
5. **Nuovi LLM**: Aggiungere supporto in `rag.generation.llm`

## Considerazioni di performance

- **Caching**: Embedding, risultati di ricerca
- **Batch processing**: Elaborazione in batch per embedding e indicizzazione
- **Concorrenza**: ThreadPoolExecutor per operazioni parallele
- **Ottimizzazione indici**: Parametri HNSW specifici per ogni vector store
- **Pre-calcolo**: Indici e embedding pre-calcolati per chat veloce
