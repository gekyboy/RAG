#!/usr/bin/env python3
"""
Verifica automatica della presenza di log di telemetria Chroma ("Failed to send telemetry event ...")
sia all'inizializzazione della pipeline sia in una breve generazione.

Implementazione robusta:
- Esegue la pipeline in un sottoprocesso Python separato che importa rag.early_env come PRIMO import.
- Cattura stdout/stderr del sottoprocesso (dove dovrebbero già essere filtrati da early_env).
- Scrive l'output grezzo su benchmark/results/telemetry_check.txt e segnala esito.

Exit code: 0 se NON trova i pattern di telemetria, 1 altrimenti.
"""

import sys
from pathlib import Path
import subprocess
import re
import textwrap
import traceback

ROOT = Path(__file__).parent.parent.parent.resolve()
OUT = ROOT / "benchmark" / "results" / "telemetry_check.txt"

CHILD_SNIPPET = textwrap.dedent(
    """
    import sys
    from pathlib import Path
    ROOT = Path(__file__).parent  # inutile qui, ma coerente
    import os
    sys.path.insert(0, str(Path(__file__).parent.parent.parent / "rag_local"))
    import rag.early_env  # deve essere PRIMA di qualsiasi import rag/chroma

    from rag.config import load_config
    from rag.pipeline import RAGPipeline

    cfg = load_config("quality")
    pipe = RAGPipeline(cfg)
    res = pipe.answer("Test rapido: conferma che non stampi log di telemetria.")
    print("[CHILD] DONE")
    """
)

def main() -> int:
    try:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        # Esegui il child come processo indipendente
        proc = subprocess.Popen(
            [sys.executable, "-c", CHILD_SNIPPET],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(ROOT),
            text=True,
        )
        out, err = proc.communicate(timeout=180)
        captured = (out or "") + "\n" + (err or "")
        OUT.write_text(captured, encoding="utf-8")

        # Cerca pattern rumorosi nel flusso del sottoprocesso
        noise_patterns = [
            r"Failed to send telemetry event",
            r"ClientStartEvent",
            r"ClientCreateCollectionEvent",
            r"CollectionQueryEvent",
        ]
        found = any(re.search(p, captured, re.IGNORECASE) for p in noise_patterns)

        print(f"[CHECK] Output scritto in: {OUT}")
        print(f"[CHECK] Telemetry noise present: {found}")
        return 1 if found else 0

    except Exception as e:
        OUT.write_text(f"Errore durante il check: {e}\n{traceback.format_exc()}", encoding="utf-8")
        print(f"[CHECK] Errore durante il check. Dettagli in: {OUT}")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
