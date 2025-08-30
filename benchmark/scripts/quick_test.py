#!/usr/bin/env python3
"""
Test rapido del sistema RAG per verificare che funzioni
"""

import sys
import os

# Aggiungi percorso del progetto
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'rag_local'))

try:
    print("📍 Debug: Import delle librerie...")
    from rag.config import load_config
    from rag.pipeline import RAGPipeline
    print("✅ Import completati")

    print("🔧 Caricamento configurazione...")
    cfg = load_config('config.fast.yaml')
    print("✅ Configurazione caricata")

    print("🔧 Inizializzazione pipeline...")
    pipe = RAGPipeline(cfg)
    print("✅ Pipeline inizializzata")

    print("❓ Test domanda...")
    question = "Qual è la capitale dell'Italia?"
    print(f"Domanda: {question}")

    print("🔍 Eseguendo ricerca...")
    result = pipe.answer(question)
    print("✅ Ricerca completata")

    print("📝 Elaborando risposta...")
    print("✅ Risposta ricevuta!")
    print("\n=== RISPOSTA ===")
    print(result.get('answer', 'Nessuna risposta'))

    print("\n=== STATISTICHE ===")
    contexts = result.get('contexts', [])
    print(f"Contesti recuperati: {len(contexts)}")
    if contexts:
        print(f"Primo contesto score: {contexts[0].get('score_rerank', 'N/A')}")

except Exception as e:
    print(f"❌ Errore: {e}")
    import traceback
    traceback.print_exc()
