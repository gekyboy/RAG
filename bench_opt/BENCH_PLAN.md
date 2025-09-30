# Piano di Benchmark Ottimizzato

## 1. Ottimizzazione Backend Vettoriali

### Chroma
- Persistente con collection ottimizzata
- Parametri HNSW:
  - `hnsw:space="cosine"`
  - `hnsw:M=32`
  - `hnsw:construction_ef=200`
  - `hnsw:search_ef=64`
- Batch insert con flush alla fine

### FAISS
- HNSW con inner product su vettori normalizzati
- Parametri:
  - `IndexHNSWFlat(dim, M=32)`
  - `efConstruction=200`
  - `efSearch=64`

### Qdrant
- Collection con parametri ottimizzati:
  - `VectorParams(size=dim, distance=Cosine)`
  - `HnswConfigDiff(m=32, ef_construct=200)`
- In ricerca: `SearchParams(hnsw_ef=64)`

## 2. Full Vectorization

1. Re-ingest di tutti i PDF da `data/pdfs`
2. Chunking configurato con smart chunking
3. Estrazione metadati per ogni chunk
4. Calcolo embeddings con `bge-m3:latest` via Ollama
5. Upsert nei 3 backend separati:
   - Chroma: `bench_mid_m3_chroma`
   - FAISS: `bench_mid_m3_faiss_hnsw`
   - Qdrant: `bench_mid_m3_qdrant`

## 3. Benchmark Retrieval

Per ogni backend:
- Dense search con `top_k=50`
- Reranker uguale per tutti con `top_k_final=8`
- 10 run per query (1 warm-up scartato)
- Metriche: `t_dense_ms`, `t_rerank_ms`, `t_total_ms`

## 4. QA con Citazioni

- Set di test da `bench_opt/tests.json`
- Risposta in italiano
- Citazioni in formato `(IL-08_21_Controllo_visivo_delle_saldature.pdf, p. 6)`
- Validazione automatica dei termini `must_include`

## 5. Output Richiesti

- `ingest_results.csv`
- `retrieval_results.csv`
- `retrieval_summary.csv`
- `summary.json`
- Directory `qa/` con risposte e metriche
- Report finale `BENCH_REPORT_OPT.md`

## 6. Robustezza

- Gestione errori per ogni backend
- Serializzazione JSON corretta
- Verifica corrispondenza dimensione embeddings
- Logging dettagliato

## Implementazione

Lo script principale `tools/bench_vectorstores_opt.py` implementa:
1. Wrapper ottimizzati per Chroma, FAISS e Qdrant
2. Funzioni per calcolo embeddings normalizzati
3. Caricamento corpus e gestione metadati
4. Benchmark di inserimento e ricerca

Lo script `tools/qa_opt_citations.py` implementa:
1. Esecuzione QA con citazioni file/pagina
2. Validazione termini must_include
3. Generazione report e metriche
