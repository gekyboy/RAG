#!/usr/bin/env python3
"""
Verifica la disponibilità dei simboli di opentelemetry richiesti da Chroma.

- Importa rag.early_env per applicare filtri/env prima di qualsiasi altro import
- Importa chromadb.telemetry.opentelemetry e verifica presenza di:
  - OpenTelemetryGranularity con membri OPERATION e ALL
  - trace_method e trace_function
Scrive i risultati in benchmark/results/opentelemetry_check.txt
"""

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent.resolve()
OUT = ROOT / "benchmark" / "results" / "opentelemetry_check.txt"

# Aggiunge percorso al pacchetto rag_local e disattiva telemetria
sys.path.insert(0, str(ROOT / "rag_local"))
import rag.early_env  # noqa: F401

lines = []
ok = True

try:
    import chromadb.telemetry.opentelemetry as otel  # type: ignore

    has_gran = hasattr(otel, "OpenTelemetryGranularity")
    lines.append(f"has OpenTelemetryGranularity: {has_gran}")
    if has_gran:
        gran = otel.OpenTelemetryGranularity  # type: ignore
        has_op = hasattr(gran, "OPERATION")
        has_all = hasattr(gran, "ALL")
        lines.append(f"OpenTelemetryGranularity.OPERATION: {has_op}")
        lines.append(f"OpenTelemetryGranularity.ALL: {has_all}")
        ok = ok and has_op and has_all
    else:
        ok = False

    has_trace_m = hasattr(otel, "trace_method")
    has_trace_f = hasattr(otel, "trace_function")
    lines.append(f"has trace_method: {has_trace_m}")
    lines.append(f"has trace_function: {has_trace_f}")
    ok = ok and has_trace_m and has_trace_f

except Exception as e:
    lines.append(f"EXCEPTION importing otel: {e!r}")
    ok = False

lines.append(f"RESULT OK: {ok}")
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text("\n".join(lines), encoding="utf-8")
print(f"[CHECK] Scritto esito in: {OUT}")
