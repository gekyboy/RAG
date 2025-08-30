#!/usr/bin/env python3
"""
Benchmark automatico delle prestazioni generali RAG
Versione non interattiva per esecuzione diretta
"""

import sys
import os
import time
from pathlib import Path
from datetime import datetime

# Aggiungi percorsi
sys.path.append(str(Path(__file__).parent.parent.parent / "rag_local"))
sys.path.append(str(Path(__file__).parent.parent))

from benchmark_runner import RAGBenchmark

def main():
    print("🚀 BENCHMARK AUTOMATICO PRESTAZIONI GENERALI RAG")
    print("="*60)
    print("📊 Test automatico di tutte le configurazioni disponibili")
    print("⚙️  3 run per domanda per statistiche robuste")
    print("📝 10 domande sui documenti aziendali OVV")
    print("="*60)

    # Percorsi
    benchmark_dir = Path(__file__).parent.parent
    configs_path = benchmark_dir / "configs" / "benchmark_configs.yaml"
    test_data_path = benchmark_dir / "test_data" / "test_questions.json"
    results_dir = benchmark_dir / "results"

    # Verifica file necessari
    required_files = [configs_path, test_data_path]
    for file_path in required_files:
        if not file_path.exists():
            print(f"❌ File richiesto non trovato: {file_path}")
            return None

    # Configurazioni da testare (tutte quelle disponibili)
    configs_to_test = [
        'fast_no_rerank',
        'quality_full',
        'balanced',
        'fast_alternative_embedding',
        'quality_alternative_llm'
    ]

    print(f"\n🎯 Configurazioni ({len(configs_to_test)}): {', '.join(configs_to_test)}")
    print(f"📝 Domande: 10 sui documenti aziendali")
    print(f"🔄 Run per domanda: 3")

    # Stima tempo
    estimated_time = len(configs_to_test) * 10 * 3 * 8  # configs × domande × run × secondi medi
    print(f"⏱️  Tempo stimato: ~{estimated_time // 60} minuti")
    start_time = time.time()

    try:
        print("\n🏁 AVVIO BENCHMARK...")

        # Inizializza benchmark
        benchmark = RAGBenchmark(str(configs_path), str(test_data_path), str(results_dir))

        # Esegui benchmark
        results = benchmark.run_full_benchmark(configs_to_test, 3)

        if results and 'comparison' in results:
            print("\n📊 RISULTATI PRELIMINARI:")

            if 'overall_ranking' in results['comparison']:
                print("\n🏆 TOP 3 CLASSIFICA COMPLESSIVA:")
                for i, config in enumerate(results['comparison']['overall_ranking'][:3], 1):
                    print(f"{i}. {config['config']}: {config['overall_score']:.3f}")
            if 'speed_ranking' in results['comparison']:
                fastest = results['comparison']['speed_ranking'][0]
                print(f"🏃‍♂️ Più veloce: {fastest['config']} ({fastest['avg_time']:.2f}s)")
            if 'quality_ranking' in results['comparison']:
                best_quality = results['comparison']['quality_ranking'][0]
                print(f"🎯 Miglior qualità: {best_quality['config']} ({best_quality['quality_score']:.2f})")
        # Salva risultati
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"benchmark_auto_{timestamp}.json"
        saved_path = benchmark.save_results(results, output_file)

        total_time = time.time() - start_time

        print("\n" + "="*60)
        print("✅ BENCHMARK COMPLETATO!")
        print("="*60)
        print(f"⏱️  Tempo totale: {total_time:.1f} secondi")
        print(f"📁 File risultati: {saved_path}")
        print(f"📊 Configurazioni testate: {len(configs_to_test)}")
        print(f"❓ Domande totali elaborate: {len(configs_to_test) * 10}")
        print(f"🔄 Run totali eseguiti: {len(configs_to_test) * 10 * 3}")

        return results, saved_path

    except Exception as e:
        total_time = time.time() - start_time
        print(f"\n❌ ERRORE dopo {total_time:.1f} secondi: {e}")
        import traceback
        traceback.print_exc()
        return None, None

if __name__ == "__main__":
    results, saved_path = main()

    if results:
        print(f"\n🎯 ANALISI DETTAGLIATA:")
        print(f"python analyze_results.py {saved_path}")
        print(f"📈 Confronto con precedenti: Disponibile nei risultati")
    else:
        print("\n❌ Benchmark fallito - controllare logs sopra")
