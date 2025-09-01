# Implementation Plan

[Overview]
Ottimizzare la pipeline RAG locale mantenendo due profili (FAST e QUALITY) introducendo chunking token-based con confini semantici e parent-child, fusione RRF nel retriever, re-ranking come ordinatore finale, metadati legali e spans, oltre a benchmark/rollback automatico con criteri di accettazione formali.

Questo piano introduce miglioramenti mirati e non distruttivi, protetti da feature flag e da una procedura A/B contro baseline con rollback automatico. L’architettura attuale (Windows offline, Ollama, Chroma persistente) resta invariata: si estendono componenti modulari esistenti (pdf_ingest, retriever, reranker, pipeline) e si aggiornano i profili YAML. Il benchmark viene ampliato per misurare metriche retrieval (Recall@50, nDCG@10) e latenza p95 end-to-end e p95 re-rank, generando report comparativo e decisione KEEP/REVERT.

[Types]  
Definire e documentare i tipi dati/strutture nuove ed aggiornate per coerenza lungo la pipeline.

- Config keys (YAML → AppConfig.extras o sezioni note):
  - ingest.tokenizer: Dict
    - type: "hf" | "heuristic"
    - path: str (path a tokenizer.json HF locale; opzionale)
    - fallback_chars_per_token: float (es. 4.0)
  - ingest.parent_child: Dict
    - enabled: bool (default true)
    - child_target_tokens: int (QUALITY 450; FAST 350)
    - child_overlap_pct: float (QUALITY 0.15; FAST 0.10)
    - parent_target_tokens: int (QUALITY 1200–1400; FAST ~1000)
  - retrieval.rrf: Dict
    - use_rrf: bool (default true)
    - k: int (default 60)
  - retrieval.mmr: Dict (già esistente)
    - enabled: bool
    - lambda: float (QUALITY 0.2)
    - k: int (QUALITY 32)
  - reranker.final_sort_only: bool (default true)  // impone ordinamento 100% score_rerank; in caso di pari punteggio tie-break sull’ordine in input (RRF/MMR)
  - metrics: Dict (opzionale)
    - emit_timings: bool (default true)
- Chunk record (corpus_jsonl + vectorstore):
  - id: str (SHA1 testo+meta, invariato)
  - text: str
  - metadata: Dict
    - source: str (path relativo)
    - title: str (basename PDF)
    - page: int
    - start_char: int
    - end_char: int
    - parent_id: str (id gruppo semantico: articolo/capo/sezione/allegato/comma)
    - child_index: int (posizione del figlio nel parent)
    - boundary_label: str ("articolo" | "capo" | "sezione" | "allegato" | "comma" | "none")
    - fonte: str (se disponibile)
    - tipo_atto: str (DLgs/DPR/Delibera/…)
    - data_pubblicazione: str (ISO YYYY-MM-DD, se parsabile)
    - ambito: str (es. rifiuti urbani/speciali) se inferibile
    - cer_codes: List[str] (codici CER rilevati)
    - keywords: List[str] (sinonimi/abbreviazioni es.: "MUD","catasto rifiuti","iscrizione Albo")
- Parent reconstruction cache (LRU):
  - key: (parent_id, child_index, profile_name)
  - value: Dict { text: str, children: [chunk], token_count: int, range: (first_idx,last_idx), built_at: ts }
  - cap: 512 voci; TTL: 10 minuti
- Metrics exposure:
  - Reranker._last_elapsed_ms: float
  - Pipeline last_metrics: Dict { total_ms, rerank_ms, retrieval_ms } (solo se metrics.emit_timings true)

[Files]
Modifiche puntuali e file nuovi per implementare le feature richieste.

- Nuovi file:
  - rag_local/rag/tokenizer.py
    - Adapter locale per tokenizzazione:
      - load_tokenizer(cfg) → callable tokenize_count(text) / split_by_tokens(text, target, overlap_tokens)
      - Supporta HF tokenizer.json se presente; fallback euristico chars_per_token.
  - benchmark/scripts/ab_report.py
    - Genera ab_report.md (tabella + grafico) comparando baseline_* vs post_* (usa analyze_results e nuove metriche retrieval/latency).
- File da modificare:
  - rag_local/rag/pdf_ingest.py
    - Passare da chunking per caratteri a token-based via tokenizer adapter.
    - Aggiungere rilevazione confini semantici (regex): articolo|capo|sezione|allegato|comma.
    - Implementare parent-child: indicizzare solo i figli; arricchire metadata con parent_id/child_index/boundary_label.
    - Estrarre metadati legali (fonte, tipo_atto, data_pubblicazione, ambito, cer_codes, keywords) e normalizzazioni ("art."→"articolo", spazi/capoversi).
    - Salvare start_char/end_char per ogni chunk.
  - rag_local/rag/retriever.py
    - Sostituire fusione z-score con RRF: score = Σ 1/(k+rank_i), k=60 (configurabile).
    - Ordine pipeline: dense + BM25 → RRF → opzionale MMR (λ=0.2) → candidati finali.
    - Feature flags: retrieval.rrf.use_rrf, retrieval.rrf.k. MMR già supportato: adeguare parametri QUALITY.
  - rag_local/rag/reranker.py
    - Imporre final sort by score_rerank 100% (no mixing; tie-break su ordine in input).
    - QUALITY: re-rank top 32 → passare top 8–10 al generatore (config).
    - FAST: backend off (opzione attivabile).
    - Esportare _last_elapsed_ms per benchmark p95 re-rank.
  - rag_local/rag/pipeline.py
    - Parent-child expansion a query-time:
      - Dopo rerank, ogni figlio selezionato produce un “parent” combinando figli confinanti (fino a parent_target_tokens).
      - Usare tokenizer adapter per calcolo token e trimming.
      - Dedup Jaccard a 0.85 (già presente; rendere soglia configurabile in context.dedup_jaccard_threshold).
    - Esportare timings: retrieval_ms (search), rerank_ms (da reranker), total_ms.
    - Propagare spans/metadati arricchiti al generatore.
  - rag_local/rag/config.py
    - Accettare nuove chiavi (ingest.tokenizer, ingest.parent_child, retrieval.rrf, context.dedup_jaccard_threshold, metrics.emit_timings, reranker.final_sort_only).
    - Defaults robusti e backward compatible.
  - rag_local/rag/vectorstore.py
    - Nessun cambio funzionale: assicurare pass-through metadati ampliati e list conversion coerente.
  - rag_local/config.fast.yaml
    - Aggiornare a parametri FAST richiesti (child 350 tokens, 10% overlap; dense_top_k=16, bm25_top_k=24; RRF k=60; re-ranker OFF per default; parent_target ≈1000; mmr off).
    - Aggiungere sezioni tokenizer/parent_child/rrf/context.metrics.
  - rag_local/config.quality.yaml
    - Aggiornare a parametri QUALITY richiesti (child 450 tokens, overlap 15%; dense_top_k=50, bm25_top_k=50; RRF k=60; MMR λ=0.2, k=32; rerank top32→top8-10; parent_target 1200–1400).
    - Disabilitare mixing con retrieval per ordinamento finale puro.
  - benchmark/scripts/benchmark_runner.py
    - Misurare Recall@50, nDCG@10 (match by metadata.title vs question.source_document).
    - Strumentare latenza p95 end-to-end e p95 re-rank (usando pipeline metrics e reranker._last_elapsed_ms).
    - Salvare baseline_fast.json, baseline_quality.json, post_fast.json, post_quality.json secondo modalità.
  - benchmark/scripts/compare_and_decide.py
    - Estendere per usare Recall@50, nDCG@10 e p95 time come criteri di decisione conformi ai requisiti.
  - benchmark/scripts/analyze_results.py
    - Abilitare generazione ab_report.md con tabella (Recall@50, nDCG@10, p95) e grafico.

[Functions]
Dettaglio funzioni nuove/modificate con firma e scopo.

- rag_local/rag/tokenizer.py
  - def load_tokenizer(cfg_ingest: dict) -> object
    - Ritorna un adapter con:
      - count_tokens(text: str) -> int
      - split_by_tokens(text: str, target_tokens: int, overlap_pct: float) -> List[Tuple[start_char, end_char]]
    - HF: carica tokenizer.json locale (usando tokenizers se disponibile); altrimenti heuristica: tokens ≈ ceil(len(text) / chars_per_token).
- rag_local/rag/pdf_ingest.py
  - def detect_boundaries(text: str) -> List[Tuple[label:str, start:int, end:int]]
    - Regex:
      - Articolo: (?i)\bart\.?\s*\d+[a-z]?\b → normalizzare "art."→"articolo"
      - Comma: (?i)\bcomma\s*\d+[a-z]?\b
      - CER: \b(?:\d{2}\s*){3}\b
  - def chunk_by_tokens(text: str, target: int, overlap_pct: float, tokenizer) -> List[Tuple[start,end]]
    - Restituisce spans char-based corrispondenti a finestre token-based.
  - def enrich_metadata(meta: Dict, page_text: str) -> Dict
    - Estrae/normalizza: fonte, tipo_atto, data_pubblicazione (ISO), ambito, cer_codes, keywords.
  - build_corpus(...): modificare per:
    - calcolare parent_id per segmenti semantici
    - creare figli con start_char/end_char, child_index, boundary_label
    - indicizzare SOLO figli
- rag_local/rag/retriever.py
  - def _fuse_rrf(dense: List[Dict], bm25: List[Dict], k_param: int) -> List[Dict]
    - rank per sorgente, punteggio rrf = Σ 1/(k + rank_i); normalizzare output su [0,1] per gating downstream.
  - search(...): usare _fuse_rrf se retrieval.rrf.use_rrf true; poi MMR opzionale.
- rag_local/rag/reranker.py
  - def rerank(...):
    - Ordinamento finale esclusivamente su score_rerank; tie-break: ordine di input.
    - Memorizzare self._last_elapsed_ms = elapsed_ms.
  - def get_last_elapsed_ms(self) -> float: ritorna ms dell’ultima chiamata.
- rag_local/rag/pipeline.py
  - def _expand_parent(child_chunk: Dict, target_tokens: int, tokenizer, cache) -> Dict
    - Ritorna nuovo chunk “parent” con text combinato (intorno al figlio) rispettando target tokens; metadati aggregati, spans aggiornati.
  - def answer(...):
    - Misurare retrieval_ms, rerank_ms, total_ms (se metrics.emit_timings).
    - Dopo rerank e selezione, applicare parent-child expansion e dedup Jaccard (soglia configurabile; default 0.85).
    - Restituire {"answer", "contexts", "metrics": {...}} (aggiunta non breaking per benchmark; main/chat ignorano chiave extra).
- rag_local/rag/config.py
  - Estendere load_config per leggere nuove chiavi e normalizzare default:
    - retrieval.rrf: {"use_rrf": True, "k": 60}
    - ingest.parent_child.enabled default True
    - ingest.tokenizer fallback_chars_per_token default 4.0
    - reranker.final_sort_only default True
    - context.dedup_jaccard_threshold default 0.85
    - metrics.emit_timings default True
- benchmark/scripts/benchmark_runner.py
  - Calcolare per ciascuna domanda:
    - top_k_retrieval = 50 (pre-rerank) → calcolo Recall@50 e nDCG@10 usando match tra metadata.title e source_document (dataset test_data/*).
    - raccogliere per-distribuzione le latenze (answer total, rerank_ms) e computare p95 a fine test.
  - Output JSON aggregato con campi:
    - retrieval_metrics: { recall_at_50, ndcg_at_10 }
    - latency: { p95_total_ms, p95_rerank_ms }
- benchmark/scripts/compare_and_decide.py
  - Integrare criteri:
    - Recall@50 e nDCG@10 >= baseline − 0.01 (nessuna regressione significativa)
    - p95 latenza FAST ≤ baseline + 5%, QUALITY ≤ baseline + 15%
    - In caso di miglioramento qualità > 20% (rispetto a baseline) mantenere anche se latenza peggiora entro +20% (secondo vincolo utente)
- benchmark/scripts/analyze_results.py & benchmark/scripts/ab_report.py
  - Generare ab_report.md con tabella comparativa (baseline vs post per profilo) e grafico (bar) su recall@50, ndcg@10, p95 latenza.

[Classes]
Nuove classi leggere a supporto della funzionalità.

- class TokenizerAdapter (rag_local/rag/tokenizer.py)
  - init: type, path, fallback_cpt
  - methods: count_tokens, split_by_tokens
- class ParentCache (rag_local/rag/pipeline.py oppure modulo dedicato)
  - LRU con TTL: get(key), set(key,value), purge_expired()
- class BoundarySegment (opzionale, semplice tuple/dict) per segnare sezioni semantiche:
  - fields: label, start_char, end_char, parent_id

[Dependencies]
Nessun vincolo online; introdurre dipendenze solo opzionali.

- Opzionale: tokenizers (HuggingFace) se presente localmente per usare tokenizer.json; fallback euristico 4 char/token se assente.
- Matplotlib già opzionale (analyze_results.py gestisce assenza).
- Nessun cambio su Ollama o Chroma; rispettare rag.early_env.

[Testing]
Approccio test/validazione e smoke/benchmark.

- Smoke test (già presenti): benchmark/scripts/run_smokes_and_report.py
  - Eseguire dopo re-index veloce con nuovi parametri.
- Benchmark baseline e post:
  - Prima dei cambi: eseguire baseline per FAST/QUALITY → benchmark/results/baseline_fast.json, benchmark/results/baseline_quality.json
  - Dopo i cambi: benchmark/results/post_fast.json, benchmark/results/post_quality.json
  - Generare report comparativo: benchmark/results/ab_report.md (tabella + grafico)
- Metriche:
  - Retrieval: Recall@50, nDCG@10
  - Latenza: p95 end-to-end e p95 re-rank
- Test di regressione:
  - benchmark/scripts/test_optimizations.py → aggiungere casi per:
    - RRF vs z-score (verifica ranking atteso su dataset sintetico)
    - Parent-child expansion (verifica lunghezza target e conservazione figli)
    - Tokenizer fallback vs HF (consistenza approssimata counts)
- Regole qualità/velocità (clinerules):
  - Nessuna regressione > 5% qualità o > 20% velocità; automatizzare rollback.

[Implementation Order]
Sequenza di implementazione con protezioni e rollback.

1) Git baseline e protezioni
   - Creare branch: improvebase
   - Tag baseline: baseline-pre-optim
   - Copie config legacy: salvare rag_local/config.fast_legacy.yaml e rag_local/config.quality_legacy.yaml prima di update
   - Introdurre feature flags: retrieval.rrf.use_rrf, ingest.parent_child.enabled, reranker.final_sort_only, metrics.emit_timings

2) Baseline benchmark (pre-cambi)
   - Eseguire indicizzazione attuale (profili esistenti)
   - Eseguire benchmark_runner (FAST e QUALITY) → salvare baseline_fast.json, baseline_quality.json

3) Tokenizer adapter
   - Aggiungere rag_local/rag/tokenizer.py
   - Integrare in pdf_ingest.py; config ingest.tokenizer
   - Fallback euristico se tokenizer.json non disponibile

4) Chunking token-based + boundaries + metadati + spans
   - Aggiornare pdf_ingest.py: detect_boundaries, chunk_by_tokens, enrich_metadata, start_char/end_char, parent_id/child_index/boundary_label, keywords/sinonimi e CER
   - Scrivere corpus JSONL aggiornato (solo figli)

5) Parent-child expansion a query-time
   - Aggiornare pipeline.py: ParentCache, _expand_parent; configurare target parent (QUALITY 1200–1400; FAST ~1000)
   - Propagare spans; rendere dedup soglia configurabile (default 0.85)

6) RRF fusion nel retriever
   - Aggiornare retriever.py: _fuse_rrf (k=60), ordine: dense+BM25 → RRF → MMR (QUALITY λ=0.2,k=32)
   - Flag use_rrf per eventuale rollback rapido

7) Re-ranker come ordinatore finale
   - Config QUALITY: cross-encoder BAAI/bge-reranker-v2-m3, re-rank top32 → pass top 8–10
   - Disabilitare mixing (final_sort_only=true); FAST: backend off
   - Esportare _last_elapsed_ms per p95 rerank

8) Aggiornare YAML profili
   - FAST: child 350/10%; dense_top_k=16, bm25_top_k=24, RRF k=60, mmr off, parent_target ~1000, reranker off (opzione attivabile base→top6)
   - QUALITY: child 450/15%; dense_top_k=50, bm25_top_k=50, RRF k=60, MMR λ=0.2 k=32; reranker top32→top8–10; parent_target 1200–1400

9) Benchmark runner e metrics
   - benchmark_runner.py: aggiungere Recall@50, nDCG@10, p95 total & p95 rerank; salvare JSON conformi
   - analyze_results.py/ab_report.py: generare ab_report.md (tabella + grafico)

10) Post-change benchmark
   - Re-index con nuovi parametri
   - Eseguire benchmark (FAST, QUALITY) → post_fast.json, post_quality.json
   - Generare ab_report.md

11) Decisione automatica e rollback
   - compare_and_decide: usare nuove metriche e soglie:
     - Recall@50 e nDCG@10 ≥ baseline − 1%
     - p95 FAST ≤ baseline + 5%, QUALITY ≤ baseline + 15%
     - Se qualità migliora > 20%, consentire regressione velocità fino a +20% (mantenere config)
   - Se FAIL: rollback (git reset --hard baseline-pre-optim oppure disattivare feature flags e ripristinare YAML legacy)
   - Documentare motivi regressione in report

12) README
   - Aggiungere sezione “Ottimizzazioni legali & come abilitarle” con flag/config e comandi
