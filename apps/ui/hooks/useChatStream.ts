"use client";

import { useCallback, useRef, useState } from "react";

export type Profile = "HIGH" | "HIGH Gemma" | "MEDIUM" | "MEDIUM Gemma" | "SMALL" | "SMALL Gemma";
export type Scenario = "ok" | "with_sources" | "controlled_error";

export type SourceItem = {
  id?: string;
  score?: number;
  text?: string;
  metadata?: {
    title?: string | null;
    page?: number | null;
    doc_id?: string | number | null;
    source?: string | null;
    file?: string | null;
    is_parent?: boolean;
    child_count?: number | null;
  };
};

export type ChatEvent =
  | { event: "token"; data: { text: string } }
  | { event: "sources"; data: { sources: SourceItem[] } }
  | { event: "final"; data: { text: string } }
  | { event: "error"; data: { message: string } }
  | { event: "done"; data: { ok: boolean } };

function parseEvent(evt: string, data: string): ChatEvent | null {
  try {
    const payload = JSON.parse(data);
    switch (evt) {
      case "token":
        return { event: "token", data: { text: String(payload.text ?? "") } };
      case "sources":
        return { event: "sources", data: { sources: Array.isArray(payload.sources) ? payload.sources : [] } };
      case "final":
        return { event: "final", data: { text: String(payload.text ?? "") } };
      case "error":
        return { event: "error", data: { message: String(payload.message ?? "Unknown error") } };
      case "done":
        return { event: "done", data: { ok: Boolean(payload.ok) } };
      default:
        return null;
    }
  } catch {
    return null;
  }
}

export type UseChatStreamState = {
  streaming: boolean;
  tokens: string;
  finalText: string;
  sources: SourceItem[];
  error: string | null;
  tokenCount: number;
  ttftMs: number | null;
  tokensPerSec: number;
};

export type StartOptions = {
  profile: Profile;
  scenario?: Scenario;
  onEvent?: (e: ChatEvent) => void;
  maxRetries?: number; // network retries
};

export function useChatStream(apiBase: string) {
  const [state, setState] = useState<UseChatStreamState>({
    streaming: false,
    tokens: "",
    finalText: "",
    sources: [],
    error: null,
    tokenCount: 0,
    ttftMs: null,
    tokensPerSec: 0,
  });

  const abortRef = useRef<AbortController | null>(null);
  const startedAtRef = useRef<number>(0);
  const firstTokenAtRef = useRef<number | null>(null);

  const stop = useCallback(() => {
    try {
      abortRef.current?.abort();
    } catch {}
    setState((s) => ({ ...s, streaming: false }));
  }, []);

  const start = useCallback(
    async (message: string, opts: StartOptions) => {
      const { profile, scenario, onEvent, maxRetries = 2 } = opts;
      if (!message.trim()) return;

      // reset state
      setState({
        streaming: true,
        tokens: "",
        finalText: "",
        sources: [],
        error: null,
        tokenCount: 0,
        ttftMs: null,
        tokensPerSec: 0,
      });

      let attempt = 0;
      // retry only on network errors (exceptions), not on HTTP non-OK
      while (true) {
        const ctrl = new AbortController();
        abortRef.current = ctrl;
        startedAtRef.current = Date.now();
        firstTokenAtRef.current = null;

        try {
          const res = await fetch(`${apiBase}/chat/stream`, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              Accept: "text/event-stream",
              "Cache-Control": "no-cache",
              Pragma: "no-cache",
            },
            body: JSON.stringify({ message: message.trim(), profile, scenario }),
            cache: "no-store",
            signal: ctrl.signal,
          });

          if (!res.ok || !res.body) {
            setState((s) => ({
              ...s,
              streaming: false,
              error: `HTTP ${res.status} while starting stream`,
            }));
            return;
          }

          const reader = res.body.getReader();
          const decoder = new TextDecoder();
          let buffer = "";

          const flush = () => {
            // Support both LF and CRLF-delimited SSE frames
            const parts = buffer.split(/\r?\n\r?\n/);
            // Keep last partial frame in buffer
            buffer = parts.pop() || "";
            for (const msg of parts) {
              let evt = "message";
              let data = "";
              const lines = msg.split(/\r?\n/);
              for (const line of lines) {
                const trimmed = line.trim();
                if (trimmed.startsWith("event:")) {
                  evt = trimmed.slice(6).trim();
                } else if (trimmed.startsWith("data:")) {
                  data += (data ? "\n" : "") + trimmed.slice(5).trim();
                }
              }
              const parsed = parseEvent(evt, data);
              if (!parsed) continue;

              onEvent?.(parsed);

              if (parsed.event === "sources") {
                setState((s) => ({ ...s, sources: parsed.data.sources || [] }));
              } else if (parsed.event === "token") {
                setState((s) => {
                  const now = Date.now();
                  let first = firstTokenAtRef.current;
                  let ttft = s.ttftMs;
                  let tokenCount = s.tokenCount + 1;
                  if (first == null) {
                    first = now;
                    firstTokenAtRef.current = first;
                    ttft = now - startedAtRef.current;
                  }
                  const elapsedSec = first ? (now - first) / 1000 : 0;
                  let tps = s.tokensPerSec;
                  // Avoid unrealistic spikes: only compute TPS after a minimal window and at least 2 tokens
                  if (elapsedSec >= 0.5 && tokenCount > 1) {
                    tps = tokenCount / Math.max(elapsedSec, 0.000001);
                  } else {
                    tps = 0;
                  }
                  return {
                    ...s,
                    tokens: s.tokens + parsed.data.text,
                    tokenCount,
                    ttftMs: ttft ?? null,
                    tokensPerSec: tps,
                  };
                });
              } else if (parsed.event === "final") {
                setState((s) => ({ ...s, finalText: parsed.data.text }));
              } else if (parsed.event === "error") {
                setState((s) => ({ ...s, error: parsed.data.message || "Unknown error" }));
              } else if (parsed.event === "done") {
                setState((s) => ({ ...s, streaming: false }));
              }
            }
          };

          while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            flush();
          }
          buffer += decoder.decode();
          flush();

          setState((s) => ({ ...s, streaming: false }));
          return;
        } catch (e: any) {
          if (e?.name === "AbortError") {
            // user stopped; do not retry
            setState((s) => ({ ...s, streaming: false, error: null }));
            return;
          }
          attempt += 1;
          if (attempt > maxRetries) {
            setState((s) => ({
              ...s,
              streaming: false,
              error: String(e?.message || e || "Network error"),
            }));
            return;
          }
          // exponential backoff: 250ms * 2^(attempt-1)
          const delay = 250 * Math.pow(2, attempt - 1);
          await new Promise((r) => setTimeout(r, delay));
          continue;
        }
      }
    },
    [apiBase]
  );

  return {
    ...state,
    start,
    stop,
    abortRef,
  };
}
