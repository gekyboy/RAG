#!/usr/bin/env python3
"""
Smoke import for Chroma + telemetry:
- Import rag.early_env first (applies env/log filters and minimal otel shims)
- Import chromadb.api.segment (the module that previously failed on OpenTelemetryGranularity.OPERATION)
Writes results to benchmark/results/test_chroma_import.txt
"""

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent.resolve()
OUT = ROOT / "benchmark" / "results" / "test_chroma_import.txt"

# Ensure local package import
sys.path.insert(0, str(ROOT / "rag_local"))

lines = []
ok = True

try:
    import rag.early_env  # noqa: F401
    lines.append("early_env imported OK")
except Exception as e:
    lines.append(f"early_env import FAILED: {e!r}")
    ok = False

try:
    # Attempt to import the module that raised earlier (SegmentAPI)
    import chromadb.api.segment as seg  # type: ignore
    lines.append("chromadb.api.segment import OK")
    # Capture some attributes to ensure module executed
    lines.append(f"SegmentAPI present: {hasattr(seg, 'SegmentAPI')}")
except Exception as e:
    lines.append(f"chromadb.api.segment import FAILED: {e!r}")
    ok = False

# Also confirm OTEL symbols actually present in this process
try:
    import chromadb.telemetry.opentelemetry as otel  # type: ignore
    ok_gran = hasattr(otel, "OpenTelemetryGranularity") and \
              hasattr(otel.OpenTelemetryGranularity, "OPERATION") and \
              hasattr(otel.OpenTelemetryGranularity, "ALL")
    ok_trace = hasattr(otel, "trace_method") and hasattr(otel, "trace_function")
    lines.append(f"otel.OpenTelemetryGranularity has OPERATION/ALL: {ok_gran}")
    lines.append(f"otel.trace_method/trace_function present: {ok_trace}")
    ok = ok and ok_gran and ok_trace
except Exception as e:
    lines.append(f"opentelemetry import FAILED: {e!r}")
    ok = False

lines.append(f"RESULT OK: {ok}")
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text("\n".join(lines), encoding="utf-8")
print(f"[TEST] Scritto esito in: {OUT}")
