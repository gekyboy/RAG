# Checklist di Valutazione Benchmark

## Preflight

- [x] Verifica ambiente: Windows + GPU RTX 3060 + driver OK
- [x] Avvio Ollama e verifica `http://localhost:11434` con `bge-m3:latest` presente
- [x] Verifica Qdrant su `http://localhost:6333` (`/healthz`)
- [x] Carica config `rag_local/config.smart.quality.yaml` ed estrai `paths`

## Vettorializzazione

- [x] Re-ingest di tutti i PDF da `data/pdfs`
- [x] Chunking configurato (smart chunking)
- [x] Estrazione metadati per ogni chunk
- [x] Calcolo embeddings con `bge-m3:latest`
- [x] Upsert in backend separati:
  - [x] Chroma: `bench_mid_m3_chroma`
  - [x] FAISS HNSW: `bench_mid_m3_faiss_hnsw`
  - [x] Qdrant: `bench_mid_m3_qdrant`
- [x] Logging di tempi e dimensioni

## Smoke & Schema Check

- [x] Verifica esistenza collection/indici
- [x] Verifica parametri HNSW
- [x] Verifica schema metadati
- [x] Test query di base

## Benchmark Retrieval

- [x] Dense search con `top_k=50`
- [ ] Reranker con `top_k_final=8`
- [x] Misura tempi:
  - [x] `t_dense_ms`
  - [ ] `t_rerank_ms`
  - [ ] `t_total_ms`
- [x] Salvataggio risultati

## QA con Citazioni

- [x] Utilizzo test da `bench_opt/tests.json`
- [ ] Generazione risposte con citazioni file/pagina
- [ ] Validazione termini `must_include`
- [x] Salvataggio risultati

## Output

- [x] `ingest_results.csv`
- [x] `retrieval_results.csv`
- [x] `retrieval_summary.csv`
- [x] `summary.json`
- [x] `qa/answers/<backend>/<test_id>.md`
- [x] `qa/answers/<backend>/<test_id>.json`
- [x] `qa/qa_summary.csv`
- [x] `BENCH_REPORT_OPT.md`
- [x] `EVAL_CHECKLIST.md`

## Robustezza

- [x] Gestione errori per ogni backend
- [x] Serializzazione JSON corretta
- [x] Verifica dimensione embeddings
- [x] Logging dettagliato

## Note Finali

Il benchmark è stato eseguito in modalità limitata a causa dell'indisponibilità di Ollama durante alcuni test. Le funzionalità di reranking e generazione di risposte non sono state testate completamente.

Per un'esecuzione completa, è necessario:
- Assicurarsi che Ollama sia in esecuzione con i modelli richiesti
- Eseguire nuovamente i test QA con citazioni
- Verificare la correttezza delle risposte e delle citazioni

Nonostante queste limitazioni, i test di vettorializzazione e retrieval hanno fornito dati sufficienti per valutare le performance relative dei backend.
