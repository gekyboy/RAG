# Implementation Plan

[Overview]
Eseguire tutti gli smoke test, i sanity test e il benchmark completo (fast_no_rerank e quality_full), analizzare i risultati e produrre un resoconto consolidato sullo stato attuale, applicando le policy di regressione prestazionale.

Il sistema include una pipeline RAG locale (Ollama + Chroma) con due profili ufficiali: FAST (fast_no_rerank) e QUALITY (quality_full). Il benchmark misura velocità e qualità tramite script dedicati in benchmark/scripts. Questo piano definisce come avviare ed osservare i test, raccogliere gli artefatti in benchmark/results, generare report riassuntivi e verificare eventuali regressioni rispetto ai risultati precedenti. La policy globale richiede smoke test e benchmark ad ogni modifica e impone revert se la regressione di velocità è ≥ 20%.

[Types]  
Definire strutture dati logiche per interpretare i risultati prodotti dagli script.

- BenchmarkInfo
  - timestamp: string (ISO 8601)
  - configs_tested: List[string]
  - num_questions: int
  - speed_runs_per_question: int

- SpeedResult
  - config_name: string
  - avg_response_time: float (seconds)
  - median_response_time: float
  - std_response_time: float
  - min_response_time: float
  - max_response_time: float
  - questions_tested: int
  - failed_runs: int

- QualityResult
  - config_name: string
  - avg_quality_score: float (0..1)
  - avg_response_time: float (seconds)
  - questions_tested: int
  - failed_questions: int
  - detailed_results: List[{
      question_id: string|int,
      question: string,
      answer?: string,
      response_time: float,
      quality_score: float,
      keywords_found: List[string],
      total_keywords: int,
      contexts_used?: int,
      error?: string
    }]

- Comparison
  - speed_ranking: List[{ config: string, avg_time: float }]
  - quality_ranking: List[{ config: string, quality_score: float }]
  - overall_ranking: List[{
      config: string,
      overall_score: float,
      speed_score: float,
      quality_score: float
    }]

- SmokeTestResult
  - test_name: string
  - cmd: string
  - exit_code: int
  - stdout_excerpt: string
  - stderr_excerpt: string

- SystemStatus
  - telemetry_noise_present: bool
  - chroma_import_ok: bool
  - otel_stub_ok: bool

- ConsolidatedReport
  - smokes: List[SmokeTestResult]
  - status_checks: SystemStatus
  - speed: Dict[string, SpeedResult]
  - quality: Dict[string, QualityResult]
  - comparison: Comparison
  - notes: string

[Files]
I test non modificano i sorgenti: producono/aggiornano artefatti nella directory risultati.

- Nuovi/aggiornati (output)
  - benchmark/results/smokes_report.txt (wrapper smoke + check)
  - benchmark/results/telemetry_check.txt (rumore telemetria)
  - benchmark/results/opentelemetry_check.txt (stub OTEL richiesto)
  - benchmark/results/test_chroma_import.txt (import di compatibilità)
  - benchmark/results/benchmark_results_YYYYMMDD_HHMMSS.json (risultati completi)
  - benchmark/results/benchmark_report_YYYYMMDD_HHMMSS.txt (report testuale)
  - benchmark/results/resoconto_stato_attuale.txt (resoconto finale consolidato)
- Esistenti da consultare (input)
  - benchmark/configs/benchmark_configs.yaml
  - benchmark/test_data/test_questions.json
  - rag_local/config.fast.yaml
  - rag_local/config.quality.yaml
- Nessun file da eliminare o spostare
- Nessun aggiornamento ai file di configurazione applicato dal piano (solo lettura)

[Functions]
Non sono richiesti cambiamenti a funzioni esistenti; si eseguono procedure CLI con parametri controllati.

- Procedure/Comandi da eseguire
  - Smoke wrapper:
    - python benchmark/scripts/run_smokes_and_report.py
  - Sanity test (UTF-8):
    - cmd: chcp 65001 && python -X utf8 benchmark/scripts/test_benchmark.py
  - Benchmark completo (2 config, 3 run):
    - python benchmark/scripts/benchmark_auto.py
    - Alternativa rapida: python benchmark/scripts/quick_benchmark.py
  - Analisi risultati (evita problemi encoding in console, scrive file report):
    - cmd: chcp 65001 && python -X utf8 benchmark/scripts/analyze_results.py benchmark/results/<ULTIMO_JSON> --output-dir benchmark/results 1>NUL 2>&1
  - Confronto baseline vs nuovo per policy regressione (facoltativo ma raccomandato):
    - python benchmark/scripts/compare_and_decide.py --baseline benchmark/results/<baseline.json> --experimental benchmark/results/<nuovo.json> --min-quality-gain 0.05 --max-time-reg 0.20

[Classes]
Nessuna modifica/aggiunta/rimozione di classi nel codice sorgente. Gli script esistenti gestiscono la pipeline e la raccolta metriche.

[Dependencies]
Nessuna nuova dipendenza. Prerequisiti operativi:
- Python 3.10–3.11
- Ollama attivo con modelli:
  - Embedding: bge-m3
  - LLM: llama3.1:8b-instruct-q4_k_m (o q4_K_M)
- Librerie già presenti (estratto pip freeze): chromadb, sentence-transformers, rank-bm25, pyyaml, pymupdf, tqdm, requests, numpy, torch+cu121.
- Indice Chroma esistente in data/chroma (altrimenti indicizzare con: python rag_local/main.py --mode index --config fast)

[Testing]
Eseguire:
- Smoke e check stabili (stderr pulito/UTF-8/telemetria spenta) con report unico.
- Sanity test benchmark (import, config, dataset) con forzatura UTF-8 su Windows.
- Benchmark completo (velocità + qualità) per fast_no_rerank e quality_full.
- Analisi e generazione report testuale.
- Validazione policy:
  - Se qualità aumenta ≥ +0.05 e regressione tempo ≤ +20% → KEEP.
  - Se regressione velocità ≥ 20% → REVERT alla versione precedente (per .clinerules).
- Consolidamento in un unico file resoconto_stato_attuale.txt.

[Implementation Order]
Sequenza di esecuzione per ridurre attriti e garantire artefatti coerenti.

1) Verifica prerequisiti
   - Ollama in esecuzione (ollama serve); modelli presenti (bge-m3, llama3.1:8b-instruct-q4_k_m).
   - Indice Chroma presente; se assente: python rag_local/main.py --mode index --config fast.

2) Esegui smoke test wrapper
   - python benchmark/scripts/run_smokes_and_report.py
   - Verifica benchmark/results/smokes_report.txt e exit codes.

3) Esegui sanity test benchmark
   - chcp 65001 && python -X utf8 benchmark/scripts/test_benchmark.py
   - Risolvi eventuali errori di encoding o import riportati.

4) Esegui benchmark completo
   - python benchmark/scripts/benchmark_auto.py
   - Attendi completamento; individua l’ultimo JSON in benchmark/results.

5) Analizza risultati e genera report testuale
   - chcp 65001 && python -X utf8 benchmark/scripts/analyze_results.py <ultimo_json> --output-dir benchmark/results
   - Conferma creazione benchmark_report_*.txt.

6) Verifica regressioni vs baseline (opzionale ma raccomandato)
   - python benchmark/scripts/compare_and_decide.py --baseline <json baseline> --experimental <ultimo_json> --min-quality-gain 0.05 --max-time-reg 0.20
   - Se regressione ≥ 20% in velocità → REVERT ai settaggi/commit precedenti.

7) Compila resoconto consolidato
   - Raccogli: smokes_report.txt, benchmark_results_*.json, benchmark_report_*.txt, telemetry/opentelemetry/chroma checks.
   - Scrivi benchmark/results/resoconto_stato_attuale.txt con sintesi chiara (stato OK/KO, metriche chiave, decisione KEEP/REVERT).
