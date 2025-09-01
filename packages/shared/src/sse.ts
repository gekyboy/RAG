/**
 * SSE event types and helpers shared between UI and server clients.
 * Events: token | sources | final | error | done
 */

export type TokenEvent = {
  event: "token";
  data: { text: string };
};

export type SourcesEvent = {
  event: "sources";
  data: {
    sources: Array<{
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
    }>;
  };
};

export type FinalEvent = {
  event: "final";
  data: { text: string };
};

export type ErrorEvent = {
  event: "error";
  data: { message: string };
};

export type DoneEvent = {
  event: "done";
  data: { ok: boolean };
};

export type ChatSSEEvent = TokenEvent | SourcesEvent | FinalEvent | ErrorEvent | DoneEvent;

/**
 * Parse a single SSE "data:" line payload into a strongly-typed event.
 * The server guarantees JSON-string payloads for "data".
 */
export function parseEvent(event: string, data: string): ChatSSEEvent | null {
  try {
    const payload = JSON.parse(data);
    switch (event) {
      case "token":
        return { event, data: { text: String(payload.text ?? "") } };
      case "sources":
        return { event, data: { sources: Array.isArray(payload.sources) ? payload.sources : [] } };
      case "final":
        return { event, data: { text: String(payload.text ?? "") } };
      case "error":
        return { event, data: { message: String(payload.message ?? "Unknown error") } };
      case "done":
        return { event, data: { ok: Boolean(payload.ok) } };
      default:
        return null;
    }
  } catch {
    return null;
  }
}

/**
 * Helper to build a readable stream parser for EventSource polyfills
 * (when manual parsing is needed). Not required for native EventSource.
 */
export function onSSEMessage(e: MessageEvent): ChatSSEEvent | null {
  // Native EventSource exposes e.data as string and event type on e.type
  const event = (e as any).type as string;
  const data = typeof e.data === "string" ? e.data : "";
  return parseEvent(event, data);
}
