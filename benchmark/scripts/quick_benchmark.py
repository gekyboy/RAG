#!/usr/bin/env python3
"""
Benchmark rapido con dataset ridotto per ottenere risultati completi velocemente
"""

import sys
import os
from pathlib import Path

# Aggiungi percorsi
sys.path.append(str(Path(__file__).parent.parent.parent / "rag_local"))
sys.path.append(str(Path(__file__).parent.parent))

from benchmark_runner import RAGBenchmark

def main():
    print("🚀 Avvio benchmark rapido con dataset ridotto...")

    # Percorsi per dataset ridotto (quick_test_questions.json)
    benchmark_dir = Path(__file__).parent.parent
    configs_path = benchmark_dir / "configs" / "quick_test_configs.yaml"
    test_data_path = benchmark_dir / "test_data" / "quick_test_questions.json"
    results_dir = benchmark_dir / "results"

    print(f"📁 Directory: {benchmark_dir}")
    print(f"⚙️  Config: {configs_path}")
    print(f"📝 Test data: {test_data_path}")

    # Inizializza benchmark
    benchmark = RAGBenchmark(str(configs_path), str(test_data_path), str(results_dir))

    # Lancia benchmark rapido su dataset ridotto (2-4 domande OVV)
    print("\n🏁 Avvio test rapido con 2 configurazioni e dataset ridotto (OVV)...")
    results = benchmark.run_full_benchmark(['fast_test', 'quality_test'], 1)

    # Salva risultati
    output_file = benchmark.save_results(results, "quick_benchmark_results.json")
    print(f"\n💾 Risultati salvati in: {output_file}")

    # Mostra riassunto
    benchmark.print_summary(results)

    return output_file

if __name__ == "__main__":
    try:
        output_file = main()
        print(f"\n✅ Benchmark completato! Analizza i risultati con:")
        print(f"python analyze_results.py {output_file}")
    except Exception as e:
        print(f"❌ Errore: {e}")
        import traceback
        traceback.print_exc()
