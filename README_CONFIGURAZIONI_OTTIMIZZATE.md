# Configurazioni RAG Ottimizzate

Questo documento descrive le configurazioni ottimizzate per il sistema RAG, che migliorano la qualità delle risposte e l'efficienza del sistema.

## File di Configurazione Ottimizzati

Sono stati creati i seguenti file di configurazione ottimizzati:

- `configs/high_chroma_optimized.yaml`: Configurazione HIGH (ChromaDB) ottimizzata per la massima qualità
- `configs/medium_qdrant_optimized.yaml`: Configurazione MEDIUM (Qdrant) bilanciata tra qualità e performance
- `configs/small_faiss_hnsw_optimized.yaml`: Configurazione SMALL (FAISS-HNSW) ottimizzata per performance
- `configs/high_chroma_gemma_optimized.yaml`: Configurazione HIGH con EmbeddingGemma

## Principali Ottimizzazioni

### 1. Named Entity Recognition (NER)

- **Approccio ibrido migliorato**: Combinazione di regex specializzate ed LLM
- **Estrazione di entità specifiche**: Norme tecniche, codici documentali, valori numerici, classi di importanza
- **Template ottimizzato**: `templates/ner_extraction_enhanced.txt`

### 2. Chunking Ibrido

- **Estrazione di concetti chiave**: Ogni chunk include i suoi concetti principali
- **Parametri ottimizzati**: Dimensione chunk e sovrapposizione calibrati per ogni profilo
- **Fallback robusto**: Sistema di fallback migliorato per garantire affidabilità

### 3. Knowledge Graph

- **Mappatura tipi di documenti**: Associazione automatica tra codici e tipi di documenti
- **Relazioni gerarchiche**: Supporto per relazioni PS → IL → MR
- **Visualizzazione**: Opzione per visualizzare il grafo delle relazioni

### 4. Retrieval Ibrido

- **Parametri ottimizzati**: Valori calibrati per top_k_dense, top_k_sparse, top_k_rerank
- **Boost exact match**: Potenziamento delle corrispondenze esatte
- **Algoritmi configurabili**: BM25 per qualità, TF-IDF per performance

### 5. Prompt Ottimizzati

- **Template specifici**: Prompt ottimizzati per ogni profilo
- **Citazioni precise**: Formato standardizzato per le citazioni (documento, pagina)
- **Istruzioni chiare**: Linee guida specifiche per il modello

### 6. Validazione Risposte

- **Verifica termini richiesti**: Controllo della presenza di termini specifici
- **Estrazione informazioni mancanti**: Capacità di recuperare informazioni specifiche
- **Strategie multiple**: Term, semantic, hybrid

## Come Utilizzare le Configurazioni

Per utilizzare una configurazione ottimizzata, specificare il percorso del file di configurazione:

```bash
python rag_local/main.py --config configs/high_chroma_optimized.yaml --mode query --question "Qual è il limite di luminosità per il controllo visivo?"
```

## Parametri Ottimali per Ciascun Profilo

### HIGH (ChromaDB)
- **Chunking**: 800 caratteri, 200 sovrapposizione
- **HNSW**: M=32, efConstruction=200, efSearch=64
- **Retrieval**: top_k_dense=10, top_k_sparse=5, top_k_rerank=5
- **Modello**: llama3:8b

### MEDIUM (Qdrant)
- **Chunking**: 700 caratteri, 175 sovrapposizione
- **HNSW**: M=16, efConstruction=100, efSearch=40
- **Retrieval**: top_k_dense=8, top_k_sparse=4, top_k_rerank=5
- **Modello**: llama3:8b

### SMALL (FAISS-HNSW)
- **Chunking**: 600 caratteri, 150 sovrapposizione
- **HNSW**: M=16, efConstruction=100, efSearch=50
- **Retrieval**: top_k_dense=5, top_k_sparse=3, top_k_rerank=5
- **Modello**: phi3:mini

## Template Ottimizzati

Sono stati creati i seguenti template ottimizzati:

- `templates/ner_extraction_enhanced.txt`: Template per l'estrazione di entità
- `templates/prompt_quality_enhanced.txt`: Template per risposte di alta qualità
- `templates/prompt_balanced_enhanced.txt`: Template bilanciato
- `templates/prompt_fast_enhanced.txt`: Template ottimizzato per velocità
- `templates/validation.txt`: Template per la validazione delle risposte



