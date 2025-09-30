# Benchmark Vector Databases (NO Synthetic Data)

## Configurazione
- **Dataset:** corpus reale (JSONL) dal tuo ingest
- **Embedding:** bge-m3:latest (Ollama) — calcolato 1 sola volta
- **Chunking:** profilo MID (chunk_size=1000, overlap=150)
- **Retrieval misurato:** denso (k=50) + rerank (top-8). BM25/fusion esclusi dal timing.
- **Reranker:** BAAI/bge-reranker-base

## Versioni
- FAISS: 1.12.0
- Qdrant client: installed
- Chroma: project dependency

## Tempi mediani (ms) per query
| Backend | kaizen | quando Quick vs Standard | campi del Major Kaizen | §6 miglioramento continuo |
|---------|--------|--------|--------|--------|
| chroma | 2.7 | 3.0 | 3.0 | 2.8 |
| faiss_flat | 0.1 | 0.1 | 0.1 | 0.1 |
| faiss_hnsw | 0.1 | 0.1 | 0.1 | 0.1 |
| qdrant | 25.1 | 22.5 | 14.4 | 21.5 |

## Qualità (hit_MR / hit_PS6)
| Backend | kaizen | quando Quick vs Standard | campi del Major Kaizen | §6 miglioramento continuo |
|---------|----------|----------|----------|----------|
| chroma | False/False | False/False | False/False | False/False |
| faiss_flat | False/False | False/False | False/False | False/False |
| faiss_hnsw | False/False | False/False | False/False | False/False |
| qdrant | False/False | False/False | False/False | False/False |
