# Implementation Plan

[Overview]
Creare una suite di test e benchmark “future‑proof” e un README/CHANGELOG unificati per l’intero monorepo (FastAPI + RAG locale + Next.js), con un runner unico per tutti i test e uno per tutti i benchmark, mantenendo anche l’esecuzione granulare.

Il progetto attuale include un server FastAPI, una pipeline RAG locale (indicizzazione, retrieval, rerank, generazione via Ollama) e una UI Next.js. Esistono script di benchmark e smoke che forniscono metriche base di qualità/velocità. L’implementazione nuova punta a: (1) introdurre una solida infrastruttura di test Python (pytest) per server e pipeline RAG, (2) introdurre E2E UI con Playwright, (3) centralizzare i runner in script unici, (4) estendere la strumentazione di benchmark con metriche richieste da data scientist/ML engineer/RAG dev (TTFT, tokens/sec, breakdown tokens, p95 rerank, risorse di sistema), (5) spostare script “quick/legacy” in una cartella legacy/ mantenendo la riproducibilità, (6) unificare README e (7) produrre un CHANGELOG machine‑parsable.

Il design minimizza impatti sul runtime: le nuove metriche sono coperte dietro flag metrics.emit_timings, i runner sono backward‑compatible e l’albero legacy è preservato per confronti/rollback. Target OS: Windows 11; test/runner Python restano cross‑platform quanto possibile.

[Types]  
Definire modelli e tipi per configurare test/benchmark e formalizzare le metriche aggregate.

- Python (pydantic; Python 3.11)
  - tests/config.py
    - class TestConfig(BaseModel)
      - python_version: str (regex: ^3\.11\..*)
      - markers: list[str] (subset: {unit, integration, e2e, smoke})
      - timeout_s: int (>=0; default 60)
  - benchmark/suite/config.py
    - class BenchmarkConfig(BaseModel)
      - profiles: list[str] (subset: {fast_no_rerank, quality_full, fast_legacy, quality_legacy})
      - speed_runs: int (>=1)
      - dataset_version: str (es. “v1”)
      - metrics: dict[str, bool] (chiavi: ttft, tokens_sec, ndcg, recall, rerank_p95, gpu, cpu_mem)
  - benchmark/suite/metrics.py
    - class MetricsRecord(BaseModel)
      - avg_quality_score: float (0..1)
      - avg_response_time_s: float (>=0)
      - median_response_time_s: float (>=0)
      - std_response_time_s: float (>=0)
      - min_response_time_s: float (>=0)
      - max_response_time_s: float (>=0)
      - p95_response_time_s: float | None
      - ndcg_at_10: float | None (0..1)
      - recall_at_50: float | None (0..1)
      - ttft_ms: float | None (>=0)
      - tokens_emitted: int | None (>=0)
      - tokens_per_sec: float | None (>=0)
      - prompt_tokens: int | None (>=0)
      - completion_tokens: int | None (>=0)
      - rerank_ms_p95: float | None (>=0)
      - gpu_util_avg: float | None (0..100)
      - cpu_util_avg: float | None (0..100)
      - mem_used_mb: float | None (>=0)
    - Validazioni: None ammesso; coerzione float/int; intervalli sopra riportati.

- TypeScript (Playwright)
  - apps/ui/e2e/types/e2e.d.ts
    - export interface TestFixture { baseURL: string; apiBase: string; serverPort: number; }
    - Eventuali helper per selectors e timeouts tipizzati.

[Files]
Creare nuovi file per test/benchmark, modificare pipeline per metriche, spostare script rapidi in legacy/, aggiornare configurazioni e documentazione.

- Nuovi file (creazione)
  - tests/python/conftest.py (fixture comuni pytest; tmp dirs; httpx AsyncClient per FastAPI)
  - tests/server/test_health.py (verifica GET /api/health 200 + schema)
  - tests/server/test_config.py (verifica GET /api/config coerenza flags/env)
  - tests/rag/test_pipeline_index.py (indice minimale su corpus fittizio in tmp; verifica no error)
  - tests/rag/test_answer_basic.py (answer non-stream: risposta non vuota, contexts>=1)
  - tests/rag/test_metrics_contract.py (se metrics.emit_timings true: retrieval_ms, rerank_ms presenti; se generazione streaming: ttft_ms opz.)
  - apps/ui/e2e/playwright.config.ts (config con baseURL http://localhost:3000)
  - apps/ui/e2e/smoke.spec.ts (caricamento pagina, invio prompt in demo mode, check elementi UI/streaming badge)
  - scripts/run_all_tests.py (runner unico: orchestri pytest backend + Playwright UI)
  - run_tests.bat (wrapper Windows per scripts\run_all_tests.py)
  - benchmark/suite/__init__.py
  - benchmark/suite/runner.py (core: run_speed/run_quality/run_full con metriche estese incl. TTFT/tokens/sec/risorse)
  - benchmark/suite/metrics.py (collector psutil/pynvml opzionale; aggregazioni)
  - benchmark/suite/report.py (A/B con nuove colonne; compat backward)
  - benchmark/suite/cli.py (entrypoint: python -m benchmark.suite.cli)
  - benchmark/suite/configs.yaml (schema superset di benchmark/configs/benchmark_configs.yaml)
  - benchmark/run_all.bat (nuovo batch unificato: indicizza, baseline se mancante, post, ab_report, decision)
  - changes/CHANGELOG.ndjson (append per riga JSON)
  - CHANGELOG.md (front‑matter YAML + sezioni leggibili)
  - scripts/add_changelog.py (append automatico a entrambi i changelog)

- File esistenti (modifiche mirate)
  - rag_local/rag/generator.py
    - Aggiungere misurazione TTFT in generate_stream: tempo tra chiamata e primo token.
    - Contatori tokens_emitted, tokens_per_sec; prompt_tokens/completion_tokens se Ollama restituisce usage.
    - Popolare result["timings"] e result["counters"] (nuovo) quando cfg.metrics.emit_timings true.
  - rag_local/rag/pipeline.py
    - In answer()/answer_stream() propagare generator.timings/counters in result["timings"]/["counters"] quando metrics.emit_timings true.
    - Nessuna rottura firma pubblica; solo arricchimento output.
  - benchmark/scripts/compare_and_decide.py
    - Leggere p95_response_time come oggi; se presenti nuove chiavi (ttft_ms, tokens_per_sec, rerank_ms_p95) includere riepilogo informativo (non vincolante) nelle stampe; lasciare criteri decisionali invariati salvo futura estensione.
  - benchmark/scripts/ab_report.py
    - Aggiungere colonne opzionali “TTFT (ms)” e “tokens/sec” se presenti nelle summary; fallback a “-” se assenti.
  - README.md
    - Riscrittura come documento unico: overview, struttura, setup, runners test/benchmark, policy, troubleshooting.
  - pnpm-workspace.yaml (nessuna modifica)
  - apps/ui/package.json
    - Aggiungere script "e2e": "playwright test" e devDependency "@playwright/test".

- File spostati (legacy/)
  - Creare benchmark/legacy/
  - Spostare:
    - benchmark/run_quick_test.bat
    - benchmark/smoke_all.bat
    - benchmark/scripts/quick_baseline.py
    - benchmark/scripts/quick_benchmark.py
    - benchmark/scripts/quick_test.py
    - benchmark/scripts/debug_one.py (se solo diagnostico)
  - Mantenere:
    - benchmark/scripts/benchmark_runner.py come legacy (per comparazioni e compat), con nota di deprecazione nel README.

[Functions]
Definire nuove funzioni per orchestrare i test e potenziare le metriche; modificare funzioni esistenti per esporre i nuovi dati.

- Nuove funzioni
  - scripts/run_all_tests.py
    - main(argv: list[str]) -> int
    - run_pytests(paths: list[str], markers: str | None, kexpr: str | None) -> int
    - run_playwright(filter: str | None) -> int
    - Stampa riassunto finale e ritorna exit code combinato.
  - benchmark/suite/runner.py (classe BenchmarkSuite)
    - __init__(configs_yaml: str, dataset_path: str, results_dir: str)
    - run_speed(config: str, runs: int) -> dict
    - run_quality(config: str) -> dict
    - run_full(configs: list[str], runs: int) -> dict
    - save_results(results: dict, output_file: str | None) -> Path
    - print_summary(results: dict) -> None
  - benchmark/suite/metrics.py
    - class SystemMetricsCollector(interval_s: float = 0.5): context manager per cpu%, ram, gpu% (se pynvml disponibile)
    - helpers: calc_ttft(stream_iter) -> float; compute_tokens_per_sec(tokens_emitted: int, elapsed_s: float) -> float

- Modifiche funzioni esistenti
  - rag_local/rag/generator.py
    - generate_stream(...): misurare TTFT; accumulare contatori; esporre timings/counters.
    - generate(...): esporre timings/counters se disponibili.
  - rag_local/rag/pipeline.py
    - answer()/answer_stream(): if cfg.metrics.emit_timings true, consolidare retrieval_ms/rerank_ms + generator.ttft_ms + counters nel result.
  - benchmark/scripts/compare_and_decide.py
    - decide(...): leggere e stampare (se presenti) ttft_ms medio, tokens/sec medio, rerank_ms_p95; lasciare logica keep/revert invariata.

- Funzioni rimosse
  - Nessuna (funzionalità “quick*” deprecate e spostate; non rimosse per compatibilità).

[Classes]
Introdurre classi per incapsulare benchmark e raccolta metriche; aggiornare pipeline senza alterare interfacce pubbliche.

- Nuove classi
  - benchmark/suite/runner.py: class BenchmarkSuite
    - Metodi: run_speed, run_quality, run_full, save_results, print_summary
  - benchmark/suite/metrics.py: class SystemMetricsCollector
    - Raccoglie metriche di sistema in background (opzionale), output medio nel periodo del test.

- Classi modificate
  - rag_local/rag/pipeline.RAGPipeline
    - Nessuna modifica di firma/metodi pubblici; arricchire structure del dict result con timings/counters (solo se metrics.emit_timings true).

- Classi rimosse
  - Nessuna.

[Dependencies]
Aggiunte/aggiornamenti alle dipendenze per test/metriche.

- Python (dev/test)
  - pytest, pytest-asyncio, pytest-cov
  - httpx, anyio (client FastAPI async)
  - psutil (CPU/mem), pynvml (GPU; opzionale con fallback silenzioso)
  - rapidfuzz (keyword/lexical scoring ausiliario se utile)
- Node (UI E2E)
  - @playwright/test (devDependency) e script “e2e”
  - Nota: download browsers Playwright su richiesta (playwright install)

[Testing]
Struttura di test multilivello e linee guida di validazione.

- Unit (rag_local/rag/*): test su retriever/reranker/generator con fixture minime; assert su contratti.
- Integration (apps/server): httpx AsyncClient → /api/health, /api/config; (opz.) smoke /api/chat/stream in dev mocks.
- Smoke (Python): integrazione end‑to‑end con dataset minimale (già esiste run_smokes_and_report; allineare output).
- E2E UI (Playwright): flusso base chat (demo/mock), check rendering, interazione, streaming badge/TTFT UI (se visibile).
- Coverage: pytest-cov (HTML/XML locali). Non richiesto coverage TS al primo pass.
- CI locale: runner .bat + script Python; eventuale estensione futura per CI server.

[Implementation Order]
Sequenza di implementazione per ridurre rischi e conflitti.

1) Infrastruttura test Python
   - Aggiungere dipendenze test (requirements-full.txt)
   - Creare tests/python/conftest.py e test server basici (health/config)
2) E2E UI con Playwright
   - Aggiungere @playwright/test in apps/ui e playwright.config.ts + smoke.spec.ts
3) Runner unificato test
   - Implementare scripts/run_all_tests.py + run_tests.bat (esecuzione pytest + e2e, più filtri per singolo test)
4) Strumentazione generator/pipeline
   - Implementare TTFT e counters in rag_local/rag/generator.py e propagazione in pipeline.py, protetti da metrics.emit_timings
5) Nuova benchmark suite
   - Aggiungere benchmark/suite/* (runner, metrics, report, cli) + configs superset
6) Report A/B aggiornato
   - Estendere benchmark/scripts/ab_report.py per nuove colonne opzionali
   - Integrare con compare_and_decide (stampa estesa, logica invariata)
7) Migrazione legacy
   - Spostare quick_* e storici in benchmark/legacy/ e aggiornare riferimenti
8) Documentazione
   - Riscrivere README.md come documento unico e creare CHANGELOG.md + changes/CHANGELOG.ndjson
9) Script changelog
   - scripts/add_changelog.py e registrare l’attività corrente
10) Validazione finale
   - Eseguire run_tests.bat e benchmark/run_all.bat; verificare report/decision; correggere eventuali difformità
