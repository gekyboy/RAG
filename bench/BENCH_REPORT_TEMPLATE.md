# BENCH_REPORT (NO Synthetic Data)

## Ambiente
- GPU: [da completare]
- CPU/RAM: [da completare]
- OS/Python: Windows 10, Python [versione]
- Modelli: embedding = bge-m3:latest (Ollama), reranker = [da verificare]
- Qdrant: v1.15.4 | Health: ok
- Cache: disabilitata (embedding calcolati 1 volta; reranker/LLM non in cache)

## Dataset & Parametri
- Corpus: D:\\OVV_RAG\\data\\corpus.jsonl | #chunk: 698 | vec_dim: [da completare]
- Chunking: fast profile (parametri da config.fast.yaml)
- Retrieval misurato: dense k=50 + rerank top-8 (BM25/fusion esclusi dai tempi)
- FAISS HNSW: M=32, efConstruction=200, efSearch=64
- Qdrant HNSW: m=16, ef_construct=200

## Ingestione (per backend)
[Tabella da completare con i risultati del benchmark]

## Query Set - Mediana su 10 run (per backend)
[Tabella da completare con i risultati del benchmark]

## Panoramica tempi (chart)
[Grafico da completare con i risultati del benchmark]

## Conclusioni
[Analisi comparativa da completare con i risultati del benchmark]

## Raccomandazioni
[Suggerimenti per l'implementazione ottimale]
