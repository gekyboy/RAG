# Requisiti completi (RAG + UI)

Questa guida elenca tutto ciò che serve per eseguire l’intero sistema (Server FastAPI + Pipeline RAG + UI Next.js) su Windows 11. Le istruzioni sono analoghe per macOS/Linux, con differenze sui comandi d’installazione.

## 1) Prerequisiti di sistema

- Windows 11 (testato) o macOS/Linux
- Python 3.10–3.11 (consigliato 3.11)
- Node.js ≥ 18 (testato con Node 22) e npm
- Git
- Ollama in esecuzione (per Real RAG): https://ollama.ai — `ollama serve`
- (Opz.) GPU NVIDIA con driver aggiornati per CUDA 12.1 (consigliata per performance)
- (Opz.) Tesseract OCR (solo per PDF scannerizzati)

Directory chiave:
- `rag_local/models/` — modelli locali (se non usi solo Ollama)
- `data/pdfs/` — PDF da indicizzare
- `data/chroma/` — indice Chroma persistente

## 2) Virtualenv Python e requirements

Dalla root del repo:
```
python -m venv .venv
.\.venv\Scripts\activate
pip install --upgrade pip
```

Installa tutte le dipendenze Python (server + rag) con CUDA 12.1 (Windows/NVIDIA):
```
pip install -r requirements-full.txt
```

Note:
- Se non hai GPU NVIDIA o vuoi CPU-only, rimuovi le tre righe `torch/torchvision/torchaudio` dal file o installale in versione CPU:
  ```
  pip install torch==2.3.1 torchvision==0.18.1 torchaudio==2.3.1
  ```
- Se usi una versione CUDA differente, modifica il link d’indice nel file (riga `-f`) in base alla tua versione CUDA da https://download.pytorch.org/whl/ (es. cu118, cu121, …).

## 3) Modelli Ollama (Real RAG)

Scarica i modelli richiesti:
```
ollama pull bge-m3                # embeddings
ollama pull qwen2.5:7b-instruct   # LLM generazione (esempio)
# alternativa:
# ollama pull llama3.1:8b-instruct
```
Assicurati che `ollama serve` sia in esecuzione quando usi la modalità Real RAG.

## 4) Dipendenze UI

Dalla root:
```
set "PATH=C:\Program Files\nodejs;%APPDATA%\npm;%PATH%"
cd apps\ui
npm install
```

## 5) Configurazioni RAG pronte

- `rag_local/config.fast.yaml` — profilo FAST (streaming e latenza bassa, reranker OFF)
- `rag_local/config.quality.yaml` — profilo QUALITY (retrieval ampio, reranker cross-encoder ON)

I profili sono richiamabili anche con alias `fast` e `quality`.

## 6) Indicizzazione PDF

Metti i PDF in `data/pdfs/`, poi:
```
python rag_local\main.py --mode index --config fast
# oppure:
python rag_local\main.py --mode index --config quality
```

## 7) Avvio rapido (script)

Dalla root:
- Demo / Mock Mode:
  ```
  avvia_demo_mode.bat
  ```
- Real RAG Mode:
  ```
  avvia_rag_mode.bat
  ```

Gli script aprono due finestre (server + UI). Se la porta 3000 è occupata:
- UI: `npm run dev -- -p 3001`
- Server (prima di avviarlo): `set CORS_ORIGINS=http://localhost:3000,http://localhost:3001`

## 8) Variabili d’ambiente principali (server)

- `DEV_MODE_MOCKS` = 0|1 (mock SSE)
- `ENABLE_UPLOADS_PLACEHOLDER` = 0|1 (abilita /api/uploads/stage)
- `ENABLE_LOCAL_TELEMETRY` = 0|1 (telemetria locale in ./logs)
- `CORS_ORIGINS` (default `http://localhost:3000`)
- `DEBUG_SSE_LOG` = 0|1 (log degli eventi SSE lato server)
- `HOST`/`PORT` (default 127.0.0.1:8000)

UI:
- `NEXT_PUBLIC_API_BASE` (default `http://127.0.0.1:8000/api`)

## 9) Test rapido SSE

CMD:
```
curl -N -H "Accept: text/event-stream" -H "Content-Type: application/json" ^
  -d "{\"message\":\"hello\",\"profile\":\"FAST\"}" ^
  http://127.0.0.1:8000/api/chat/stream
```

PowerShell:
```
curl -N -H 'Accept: text/event-stream' -H 'Content-Type: application/json' `
  -d '{\"message\":\"hello\",\"profile\":\"FAST\"}' `
  http://127.0.0.1:8000/api/chat/stream
```

## 10) Troubleshooting essenziale

- Real RAG non mostra output:
  - Controlla la finestra server: con `DEBUG_SSE_LOG=1` vedi righe `SSE -> ...`.
  - Se compare “Pipeline init failed: …”, mancano modelli o config errata in `rag_local/`.
- UI su 3000 occupata: usa 3001 e aggiungi la porta a `CORS_ORIGINS`.
- Tipi OpenAPI: avvia il server prima di `npm run generate:openapi` in `packages/shared`.
