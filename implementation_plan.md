# Implementation Plan

[Overview]
Progettare ed aggiungere una GUI stile ChatGPT per il RAG locale in un monorepo multi-app (FastAPI + Next.js), con streaming SSE, mock end‑to‑end offline-first, drag&drop PDF in staging (placeholder), temi light/dark e telemetria SOLO locale opzionale.

Questo piano crea una nuova architettura a tre pacchetti: apps/server (FastAPI) che incapsula la pipeline esistente (rag_local/*) ed espone REST+SSE; apps/ui (Next.js 14, App Router, TS, Tailwind, shadcn/ui, Zustand, TanStack Query) per l’interfaccia ChatGPT-like; packages/shared (TypeScript) per tipi generati da OpenAPI, enum eventi SSE e utility condivise. Il sistema resta 100% locale by default, senza chiamate esterne né telemetria remota, con CORS limitati e server bind su 127.0.0.1. Si implementano mock completi governati da DEV_MODE_MOCKS per sviluppo e test offline, predisponendo anche gli adapter LLM (Ollama oggi; OpenAI stub per il futuro). La soluzione rispetta i criteri di accettazione e prepara il terreno a future evolutive (auth, LAN, RBAC, provider multipli, packaging Tauri) senza implementarle ora.

[Types]  
Le modifiche tipologiche standardizzano contratti API/SSE e i tipi condivisi UI↔Server.

- Tipi OpenAPI (server → pacchetto TS via generator):
  - HealthResponse:
    - status: "ok" | "degraded"
    - versions: { ui: string; server: string; rag: string }
  - ConfigResponse:
    - profiles: ("FAST" | "QUALITY")[]
    - flags: {
        ENABLE_SOURCES_PANEL: boolean;
        ENABLE_CONV_SIDEBAR: boolean;
        PROFILE_SWITCH: boolean;
        DEV_MODE_MOCKS: boolean;
        ENABLE_LOCAL_TELEMETRY: boolean;
        ENABLE_UPLOADS_PLACEHOLDER: boolean;
      }
    - limits: { maxUploadSizeMB: number; maxFilesPerUpload: number }
    - baseUrl: string
  - ChatMessage:
    - role: "user" | "assistant"
    - content: string
  - ChatStreamRequest:
    - message: string
    - profile: "FAST" | "QUALITY"
    - history?: ChatMessage[]
  - UploadStageItem:
    - id: string
    - name: string
    - size: number
    - mime: "application/pdf"
    - hash: string
    - path: string
    - stagedAt: string (ISO)
  - UploadStageResponse:
    - files: UploadStageItem[]
  - IndexStatusResponse (facoltativo):
    - size: { docs: number; vectors: number; lastIngestAt?: string }

- Eventi SSE (packages/shared/src/sse.ts):
  - enum SSEEventType = "token" | "sources" | "final" | "error" | "done"
  - TokenEvent: { id: string; token: string }
  - SourcesEvent: { id: string; sources: SourceCard[] }
  - FinalEvent: { id: string; content: string }
  - ErrorEvent: { id: string; code?: string; message: string }
  - DoneEvent: { id: string; metrics?: { ttft_ms?: number; total_ms?: number; retrieval_ms?: number; rerank_ms?: number } }
  - SourceCard: { title: string; source: string; page?: number; excerpt?: string; doc_id?: string }

- Utilità SSE lato client:
  - createEventSource(url, options): { es: EventSource; abort(): void }
    - options: { headers?; onEvent(type,payload); onOpen; onError; backoff: { baseMs: number; maxMs: number; jitter: boolean } }

- Adapter LLM lato server:
  - interface LLMProvider:
    - stream(question: string, contexts: any[], history?: ChatMessage[]): AsyncIterator<{ type: "token" | "final"; data: string }>
    - send(question: string, contexts: any[], history?: ChatMessage[]): Promise<string>
  - class OllamaProvider implements LLMProvider (oggi)
  - class OpenAIProvider implements LLMProvider (stub futuro, non chiamato)

[Files]
Nuove directory/file per monorepo + integrazione pipeline esistente; nessuna rimozione della CLI attuale.

- Nuove directory principali:
  - apps/server/
  - apps/ui/
  - packages/shared/

- Nuovi file (server FastAPI):
  - apps/server/main.py — bootstrap FastAPI, CORS (solo http://localhost:3000), mount /api
  - apps/server/api/routes_health.py — GET /api/health
  - apps/server/api/routes_config.py — GET /api/config
  - apps/server/api/routes_chat.py — POST /api/chat/stream (SSE)
  - apps/server/api/routes_uploads.py — POST /api/uploads/stage (placeholder, salvataggio in ./staging/)
  - apps/server/api/routes_index.py — GET /api/index/status (facoltativo)
  - apps/server/services/rag_service.py — wrapper su rag_local.rag.pipeline.RAGPipeline, mapping FAST/QUALITY
  - apps/server/services/mocks_service.py — generatori di eventi SSE da fixture (DEV_MODE_MOCKS)
  - apps/server/providers/base.py — interfaccia LLMProvider
  - apps/server/providers/ollama.py — implementazione reale (adatta rag_local.rag.generator.generate_stream)
  - apps/server/providers/openai_stub.py — stub futuro (GPT‑5 API placeholder)
  - apps/server/sse.py — helper EventSourceResponse e serializzazione eventi
  - apps/server/telemetry.py — logger con rotazione (RotatingFileHandler) condizionato da ENABLE_LOCAL_TELEMETRY
  - apps/server/logging_config.py — configurazione logging condivisa
  - apps/server/mocks/streams/
    - ping_pong.ndjson
    - with_sources.ndjson
    - controlled_error.ndjson
  - apps/server/.env.example — flags e limiti default
  - apps/server/pyproject.toml (o requirements.txt) — dipendenze server
  - apps/server/README.md — avvio e contratti API

- Nuovi file (packages/shared):
  - packages/shared/package.json
  - packages/shared/src/api.types.ts — tipi TS generati da OpenAPI
  - packages/shared/src/sse.ts — enum eventi SSE + utility
  - packages/shared/src/index.ts — re-export
  - packages/shared/scripts/generate-types.ts — script generator (openapi-typescript)
  - packages/shared/README.md

- Nuovi file (UI Next.js 14):
  - apps/ui/package.json (pnpm)
  - apps/ui/next.config.mjs
  - apps/ui/tailwind.config.ts, postcss.config.mjs
  - apps/ui/app/layout.tsx, app/page.tsx
  - apps/ui/app/globals.css
  - apps/ui/components/ui/… (shadcn/ui)
  - apps/ui/components/chat/ChatView.tsx
  - apps/ui/components/chat/ChatMessage.tsx
  - apps/ui/components/chat/SourcesPanel.tsx
  - apps/ui/components/layout/Sidebar.tsx
  - apps/ui/components/layout/Header.tsx
  - apps/ui/components/input/ChatInput.tsx
  - apps/ui/components/settings/SettingsSheet.tsx
  - apps/ui/hooks/useChatStream.ts — contratto richiesto
  - apps/ui/lib/eventSource.ts — wrapper createEventSource (backoff, abort)
  - apps/ui/store/chatStore.ts — Zustand per conversazioni e sessione
  - apps/ui/theme/ThemeProvider.tsx — gestione temi light/dark con persistenza (localStorage) e prefers-color-scheme
  - apps/ui/.env.example — SERVER_BASE_URL, flag UI
  - apps/ui/README.md — avvio UI, mock mode e scorciatoie

- File esistenti da non toccare (solo riuso):
  - rag_local/**/* — pipeline e CLI attuali
  - benchmark/**/* — smoke/benchmark già esistenti (si aggiungono nuovi smoke per GUI)

[Functions]
Nuove funzioni e modifiche con collocazione precisa.

- Server API
  - routes_health.get_health() → HealthResponse (apps/server/api/routes_health.py)
  - routes_config.get_config() → ConfigResponse (apps/server/api/routes_config.py)
  - routes_chat.chat_stream(req: ChatStreamRequest) → EventSourceResponse (apps/server/api/routes_chat.py)
    - Se DEV_MODE_MOCKS: usa mocks_service.stream_fixture()
    - Altrimenti: usa rag_service.answer_stream() → mappa a eventi SSE: token, sources, final, done/error
  - routes_uploads.stage_upload(files: UploadFile[]) → UploadStageResponse (apps/server/api/routes_uploads.py)
    - Validazione: solo application/pdf; max 10 file; max 25MB/f (configurabile)
    - Persistenza: ./staging/<hash>.pdf; response con metadati
  - routes_index.get_index_status() → IndexStatusResponse (facoltativo)
  - telemetry.log_event(event: dict) — scrive su ./logs se ENABLE_LOCAL_TELEMETRY=1

- Servizi
  - rag_service.get_pipeline(profile: "FAST" | "QUALITY") → RAGPipeline singleton per profilo
  - rag_service.answer_stream(message, history, profile) → Async generator di:
    - "token": string
    - "sources": SourceCard[] (derivati da contexts dopo rerank/selection)
    - "final": string
    - "done": {metrics?}
  - mocks_service.stream_fixture(name: "ping_pong"|"with_sources"|"controlled_error") → Async generator eventi SSE da .ndjson (rispetto TTFT ≤ 2s)

- Providers
  - OllamaProvider.stream(question, contexts, history?) → mappa direttamente rag_local.rag.generator.generate_stream ad eventi "token"/"final"
  - OpenAIProvider.* (stub): raise NotImplementedError (disabilitato via flag)

- UI
  - useChatStream:
    - start({ message, profile, history? })
    - stop()
    - status: "idle" | "connecting" | "streaming" | "error"
    - messages: ChatMessage[]
    - sourcesByMessageId: Record<string, SourceCard[]>
    - callbacks onToken/onFinal/onSources/onError/onDone
    - Comportamenti: backoff con jitter, abort su stop(), debounce typing indicator
  - createEventSource(url, opts):
    - implementa backoff esponenziale (base=250ms…max=4s) + jitter; supporta abort controller
  - Persistenza conversazioni:
    - localStorage (sidebar), chiavi per thread e tema
  - Drag&drop PDF:
    - Componente panel con input type="file" multiple; sondaggio server per staging ok; progress visivo; badge “solo staging”

[Classes]
- Server
  - class SSEStream (apps/server/sse.py)
    - send(event_type: SSEEventType, payload: dict) → str di evento SSE (event: …\ndata: …\n\n)
  - class OllamaProvider (apps/server/providers/ollama.py) implements LLMProvider
  - class OpenAIProvider (apps/server/providers/openai_stub.py) implements LLMProvider (stub)
- UI
  - Semplici component class/FC React (TSX) organizzati per feature-slices:
    - ui/features/chat, ui/entities/message, ui/shared/ui
- Shared
  - enum SSEEventType e tipi TS in sse.ts

[Dependencies]
- Server (Python)
  - fastapi, uvicorn[standard]
  - sse-starlette (oppure Starlette EventSourceResponse incorporata)
  - pydantic (>=2)
  - python-multipart (upload)
  - aiofiles (persistenza upload)
  - python-dotenv (caricamento .env)
  - loguru o logging stdlib (rotazione: logging.handlers.RotatingFileHandler)
  - Tip: riutilizza rag_local dipendenze già presenti (requests, numpy, tqdm, chromadb, ecc.)
- UI (Node/PNPM)
  - next@14, react@18, react-dom@18, typescript, @types/node
  - tailwindcss, postcss, autoprefixer
  - class-variance-authority, tailwind-merge, lucide-react (per shadcn/ui)
  - @tanstack/react-query
  - zustand
  - openapi-typescript (dev) per generare tipi da OpenAPI
- Shared
  - typescript, tsup (build lib opzionale)

[Testing]
Strategia di test e validazione end‑to‑end conforme ai criteri.

- Smoke test GUI/server (nuovi):
  - Server mock mode:
    - avvio uvicorn (DEV_MODE_MOCKS=1) → verifica /api/health e /api/chat/stream (fixture ping_pong, with_sources, controlled_error)
  - UI:
    - start pnpm dev, con baseUrl http://localhost:8000, profili FAST/QUALITY
    - simulare chat: invio prompt → ricezione token, sources, final, done; test stop()
    - drag&drop: carica 2–3 PDF < 1MB → lista staged con metadati
  - Script Windows:
    - scripts/run_gui_smokes.bat: avvia server+ui, chiama pagine testate tramite Playwright o puppeteer remoto (facoltativo)
- Benchmark/regressione (riuso):
  - Non intacca benchmark esistenti CLI; aggiungere README con istruzioni per lanciare GUI in mock e reale
- Telemetria locale:
  - con ENABLE_LOCAL_TELEMETRY=1: verifica creazione file in ./logs/ con rotazione
- Lint/format/TS strict:
  - UI: ESLint, Prettier, TS strict
  - Server: ruff/flake8 opzionale, black (facoltativo)
- Accessibilità:
  - Test scorciatoie: Ctrl+Enter invio, Esc stop; ARIA roles sui componenti principali

[Implementation Order]
Ordine operativo per ridurre rischi e rispettare rollback.

1) Git e baseline
   - Branch: guirag
   - Tag: baseline-pre-ui
   - Protezioni: non toccare rag_local CLI; tutto in apps/* e packages/shared
2) Scaffold monorepo
   - Crea cartelle apps/server, apps/ui, packages/shared
   - Aggiungi .gitignore, README per ciascun pacchetto
3) Server FastAPI (struttura e health/config)
   - main.py con CORS (http://localhost:3000), bind 127.0.0.1:8000
   - GET /api/health, GET /api/config (profili e flag da .env)
   - Logging/telemetria con rotazione (abilitata SOLO se ENABLE_LOCAL_TELEMETRY=1)
4) Mock SSE end‑to‑end
   - Implementa DEV_MODE_MOCKS=1 → /api/chat/stream serve .ndjson da apps/server/mocks/streams
   - Fixture: ping_pong, with_sources (≥3 fonti), controlled_error
   - TTFT mock ≤ 2s
5) Uploads staging (placeholder)
   - POST /api/uploads/stage: salva PDF in ./staging/ con metadati (hash, nome, size, mime)
   - Validazioni: application/pdf, max 25MB/file, max 10 file/richiesta
6) Integrazione pipeline reale (non mock)
   - rag_service: costruisce RAGPipeline(rag_local/*), mappa profili FAST/QUALITY
   - Adapter SSE: stream token; calcolo fonti (sources) da contexts selezionati; final + done; error handling coerente
7) OpenAPI e tipi TS condivisi
   - Esponi /openapi.json
   - packages/shared/scripts/generate-types.ts (openapi-typescript) → src/api.types.ts
   - src/sse.ts con enum eventi e createEventSource
8) UI scaffold
   - Next.js 14 App Router, Tailwind, shadcn/ui
   - Layout ChatGPT-like: Sidebar, Header, ChatView, SourcesPanel, ChatInput
   - Tema light/dark con persistenza, rispetto prefers-color-scheme
   - Stato: Zustand + TanStack Query
   - Implementa useChatStream (contratto): start/stop/status/messages/sourcesByMessageId + callbacks
   - Shortcuts: Ctrl+Enter invio, Esc stop; focus management e ARIA roles
9) Impostazioni e profili
   - SettingsSheet: toggle profilo FAST/QUALITY, flag dev mock e telemetria locale
   - Propagazione profilo nelle richieste
10) Drag&drop PDF (UI)
   - Pannello dedicato, progress locale, lista staged; badge “solo staging”
11) Telemetria locale UI
   - Se attiva: POST a /api/telemetry/local per eventi rilevanti (avvio stream, errore rete, TTFT, p95 loop stream, upload staging)
   - Nessun invio esterno
12) Script e DX
   - pnpm -r install; comandi: pnpm dev (UI), uvicorn apps.server.main:app (server)
   - ESLint/Prettier/Husky; .env esempio in server/UI
   - README server/UI aggiornati
13) Smoke e verifica criteri
   - Avvia mock mode e reale; verifica criteri 1–10 dell’utente
   - Aggiungi script smoke GUI per automazione locale
14) Predisposizione Tauri
   - Garantire che UI non dipenda da API esterne e che le origin siano localhost
   - Non implementare packaging ora
