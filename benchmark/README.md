# 🏁 Sistema di Benchmark RAG

Sistema per testare e confrontare le prestazioni generali del sistema RAG sui documenti aziendali OVV. Valuta sia velocità che qualità delle risposte.

Nota: Sono supportate solo 2 configurazioni ufficiali:
- fast_no_rerank (velocità)
- quality_full (qualità)

Configurazioni e profili precedenti/alternativi (balanced, fast_alternative_embedding, quality_alternative_llm, ultra_fast_optimized, quality_experimental) sono stati rimossi per pulizia.

## 📁 Struttura

```
benchmark/
├── configs/
│   ├── benchmark_configs.yaml        # 2 configurazioni supportate (fast_no_rerank, quality_full)
│   └── quick_test_configs.yaml       # (opzionale) set rapido, se usato dagli script
├── test_data/
│   ├── test_questions.json          # 10 domande documenti aziendali OVV
│   └── quick_test_questions.json    # 2 domande per test rapidi
├── results/                          # Risultati dei test
│   ├── benchmark_results_*.json     # Risultati completi
│   └── benchmark_report_*.txt       # Report testuali
└── scripts/
    ├── benchmark_runner.py          # Core runner (CLI)
    ├── benchmark_auto.py            # Benchmark automatico (2 config)
    ├── benchmark_complete.py        # Benchmark interattivo (2 config)
    ├── benchmark_completo.py        # Benchmark comparativo fast vs quality
    ├── analyze_results.py           # Analisi risultati (text + opz. grafici)
    ├── quick_benchmark.py           # Benchmark rapido (2 config)
    ├── run_example.py               # Esempio d'uso (2 config)
    └── test_benchmark.py            # Test del sistema
```

## 🚀 Modalità d’uso

### 🎯 Benchmark automatico completo (consigliato)
```
cd benchmark/scripts
python benchmark_auto.py
```
- Configurazioni: fast_no_rerank, quality_full
- Domande: 10
- Run per domanda: 3
- Salva JSON con timestamp e stampa riassunti

### ⚡ Benchmark rapido (verifica veloce)
```
cd benchmark/scripts
python quick_benchmark.py
```
- Configurazioni: fast_no_rerank, quality_full
- 1 run per domanda sul dataset principale

### 🎮 Benchmark interattivo
```
cd benchmark/scripts
python benchmark_complete.py
```
- Chiede conferma, esegue le 2 configurazioni e salva i risultati

### 🧪 Test del sistema
```
cd benchmark/scripts
python test_benchmark.py
```
- Verifica import librerie, caricamento configurazioni e domande

### 📊 Analisi risultati
```
# Analizza un file di risultati
python analyze_results.py ../results/benchmark_results_YYYYMMDD_HHMMSS.json

# (Opz.) Specifica directory di output per report
python analyze_results.py ../results/file.json --output-dir ./report_dir
```

## 🔍 Smoke test rapidi

Esegui controlli minimi end-to-end sul sistema RAG (streaming e non-interattivo).
- Nota percorsi: tutti i path negli esempi sono relativi alla root del repository.

Prerequisiti:
- Ollama in esecuzione (ollama serve) con modelli richiesti
- Indice Chroma creato (se assente): python rag_local/main.py --mode index --config fast

Comandi:
- Chat streaming (QUALITY - default):
  python benchmark/scripts/smoke_chat.py
- Chat streaming (FAST):
  python benchmark/scripts/smoke_chat.py --config fast
- Test diretto non-interattivo (QUALITY):
  python benchmark/scripts/direct_test.py

Codici di uscita: 0 = OK, 1 = errore.
In alternativa su Windows: benchmark\smoke_all.bat (esegue tutti gli smoke in sequenza).

## ⚙️ Configurazioni supportate

| Configurazione       | Velocità attesa | Qualità attesa | Reranker |
|----------------------|------------------|----------------|----------|
| fast_no_rerank       | Alta             | Media          | OFF      |
| quality_full         | Bassa            | Alta           | ON       |

Suggerimenti d’uso:
- Produzione quotidiana/chat rapida: fast_no_rerank
- Q&A puntuali/report: quality_full

Novità qualità (configurazioni YAML)
- retrieval.score_fusion_mode: "weighted" | "sum_norm" | "zscore" (default consigliato per QUALITY: zscore)
- retrieval.mmr: { enabled, lambda, k } per diversificazione MMR
- reranker.mix_with_retrieval: { enabled, alpha } → score_final = (1-alpha)*retrieval + alpha*rerank
- context: { min_relevance_threshold, deduplicate, max_contexts } → gating e dedup nel flusso
- generator.citation_style: "title_page" | "short_id" | "none" → formattazione citazioni coerente

Profilo QUALITY aggiornato (estratto)
retrieval:
  score_fusion_mode: "zscore"
  mmr: { enabled: true, lambda: 0.7, k: 10 }
reranker:
  backend: "cross-encoder"
  model_name: "BAAI/bge-reranker-v2-m3"
  score_norm: true
  mix_with_retrieval: { enabled: true, alpha: 0.2 }
context:
  min_relevance_threshold: 0.10
  deduplicate: true
  max_contexts: 10
generator:
  citation_style: "title_page"

KEEP/REVERT (decisione automatica)
- Criteri: KEEP se qualità ↑ ≥ +0.05 e regressione tempo ≤ +20%; altrimenti REVERT e prova altro settaggio.
- Risultato quick OVV (4 domande): quality_full (aggiornato) ha ottenuto avg_quality 0.2667 vs 0.2167 (+0.050) e tempo medio 4.32s (nessuna regressione) → DECISIONE: KEEP.
- Per eseguire benchmark completo:
  python benchmark_auto.py
- Per quick benchmark:
  python quick_benchmark.py

## 📊 Metriche

- Velocità: tempo medio, mediana, std, min/max per domanda
- Qualità: punteggio qualità/keywords match, contesti usati
- Stabilità: success rate per domanda
- Memoria (alcuni script): peak e variazioni durante le query

## 🔧 Requisiti

- Python 3.10–3.11
- Sistema RAG funzionante in ../rag_local/
- Ollama attivo con modelli richiesti (LLM + embeddings)
- Indice Chroma costruito (data/chroma presente); in caso contrario: `cd rag_local && python main.py --mode index --config fast`

## 🛠️ Troubleshooting

- Modelli assenti in Ollama: `ollama list` e `ollama pull <modello>`
- Telemetria Chroma rumorosa: vedi `rag_local/rag/early_env.py`
- Matplotlib non installato: analyze_results genera comunque report testuali
- Indice corrotto: eliminare `data/chroma/` e reindicizzare

## 📈 Esempio di output (riassunto)

```
🏆 CLASSIFICA COMPLESSIVA:
  1. fast_no_rerank        score=0.47
  2. quality_full          score=0.21

🏃‍♂️ Più veloce: fast_no_rerank (avg=9.8s)
🎯 Miglior qualità: quality_full (score=0.43)
```

## 🧹 Pulizia e policy

- Sono mantenute solo le configurazioni: fast_no_rerank, quality_full.
- Eventuali riferimenti a configurazioni rimosse nei vecchi report JSON rimangono solo a scopo storico.
- Gli script sono stati aggiornati per non elencare più profili obsoleti.

## 🧯 Stabilità e Telemetria (aggiornato)

- Il progetto usa `rag_local/rag/early_env.py` che, se importato come prima riga nei runner RAG, disattiva la telemetria (CHROMA_*/POSTHOG_*/OTEL_*) e forza l'I/O UTF-8.  
- Gli script di benchmark usano `subprocess.Popen(..., encoding="utf-8", errors="replace")` per evitare UnicodeDecodeError su Windows (cp1252).
- Sono disponibili check dedicati:
  - `python benchmark/scripts/check_telemetry_noise.py` → scrive `benchmark/results/telemetry_check.txt`
  - `python benchmark/scripts/check_opentelemetry_stub.py` → verifica simboli OTEL richiesti (OPERATION/ALL; trace_method/trace_function)
  - `python benchmark/scripts/test_chroma_import.py` → verifica import `chromadb.api.segment` in presenza dei filtri/compatibilità

## 📦 Wrapper smoke completo e artefatti

Esegue tutti gli smoke e scrive un report unico:

```
python benchmark/scripts/run_smokes_and_report.py
```

- Report: `benchmark/results/smokes_report.txt`
- Exit code: 0 se tutti OK, 1 se almeno un test fallisce
- Prerequisiti (percorsi relativi alla root repo):
  - Ollama attivo (ollama serve)
  - Indice Chroma creato
    - `python rag_local/main.py --mode index --config fast`

Se vedi errori di encoding o messaggi di telemetria in stderr:
- verifica che l'OTEL noise check sia OK: `python benchmark/scripts/check_telemetry_noise.py`
- esegui i check specifici indicati sopra per isolare eventuali differenze di build Chroma.
