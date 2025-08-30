#!/usr/bin/env python3
"""
Test diretto semplice per verificare il RAG con documenti aziendali
"""

import sys
import os
from pathlib import Path

# Aggiungi percorso
sys.path.append(str(Path(__file__).parent.parent.parent / "rag_local"))

try:
    from rag.config import load_config
    from rag.pipeline import RAGPipeline

    print("🔧 Caricamento configurazione...")
    cfg = load_config('config.fast.yaml')

    print("🔧 Inizializzazione pipeline...")
    pipe = RAGPipeline(cfg)

    print("❓ Test domanda specifica sui documenti aziendali...")

    # Domanda sulla raccolta differenziata dei rifiuti
    question = "Quali sono i colori utilizzati per la raccolta differenziata dei rifiuti in azienda secondo le istruzioni IL-06_01?"

    print(f"Domanda: {question}")

    print("🔍 Eseguendo ricerca nei documenti aziendali...")
    result = pipe.answer(question)

    print("✅ Ricerca completata!")

    print("\n" + "="*80)
    print("📋 RISULTATI TEST")
    print("="*80)

    print("
❓ DOMANDA:"    print(f"{question}")

    print("
💬 RISPOSTA DEL SISTEMA:"    print(f"{result.get('answer', 'Nessuna risposta')}")

    print("
📊 STATISTICHE:"    contexts = result.get('contexts', [])
    print(f"- Contesti recuperati: {len(contexts)}")
    if contexts:
        print(f"- Primo contesto score: {contexts[0].get('score_rerank', 'N/A')}")
        print(f"- Documento di riferimento: {contexts[0].get('metadata', {}).get('title', 'N/A')}")

    print("
🎯 VALUTAZIONE QUALITÀ:"    # Verifica se la risposta contiene informazioni sui colori
    answer_lower = result.get('answer', '').lower()
    colors_found = []
    expected_colors = ['blu', 'marrone', 'giallo', 'verde', 'rosa', 'arancione', 'bianco', 'viola', 'lilla', 'celeste']

    for color in expected_colors:
        if color in answer_lower:
            colors_found.append(color)

    print(f"- Colori menzionati nella risposta: {len(colors_found)}/{len(expected_colors)}")
    if colors_found:
        print(f"- Colori trovati: {', '.join(colors_found)}")

    quality_score = len(colors_found) / len(expected_colors)
    print(".2%")

    print("\n" + "="*80)

except Exception as e:
    print(f"❌ Errore: {e}")
    import traceback
    traceback.print_exc()
