# Strumenti di Vettorializzazione OVV RAG

Questa directory contiene strumenti specializzati per la vettorializzazione e il benchmarking del sistema RAG.

## Script Principali

### full_vectorization_new.py

Script unificato per la vettorializzazione completa dei PDF su tutti e tre i backend vettoriali (ChromaDB, FAISS-HNSW, Qdrant).

#### Caratteristiche

- Supporto completo per ChromaDB, FAISS-HNSW e Qdrant
- Parametri HNSW ottimizzati per ogni backend
- Batch processing e multi-threading
- Normalizzazione vettori (L2 norm)
- Caching degli embedding
- Logging dettagliato

#### Uso

```bash
# Vettorializzazione completa su tutti i backend
python tools/full_vectorization_new.py --pdf-dir data/pdfs --recreate --cache-embeddings

# Vettorializzazione solo su Qdrant con parametri HNSW personalizzati
python tools/full_vectorization_new.py --backends qdrant --hnsw-m 48 --hnsw-efc 300 --hnsw-efs 96

# Modalità di debug con output dettagliato
python tools/full_vectorization_new.py --log-level DEBUG --backends faiss
```

#### Parametri Principali

- `--pdf-dir`: Directory contenente i file PDF (default: data/pdfs)
- `--persist-dir`: Directory di persistenza (default: bench_opt)
- `--corpus-jsonl`: Path del file corpus JSONL (default: data/corpus.smart.quality.jsonl)
- `--recreate`: Ricrea indici/collezioni esistenti
- `--reindex`: Rigenera corpus da PDF ignorando cache
- `--backends`: Backend da utilizzare: all, chroma, faiss, qdrant (default: all)
- `--cache-embeddings`: Salva/carica embeddings da file cache

#### Parametri HNSW

- `--hnsw-m`: Parametro M, numero di connessioni per vertice (default: 32)
- `--hnsw-efc`: Parametro efConstruction, accuratezza costruzione (default: 200)
- `--hnsw-efs`: Parametro efSearch, accuratezza ricerca (default: 64)

### test_full_vectorization.py

Script per testare rapidamente la vettorializzazione su un subset di PDF.

```bash
# Test di tutti i backend
python scripts/test_full_vectorization.py

# Test di un backend specifico
python scripts/test_full_vectorization.py --backend chroma
python scripts/test_full_vectorization.py --backend faiss
python scripts/test_full_vectorization.py --backend qdrant
```

## Prerequisiti

Prima di utilizzare questi strumenti, assicurarsi che:

1. L'ambiente sia configurato correttamente con tutte le dipendenze
2. Ollama sia in esecuzione con il modello `bge-m3:latest` disponibile
3. Per Qdrant, il server sia in esecuzione sulla porta 6333 (default)

```bash
# Verifica prerequisiti
python tools/preflight_check.py

# Avvio server Qdrant (se necessario)
docker run -p 6333:6333 -v $(pwd)/qdrant_storage:/qdrant/storage qdrant/qdrant
```

## Pipeline di Benchmark Completa

1. Eseguire la vettorializzazione completa:
```bash
python tools/full_vectorization_new.py --recreate
```

2. Eseguire il benchmark di retrieval:
```bash
python tools/bench_vectorstores_opt.py
```

3. Generare report comparativo:
```bash
python tools/generate_bench_report.py
```
