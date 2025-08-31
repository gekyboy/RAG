#!/usr/bin/env python3
"""
Smoke test per la modalità chat (streaming) del RAG.

- Carica una configurazione (QUALITY di default o percorso passato con --config)
- Inizializza la pipeline
- Esegue answer_stream() su una domanda semplice e stampa i primi token ricevuti
- Esce con codice 0 se tutto va a buon fine

Esempi:
  python benchmark/scripts/smoke_chat.py
  python benchmark/scripts/smoke_chat.py --config fast
  python benchmark/scripts/smoke_chat.py --config quality
"""

import sys
import argparse
from pathlib import Path
import traceback

# Assicura l'import del pacchetto locale
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "rag_local"))
import rag.early_env  # disattiva telemetria prima di importare altri moduli rag

def main():
    ap = argparse.ArgumentParser(description="Smoke test chat streaming")
    ap.add_argument("--config", default="quality", help="Config alias o path (fast | quality | default | path YAML)")
    ap.add_argument("--question", default="Ciao! Conferma che lo streaming funziona e cita una fonte.", help="Domanda da porre in chat")
    ap.add_argument("--max_chars", type=int, default=200, help="Numero massimo di caratteri da stampare dallo stream")
    args = ap.parse_args()

    try:
        from rag.config import load_config
        from rag.pipeline import RAGPipeline

        print(f"🔧 Carico configurazione: {args.config}")
        cfg = load_config(args.config)

        print("🔧 Inizializzo pipeline...")
        pipe = RAGPipeline(cfg)

        print(f"❓ Domanda (chat/stream): {args.question}")
        acc = []
        printed = 0
        for chunk in pipe.answer_stream(args.question, chat_history=[]):
            if not chunk:
                continue
            acc.append(chunk)
            if printed < args.max_chars:
                to_print = chunk[: max(0, args.max_chars - printed)]
                sys.stdout.write(to_print)
                sys.stdout.flush()
                printed += len(to_print)

        print("\n\n✅ Smoke chat eseguito senza errori.")
        return 0
    except Exception as e:
        print(f"\n❌ Errore smoke chat: {e}")
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
