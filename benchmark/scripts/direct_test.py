#!/usr/bin/env python3
"""
Test diretto semplice per verificare end-to-end il RAG con la config QUALITY.
Esegue:
  - Caricamento config QUALITY
  - Inizializzazione pipeline
  - Una query sui documenti OVV
Stampa una sintesi di risposta e contesti.
"""

import sys
from pathlib import Path
import traceback

# Aggiungi percorso al pacchetto rag_local
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "rag_local"))
import rag.early_env  # disattiva telemetria prima di importare altri moduli rag

def main():
    try:
        print("🔧 Caricamento configurazione QUALITY...")
        from rag.config import load_config
        cfg = load_config("quality")

        print("🔧 Inizializzazione pipeline...")
        from rag.pipeline import RAGPipeline
        pipe = RAGPipeline(cfg)

        question = "Qual è lo scopo della procedura PS-08_08?"
        print(f"❓ Domanda: {question}")

        print("🔍 Eseguo answer() ...")
        result = pipe.answer(question)

        answer = result.get("answer", "").strip()
        contexts = result.get("contexts", []) or []

        print("\n" + "=" * 80)
        print("📋 RISULTATI TEST")
        print("=" * 80)
        print("❓ DOMANDA:")
        print(question)
        print("\n💬 RISPOSTA DEL SISTEMA:")
        print(answer if answer else "(nessuna risposta)")
        print("\n📊 STATISTICHE:")
        print(f"- Contesti recuperati: {len(contexts)}")
        if contexts:
            first = contexts[0]
            print(f"- Primo contesto: score_rerank={first.get('score_rerank', 'N/A')} | doc={first.get('metadata', {}).get('title', 'N/A')}")

        print("\n✅ Test completato.")
        print("=" * 80)
        return 0
    except Exception as e:
        print("❌ Errore durante il test:", e)
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
