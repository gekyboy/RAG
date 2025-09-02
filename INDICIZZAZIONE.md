# Guida all’indicizzazione (Windows)

Questo documento elenca gli script e i comandi da lanciare per (ri)costruire l’indice vettoriale locale e verificare che il recupero dai documenti funzioni correttamente.

Lingua: Italiano  
Shell: PowerShell o CMD (apri nella root del repository)  
Prerequisito: Virtualenv attivo (.venv) e Ollama in esecuzione


## 0) Prerequisiti

- Attiva l’ambiente Python
  - PowerShell:
    - .\.venv\Scripts\Activate.ps1
  - CMD:
    - .\.venv\Scripts\activate.bat
- Verifica Ollama e modelli richiesti:
  - curl -s http://localhost:11434/api/tags
  - Modelli necessari:
    - bge-m3 (embeddings)
    - llama3.1:8b-instruct-q4_K_M (generazione)


## 1) Configurazione di base (già allineata)

- Persistenza Chroma (evita errori di schema):
  - Directory: data/chroma_new
  - Collection: docs_pc
- File YAML già configurati:
  - rag_local/config.quality.yaml → paths.persist_dir: data/chroma_new, index.collection_name: docs_pc
  - rag_local/config.fast.yaml → paths.persist_dir: data/chroma_new, index.collection_name: docs_pc

Nota: Se hai ancora data/chroma “vecchia”, non usarla (su build moderne causa l’errore “‘_type’”). Mantieni o rimuovi/archivia la cartella data/chroma.


## 2) Creazione/aggiornamento del corpus (estrazione testo PDF)

Questo step genera/aggiorna data/corpus.jsonl a partire dai PDF.

- Comando:
  - python rag_local\main.py --mode index --config quality

Output atteso:
- [INDEX] Caricato corpus esistente: N chunk
- ✓ Indicizzazione completata.

Questo step crea/aggiorna solo il corpus (JSONL), non popola necessariamente la collection Chroma con embeddings in modo compatibile per tutte le versioni.


## 3) Popolamento del Vector Store con metadati sanificati

Per Chroma 0.5.x, i metadati devono essere **scalari** (niente nested dict/list). Usa lo script “sanitized” per calcolare embeddings e fare upsert sicuro.

- Script:
  - scripts\bulk_upsert_sanitized.py
- Comando:
  - python scripts\bulk_upsert_sanitized.py

Cosa fa:
- Legge data/corpus.jsonl
- Sanifica i metadati (stringifica i campi annidati)
- Calcola embeddings con Ollama (bge-m3)
- Upsert a blocchi nella collection docs_pc (data/chroma_new)


## 4) Verifiche rapide

- Conta documenti in Chroma:
  - python scripts\inspect_counts.py
  - Output atteso: “collection docs_pc count: > 0” (tipicamente ~532+)
- Test recupero con pipeline (QUALITY):
  - python -c "from rag_local.rag.config import load_config; from rag_local.rag.pipeline import RAGPipeline; cfg=load_config('quality'); pipe=RAGPipeline(cfg); res=pipe.retriever.search('rifiuti'); print('QUALITY hits:', len(res))"
  - Output atteso: “QUALITY hits: > 0”
- (Opzionale) Debug dettagliato:
  - python scripts\debug_retrieval.py
  - Stampa dim embedding, primi ID, ecc.


## 5) Avvio servizi (facoltativo)

- Server FastAPI:
  - uvicorn apps.server.main:app --host 127.0.0.1 --port 8000
  - Health: http://127.0.0.1:8000/api/health
- UI Next.js:
  - cd apps\ui
  - npm run dev
  - Se il server usa 8001, impostare in UI l’ENV: NEXT_PUBLIC_API_BASE=http://127.0.0.1:8001/api


## 6) Script utili/diagnostica (facoltativi)

- Verifica contenuti/embedding/peek/query (LOW-LEVEL):
  - python scripts\debug_retrieval.py
- Inserimento record di test via API Chroma (raw):
  - python scripts\quick_add.py
- Inserimento record di test via VectorStore:
  - python scripts\test_vs_add.py
- Ispezione rapida collezioni:
  - python scripts\inspect_counts.py
- (Legacy, non consigliato su Chroma 0.5.x) Bulk upsert diretto:
  - python scripts\bulk_upsert_from_corpus.py
  - Nota: su build recenti non incrementa la count se i metadati sono annidati (usa la versione sanitized).


## 7) Sequenza completa consigliata per una nuova indicizzazione

1) Attiva venv e avvia Ollama con i modelli necessari  
2) Genera/aggiorna corpus da PDF:
   - python rag_local\main.py --mode index --config quality
3) Popola Chroma con metadati sanificati:
   - python scripts\bulk_upsert_sanitized.py
4) Verifica count e query:
   - python scripts\inspect_counts.py
   - python -c "from rag_local.rag.config import load_config; from rag_local.rag.pipeline import RAGPipeline; cfg=load_config('quality'); pipe=RAGPipeline(cfg); res=pipe.retriever.search('rifiuti'); print('QUALITY hits:', len(res))"
5) Avvia server e UI se necessario


## Note operative

- Chroma 0.5.x:
  - Evita metadati annidati durante add/upsert: lo script sanitized converte i campi complessi in stringhe.
- Persistenza:
  - Usa sempre data/chroma_new (schema nuovo). Non tornare a data/chroma “storica”.
- Performance:
  - Gli embeddings via Ollama richiedono tempo (dipende dal modello, VRAM e concorrenza).
  - Puoi modificare la batch size in scripts\bulk_upsert_sanitized.py (B = 32) in base alle risorse.
- Profili:
  - FAST e QUALITY puntano alla stessa collection docs_pc, per risultati coerenti.


## Troubleshooting

- “‘_type’” durante init pipeline:
  - Causato da store vecchio. Soluzione: usare data/chroma_new + collection docs_pc come da YAML attuali.
- Count = 0 dopo index:
  - Probabilmente metadati annidati non accettati. Usa bulk_upsert_sanitized.py.
- Nessun risultato in query:
  - Verifica count > 0 in docs_pc
  - Verifica che bge-m3 sia disponibile in Ollama
  - Verifica persist_dir/collection_name nei YAML
