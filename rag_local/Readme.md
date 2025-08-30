RAG Locale (IT) — Windows + Ollama + Chroma

Sistema Retrieval-Augmented Generation interamente offline su Windows, ottimizzato per RTX 3060 (Laptop).
Pipeline: PDF → chunking → embeddings (Ollama, paralleli) → Chroma → retrieval ibrido (denso+BM25) → (opz.) rerank → generazione (LLM via Ollama).
Sono inclusi due profili pronti: FAST (chat reattiva) e QUALITY (massima precisione con reranker).

Indice

Caratteristiche

Requisiti

Struttura del progetto

Installazione

Modelli Ollama

Configurazioni pronte (FAST / QUALITY)

Indicizzazione

Modalità Query (one-shot)

Modalità Chat (streaming)

Come funziona (architettura)

Tuning prestazioni

Verifica reranker in QUALITY

Rimozione rumore di telemetria Chroma

Troubleshooting

Comandi utili

FAQ

.gitignore consigliato

Licenza

Caratteristiche

✅ 100% locale: file, indice e modelli restano sul PC

⚡ FAST-CHAT: latenza minima con streaming token-per-token

🎯 QUALITY: reranker cross-encoder per citazioni più pertinenti

🧩 Modulare: parser, embedder, vector store, retriever, reranker, generator

🧪 Log chiari e fallback robusti; profili commutabili via --config

Requisiti

Windows 10/11

Python 3.10–3.11

Ollama in esecuzione su http://localhost:11434

Driver NVIDIA aggiornati

(Opz.) Tesseract OCR se indicizzi PDF scannerizzati

Struttura del progetto
rag_local/
├─ README.md
├─ main.py                  # CLI index/query
├─ chat.py                  # chat streaming con history
├─ config.fast.yaml         # profilo chat veloce (reranker OFF)
├─ config.quality.yaml      # profilo qualità (reranker ON)
└─ rag/
   ├─ early_env.py          # disattiva telemetria PRIMA di importare chroma
   ├─ config.py             # loader YAML → AppConfig
   ├─ pdf_ingest.py         # estrazione testo + chunking (+OCR opz.)
   ├─ embedder.py           # Ollama /api/embeddings con concorrenza + retry
   ├─ vectorstore.py        # Chroma persistente (telemetria OFF)
   ├─ retriever.py          # denso+BM25 con fusione pesata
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
pip install chromadb==0.5.5 sentence-transformers==3.0.1 rank-bm25==0.2.2 `
            pydantic==2.8.2 pyyaml==6.0.2 pymupdf==1.24.9 tqdm==4.66.5 `
            requests==2.32.3 numpy==1.26.4 pillow

# 3) (Opz.) OCR per PDF scannerizzati
# pip install pytesseract
# Installare Tesseract per Windows e aggiungere 'tesseract.exe' al PATH


Nota: se vedi rumore di telemetria Chroma, vedi sezione più avanti “Rimozione rumore di telemetria”.

Modelli Ollama
# Embedding
ollama pull bge-m3

# LLM generazione
ollama pull qwen2.5:7b-instruct
# alternativa: ollama pull llama3.1:8b-instruct

Configurazioni pronte (FAST / QUALITY)
config.fast.yaml — chat reattiva (reranker OFF)

Retrieval snello, streaming ON, max_tokens contenuto → bassa latenza.

Consigliato per conversazione fluida.

config.quality.yaml — massima precisione (reranker ON)

Retrieval più ampio, reranker cross-encoder via sentence-transformers su GPU → citazioni più pertinenti.

Consigliato per Q&A puntuali, report, documenti ampi/eterogenei.

Entrambi i file sono già inclusi nel repo. Modifica eventuali path se necessario.

Indicizzazione

Metti i PDF in:

C:\eu\ragprojectovv\data\pdfs


Indicizza (vale per entrambi i profili, l’indice è lo stesso):

python main.py --mode index --config config.fast.yaml
# oppure:
python main.py --mode index --config config.quality.yaml


Output atteso (esempio):

Parsing PDF: 55/55 ...
[INGEST] PDF: 55 | pagine utili: 347 | chunk: 943
[INDEX] Corpus nuovo: 943 chunk
Indicizzazione: 100%|██████████| 943/943
[BM25] Indicizzati 943 chunk.
✓ Indicizzazione completata.


Se i PDF sono scannerizzati, imposta ingest.ocr_scanned_pdfs: true nel file di config e installa Tesseract.

Modalità Query (one-shot)
# FAST (chatty, rapido)
python main.py --mode query --config config.fast.yaml --question "Quali sono gli obblighi del fornitore previsti nel capitolato?"

# QUALITY (più preciso)
python main.py --mode query --config config.quality.yaml --question "Quali sono gli obblighi del fornitore previsti nel capitolato?"

Modalità Chat (streaming)

Assicurati che Ollama sia avviato (ollama serve), poi:

# Chat veloce
python chat.py --config config.fast.yaml

# Chat precisa (reranker attivo)
python chat.py --config config.quality.yaml


In chat:

digita la domanda e premi Invio

/reset azzera la conversazione

exit / quit per uscire

Come funziona (architettura)

Parsing & chunking (pdf_ingest.py)

Estrae testo con PyMuPDF; se abilitato, usa Tesseract OCR come fallback per pagine senza testo.

Segmenta in chunk con overlap per preservare il contesto (configurabile via YAML).

Embeddings (embedder.py)

Usa Ollama /api/embeddings con concorrenza (ThreadPool) e retry.

Normalizza i vettori L2 (compatibile con distanza coseno).

Vector store (vectorstore.py)

Chroma persistente su disco, spazio cosine, telemetria disattivabile.

Scrittura in lotti durante l’indicizzazione; query ANN per ricerca densa.

Retrieval ibrido (retriever.py)

Combina denso (Chroma) + BM25 (rank-bm25).

Fusione pesata (configurabile) → recall robusto a sinonimi/keyword.

Reranker (reranker.py)

FAST: backend: off (massima velocità).

QUALITY: backend: cross-encoder (es. BAAI/bge-reranker-v2-m3) via sentence-transformers su GPU → score di rilevanza query↔chunk, ordinamento migliore.

Generator (generator.py)

LLM via Ollama /api/generate, con streaming token-per-token per esperienza chat.

Prompt in IT con istruzioni a citare le fonti come (Titolo, p.X).

Pipeline (pipeline.py)

index(): costruisce/aggiorna corpus, calcola embeddings, scrive su Chroma, prepara BM25.

answer()/answer_stream(): retrieval → (opz.) rerank → generazione → output.

Tuning prestazioni

Profilo FAST (latency-first):

retrieval.top_k_dense/bm25/fuse_top_k bassi (es. 12/8/12)

reranker.backend: off

generator.max_tokens: 256–384, stream: true

Profilo QUALITY (precision-first):

retrieval.top_k_* alti, fuse_top_k ~ 30

reranker.top_k ~ 8–12, doc_char_limit ~ 600–800

generator.max_tokens: 512–800, stream: true

Indicizzazione:

embedding.concurrency: 6–8 (sfrutta CPU/GPU)

index.batch_size: 96–192

ingest.chunk_size: 1200–1600 se sezioni lunghe → meno richieste embedding

Monitor GPU:

nvidia-smi -l 1

Verifica reranker in QUALITY

Nel file config.quality.yaml è possibile abilitare log espliciti:

reranker:
  backend: "cross-encoder"
  model_name: "BAAI/bge-reranker-v2-m3"
  top_k: 10
  doc_char_limit: 800
  debug: true


Eseguendo una query QUALITY vedrai righe tipo:

[RERANK] Init CrossEncoder: BAAI/bge-reranker-v2-m3
[RERANK] backend=cross-encoder | model=BAAI/bge-reranker-v2-m3 | top_k=10 | elapsed=XYZ ms


Se compaiono, il reranker è attivo.

Rimozione rumore di telemetria Chroma

Per sopprimere definitivamente messaggi tipo
Failed to send telemetry event ClientStartEvent ...:

rag/early_env.py (importato prima di tutto in main.py e chat.py):

# rag/early_env.py
import os, logging
os.environ["CHROMA_TELEMETRY_ENABLED"] = "false"
os.environ["CHROMA_ANONYMIZED_TELEMETRY"] = "false"
os.environ["ANONYMIZED_TELEMETRY"] = "false"
os.environ["POSTHOG_DISABLED"] = "true"

try:
    import chromadb.telemetry.telemetry as tele
    def _noop_capture(*args, **kwargs): return None
    if hasattr(tele, "capture"): tele.capture = _noop_capture
    if hasattr(tele, "_telemetry_impl"):
        class _NoopImpl: 
            def capture(self, *a, **k): return None
        tele._telemetry_impl = _NoopImpl()
    for name in ("chromadb.telemetry","chromadb.telemetry.posthog","chromadb.telemetry.utils"):
        lg = logging.getLogger(name); lg.propagate=False; lg.disabled=True; lg.setLevel(logging.CRITICAL)
except Exception:
    pass


In cima a main.py e chat.py:

import rag.early_env  # deve essere la PRIMA riga


In vectorstore.py usa:

from chromadb.config import Settings
settings = Settings(anonymized_telemetry=False)


In alternativa, pin di versione: pip install "chromadb==0.5.0".

Troubleshooting

Telemetria Chroma rumorosa → vedi sezione sopra (early_env + Settings).

404 su /api/generate → il modello non è pullato in Ollama (ollama pull <modello>).

ZeroDivisionError in BM25 → corpus vuoto: controlla i PDF, abilita OCR se scanner.

Lentezza → usa FAST, riduci top_k_*, max_tokens, disattiva reranker.

Reranker lento via Ollama → usa QUALITY (cross-encoder) o riduci fuse_top_k / reranker.top_k.

Timeout GPU/VRAM → usa LLM più piccolo o max_tokens più basso.

Comandi utili
# Avvio Ollama
ollama serve

# Lista modelli
ollama list

# Test embeddings
curl -s http://localhost:11434/api/embeddings -d `
"{\"model\":\"bge-m3\",\"prompt\":\"Testo di prova in italiano\"}"

# Test generate
curl -s http://localhost:11434/api/generate -d `
"{\"model\":\"qwen2.5:7b-instruct\",\"prompt\":\"Di' ciao in italiano.\"}"

FAQ

A cosa serve il reranker?
Riordina i passaggi recuperati mettendo in cima quelli più pertinenti alla query. Aumenta la precisione e riduce rumore/allucinazioni. È attivo in QUALITY (cross-encoder).

Posso cambiare LLM?
Sì: modifica generator.model (es. llama3.1:8b-instruct) e fai ollama pull.

Devo re-indicizzare se cambio profilo FAST/QUALITY?
No, a meno che tu non cambi chunking o modello di embedding.

Posso usare solo Ollama (anche per rerank)?
Sì, ma è più lento: backend: "ollama-generate" con un modello “reranker” community e fuse_top_k basso.

.gitignore consigliato
# Python
.venv/
__pycache__/
*.pyc

# Dati locali (se usi path assoluti, adattali)
C:/eu/ragprojectovv/data/chroma/
C:/eu/ragprojectovv/data/corpus.jsonl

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

Buon lavoro! 🚀