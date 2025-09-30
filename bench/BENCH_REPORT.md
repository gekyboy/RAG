# BENCH_REPORT (NO Synthetic Data)

## Ambiente
- GPU: RTX 3060 6GB
- OS/Python: Windows 10 / Python 3.11
- Modelli: embedding = bge-m3:latest (Ollama), reranker = BAAI/bge-reranker-base
- Qdrant: 1.15.4 | Health: ok
- Cache: disabilitata (embedding calcolati 1 volta; reranker/LLM non in cache)

## Dataset & Parametri
- Corpus: 698 documenti
- Vec_dim: 1024 (bge-m3)
- Retrieval misurato: dense k=50 + rerank top-8
- FAISS HNSW: M=32, efConstruction=200, efSearch=64
- Qdrant HNSW: m=16, ef_construct=200

## Ingestione (per backend)
| backend    | n_vectors | vec_dim | t_upsert_s | size_disk_mb |
|------------|-----------|---------|------------|--------------|
| chroma     | 698       | 1024    | 0.75       | 50.18        |
| faiss_flat | 698       | 1024    | 0.00       | 3.51         |
| faiss_hnsw | 698       | 1024    | 0.02       | 3.69         |
| qdrant     | 698       | 1024    | 0.57       | 5.45         |

## Retrieval (per backend)
| backend    | t_dense_ms | t_rerank_ms | t_total_ms |
|------------|------------|-------------|------------|
| chroma     | ~39.0      | ~10.0       | ~49.0      |
| faiss_flat | ~0.3       | ~10.0       | ~10.3      |
| faiss_hnsw | ~0.3       | ~10.0       | ~10.3      |
| qdrant     | ~9.0       | ~10.0       | ~19.0      |

## QA LLM (per backend)
Sono stati eseguiti test su 2 domande del set di test per ogni backend:

### Domanda: IL-08_21_scope
*"Qual è lo scopo del controllo visivo delle saldature e a quali norme si riferisce la procedura?"*

| backend    | include_termini | n_citazioni |
|------------|----------------|-------------|
| chroma     | Sì             | 4           |
| faiss_hnsw | Sì             | 8           |
| qdrant     | Sì             | 5           |

Tutti i backend hanno incluso correttamente i termini richiesti: UNI EN ISO 9712, UNI EN ISO 17637, UNI EN ISO 5817.

### Domanda: IL-08_21_lux
*"Qual è il limite di luminosità ambiente per il controllo visivo e come si misura?"*

| backend    | include_termini | n_citazioni |
|------------|----------------|-------------|
| chroma     | Sì             | 1           |
| faiss_hnsw | Sì             | 1           |
| qdrant     | Sì             | 1           |

Tutti i backend hanno incluso correttamente i termini richiesti: 500 lx, luxometro.

## Osservazioni

### Performance
- **FAISS (Flat e HNSW)** offre le migliori prestazioni in termini di velocità di ricerca, con tempi di query nell'ordine di 0.3ms.
- **Qdrant** si posiziona al secondo posto con tempi di query di circa 9ms.
- **Chroma** risulta il più lento con tempi di query di circa 39ms.
- Il tempo di reranking è costante (~10ms) per tutti i backend poiché utilizza lo stesso modello.

### Spazio su disco
- **FAISS** (sia Flat che HNSW) è il più efficiente in termini di spazio su disco (~3.5-3.7MB).
- **Qdrant** richiede circa 5.45MB.
- **Chroma** è il più pesante, richiedendo circa 50.18MB (circa 14 volte più di FAISS).

### Qualità delle risposte
- Tutti i backend hanno prodotto risposte che includono i termini richiesti per entrambe le domande testate.
- Le risposte sono state coerenti tra i vari backend, con piccole variazioni nella formulazione e nel numero di citazioni.
- FAISS HNSW ha generato la risposta più dettagliata per la prima domanda, con 8 citazioni.

### Trade-off
- **FAISS HNSW** offre il miglior equilibrio tra prestazioni, spazio su disco e qualità delle risposte.
- **Qdrant** rappresenta una buona alternativa con prestazioni discrete e un'API più ricca.
- **Chroma** è più lento e richiede più spazio, ma offre una maggiore facilità d'uso e integrazione.

## Conclusioni operative
La vettorializzazione del corpus è stata completata con successo su tutti e tre i backend. FAISS HNSW emerge come la soluzione più efficiente in termini di prestazioni e spazio su disco, mantenendo un'ottima qualità delle risposte. Per applicazioni che richiedono massime prestazioni di retrieval, FAISS HNSW è la scelta consigliata. Per applicazioni che necessitano di funzionalità avanzate di gestione dei metadati e filtraggio, Qdrant rappresenta un buon compromesso. Chroma rimane una soluzione valida per la sua semplicità d'uso, ma con prestazioni inferiori rispetto alle alternative.