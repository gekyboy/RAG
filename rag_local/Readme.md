RAG Locale (IT) — Windows + Ollama + Chroma

Sistema Retrieval-Augmented Generation interamente offline su Windows, ottimizzato per RTX 3060 (Laptop).
Pipeline: PDF → chunking → embeddings (Ollama, paralleli) → Chroma → retrieval ibrido (denso+BM25) → (opz.) rerank → generazione (LLM via Ollama).
Sono inclusi due profili pronti: FAST (chat reattiva) e QUALITY (massima precisione con reranker).

Indice

- Caratteristiche
- Requisiti
- Struttura del progetto
- Installazione
- Modelli Ollama
- Configurazioni pronte (FAST / QUALITY)
- Indicizzazione
- Modalità Query (one-shot)
- Modalità Chat (streaming)
- Smoke test rapidi
- Come funziona (architettura)
- Tuning prestazioni
- Verifica reranker in QUALITY
- Novità e opzioni avanzate per la qualità (config YAML)
- Stabilità e telemetria (aggiornato)
- Troubleshooting
- Comandi utili
- FAQ
- .gitignore consigliato
- Licenza
- Suggerimenti prompt (esempi)

Caratteristiche

- 100% locale: file, indice e modelli restano sul PC
- FAST-CHAT: latenza minima con streaming token-per-token
- QUALITY: reranker cross-encoder per citazioni più pertinenti
- Modulare: parser, embedder, vector store, retriever, reranker, generator
- Log chiari e fallback robusti; profili commutabili via --config

Requisiti

- Windows 10/11
- Python 3.10–3.11
- Ollama in esecuzione su http://localhost:11434
- Driver NVIDIA aggiornati
- (Opz.) Tesseract OCR se indicizzi PDF scannerizzati

Struttura del progetto
rag_local/
├─ Readme.md
├─ main.py                  # CLI index/query
├─ chat.py                  # chat streaming con history
├─ config.fast.yaml         # profilo chat veloce (reranker OFF)
├─ config.quality.yaml      # profilo qualità (reranker ON)
└─ rag/
   ├─ early_env.py          # disattiva telemetria e forza UTF-8 PRIMA di importare chroma
   ├─ config.py             # loader YAML → AppConfig (alias “fast”/“quality”)
   ├─ pdf_ingest.py         # estrazione testo + chunking (+OCR opz.)
   ├─ embedder.py           # Ollama /api/embeddings con concorrenza + retry
   ├─ vectorstore.py        # Chroma persistente (telemetria OFF)
   ├─ retriever.py          # denso+BM25 con fusioni e MMR
   ├─ reranker.py           # off | ollama-generate | cross-encoder
   ├─ generator.py          # LLM via Ollama (supporto streaming)
   └─ pipeline.py           # orchestrazione ingest/index/query/chat

Installazione
# 1) Virtualenv
python -m venv .venv
.venv\Scripts\activate

# 2) Dipendenze principali
pip install --upgrade pip
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
pip install chromadb==0.5.5 sentence-transformers==3.0.1 rank-bm25==0.2.2 ^
            pydantic==2.8.2 pyyaml==6.0.2 pymupdf==1.24.9 tqdm==4.66.5 ^
            requests==2.32.3 numpy==1.26.4 pillow

# 3) (Opz.) OCR per PDF scannerizzati
# pip install pytesseract
# Installare Tesseract per Windows e aggiungere 'tesseract.exe' al PATH

Nota: percorsi relativi. Esegui i comandi dalla root del repo salvo diversa indicazione.

Modelli Ollama
# Embedding
ollama pull bge-m3

# LLM generazione
ollama pull qwen2.5:7b-instruct
# alternativa: ollama pull llama3.1:8b-instruct

Configurazioni pronte (FAST / QUALITY)

config.fast.yaml — chat reattiva (reranker OFF)
- Retrieval snello, streaming ON, max_tokens contenuto → bassa latenza.
- Consigliato per conversazione fluida.

config.quality.yaml — massima precisione (reranker ON)
- Retrieval più ampio, reranker cross-encoder via sentence-transformers → citazioni più pertinenti.
- Consigliato per Q&A puntuali, report, documenti ampi/eterogenei.

Alias CWD-agnostici supportati ovunque:
- --config fast
- --config quality

Indicizzazione

Metti i PDF in:
data/pdfs

Indicizza (vale per entrambi i profili, l’indice è lo stesso):
python rag_local\main.py --mode index --config fast
# oppure:
python rag_local\main.py --mode index --config quality

Modalità Query (one-shot)
# FAST (chatty, rapido)
python rag_local\main.py --mode query --config fast --question "Quali sono gli obblighi del fornitore previsti nel capitolato?"

# QUALITY (più preciso)
python rag_local\main.py --mode query --config quality --question "Quali sono gli obblighi del fornitore previsti nel capitolato?"

Modalità Chat (streaming)
Assicurati che Ollama sia avviato (ollama serve), poi:

# Chat veloce
python rag_local\chat.py --config fast

# Chat precisa (reranker attivo)
python rag_local\chat.py --config quality

In chat:
- digita la domanda e premi Invio
- /reset azzera la conversazione
- exit / quit per uscire

Smoke test rapidi

Esegui controlli minimi end-to-end (streaming e non-interattivo). Tutti i percorsi sono relativi alla root del repo.

Prerequisiti:
- Ollama in esecuzione: ollama serve
- Indice creato: python rag_local\main.py --mode index --config fast

Comandi singoli:
- Chat streaming (QUALITY - default):
  python benchmark\scripts\smoke_chat.py
- Chat streaming (FAST):
  python benchmark\scripts\smoke_chat.py --config fast
- Test diretto non-interattivo (QUALITY):
  python benchmark\scripts\direct_test.py
- Chat a due turni (rileva bug “risposta ripetuta”):
  python benchmark\scripts\smoke_chat_two_turns.py --config quality

Esecuzione wrapper (tutti gli smoke + check telemetria):
- python benchmark\scripts\run_smokes_and_report.py
  Report: benchmark\results\smokes_report.txt
Codici di uscita: 0 = OK, 1 = errore.

Come funziona (architettura)

Parsing & chunking (pdf_ingest.py)
- Estrae testo con PyMuPDF; se abilitato, usa Tesseract OCR come fallback.
- Segmenta in chunk con overlap (configurabile via YAML).

Embeddings (embedder.py)
- Ollama /api/embeddings con concorrenza e retry.
- Normalizza i vettori L2 (cosine).

Vector store (vectorstore.py)
- Chroma persistente su disco, spazio cosine, telemetria disattivabile.
- Scrittura in lotti durante l’indicizzazione; query ANN per denso.
- Scrittura idempotente per evitare spam di “Add of existing embedding ID”.

Retrieval ibrido (retriever.py)
- Combina denso (Chroma) + BM25 (rank-bm25).
- Fusioni supportate: weighted, sum_norm, zscore; supporto MMR.

Reranker (reranker.py)
- FAST: backend: off (massima velocità).
- QUALITY: backend: cross-encoder (es. BAAI/bge-reranker-v2-m3) via sentence-transformers (fallback CPU se CUDA assente).

Generator (generator.py)
- LLM via Ollama /api/generate, con streaming token-per-token.
- Prompt in IT con citazioni stile configurabile.

Pipeline (pipeline.py)
- index(): costruisce/aggiorna corpus, calcola embeddings, scrive su Chroma, prepara BM25.
- answer()/answer_stream(): retrieval → (opz.) rerank → generazione → output.

Tuning prestazioni

Profilo FAST (latency-first):
- retrieval.top_k_dense/bm25/fuse_top_k bassi (es. 12/8/12)
- reranker.backend: off
- generator.max_tokens: 256–384, stream: true

Profilo QUALITY (precision-first):
- retrieval.top_k_* alti, fuse_top_k ~ 30
- reranker.top_k ~ 8–12, doc_char_limit ~ 600–800
- generator.max_tokens: 512–1024, stream: true

Indicizzazione:
- embedding.concurrency: 6–8
- index.batch_size: 96–192
- ingest.chunk_size: 1200–1600 per sezioni lunghe

Verifica reranker in QUALITY

Estratto suggerito (config.quality.yaml):
reranker:
  backend: "cross-encoder"
  model_name: "BAAI/bge-reranker-v2-m3"
  top_k: 10
  doc_char_limit: 800
  debug: true

Eseguendo una query QUALITY vedrai righe tipo:
[RERANK] Init CrossEncoder: BAAI/bge-reranker-v2-m3
[RERANK] backend=cross-encoder | ... | elapsed=XYZ ms

Novità e opzioni avanzate per la qualità (config YAML)

Sono stati aggiunti controlli per migliorare la qualità senza reindicizzare:
- retrieval.score_fusion_mode: weighted | sum_norm | zscore
- retrieval.mmr: { enabled: bool, lambda: 0..1, k: int }
- reranker.mix_with_retrieval: { enabled: bool, alpha: 0..1 }
- context: { min_relevance_threshold: 0..1, deduplicate: bool, max_contexts: int }
- generator.citation_style: title_page | short_id | none

Esempio QUALITY:
retrieval:
  score_fusion_mode: "zscore"
  mmr: { enabled: true, lambda: 0.7, k: 10 }
reranker:
  backend: "cross-encoder"
  mix_with_retrieval: { enabled: true, alpha: 0.3 }
context:
  min_relevance_threshold: 0.10
  deduplicate: true
  max_contexts: 12
generator:
  citation_style: "title_page"

Stabilità e telemetria (aggiornato)

- rag_local/rag/early_env.py è importato come PRIMA riga in main.py e chat.py e:
  - Disattiva telemetria via variabili d’ambiente (CHROMA_* / POSTHOG_* / OTEL_*).
  - Forza I/O UTF-8 (PYTHONIOENCODING, PYTHONUTF8, reconfigure stream) per evitare UnicodeDecodeError su Windows.
  - Applica filtri logging/warnings/stream per sopprimere rumori (es. “Failed to send telemetry event …”).
  - Aggiunge solo se necessario alcuni simboli minimi in chromadb.telemetry.opentelemetry (trace_method/trace_function e OpenTelemetryGranularity.OPERATION/ALL) per compatibilità con build diverse. Non modifica la logica di Chroma.

- Non sono più necessari monkeypatch/import-hook intrusivi.

Troubleshooting

Ricostruzione indice (duplicati o anomalie)
- Chiudi tutte le istanze Python attive (chat/benchmark).
- Elimina l’indice locale e (opzionale) il corpus JSONL:
  rmdir /s /q data\chroma
  del /q data\corpus.jsonl
- Indicizza di nuovo:
  python rag_local\main.py --mode index --config fast

Telemetria Chroma rumorosa
- Verifica che rag.early_env sia importato prima di altri moduli.
- Usa gli smoke: python benchmark\scripts\check_telemetry_noise.py (esito in benchmark\results\telemetry_check.txt)

UnicodeDecodeError in Windows (cp1252)
- Garantito da early_env: forzato UTF-8 sugli stream e sugli script runner. Esegui gli smoke wrapper per confermare.

Modelli assenti in Ollama
- ollama list e ollama pull <modello> per embeddings e LLM.

Lentezza / memoria
- Usa FAST, riduci i top_k, max_tokens; disattiva reranker; prova LLM più piccolo.

Comandi utili
# Avvio Ollama
ollama serve

# Lista modelli
ollama list

# Test embeddings
curl -s http://localhost:11434/api/embeddings -d ^
"{\"model\":\"bge-m3\",\"prompt\":\"Testo di prova in italiano\"}"

# Test generate
curl -s http://localhost:11434/api/generate -d ^
"{\"model\":\"qwen2.5:7b-instruct\",\"prompt\":\"Di' ciao in italiano.\"}"

FAQ

A cosa serve il reranker?
- Riordina i passaggi recuperati mettendo in cima quelli più pertinenti alla query. È attivo in QUALITY (cross-encoder).

Posso cambiare LLM?
- Sì: modifica generator.model (es. llama3.1:8b-instruct) e fai ollama pull.

Devo re-indicizzare se cambio profilo FAST/QUALITY?
- No, a meno che tu non cambi chunking o modello di embedding.

Posso usare solo Ollama (anche per rerank)?
- Sì, ma è più lento: backend: "ollama-generate" con un modello “reranker” community e fuse_top_k basso.

.gitignore consigliato
# Python
.venv/
__pycache__/
*.pyc

# Dati locali (percorsi relativi)
data/chroma/
data/corpus.jsonl

# Log e cache
*.log
logs/
.cache/

Licenza

Prototipo interno. Aggiungi la licenza che preferisci (es. MIT/Apache-2.0).

Suggerimenti prompt (esempi)

“Elenca in punti gli obblighi del fornitore previsti nel capitolato, con riferimenti (Titolo, p.X).”
“Riassumi in 120 parole la sezione Sicurezza, citando le pagine.”
“Confronta procedura X e procedura Y (differenze chiave, riferimenti).”

## Ottimizzazioni legali & come abilitarle (aggiornato)

Questa release introduce miglioramenti mirati per documenti normativi/legali e benchmark A/B integrati. Tutto è abilitabile/disattivabile via YAML senza rompere la compatibilità.

Feature principali
- Chunking a token con confini semantici
  - ingest.tokenizer: usa tokenizer locale (tokenizer.json se presente) o fallback euristico (~4 char/token)
  - Confini semantici per parole chiave: articolo, capo, sezione, allegato, comma
  - Span per citazioni: start_char / end_char per ogni chunk
- Parent–Child indexing
  - Index solo i “figli”; i “parent” vengono ricostruiti dinamicamente in query sul gruppo (doc_id, parent_group)
  - Cache LRU (512 entry, TTL 10min) per evitare accessi ripetuti
  - Metadati aggiunti su ogni chunk: doc_id, parent_group, child_index, boundary_label (se presente)
- Fusion RRF + MMR
  - retrieval.rrf.use_rrf: ordina i candidati con Reciprocal Rank Fusion (somma dei reciproci dei rank)
  - MMR (λ=0.2, k=32 su QUALITY) per diversificazione post‑RRF
- Reranker come ordinatore finale
  - reranker.final_sort_only: true in QUALITY → ordine 100% sullo score del reranker, senza mix con retrieval
- Dedup e metriche configurabili
  - context.dedup_jaccard_threshold: soglia Jaccard per dedup (default 0.85)
  - metrics.emit_timings: se true, aggiunge nel risultato timings.retrieval_ms e timings.rerank_ms

Come abilitare/disabilitare (per profilo)
- QUALITY (già abilitato):
  - ingest.parent_child.enabled: true
  - ingest.tokenizer: configurato con child_target_tokens=450, overlap~15%, parent_target_tokens=1300
  - retrieval.rrf.use_rrf: true, rrf.k: 60
  - retrieval.mmr: {enabled: true, lambda: 0.2, k: 32}
  - reranker.final_sort_only: true
  - metrics.emit_timings: true
- FAST (disattivato per velocità):
  - ingest.parent_child.enabled: false
  - retrieval.rrf.use_rrf: false
  - reranker.backend: off
  - metrics.emit_timings: false

Suggerimento: puoi provare le ottimizzazioni anche in FAST impostando temporaneamente:
- ingest.parent_child.enabled: true
- retrieval.rrf.use_rrf: true
- reranker.backend: off (resta veloce), final_sort_only irrilevante se backend=off

Runner benchmark e smoke (Windows)
- 1‑click benchmark + report + decisione:
  - benchmark\run_benchmarks_and_report.bat
  - Produce: baseline_*.json, post_*.json, ab_report.md, decision_quality.txt
- 1‑click smoke tests:
  - benchmark\run_smokes_and_report.bat
  - Produce: benchmark\results\smokes_report.txt

Parametri chiave aggiornati (estratto QUALITY)
- ingest.parent_child.enabled: true
- ingest.tokenizer:
  - child_target_tokens: 450
  - child_overlap_tokens: ~15% (es. 68)
  - parent_target_tokens: 1300
  - boundary_pattern: "\\b(articolo|capo|sezione|allegato|comma)\\b"
- retrieval:
  - rrf.use_rrf: true, rrf.k: 60
  - mmr: {enabled: true, lambda: 0.2, k: 32}
- reranker:
  - backend: cross-encoder
  - final_sort_only: true
  - mix_with_retrieval.enabled: false
- context:
  - dedup_jaccard_threshold: 0.85
  - max_contexts: 10
- metrics.emit_timings: true

Rollback rapido
- Usa i profili legacy per tornare al comportamento precedente:
  - rag_local\config.fast.legacy.yaml
  - rag_local\config.quality.legacy.yaml
- Oppure disattiva le singole feature in YAML:
  - ingest.parent_child.enabled: false
  - retrieval.rrf.use_rrf: false
  - reranker.final_sort_only: false (e/o riabilita mix_with_retrieval)
- I dataset Chroma possono convivere cambiando il nome della collezione:
  - index.collection_name: "docs" (FAST) / "docs_pc" (QUALITY)

Buon lavoro! 🚀
