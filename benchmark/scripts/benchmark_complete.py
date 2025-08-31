#!/usr/bin/env python3
"""
Benchmark completo delle prestazioni generali RAG
Testa le 2 configurazioni supportate (fast_no_rerank, quality_full) con statistiche robuste (3 run per domanda)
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
    print("🚀 BENCHMARK COMPLETO PRESTAZIONI GENERALI RAG")
    print("=" * 60)

    # Percorsi
    benchmark_dir = Path(__file__).parent.parent
    configs_path = benchmark_dir / "configs" / "benchmark_configs.yaml"
    test_data_path = benchmark_dir / "test_data" / "test_questions.json"
    results_dir = benchmark_dir / "results"

    print(f"📁 Directory: {benchmark_dir}")
    print(f"⚙️  Configs: {configs_path}")
    print(f"📝 Test data: {test_data_path}")
    print(f"📊 Results: {results_dir}")

    # Verifica file
    if not configs_path.exists():
        print(f"❌ File configurazioni non trovato: {configs_path}")
        return

    if not test_data_path.exists():
        print(f"❌ File test data non trovato: {test_data_path}")
        return

    print("\n📋 DETTAGLI BENCHMARK:")
    print("- Configurazioni: fast_no_rerank, quality_full")
    print("- Domande: 10 sui documenti aziendali OVV")
    print("- Run per domanda: 3 (per statistiche robuste)")
    print("- Metriche: Velocità + Qualità")
    print("- Dataset: Documenti reali aziendali")

    # Lista delle configurazioni da testare
    configs_to_test = [
        "fast_no_rerank",
        "quality_full",
    ]

    print(f"\n🎯 Configurazioni da testare ({len(configs_to_test)}):")
    for i, config in enumerate(configs_to_test, 1):
        print(f"  {i}. {config}")

    # Stima tempo
    estimated_time_per_config = 10 * 3 * 8  # 10 domande × 3 run × ~8 secondi
    total_estimated_time = estimated_time_per_config * len(configs_to_test)
    print(f"\n⏱️  Tempo stimato: ~{total_estimated_time // 60} minuti")

    # Chiedi conferma
    response = input("\n▶️  Vuoi procedere con il benchmark completo? (y/N): ").lower().strip()
    if response not in ["y", "yes", "s", "si"]:
        print("❌ Benchmark annullato dall'utente")
        return

    print("\n🏁 AVVIO BENCHMARK COMPLETO...")
    start_time = time.time()

    try:
        # Inizializza benchmark
        benchmark = RAGBenchmark(str(configs_path), str(test_data_path), str(results_dir))

        # Esegui benchmark completo
        results = benchmark.run_full_benchmark(configs_to_test, 3)

        # Salva risultati
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"benchmark_complete_{timestamp}.json"
        saved_path = benchmark.save_results(results, output_file)

        # Calcola tempo totale
        total_time = time.time() - start_time

        # Mostra riassunto rapido
        print("\n" + "=" * 60)
        print("📊 RIASSUNTO RAPIDO RISULTATI")
        print("=" * 60)

        if results and "comparison" in results:
            comp = results["comparison"]
            if "overall_ranking" in comp:
                print("\n🏆 CLASSIFICA COMPLESSIVA:")
                for i, cfg in enumerate(comp["overall_ranking"][: len(configs_to_test)], 1):
                    print(f"{i:2d}. {cfg['config']:<20} score={cfg['overall_score']:.3f}")
            if "speed_ranking" in comp and comp["speed_ranking"]:
                fastest = comp["speed_ranking"][0]
                print(f"\n🏃‍♂️ Più veloce: {fastest['config']} (avg={fastest['avg_time']:.2f}s)")
            if "quality_ranking" in comp and comp["quality_ranking"]:
                bestq = comp["quality_ranking"][0]
                print(f"🎯 Miglior qualità: {bestq['config']} (score={bestq['quality_score']:.3f})")

        # Successo
        print("\n" + "=" * 60)
        print("✅ BENCHMARK COMPLETATO CON SUCCESSO!")
        print("=" * 60)
        print(f"📁 Risultati salvati in: {saved_path}")
        print(f"⏱️  Tempo totale: {total_time:.1f} secondi")
        print(f"📊 Configurazioni testate: {len(configs_to_test)}")
        print(f"❓ Domande totali: {len(configs_to_test) * 10}")
        print(f"🔄 Run totali: {len(configs_to_test) * 10 * 3}")

        print("\n🎯 PROSSIMI PASSI:")
        print(f"  1. python analyze_results.py ../results/{output_file}")
        print("  2. Confronta con risultati precedenti se disponibili")

        return results

    except Exception as e:
        print(f"\n❌ ERRORE durante il benchmark: {e}")
        import traceback

        traceback.print_exc()
        return None


if __name__ == "__main__":
    results = main()
