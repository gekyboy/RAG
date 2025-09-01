# 🏁 Sistema di Benchmark RAG

Sistema per testare e confrontare le prestazioni generali del sistema RAG sui documenti aziendali OVV. Valuta sia velocità che qualità delle risposte e produce report e decisioni automatiche KEEP/REVERT.

Nota: Sono supportate due configurazioni ufficiali:
- fast_no_rerank (velocità)
- quality_full (qualità)

Sono presenti anche i profili legacy solo per baseline/rollback:
- fast_legacy
- quality_legacy

---

## ✅ One‑click runner (Windows)

Esegui tutti i benchmark e genera report con un click:
- File: `benchmark\run_benchmarks_and_report.bat`

Cosa fa:
1) Attiva `.venv`
2) Indicizza FAST e QUALITY
3) Crea baseline se mancanti:
   - `benchmark/results/baseline_fast.json`
   - `benchmark/results/baseline_quality.json`
4) Esegue i benchmark post‑cambi:
   - `benchmark/results/post_fast.json`
   - `benchmark/results/post_quality.json`
5) Genera A/B report:
   - `benchmark/results/ab_report.md`
6) Esegue decisione automatica (KEEP/REVERT):
   - `benchmark/results/decision_quality.txt`

Esecuzione:
- Doppio click su `benchmark\run_benchmarks_and_report.bat`
- Oppure da terminale (root repo): `benchmark\run_benchmarks_and_report.bat`

Prerequisiti:
- `.venv` presente e dipendenze installate
- Ollama attivo con i modelli necessari
- PDF presenti in `data/pdfs`

---

## 🔍 One‑click smoke tests

Esegui tutti gli smoke test e apri il report:
- File: `benchmark\run_smokes_and_report.bat`

Cosa fa:
1) Attiva `.venv`
2) Indicizza FAST e QUALITY (se necessario)
3) Esegue `benchmark/scripts/run_smokes_and_report.py`
4) Apre `benchmark/results/smokes_report.txt`

Esecuzione:
- Doppio click su `benchmark\run_smokes_and_report.bat`
- Oppure: `benchmark\run_smokes_and_report.bat`

---

## 📁 Struttura

```
benchmark/
├── configs/
│   ├── benchmark_configs.yaml        # fast_no_rerank, quality_full (+ legacy)
│   └── quick_test_configs.yaml       # (opzionale) set rapido
├── test_data/
│   ├── test_questions.json           # dataset principale (OVV)
│   └── quick_test_questions.json     # dataset rapido
├── results/                          # Risultati dei test
│   ├── baseline_fast.json
│   ├── baseline_quality.json
│   ├── post_fast.json
│   ├── post_quality.json
│   ├── ab_report.md
│   └── decision_quality.txt
├── run_benchmarks_and_report.bat     # 1‑click: benchmark + report + decision
├── run_smokes_and_report.bat         # 1‑click: smoke tests + report
├── smoke_all.bat                     # (storico) smokes in sequenza
└── scripts/
    ├── benchmark_runner.py           # Core runner (CLI)
    ├── ab_report.py                  # Genera ab_report.md
    ├── compare_and_decide.py         # KEEP/REVERT secondo criteri
    ├── quick_benchmark.py            # Benchmark rapido
    ├── run_smokes_and_report.py      # Smokes orchestrator (con report)
    ├── smoke_chat.py / two_turns.py  # Smokes chat
    ├── direct_test.py                # Smoke non‑interattivo
    ├── check_telemetry_noise.py      # Check rumore telemetria
    └── check_opentelemetry_stub.py   # Verifica compat simboli OTEL
```

---

## 🚀 Uso CLI (manuale)

Benchmark completo (config singola):
```
python benchmark/scripts/benchmark_runner.py --configs fast_no_rerank --speed-runs 3 --output baseline_fast.json
python benchmark/scripts/benchmark_runner.py --configs quality_full --speed-runs 3 --output baseline_quality.json

python benchmark/scripts/benchmark_runner.py --configs fast_no_rerank --speed-runs 3 --output post_fast.json
python benchmark/scripts/benchmark_runner.py --configs quality_full --speed-runs 3 --output post_quality.json
```

Report A/B:
```
python benchmark/scripts/ab_report.py ^
  --results-dir benchmark/results ^
  --baseline-fast baseline_fast.json --post-fast post_fast.json ^
  --baseline-quality baseline_quality.json --post-quality post_quality.json ^
  --out ab_report.md
```

Decisione automatica:
```
python benchmark/scripts/compare_and_decide.py ^
  --baseline benchmark/results/baseline_quality.json ^
  --experimental benchmark/results/post_quality.json ^
  --min-quality-gain 0.00 --max-time-regression 0.20 ^
  --max-p95-regression 0.20 --quality-tolerance 0.01 ^
  --decision-file decision_quality.txt
```

---

## 📊 Metriche (aggiornato)

Il runner produce:
- Velocità
  - avg/median/std/min/max per domanda
  - p95_response_time (aggregato)
- Qualità
  - keyword match medio (avg_quality_score)
  - nDCG@10 (media) sui contesti
  - Recall@50 (rate) confrontando metadata.title vs source_document (dataset)
- Rerank timing
  - p95_rerank_ms (se disponibile `metrics.emit_timings: true`)

Report:
- `ab_report.md`: confronto baseline vs post (avg_quality, avg_time, p95, nDCG@10, Recall@50, delta)
- `decision_quality.txt`: KEEP/REVERT con motivazione a console

---

## 🔒 Criteri KEEP/REVERT (guardrail)

Implementati in `compare_and_decide.py`:
- Regola principale: qualità ≥ baseline − 1% (tolleranza) e regressione tempo ≤ +20%, p95 entro +20%
- Eccezione: se qualità ↑ ≥ +20%, è permessa regressione tempo ≤ +20% (p95 entro +20%)
- Output: stampa confronto e scrive `decision_quality.txt`

Questi criteri rispettano la policy globale:
- Reg. velocità: non superare +20% (in questo flusso la regressione non è ammessa se non con qualità ↑ ≥ 20%)
- Reg. qualità: non peggiorare oltre 1% (tolleranza configurabile)

---

## 🔍 Smoke test rapidi

Script orchestratore:
```
python benchmark/scripts/run_smokes_and_report.py
```
- Report: `benchmark/results/smokes_report.txt`
- Exit code: 0 se tutti OK, 1 se almeno un test fallisce

Batch 1‑click:
- `benchmark\run_smokes_and_report.bat`

---

## ⚙️ Configurazioni supportate

| Configurazione  | Velocità attesa | Qualità attesa | Reranker |
|-----------------|------------------|----------------|----------|
| fast_no_rerank  | Alta             | Media          | OFF      |
| quality_full    | Media            | Alta           | ON       |

Config legacy per baseline/rollback:
- fast_legacy → `rag_local/config.fast.legacy.yaml`
- quality_legacy → `rag_local/config.quality.legacy.yaml`

---

## 📦 Requisiti

- Python 3.10–3.11
- RAG operativo in `rag_local/`
- Ollama attivo con modelli richiesti (LLM + embeddings)
- Indice Chroma su `data/chroma` oppure indicizzare con:
  ```
  python rag_local/main.py --mode index --config fast
  ```

---

## 🛠️ Troubleshooting

- Modelli assenti (Ollama): `ollama list`, poi `ollama pull <modello>`
- Telemetria rumorosa: `python benchmark/scripts/check_telemetry_noise.py` → `benchmark/results/telemetry_check.txt`
- p95 non valorizzati: assicurati che `metrics.emit_timings: true` in QUALITY (`rag_local/config.quality.yaml`)
- Indice corrotto: cancella `data/chroma/` e reindicizza

---

## 📈 Esempio di output (riassunto)

```
🏆 CLASSIFICA COMPLESSIVA:
  1. fast_no_rerank        score=0.47
  2. quality_full          score=0.21

🏃‍♂️ Più veloce: fast_no_rerank (avg=9.8s, p95=12.3s)
🎯 Miglior qualità: quality_full (score=0.43, nDCG@10=0.36, Recall@50=0.84)
