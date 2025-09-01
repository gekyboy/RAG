# FastAPI Server (Local-only RAG Backend)

Local FastAPI backend that exposes health/config endpoints, a streaming Chat SSE endpoint, uploads staging, and optional local telemetry. Designed to run strictly on 127.0.0.1 with CORS limited to the local UI.

- Bind: 127.0.0.1 (local only)
- CORS: restricted to http://localhost:3000 by default
- OpenAPI: http://127.0.0.1:8000/api/openapi.json

See `.env.example` in this folder for variables.

## Requirements

- Python 3.11+ recommended
- Install dependencies:
  - Server-only: `pip install -r apps/server/requirements.txt`
  - Full RAG stack (LLM/Retriever/etc.): `pip install -r requirements-full.txt`

If you intend to run Real RAG (DEV_MODE_MOCKS=0), also prepare models and data as described in `rag_local/Readme.md`.

## Environment Variables

See `apps/server/.env.example` for a complete list. Most relevant:

- HOST, PORT (default 127.0.0.1:8000)
- CORS_ORIGINS (default `http://localhost:3000`)
- DEV_MODE_MOCKS (1=serve mock SSE fixtures; 0=run real RAG pipeline)
- ENABLE_UPLOADS_PLACEHOLDER (1=enable `/api/uploads/stage`)
- ENABLE_LOCAL_TELEMETRY (1=enable `/api/telemetry/local` → `./logs/telemetry.ndjson`)
- PROFILE_SWITCH, ENABLE_SOURCES_PANEL, ENABLE_CONV_SIDEBAR (exposed via `/api/config` for UI gating)
- UPLOADS_MAX_FILES (default 10), UPLOADS_MAX_PDF_SIZE_MB (default 25)
- STAGING_DIR (default `./staging`), LOGS_DIR (default `./logs`)
- DEBUG_SSE_LOG (1=debug print SSE events to console)

## Quickstart (Windows CMD)

Mock mode (fixtures streamed by `/api/chat/stream`):

```
set DEV_MODE_MOCKS=1 ^
& set ENABLE_UPLOADS_PLACEHOLDER=1 ^
& set ENABLE_LOCAL_TELEMETRY=0 ^
& set CORS_ORIGINS=http://localhost:3000 ^
& python -m uvicorn apps.server.main:app --host 127.0.0.1 --port 8000 --reload
```

Real RAG mode (requires full deps + models/data; see `rag_local/Readme.md`):

```
set DEV_MODE_MOCKS=0 ^
& set ENABLE_UPLOADS_PLACEHOLDER=1 ^
& set ENABLE_LOCAL_TELEMETRY=0 ^
& set DEBUG_SSE_LOG=1 ^
& set CORS_ORIGINS=http://localhost:3000 ^
& python -m uvicorn apps.server.main:app --host 127.0.0.1 --port 8000 --reload
```

Notes:
- Keep the bind on `127.0.0.1` for local-only security.
- Ensure the UI runs on `http://localhost:3000` to satisfy CORS by default.

## Endpoints

- GET `/api/health`
  - Simple health probe. Returns `{ "status": "ok", "time": <timestamp> }`.

- GET `/api/config`
  - Returns sanitized server flags for UI gating:
    ```
    {
      "profile_switch": boolean,
      "enable_sources_panel": boolean,
      "enable_conv_sidebar": boolean,
      "dev_mode_mocks": boolean,
      "enable_local_telemetry": boolean,
      "enable_uploads_placeholder": boolean,
      "uploads": {
        "maxFiles": number,
        "maxPdfSizeBytes": number,
        "allowedMimeTypes": string[]
      },
      "server": {
        "host": string, "port": number,
        "cors": string[], "baseUrl": string, "apiBase": "/api"
      }
    }
    ```

- POST `/api/chat/stream` (Server-Sent Events)
  - Contract (event → JSON in `data`):
    - `sources`: `{ "sources": Array<{ id, score, text?, metadata?... }> }`
    - `token`: `{ "text": string }`
    - `final`: `{ "text": string }`
    - `error`: `{ "message": string }`
    - `done`: `{ "ok": boolean }`
  - Implementation emits early feedback tokens in real mode (e.g., `"[initializing pipeline…]"`), anti-buffering headers, and periodic pings.
  - See OpenAPI at `/api/openapi.json` for exact request schema.

- POST `/api/uploads/stage`
  - Enabled when `ENABLE_UPLOADS_PLACEHOLDER=1`.
  - Accepts multiple PDFs (multipart/form-data), enforces:
    - `application/pdf` only
    - ≤ `UPLOADS_MAX_FILES` files per request
    - Each file ≤ `UPLOADS_MAX_PDF_SIZE_MB` MB
  - Saves into `./staging` using sha256-based filenames plus JSON sidecar metadata.

- POST `/api/telemetry/local`
  - Enabled when `ENABLE_LOCAL_TELEMETRY=1`.
  - Appends JSON Lines to `./logs/telemetry.ndjson` with rotation.

## SSE Client Types

TypeScript types for SSE events exist in `packages/shared/src/sse.ts` and OpenAPI-generated types under `packages/shared/src/generated/openapi.ts`.

## Troubleshooting

- No streaming in UI:
  - Ensure `Accept: text/event-stream` is set by the client.
  - Enable `DEBUG_SSE_LOG=1` to print server-side SSE events.
  - Verify the client sends `Cache-Control: no-cache` (UI already enforces).
  - Check CORS and that the server is bound to `127.0.0.1`.

- Uploads 404:
  - Set `ENABLE_UPLOADS_PLACEHOLDER=1`.

- Telemetry not writing:
  - Set `ENABLE_LOCAL_TELEMETRY=1` and ensure `./logs` exists/writable.

## Smoke/BENCH

From repository root, Windows:
- Smoke suite (validates endpoints + flows): `benchmark\run_smokes_and_report.bat`
- Quick test: `benchmark\run_quick_test.bat`
- Benchmarks: `benchmark\run_benchmarks_and_report.bat`

Per global policy, ensure no regressions (<=20% speed, <=5% output quality). If violated, revert and iterate.

## Security Defaults

- Local-only bind on `127.0.0.1`
- CORS restricted to `http://localhost:3000`
- No remote telemetry; only optional local JSONL logging when enabled
