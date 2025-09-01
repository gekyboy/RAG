"use client";

import * as React from "react";
import { Separator } from "../../components/ui/separator";
import { useSettingsStore } from "../../store/settings";

type SourceItem = {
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

export interface ChatWindowProps {
  tokens: string;
  finalText: string;
  error: string | null;
  sources: SourceItem[];
  streaming: boolean;
  tokenCount: number;
  ttftMs: number | null;
  tokensPerSec: number;
}

export function ChatWindow({ tokens, finalText, error, sources, streaming, tokenCount, ttftMs, tokensPerSec }: ChatWindowProps) {
  const showStreamingTokens = useSettingsStore((s) => s.showStreamingTokens);
  // Hydration guard: ensure SSR and first client render match before reading persisted settings
  const [hydrated, setHydrated] = React.useState(false);
  React.useEffect(() => {
    setHydrated(true);
  }, []);
  const showStream = hydrated ? showStreamingTokens : true;
  return (
    <div className="space-y-6">
      {error && (
        <p className="text-red-600" role="alert">
          Error: {error}
        </p>
      )}

      {(() => {
        if (showStream) {
          return (
            <section aria-labelledby="tokens-heading" role="region" aria-live="polite" aria-atomic="false">
              <h2 id="tokens-heading" className="font-medium">Streaming tokens</h2>
              <div className="mt-2 whitespace-pre-wrap border rounded p-3 bg-white dark:bg-slate-900 min-h-[4rem]">
                {tokens}
              </div>
            </section>
          );
        }
        // Indicatore compatto
        return (
          <section aria-labelledby="gen-metrics-heading" role="status" aria-live="polite" aria-atomic="true">
            <h2 id="gen-metrics-heading" className="font-medium">Generation</h2>
            <div className="mt-2 border rounded p-3 bg-white dark:bg-slate-900 flex items-center gap-3 text-sm">
              {streaming ? (
                <>
                  <div className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" aria-hidden />
                  <span className="opacity-80">Generazione in corso…</span>
                </>
              ) : (
                <span className="opacity-80">Completato</span>
              )}
              <span className="mx-1">•</span>
              <span>TTFT: {ttftMs != null ? `${Math.max(0, Math.round(ttftMs))} ms` : "—"}</span>
              <span className="mx-1">•</span>
              <span>tokens: {tokenCount}</span>
              <span className="mx-1">•</span>
              <span>t/s: {tokensPerSec ? tokensPerSec.toFixed(1) : "0.0"}</span>
            </div>
          </section>
        );
      })()}

      <section aria-labelledby="final-heading" role="region" aria-live="polite" aria-atomic="true">
        <h2 id="final-heading" className="font-medium">Final</h2>
        <div className="mt-2 whitespace-pre-wrap border rounded p-3 bg-white dark:bg-slate-900 min-h-[4rem]">
          {finalText}
        </div>
      </section>

      <Separator className="my-2" />

      <section>
        <h2 className="font-medium">Sources</h2>
        <ul className="mt-2 space-y-2">
          {(sources || []).map((s, i) => (
            <li key={(s.id ?? i) as any} className="border rounded p-2 bg-white dark:bg-slate-900">
              <div className="text-sm">
                {s.metadata?.title ?? s.metadata?.file ?? s.id ?? "source"}{" "}
                {s.metadata?.page != null ? `(p.${s.metadata.page})` : ""}{" "}
                {s.score != null ? `• conf: ${s.score?.toFixed ? s.score.toFixed(3) : s.score}` : ""}
              </div>
            </li>
          ))}
          {(!sources || sources.length === 0) && (
            <li className="text-sm opacity-70">No sources yet.</li>
          )}
        </ul>
      </section>
    </div>
  );
}
