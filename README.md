# RAG Local Monorepo (FastAPI + RAG + Next.js)

Suite locale per Retrieval-Augmented Generation con API FastAPI, pipeline RAG locale e UI Next.js 14.
Questa revisione introduce una suite di test e benchmark “future‑proof”, runner unificati, strumentazione metrica estesa e changelog machine‑parsable.

Sicurezza e policy:
- Server bind su 127.0.0.1
- CORS ristretto (default http://localhost:3000)
- Nessuna telemetria remota; telemetria locale opzionale
- Policy benchmark: non accettare regressioni >20% speed / >5% quality

## Struttura del progetto

```
apps/
  server/                   FastAPI (SSE / uploads / local telemetry)
  ui/                       Next.js 14 (App Router, TS, Tailwind)
packages/
  shared/                   Tipi TS (OpenAPI-generated + SSE helpers)
benchmark/
  suite/                    Nuova suite benchmark unificata (runner/metrics/report/cli)
  results/                  Output JSON e report (benchmark_report.md, *.json)
  test_data/                Dataset di test (questions JSON)
  run_all.bat               Runner unificato benchmark (Windows)
rag_local/
  rag/                      Pipeline RAG locale (retriever, reranker, generator, …)
  config.fast.yaml          Profilo FAST (senza reranker)
  config.quality.yaml       Profilo QUALITY (con/ senza reranker secondo config)
scripts/
  run_all_tests.py          Runner unificato test (Python + UI E2E)
  add_changelog.py          Append a CHANGELOG.md e changes/CHANGELOG.ndjson
tests/
  python/                   conftest e fixture
  server/                   test FastAPI (health/config)
  rag/                      test pipeline (index/answer/metrics)
  results/                  Output test (pytest-junit.xml, coverage.xml, e2e/)
```

Nota: directory/strumenti legacy dei benchmark precedenti sono stati rimossi. Usare esclusivamente la nuova suite in `benchmark/suite` e il runner `benchmark/run_all.bat`.

## Requisiti

- Windows 11 (testato), oppure macOS/Linux
- Python 3.11 (consigliato) + pip
- Node.js ≥ 18 (testato anche con Node 22)
- pnpm (consigliato) o npm
- Git
- Spazio disco per modelli locali in `rag_local/models/` per modalità Real RAG
- Ollama in esecuzione con i modelli richiesti (es. bge-m3, llama3.1:8b-instruct-q4_k_m)

Per dettagli completi e suggerimenti hardware/porte/ambiente: REQUIREMENTS.md.

## Setup

1) Ambiente Python
```
python -m venv .venv
.\.venv\Scripts\activate
pip install --upgrade pip
pip install -r apps\server\requirements.txt
REM Oppure installa tutto (server+pipeline+test):
pip install -r requirements-full.txt
```

2) Ambiente UI (consigliato pnpm)
```
pnpm -C apps/ui install
pnpm -C apps/ui exec playwright install
```

Se usi npm:
```
cd apps/ui
npm install
npx playwright install
```

## Avvio (script pronti)

- Demo / Mock Mode
  ```
  avvia_demo_mode.bat
  ```
  Server con `DEV_MODE_MOCKS=1`, uploads placeholder, UI http://localhost:3000.
  In UI è visibile lo switch scenario SSE (ok/with_sources/controlled_error).

- Real RAG Mode
  ```
  avvia_rag_mode.bat
  ```
  Server con `DEV_MODE_MOCKS=0`: usa la pipeline reale in `rag_local/` (config FAST/QUALITY).  
  Verifica modelli/indici locali (vedi `rag_local/Readme.md`).

Porta alternativa UI: usare `-- -p 3001` e aggiornare `CORS_ORIGINS` lato server.

## Variabili d’ambiente (server)

- HOST (default 127.0.0.1), PORT (default 8000)
- CORS_ORIGINS (default http://localhost:3000)
- DEV_MODE_MOCKS=0|1 (fixture SSE)
- ENABLE_LOCAL_TELEMETRY=0|1 (JSONL in ./logs; off di default)
- ENABLE_UPLOADS_PLACEHOLDER=0|1
- PROFILE_SWITCH=0|1, ENABLE_SOURCES_PANEL=0|1, ENABLE_CONV_SIDEBAR=0|1
- UPLOADS_MAX_FILES, UPLOADS_MAX_PDF_SIZE_MB (MB)
- STAGING_DIR (default ./staging), LOGS_DIR (default ./logs)
- DEBUG_SSE_LOG=0|1 (log eventi SSE)

UI:
- NEXT_PUBLIC_API_BASE (default http://127.0.0.1:8000/api)

## Test unificati

Runner unificato (Windows):
```
run_tests.bat
```

Esempi mirati:
```
run_tests.bat --py-only
run_tests.bat --ui-only --ui-grep "Smoke"
run_tests.bat --py-path tests\server\test_health.py
run_tests.bat --ui-spec e2e\smoke.spec.ts
```

Sotto il cofano:
- Python (pytest): test unit/integration per server e pipeline RAG; fixture httpx AsyncClient.
- UI E2E (Playwright): smoke test su Next.js con avvio automatico (webServer).  
  - Reporter: list + junit + html  
  - Output E2E: `tests/results/e2e/` (junit.xml, html/, artifacts/)

Output test:
- Report unico: `tests/results/test_report.md`
- PyTest: `tests/results/pytest-junit.xml`, `tests/results/coverage.xml`
- E2E: `tests/results/e2e/…`

## Benchmark unificati

Nuova suite `benchmark/suite` con metriche estese:
- Speed: avg/median/std/min/max/p95 response time
- Generation: TTFT (ms), tokens/sec, prompt/completion tokens
- Reranker: rerank_ms_p95
- Sistema: CPU%, RAM (MB), GPU% (se `pynvml` disponibile)
- Quality: lexical score baseline (keyword coverage); estendibile per nDCG/Recall

Runner Windows:
```
benchmark\run_all.bat
```
Cosa fa:
1) (Se necessario) Indicizza corpus (profilo FAST); salta se esiste un persist già pronto (es. `data/chroma_new`)
2) Esegue QUALITY baseline (legacy) e post (current)
3) (Opzionale info) Esegue qualità FAST legacy/post
4) Genera report unico con decisioni incorporate

Output benchmark:
- Directory: `benchmark/results/`
- File:  
  - `baseline_quality.json`, `post_quality.json`  
  - `baseline_fast.json`, `post_fast.json`  
  - Report unico: `benchmark_report.md`

CLI diretta:
```
python -m benchmark.suite.cli speed   --results-dir benchmark\results --profile fast_no_rerank --runs 3
python -m benchmark.suite.cli quality --results-dir benchmark\results --profile quality_full
python -m benchmark.suite.cli full    --results-dir benchmark\results --profiles fast_no_rerank quality_full --runs 3
```

## Strumentazione metrica (pipeline RAG)

Abilitata da `cfg.metrics.emit_timings = true`:
- `rag_local/rag/generator.py`: 
  - streaming: `ttft_ms`, `tokens_emitted`, `tokens_per_sec`, `prompt_tokens`, `completion_tokens`; durate Ollama convertite in ms se disponibili
  - non-stream: `tokens_per_sec`, `prompt/completion tokens`, tempi totali
- `rag_local/rag/pipeline.py`:
  - `answer()` e `answer_stream()` aggregano `retrieval_ms`, `rerank_ms` e i campi del generatore in `result["timings"]` e `result["counters"]`

Compatibilità: nessuna rottura di firma pubblica, arricchimento condizionale.

## Legacy/Compatibilità

Gli script e le configurazioni benchmark legacy sono stati rimossi perché obsoleti.
Mantenere solo:
- `benchmark/suite/*`
- `benchmark/run_all.bat`
- `benchmark/results/*`
- `benchmark/test_data/*`

## Run query (script)

- Posizione: tutti gli script sono in `run_query/`
- Output: salvati in `run_query/results`
- Esecuzioni:
  - `python run_query/run_queries.py`
  - `python run_query/run_queries_V2.py --config quality.custom --format jsonl`
  - `python run_query/run_queries_light.py --config fast`
- Backward compatibility: i file di comodo `run_queries*.py` al root sono wrapper deprecati che delegano a `run_query/*`.

## Changelog machine‑parsable

- File umani: `CHANGELOG.md` (front‑matter YAML + sezioni in ordine decrescente)
- File per agenti: `changes/CHANGELOG.ndjson` (una riga JSON per entry)
- Append via script:
```
python scripts\add_changelog.py --summary "Runner test/benchmark unificati, output instradati, E2E artifacts, gen_reports" ^
  --files "scripts/run_all_tests.py,apps/ui/e2e/playwright.config.ts,benchmark/run_all.bat,benchmark/suite/gen_reports.py,benchmark/suite/runner.py,README.md" ^
  --tags "tests,benchmarks,metrics,docs" ^
  --components "server,ui,rag,bench"
```

## Endpoints principali

- GET `/api/health`
- GET `/api/config`
- POST `/api/chat/stream` (SSE: events: sources, token, final, error, done)
- POST `/api/uploads/stage` (PDF-only; ≤25MB/file; ≤10 file)
- POST `/api/telemetry/local` (se abilitata)

## Troubleshooting

- UI 3000 occupata → usare 3001 e aggiornare `CORS_ORIGINS`.
- Real RAG non parte → controlla log server: messaggio `Pipeline init failed: ...` e revisione modelli/percorsi.
- Playwright non trova i browser → `pnpm -C apps/ui exec playwright install` (o `npx playwright install` se usi npm).
- PyTest non trovato → assicurarsi di essere nella venv `.venv` e che `pytest` sia installato (vedi requirements).
- Chroma warnings di telemetria (capture() …): innocui; risultati scritti normalmente.

## Note

- Target OS: Windows 11 (priorità); runner Python cross‑platform quando possibile.
- Migliorie future: estendere quality con nDCG/Recall calcolati su giudizi; integrazione CI.
