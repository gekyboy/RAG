# rag/early_env.py
"""
Disabilita la telemetria e riduce il rumore log/encoding PRIMA di importare altri moduli.

Scelte di design:
- NIENTE monkeypatch/import hook su chromadb.* (troppo fragile e soggetto a rotture)
- Solo variabili d'ambiente, filtri logging/warnings e filtri stdout/stderr
- Forza UTF-8 per evitare UnicodeDecodeError su Windows (cp1252)
"""

import os
import sys
import logging
import warnings
import re

# 1) Variabili d'ambiente per disabilitare telemetria e rumore
os.environ.setdefault("CHROMA_TELEMETRY_ENABLED", "false")
os.environ.setdefault("CHROMA_ANONYMIZED_TELEMETRY", "false")
os.environ.setdefault("ANONYMIZED_TELEMETRY", "false")
os.environ.setdefault("POSTHOG_DISABLED", "true")
os.environ.setdefault("CHROMA_LOG_LEVEL", "ERROR")
os.environ.setdefault("CHROMADB_LOG_LEVEL", "ERROR")

# OpenTelemetry: disabilita tutto
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
os.environ.setdefault("OTEL_TRACES_EXPORTER", "none")
os.environ.setdefault("OTEL_METRICS_EXPORTER", "none")
os.environ.setdefault("OTEL_LOGS_EXPORTER", "none")
os.environ.setdefault("OTEL_EXPORTER_OTLP_PROTOCOL", "http/protobuf")
os.environ.setdefault("OTEL_EXPORTER_OTLP_ENDPOINT", "")

# Forza UTF-8 per stream I/O Python (evita UnicodeDecodeError su Windows)
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")
try:
    # Python 3.7+: reconfigure disponibile su stream di testo
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
except Exception:
    pass

# 2) Filtra warning noti/rumorosi
try:
    warnings.filterwarnings("ignore", message=r".*Add of existing embedding ID.*")
    warnings.filterwarnings("ignore", message=r".*CollectionQueryEvent.*")
    warnings.filterwarnings("ignore", message=r".*ClientStartEvent.*")
    warnings.filterwarnings("ignore", message=r".*ClientCreateCollectionEvent.*")
    warnings.filterwarnings("ignore", message=r".*Failed to send telemetry event.*")
except Exception:
    pass

# 3) Filtri logging per ridurre rumore chromadb.* (mantieni solo ERROR+)
_ANSI_RE = re.compile(r"\x1B\[[0-?]*[ -/]*[@-~]")
def _strip_ansi(s: str) -> str:
    try:
        return _ANSI_RE.sub("", s)
    except Exception:
        return s

_SUPPRESS_PATTERNS = (
    "Add of existing embedding ID",
    "CollectionQueryEvent",
    "ClientStartEvent",
    "ClientCreateCollectionEvent",
    "Failed to send telemetry event",
)

class _ChromaFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        name = getattr(record, "name", "") or ""
        msg = ""
        try:
            msg = record.getMessage()
        except Exception:
            msg = str(getattr(record, "msg", ""))
        msg_clean = _strip_ansi(msg or "")
        if name.startswith("chromadb"):
            for pat in _SUPPRESS_PATTERNS:
                if pat in msg_clean:
                    return False
            # consenti solo ERROR+ per logger chromadb.*
            return record.levelno >= logging.ERROR
        return True

try:
    root_logger = logging.getLogger()
    root_logger.addFilter(_ChromaFilter())
except Exception:
    pass

# 4) Ultima linea di difesa: filtra stdout/stderr
try:
    _orig_stderr_write = sys.stderr.write
    def _stderr_filter(s: str):
        try:
            s_clean = _strip_ansi(s or "")
            for pat in _SUPPRESS_PATTERNS:
                if pat in s_clean:
                    return 0
        except Exception:
            pass
        return _orig_stderr_write(s)
    sys.stderr.write = _stderr_filter  # type: ignore
except Exception:
    pass

try:
    _orig_stdout_write = sys.stdout.write
    def _stdout_filter(s: str):
        try:
            s_clean = _strip_ansi(s or "")
            for pat in _SUPPRESS_PATTERNS:
                if pat in s_clean:
                    return 0
        except Exception:
            pass
        return _orig_stdout_write(s)
    sys.stdout.write = _stdout_filter  # type: ignore
except Exception:
    pass

# Nota: Nessun import o monkeypatch di chromadb.* qui!
# Affidarsi solo a ENV/warnings/log-filter previene incompatibilità con versioni diverse di Chroma.
# Compatibilità minima post-import: aggiunge simboli mancanti in chromadb.telemetry.opentelemetry
# in modo non invasivo (solo se assenti) per evitare AttributeError con build diverse.
try:
    import chromadb.telemetry.opentelemetry as _otel  # type: ignore

    # Garantisce esistenza dei decorator utilities usati da alcune build
    if not hasattr(_otel, "trace_method"):
        def trace_method(*dargs, **dkwargs):  # type: ignore
            def _decorator(fn):
                return fn
            return _decorator
        _otel.trace_method = trace_method  # type: ignore
    if not hasattr(_otel, "trace_function"):
        def trace_function(*dargs, **dkwargs):  # type: ignore
            def _decorator(fn):
                return fn
            return _decorator
        _otel.trace_function = trace_function  # type: ignore

    # Garantisce esistenza di OpenTelemetryGranularity con membri richiesti
    if not hasattr(_otel, "OpenTelemetryGranularity"):
        class OpenTelemetryGranularity:  # fallback minimale
            OPERATION = "operation"
            ALL = "all"
        _otel.OpenTelemetryGranularity = OpenTelemetryGranularity  # type: ignore
    else:
        try:
            gran = _otel.OpenTelemetryGranularity  # type: ignore
            if not hasattr(gran, "OPERATION"):
                try:
                    setattr(gran, "OPERATION", "operation")  # type: ignore
                except Exception:
                    class _OTG:
                        OPERATION = "operation"
                        ALL = getattr(gran, "ALL", "all")
                    _otel.OpenTelemetryGranularity = _OTG  # type: ignore
            if not hasattr(gran, "ALL"):
                try:
                    setattr(gran, "ALL", "all")  # type: ignore
                except Exception:
                    pass
        except Exception:
            pass
except Exception:
    # Se il modulo non è disponibile o cambia struttura, ignora: i filtri ENV/log già riducono il rumore.
    pass
