#!/usr/bin/env python3
"""
Smoke test a due turni per verificare che la seconda domanda non riutilizzi la risposta precedente.

- Carica una configurazione (QUALITY di default o alias passato con --config)
- Inizializza la pipeline
- Esegue due domande in sequenza in modalità streaming con history
- Stampa i primi caratteri di ciascuna risposta e verifica se sono diverse
- Exit code: 0 se OK, 1 se le risposte risultano identiche (sospetto cache errata)
"""

import sys
import argparse
from pathlib import Path
import traceback

# Assicura import del pacchetto locale e disattiva telemetria prima di altri import
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "rag_local"))
import rag.early_env  # noqa: F401


def run_two_turns(cfg_alias: str, q1: str, q2: str, max_chars: int = 300) -> int:
    from rag.config import load_config
    from rag.pipeline import RAGPipeline

    print(f"🔧 Config: {cfg_alias}")
    cfg = load_config(cfg_alias)

    print("🔧 Inizializzo pipeline...")
    pipe = RAGPipeline(cfg)

    history = []
    print(f"❓ Q1: {q1}")
    r1_acc = []
    for chunk in pipe.answer_stream(q1, chat_history=history):
        r1_acc.append(chunk)
    r1 = "".join(r1_acc).strip()
    history.append({"role": "user", "content": q1})
    history.append({"role": "assistant", "content": r1})

    print(f"\n❓ Q2: {q2}")
    r2_acc = []
    for chunk in pipe.answer_stream(q2, chat_history=history):
        r2_acc.append(chunk)
    r2 = "".join(r2_acc).strip()

    print("\n--- RIEPILOGO ---")
    print("A1:", (r1[:max_chars] + ("..." if len(r1) > max_chars else "")))
    print("\nA2:", (r2[:max_chars] + ("..." if len(r2) > max_chars else "")))
    print("\nLunghezze:", len(r1), len(r2))

    # Semplice controllo: risposte non devono essere identiche
    if r1 and r2 and r1 != r2:
        print("\n✅ Test OK: la seconda risposta è diversa dalla prima.")
        return 0
    else:
        print("\n❌ Test FALLITO: la seconda risposta coincide con la prima (sospetto caching errato).")
        return 1


def main():
    ap = argparse.ArgumentParser(description="Smoke test a due turni (chat)")
    ap.add_argument("--config", default="quality", help="Config alias o path (fast | quality | default | path YAML)")
    ap.add_argument("--q1", default="Cosa devono fare i fornitori?", help="Prima domanda")
    ap.add_argument("--q2", default="Cosa prevede la gestione dei rifiuti?", help="Seconda domanda")
    ap.add_argument("--max_chars", type=int, default=300, help="Num. massimo di caratteri da stampare per risposta")
    args = ap.parse_args()

    try:
        code = run_two_turns(args.config, args.q1, args.q2, args.max_chars)
        return code
    except Exception as e:
        print(f"\n❌ Errore smoke due turni: {e}")
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
