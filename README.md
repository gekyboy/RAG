# RAG Local Monorepo (FastAPI + Next.js)

Local-only Retrieval Augmented Generation GUI and API.  
Monorepo con FastAPI (SSE, uploads, telemetria locale) e Next.js 14 (App Router, TypeScript, Tailwind).

Sicurezza:
- Server bind su 127.0.0.1
- CORS ristretto a http://localhost:3000
- Nessuna telemetria remota; opzionale telemetria locale (JSONL) solo se abilitata

## Struttura

```
apps/
  server/         FastAPI (SSE / uploads / local telemetry)
  ui/             Next.js 14 (App Router, TS, Tailwind)
packages/
  shared/         TS types (OpenAPI-generated + SSE helpers)
benchmark/        Smoke/benchmark scripts e risultati
rag_local/        Pipeline RAG locale (retriever, reranker, generator,…)
data/             Dati locali (PDFs, vector DB)
```

## Requisiti (high level)

- Windows 11 (testato), oppure macOS/Linux
- Python 3.10+ (consigliato 3.11) + pip
- Node.js ≥ 18 (testato con Node 22) + npm
- Git
- Spazio disco sufficiente per i modelli in `rag_local/models/` in modalità Real RAG

Per il dettaglio completo e suggerimenti hardware/porte/ambiente, vedere REQUIREMENTS.md.

## Setup rapido

1) Creazione venv e dipendenze Server (da root)
```
python -m venv .venv
.\.venv\Scripts\activate
pip install -r apps\server\requirements.txt
```

2) Dipendenze UI (prima esecuzione)
```
set "PATH=C:\Program Files\nodejs;%APPDATA%\npm;%PATH%"
cd apps\ui
npm install
```

## Avvio (script pronti)

Nella root trovi due script .bat che aprono due finestre (server + UI):

- Demo / Mock Mode
  ```
  avvia_demo_mode.bat
  ```
  Server con `DEV_MODE_MOCKS=1`, uploads placeholder abilitati, UI su http://localhost:3000.
  Mock SSE: selettore scenario (ok/with_sources/controlled_error) visibile in UI.

- Real RAG Mode
  ```
  avvia_rag_mode.bat
  ```
  Server con `DEV_MODE_MOCKS=0`: usa la pipeline reale in `rag_local/` (config in `rag_local/config.fast.yaml` o `rag_local/config.quality.yaml`).
  Nota: assicurati di avere i modelli e gli indici locali dove la config li cerca (vedi `rag_local/Readme.md`).

Porta UI alternativa: se 3000 è occupata
- Lancia manualmente nella finestra UI: `npm run dev -- -p 3001`
- Avvia il server con `CORS_ORIGINS=http://localhost:3000,http://localhost:3001`

## Endpoints principali

- GET `/api/health`
- GET `/api/config` (flag per UI)
- POST `/api/chat/stream` (SSE: events: sources, token, final, error, done)
- POST `/api/uploads/stage` (PDF-only; ≤ 25MB/file; ≤ 10 files/request; salva in ./staging)
- POST `/api/telemetry/local` (solo se abilitato)

## UI: funzionalità

- Chat in streaming SSE
  - Toggle “Mostra streaming token” (Settings)
    - ON: mostra i token in streaming
    - OFF: mostra indicatore compatto con TTFT/tokens/tokens/sec + risultato finale
  - Scorciatoie: Enter invia, Esc interrompe, Ctrl+/ apre Settings
- Sources: solo riferimenti (titolo/file + pagina + confidenza), non viene mostrato il testo
- Upload PDFs: drag&drop → POST `/api/uploads/stage` (placeholder controllato dal flag)
- Tema dark/light con persistenza e pre-hydration script per evitare FOUC

## Variabili d’ambiente (server)

- HOST (default 127.0.0.1), PORT (default 8000)
- CORS_ORIGINS (default http://localhost:3000)
- DEV_MODE_MOCKS=0|1 (mock SSE fixtures)
- ENABLE_LOCAL_TELEMETRY=0|1 (JSONL in ./logs; disabilitato di default)
- ENABLE_UPLOADS_PLACEHOLDER=0|1 (abilita `uploads/stage`)
- PROFILE_SWITCH=0|1, ENABLE_SOURCES_PANEL=0|1, ENABLE_CONV_SIDEBAR=0|1
- UPLOADS_MAX_FILES (default 10), UPLOADS_MAX_PDF_SIZE_MB (default 25)
- STAGING_DIR (default ./staging), LOGS_DIR (default ./logs)
- DEBUG_SSE_LOG=0|1 (logga in console gli eventi SSE in modalità Real)

UI
- NEXT_PUBLIC_API_BASE (default http://127.0.0.1:8000/api)

## Tipi OpenAPI condivisi (packages/shared)

Rigenera i tipi TS da OpenAPI del server:
```
set "PATH=C:\Program Files\nodejs;%APPDATA%\npm;%PATH%"
cd packages\shared
npm install
npm run generate:openapi
```

Output: `packages/shared/src/generated/openapi.ts`

## Test SSE rapido (curl)

CMD (Windows):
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

## Troubleshooting

- UI non parte (porta 3000 occupata): usare 3001 e aggiungere la porta a CORS_ORIGINS.
- Real RAG “non stampa nulla”: controlla la finestra server per `SSE -> ...`. In caso di errore pipeline: `Pipeline init failed: ...` → verificare modelli/percorsi/indici in `rag_local/`.
- PATH Node: assicurarsi `C:\Program Files\nodejs` nel PATH o usare gli script .bat.
- OpenAPI types: assicurarsi che il server sia avviato (serve `/api/openapi.json`).

## Policy benchmark/smoke

Il progetto include script in `benchmark/` per smoke/benchmark; per policy nessuna regressione >20% speed / >5% quality. In caso, rollback e iterazione.
