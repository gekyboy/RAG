#!/usr/bin/env python3
"""
Benchmark completo delle ottimizzazioni RAG
Confronto prestazioni tra le due configurazioni supportate:
- config.fast
- config.quality
"""

import sys
import os
import time
import json
import psutil
import tracemalloc
from pathlib import Path
from typing import Dict, Any
import numpy as np
from datetime import datetime

# Aggiungi il percorso del progetto (rag_local) e degli script benchmark
sys.path.append(str(Path(__file__).parent.parent.parent / "rag_local"))

def get_memory_usage() -> float:
    """Restituisce uso memoria corrente in MB"""
    process = psutil.Process(os.getpid())
    return process.memory_info().rss / 1024 / 1024


def benchmark_configuration(config_name: str, num_queries: int = 5) -> Dict[str, Any]:
    """Benchmark di una singola configurazione utilizzando la pipeline RAG"""
    print(f"\n🔬 TEST CONFIGURAZIONE: {config_name}")
    print("=" * 60)

    # Query di test rappresentative (placeholder generici)
    test_queries = [
        "Qual è la capitale dell'Italia?",
        "Spiega cos'è il machine learning",
        "Come funziona un sistema RAG?",
        "Quali sono i principali algoritmi di machine learning?",
        "Come si ottimizza un modello di deep learning?"
    ]

    results: Dict[str, Any] = {
        "config_name": config_name,
        "timestamp": datetime.now().isoformat(),
        "queries_tested": min(num_queries, len(test_queries)),
        "query_results": [],
        "summary": {}
    }

    try:
        # Import e inizializzazione pipeline
        from rag.config import load_config
        from rag.pipeline import RAGPipeline

        # Carica configurazione
        config_path = f"rag_local/{config_name}.yaml"
        if not Path(config_path).exists():
            # fallback alternativo (es. "quality" -> "config.quality.yaml")
            config_path = f"rag_local/config.{config_name.replace('config.', '')}.yaml"

        print(f"📂 Caricamento configurazione: {config_path}")
        cfg = load_config(config_path)

        # Misura memoria iniziale e avvia tracemalloc
        initial_memory = get_memory_usage()
        tracemalloc.start()

        # Inizializza pipeline
        init_start = time.time()
        pipe = RAGPipeline(cfg)
        init_time = time.time() - init_start
        init_memory = get_memory_usage()
        init_mem_increase = init_memory - initial_memory

        print(f"  🔧 Tempo inizializzazione: {init_time:.1f}s | ΔMem: {init_mem_increase:.1f} MB")

        # Test query
        query_times = []
        memory_peaks = []

        for i, query in enumerate(test_queries[:num_queries]):
            print(f"  🔍 Query {i+1}/{num_queries}: {query[:60]}...")

            pre_query_memory = get_memory_usage()
            query_start = time.time()
            try:
                result = pipe.answer(query)
                query_time = time.time() - query_start

                post_query_memory = get_memory_usage()
                memory_increase = post_query_memory - pre_query_memory

                query_times.append(query_time)
                memory_peaks.append(memory_increase)

                print(f"    ⏱️  Tempo: {query_time:.3f}s | ΔMem: {memory_increase:.1f} MB")

                results["query_results"].append({
                    "query_id": i + 1,
                    "query": query,
                    "response_time": query_time,
                    "memory_increase": memory_increase,
                    "answer_length": len(result.get("answer", "")),
                    "contexts_used": len(result.get("contexts", [])),
                    "success": True
                })
            except Exception as e:
                query_time = time.time() - query_start
                print(f"    ❌ Errore: {e}")

                results["query_results"].append({
                    "query_id": i + 1,
                    "query": query,
                    "response_time": query_time,
                    "error": str(e),
                    "success": False
                })

        # Calcola statistiche finali
        final_memory = get_memory_usage()
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        successful = [q for q in results["query_results"] if q.get("success")]
        successful_times = [q["response_time"] for q in successful]
        successful_mems = [q.get("memory_increase", 0.0) for q in successful]

        results["summary"] = {
            "initialization_time": init_time,
            "initial_memory": initial_memory,
            "init_memory_increase": init_mem_increase,
            "avg_response_time": float(np.mean(successful_times)) if successful_times else 0.0,
            "median_response_time": float(np.median(successful_times)) if successful_times else 0.0,
            "min_response_time": float(min(successful_times)) if successful_times else 0.0,
            "max_response_time": float(max(successful_times)) if successful_times else 0.0,
            "std_response_time": float(np.std(successful_times)) if successful_times else 0.0,
            "avg_memory_increase": float(np.mean(successful_mems)) if successful_mems else 0.0,
            "peak_memory_usage": final_memory,
            "total_memory_increase": final_memory - initial_memory,
            "tracemalloc_current": current / 1024 / 1024,  # MB
            "tracemalloc_peak": peak / 1024 / 1024,        # MB
            "successful_queries": len(successful),
            "failed_queries": len(results["query_results"]) - len(successful),
        }

        # Test ottimizzazioni memoria
        print("  🔧 Ottimizzazione memoria (optimize_memory)...")
        mem_stats = pipe.get_memory_stats()
        results["memory_stats"] = mem_stats

        pipe.optimize_memory()
        optimized_memory = get_memory_usage()
        memory_saved = final_memory - optimized_memory
        results["memory_optimization"] = {
            "memory_before_optimization": final_memory,
            "memory_after_optimization": optimized_memory,
            "memory_saved": memory_saved,
            "optimization_efficiency": (memory_saved / final_memory) if final_memory > 0 else 0.0
        }
        print(f"  💾 Memoria: prima={final_memory:.1f}MB, dopo={optimized_memory:.1f}MB, salvata={memory_saved:.1f}MB")

    except Exception as e:
        print(f"❌ Errore benchmark {config_name}: {e}")
        results["error"] = str(e)

    return results


def compare_configurations(results: Dict[str, Any]) -> Dict[str, Any]:
    """Confronta i risultati delle diverse configurazioni (ranking per velocità)"""
    comparison: Dict[str, Any] = {
        "ranking": [],
        "best_overall": None,
        "improvements": {}
    }

    if len(results) < 1:
        return comparison

    # Ranking basato su velocità (tempo medio) e success rate
    speed_ranking = []
    for config_name, result in results.items():
        if "summary" in result and "avg_response_time" in result["summary"]:
            queries_tested = result.get("queries_tested", len(result.get("query_results", [])))
            successful = result["summary"].get("successful_queries", 0)
            success_rate = successful / queries_tested if queries_tested > 0 else 0.0

            speed_ranking.append({
                "config": config_name,
                "avg_time": result["summary"]["avg_response_time"],
                "success_rate": success_rate
            })

    speed_ranking.sort(key=lambda x: (x["avg_time"], -x["success_rate"]))
    comparison["ranking"] = speed_ranking

    if speed_ranking:
        comparison["best_overall"] = speed_ranking[0]["config"]

    return comparison


def generate_report(results: Dict[str, Any], comparison: Dict[str, Any]) -> str:
    """Genera un report dettagliato dei risultati"""
    lines = []
    lines.append("🚀 REPORT BENCHMARK OTTIMIZZAZIONI RAG")
    lines.append("=" * 60)
    lines.append(f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")

    # Risultati individuali
    lines.append("📊 RISULTATI PER CONFIGURAZIONE:")
    lines.append("-" * 60)

    for config_name, result in results.items():
        lines.append(f"\n🔧 {config_name.upper()}:")
        if "summary" in result:
            s = result["summary"]
            queries_tested = result.get("queries_tested", len(result.get("query_results", [])))

            lines.append(f"  ⏱️  Init: {s['initialization_time']:.1f}s | ΔMem init: {s['init_memory_increase']:.1f}MB")
            lines.append(f"  ⏱️  Avg: {s['avg_response_time']:.3f}s | Med: {s['median_response_time']:.3f}s | Std: {s['std_response_time']:.3f}s")
            lines.append(f"  ⏱️  Min: {s['min_response_time']:.3f}s | Max: {s['max_response_time']:.3f}s")
            lines.append(f"  💾 Avg ΔMem: {s['avg_memory_increase']:.1f}MB | Peak mem: {s['peak_memory_usage']:.1f}MB")
            lines.append(f"  🔎 Tracemalloc peak: {s['tracemalloc_peak']:.1f}MB")
            lines.append(f"  ✅ Query riuscite: {s['successful_queries']}/{queries_tested}")

            if "memory_optimization" in result:
                opt = result["memory_optimization"]
                lines.append(f"  💾 Ottimizzazione: prima {opt['memory_before_optimization']:.1f}MB → "
                             f"dopo {opt['memory_after_optimization']:.1f}MB "
                             f"(salvata {opt['memory_saved']:.1f}MB, efficienza {opt['optimization_efficiency']:.1%})")
        else:
            lines.append("  ❌ Errore nel benchmark")

    # Confronto
    if comparison.get("ranking"):
        lines.append("\n🏆 CLASSIFICA PRESTAZIONI:")
        lines.append("-" * 60)
        for i, rank in enumerate(comparison["ranking"], 1):
            lines.append(f"  {i:2d}. {rank['config']:<16} avg={rank['avg_time']:.3f}s | success={rank['success_rate']:.0%}")

    # Raccomandazioni
    lines.append("\n💡 RACCOMANDAZIONI:")
    lines.append("-" * 60)
    if comparison.get("best_overall"):
        lines.append(f"✅ Configurazione raccomandata (velocità): {comparison['best_overall']}")
    lines.append("✅ Usa optimize_memory() periodicamente per mantenere prestazioni")
    lines.append("✅ Monitora cache stats per ottimizzare dimensioni")
    lines.append("✅ In produzione, calibra concurrency e timeout in base al carico")

    return "\n".join(lines)


def save_results(results: Dict[str, Any], comparison: Dict[str, Any], report: str) -> None:
    """Salva risultati su file nella directory corrente"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    output_data = {
        "benchmark_results": results,
        "comparison": comparison,
        "timestamp": timestamp
    }

    with open(f"benchmark_results_{timestamp}.json", "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    with open(f"benchmark_report_{timestamp}.txt", "w", encoding="utf-8") as f:
        f.write(report)

    print(f"\n💾 Risultati salvati:")
    print(f"  📄 Report: benchmark_report_{timestamp}.txt")
    print(f"  📊 Dati:   benchmark_results_{timestamp}.json")


def main():
    """Esegue benchmark completo per config.fast e config.quality"""
    print("🚀 BENCHMARK COMPLETO OTTIMIZZAZIONI RAG")
    print("=" * 60)

    # Configurazioni da testare
    configurations = [
        "config.fast",
        "config.quality"
    ]

    # Verifica esistenza file di configurazione
    available_configs = []
    for config in configurations:
        config_path = f"rag_local/{config}.yaml"
        if not Path(config_path).exists():
            config_path = f"rag_local/config.{config.replace('config.', '')}.yaml"
        if Path(config_path).exists():
            available_configs.append(config)
        else:
            print(f"⚠️ Configurazione non trovata: {config_path}")

    if not available_configs:
        print("❌ Nessuna configurazione trovata!")
        return

    print(f"📋 Configurazioni da testare: {available_configs}")

    # Esegui benchmark per ogni configurazione
    results: Dict[str, Any] = {}
    for config in available_configs:
        try:
            result = benchmark_configuration(config, num_queries=3)  # 3 query per rapidità
            results[config] = result
        except Exception as e:
            print(f"❌ Errore benchmark {config}: {e}")
            results[config] = {"error": str(e)}

    # Confronta risultati e genera report
    comparison = compare_configurations(results)
    report = generate_report(results, comparison)

    # Salva risultati
    save_results(results, comparison, report)

    # Stampa report finale
    print("\n" + report)


if __name__ == "__main__":
    main()
