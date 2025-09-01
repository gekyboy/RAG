from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, Optional

from sse_starlette.sse import EventSourceResponse


Event = Dict[str, Any]


async def mock_events_from_fixture(
    fixture_path: Path, default_delay_ms: int = 150
) -> AsyncGenerator[Event, None]:
    """
    Async generator that yields SSE events defined in an .ndjson fixture.

    Each line in the fixture must be a JSON object with at least:
      - "event": str (e.g., "token", "sources", "final", "error", "done")
      - "data": any JSON-serializable payload
    Optional:
      - "delay_ms": int (delay before yielding this event; default default_delay_ms)

    Example line:
      {"event": "token", "data": {"text": "Hello"}, "delay_ms": 100}
    """
    if not fixture_path.exists():
        # Yield an error event if fixture is missing
        yield {"event": "error", "data": json.dumps({"message": f"Fixture not found: {fixture_path}"})}
        yield {"event": "done", "data": json.dumps({"ok": False})}
        return

    # Ensure TTFT is reasonable: first event within 2s in mock mode
    with fixture_path.open("r", encoding="utf-8") as f:
        for raw in f:
            raw = raw.strip()
            if not raw:
                continue
            try:
                obj = json.loads(raw)
                event = obj.get("event") or "token"
                data = obj.get("data")
                delay_ms = int(obj.get("delay_ms") or default_delay_ms)
            except Exception as e:  # malformed line
                event = "error"
                data = {"message": f"Invalid fixture line: {raw}", "error": str(e)}
                delay_ms = default_delay_ms

            if delay_ms > 0:
                await asyncio.sleep(delay_ms / 1000.0)

            # sse-starlette will format dicts with "event" and "data" correctly if data is a string
            # We JSON-encode data to a string payload explicitly.
            try:
                payload = json.dumps(data)
            except Exception:
                payload = json.dumps({"value": str(data)})

            yield {"event": event, "data": payload}


def event_source_response_from_fixture(
    fixture_path: Path, ping_interval: Optional[float] = None
) -> EventSourceResponse:
    """
    Convenience helper to create an EventSourceResponse streaming a given fixture.
    """
    return EventSourceResponse(mock_events_from_fixture(fixture_path), ping=ping_interval)
