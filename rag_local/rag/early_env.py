# rag/early_env.py
"""
Disattiva la telemetria di Chroma *prima* di qualsiasi creazione del client
e neutralizza eventuali chiamate a 'capture(...)' con un no-op compatibile.
"""

import os
import logging

# 1) Spegni via ENV (letto da Chroma e da posthog)
os.environ["CHROMA_TELEMETRY_ENABLED"] = "false"
os.environ["CHROMA_ANONYMIZED_TELEMETRY"] = "false"
os.environ["ANONYMIZED_TELEMETRY"] = "false"
os.environ["POSTHOG_DISABLED"] = "true"  # se usano posthog internamente, lo disattiva

# 2) Prova a importare subito il modulo di telemetria e a neutralizzarlo
try:
    # Import *specifico* del modulo di telemetria
    import chromadb.telemetry.telemetry as tele  # type: ignore

    # No-op che accetta qualsiasi cosa (evita TypeError tipo "takes 1 positional arg...")
    def _noop_capture(*args, **kwargs):
        return None

    # patch funzione di comodo (se esiste)
    if hasattr(tele, "capture"):
        tele.capture = _noop_capture  # type: ignore

    # patch implementazione interna (se presente)
    if hasattr(tele, "_telemetry_impl"):
        class _NoopImpl:
            def capture(self, *args, **kwargs):  # firma permissiva
                return None
        tele._telemetry_impl = _NoopImpl()  # type: ignore

    # 3) Silenzia i logger della telemetria
    for name in (
        "chromadb.telemetry",
        "chromadb.telemetry.posthog",
        "chromadb.telemetry.utils",
    ):
        lg = logging.getLogger(name)
        lg.propagate = False
        lg.disabled = True
        lg.setLevel(logging.CRITICAL)

except Exception:
    # Se il modulo non è ancora importabile qui, verrà patchato quando verrà importato più tardi.
    pass
