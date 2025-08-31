#!/usr/bin/env python3
"""
Esempio di utilizzo del sistema di benchmark RAG
"""

import sys
from pathlib import Path

# Aggiungi percorso del progetto
sys.path.append(str(Path(__file__).parent.parent.parent / "rag_local"))

from benchmark_runner import RAGBenchmark

def main():
    """Esempio di esecuzione benchmark"""

    print("🚀 ESEMPIO UTILIZZO SISTEMA BENCHMARK RAG")
    print("="*50)

    # Percorsi
    benchmark_dir = Path(__file__).parent.parent
    configs_path = benchmark_dir / "configs" / "benchmark_configs.yaml"
    test_data_path = benchmark_dir / "test_data" / "test_questions.json"
    results_dir = benchmark_dir / "results"

    print(f"📁 Directory benchmark: {benchmark_dir}")
    print(f"⚙️  Configurazioni: {configs_path}")
    print(f"📝 Domande test: {test_data_path}")
    print(f"📊 Risultati: {results_dir}")

    # Inizializza benchmark
    print("\n🔧 Inizializzazione benchmark...")
    benchmark = RAGBenchmark(configs_path, test_data_path, results_dir)

    # Test solo alcune configurazioni per l'esempio
    configs_to_test = ["fast_no_rerank", "quality_full"]

    print(f"\n🎯 Configurazioni da testare: {configs_to_test}")

    # Nota: Questo è solo un esempio, non esegue realmente il benchmark
    # per evitare di richiedere troppo tempo
    print("\n⚠️  NOTA: Questo è solo un esempio!")
    print("   Per eseguire il benchmark completo usa:")
    print("   python benchmark_runner.py --configs fast_no_rerank quality_full")

    # Mostra struttura risultati attesa
    print("\n📋 Struttura risultati attesa:")
    expected_results = {
        'benchmark_info': {
            'timestamp': '2024-12-01T14:30:22',
            'configs_tested': configs_to_test,
            'num_questions': 10,
            'speed_runs_per_question': 3
        },
        'speed_results': {
            'fast_no_rerank': {
                'config_name': 'fast_no_rerank',
                'avg_response_time': 2.5,
                'median_response_time': 2.3,
                'std_response_time': 0.4,
                'questions_tested': 10
            },
            'quality_full': {
                'config_name': 'quality_full',
                'avg_response_time': 8.2,
                'median_response_time': 7.9,
                'std_response_time': 1.1,
                'questions_tested': 10
            }
        },
        'quality_results': {
            'fast_no_rerank': {
                'config_name': 'fast_no_rerank',
                'avg_quality_score': 0.75,
                'avg_response_time': 2.5,
                'questions_tested': 10
            },
            'quality_full': {
                'config_name': 'quality_full',
                'avg_quality_score': 0.92,
                'avg_response_time': 8.2,
                'questions_tested': 10
            }
        }
    }

    print("\n🏃‍♂️ Risultati velocità attesi:")
    for config, data in expected_results['speed_results'].items():
        print(f"- {config}: avg={{data['avg_response_time']:.2f}}s, med={{data['median_response_time']:.2f}}s, std={{data['std_response_time']:.2f}}s")
    print("\n🎯 Risultati qualità attesi:")
    for config, data in expected_results['quality_results'].items():
        print(f"- {config}: quality={{data['avg_quality_score']:.2f}}, time={{data['avg_response_time']:.2f}}s")
    print("\n💡 Interpretazione:")
    print("- fast_no_rerank: Più veloce ma qualità leggermente inferiore")
    print("- quality_full: Più lento ma qualità superiore")
    print("- Scelta dipende dalle esigenze specifiche dell'applicazione")

    # Comandi per eseguire realmente il benchmark
    print("\n" + "="*50)
    print("🚀 COMANDI PER ESEGUIRE IL BENCHMARK:")
    print("="*50)
    print("# Test completo tutte le configurazioni")
    print("python scripts/benchmark_runner.py")
    print()
    print("# Test solo velocità (più veloce)")
    print("python scripts/benchmark_runner.py --skip-quality")
    print()
    print("# Test configurazioni specifiche")
    print("python scripts/benchmark_runner.py --configs fast_no_rerank quality_full")
    print()
    print("# Analizza risultati")
    print("python scripts/analyze_results.py results/benchmark_results.json")
    print()
    print("# Test del sistema")
    print("python scripts/test_benchmark.py")

if __name__ == "__main__":
    main()
