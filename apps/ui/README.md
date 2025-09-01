# Next.js 14 UI (Local-only RAG GUI)

Modern UI built with Next.js 14 (App Router), TypeScript, Tailwind CSS, and shadcn-style components. Talks to the local FastAPI backend via Server-Sent Events (SSE) and exposes uploads staging and optional local telemetry.

- Runtime: Local-only. No external calls. Server base defaults to `http://127.0.0.1:8000/api`.
- Tailwind + shadcn-style primitives provided under `components/ui/*`.
- Accessibility: Keyboard shortcuts and ARIA labelling for primary panels.

See `.env.example` in this folder for environment variables.

## Requirements

- Node.js 20+ (Node 22 recommended)
- npm or pnpm

Install dependencies (from repository root or `apps/ui`):

- Using pnpm (preferred if installed):
  ```
  pnpm install
  ```
- Using npm:
  ```
  npm install
  ```

## Environment

- `NEXT_PUBLIC_API_BASE`: Base URL for the FastAPI server API.
  - Default (also in `next.config.mjs`): `http://127.0.0.1:8000/api`
  - To override, copy `.env.example` to `.env.local` and adjust.

```
cp apps/ui/.env.example apps/ui/.env.local
# edit as needed
```

Windows users can simply create `apps\ui\.env.local` and add:
```
NEXT_PUBLIC_API_BASE=http://127.0.0.1:8000/api
```

## Running the UI (Dev)

Ensure the server is running (see `apps/server/README.md`). Then:

- pnpm:
  ```
  cd apps/ui
  pnpm dev
  ```
- npm:
  ```
  cd apps/ui
  npm run dev
  ```

Windows CMD example (ensures Node on PATH; optional):
```
set "PATH=C:\Program Files\nodejs;%APPDATA%\npm;%PATH%" & cd apps\ui & npm run dev
```

Open http://localhost:3000

## Features Overview

- Chat Controls (`components/chat/ChatControls.tsx`)
  - Profile switch (FAST / QUALITY) — gated by server `/api/config.profile_switch`.
  - Scenario selector for mock fixtures — visible only when server `dev_mode_mocks = true`.
  - Theme toggle (light/dark) with persistence; prefers-color-scheme honored (see Layout).
  - Settings toggle (opens Settings Panel).
  - Keyboard shortcuts:
    - Enter: Send
    - Esc: Stop streaming
    - Ctrl/Cmd + /: Toggle settings

- Chat Window (`components/chat/ChatWindow.tsx`)
  - Streams assistant tokens with SSE.
  - Toggle to hide tokens and show compact metrics:
    - TTFT (time to first token)
    - Token count / Tokens per second
    - Status indicator
  - Sources panel: shows document title/file + page + confidence score.

- Settings Panel (`components/settings/SettingsPanel.tsx`)
  - Toggle “Mostra streaming token” (persisted).
  - Persisted in Zustand store (`store/settings.ts`).

- Uploads Panel (`components/uploads/UploadPanel.tsx`)
  - Drag & drop multiple PDFs.
  - Validates type/size/count against server config.
  - Posts `multipart/form-data` to `POST /api/uploads/stage`.
  - Progress UI and staged file list on success.
  - Visible when server `enable_uploads_placeholder = true`.

## Configuration & Gating (GET /api/config)

On first load, the UI fetches `/api/config` and gates features accordingly (`store/config.ts`):

- `profile_switch`: show/hide FAST/QUALITY control.
- `enable_sources_panel`: show/hide sources UI.
- `enable_conv_sidebar`: reserved for future convo sidebar UI.
- `dev_mode_mocks`: show scenario selector (mock fixtures).
- `enable_local_telemetry`: allow posting to `/api/telemetry/local` (UI respects this; when false, UI does not send telemetry).
- `enable_uploads_placeholder`: show/hide Uploads panel.
- `uploads`: limits used for client-side validation (max files, max size, allowed mime types).
- `server`: host/port/cors/baseUrl/apiBase (informational).

Server flags are documented in `apps/server/README.md` and `apps/server/.env.example`.

## SSE Hook

`hooks/useChatStream.ts` encapsulates the streaming lifecycle:
- Manual SSE parsing tolerant to `\r\n` and `\n`.
- `AbortController` to stop streaming.
- Exponential backoff on network failures.
- Metrics:
  - `ttftMs`: first token latency
  - `tokenCount`
  - `tokensPerSec`

Types:
- SSE event unions in `@rag/shared` (`packages/shared/src/sse.ts`).
- OpenAPI-generated types in `packages/shared/src/generated/openapi.ts`.

## Styling

- Tailwind config in `apps/ui/tailwind.config.ts`
- PostCSS config in `apps/ui/postcss.config.mjs`
- Global styles and CSS variables in `apps/ui/app/globals.css`
- shadcn-style primitives in `apps/ui/components/ui/*`

## Layout & Theme

- App Router layout in `app/layout.tsx`.
- Pre-hydration theme script:
  - Reads localStorage
  - Fallback to `prefers-color-scheme`
  - Applies `class="dark"` early to avoid FOUC
- Toggle in Chat Controls.

## Troubleshooting

- No streaming tokens:
  - Server should emit SSE with `Accept: text/event-stream` responses.
  - Ensure server has anti-buffering headers and pings (already implemented).
  - Consider setting `DEBUG_SSE_LOG=1` server-side to debug.
  - Ensure `NEXT_PUBLIC_API_BASE` points to `http://127.0.0.1:8000/api` (or your chosen base).

- Uploads disabled:
  - Server must have `ENABLE_UPLOADS_PLACEHOLDER=1`.

- CORS issues:
  - Server should allow `http://localhost:3000` in `CORS_ORIGINS`.
  - Keep server bound to `127.0.0.1`.

## Smoke/BENCH

From repository root (Windows):
- Smoke suite: `benchmark\run_smokes_and_report.bat`
- Quick test: `benchmark\run_quick_test.bat`
- Benchmarks: `benchmark\run_benchmarks_and_report.bat`

Per global policy, ensure no regressions (<=20% speed, <=5% output quality). If violated, revert and iterate.

## Notes

- The project includes both `next.config.mjs` (active) and `next.config.ts` (legacy). The `.mjs` is the canonical config with typed routes enabled.
- All operations are local-only by default. No remote telemetry is sent.
