#!/usr/bin/env python3
"""
Test singolo con una domanda specifica sui documenti aziendali
"""

import sys
import os
from pathlib import Path

# Aggiungi percorsi
sys.path.append(str(Path(__file__).parent.parent.parent / "rag_local"))
sys.path.append(str(Path(__file__).parent.parent))

from benchmark_runner import RAGBenchmark

def main():
    print("🧪 Test singolo con domanda specifica sui documenti aziendali")

    # Percorsi
    benchmark_dir = Path(__file__).parent.parent
    configs_path = benchmark_dir / "configs" / "quick_test_configs.yaml"
    test_data_path = benchmark_dir / "test_data" / "test_questions.json"
    results_dir = benchmark_dir / "results"

    # Carica solo la prima domanda
    import json
    with open(test_data_path) as f:
        data = json.load(f)

    # Prendi solo la prima domanda sui rifiuti
    single_question_data = [data['questions'][0]]  # Domanda sui colori raccolta differenziata

    # Crea dataset ridotto
    single_test_data = {
        'test_set': 'single_test_ovv',
        'description': 'Test singolo domanda documenti aziendali',
        'questions': single_question_data
    }

    # Salva file temporaneo
    temp_file = results_dir / "temp_single_question.json"
    with open(temp_file, 'w', encoding='utf-8') as f:
        json.dump(single_test_data, f, ensure_ascii=False, indent=2)

    print(f"📝 Domanda di test: {single_question_data[0]['question'][:100]}...")

    # Inizializza benchmark con dataset ridotto
    benchmark = RAGBenchmark(str(configs_path), str(temp_file), str(results_dir))

    print("\n🚀 Test con configurazione fast_test...")
    results = benchmark.run_full_benchmark(['fast_test'], 1)

    print("
✅ Test completato!"    print(f"📊 Punteggio qualità: {results['quality_results']['fast_test']['avg_quality_score']:.2f}")
    print(f"⏱️  Tempo risposta: {results['quality_results']['fast_test']['avg_response_time']:.2f}s")

    # Mostra la risposta
    detailed_results = results['quality_results']['fast_test']['detailed_results']
    if detailed_results:
        answer = detailed_results[0]['answer']
        print(f"\n💬 Risposta del sistema:")
        print(f"{answer[:300]}{'...' if len(answer) > 300 else ''}")

    # Pulisci file temporaneo
    temp_file.unlink()

    return results

if __name__ == "__main__":
    try:
        results = main()
    except Exception as e:
        print(f"❌ Errore: {e}")
        import traceback
        traceback.print_exc()
