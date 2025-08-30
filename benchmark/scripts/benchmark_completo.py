#!/usr/bin/env python3
"""
Benchmark completo delle ottimizzazioni RAG
Confronto prestazioni tra configurazioni
"""

import sys
import os
import time
import json
import psutil
import tracemalloc
from pathlib import Path
from typing import Dict, List, Any
import numpy as np
from datetime import datetime

# Aggiungi il percorso del progetto
sys.path.append(str(Path(__file__).parent.parent.parent / "rag_local"))

def get_memory_usage():
    """Restituisce uso memoria corrente in MB"""
    process = psutil.Process(os.getpid())
    return process.memory_info().rss / 1024 / 1024

def benchmark_configuration(config_name: str, num_queries: int = 5) -> Dict[str, Any]:
    """Benchmark di una singola configurazione"""
    print(f"\n🔬 TEST CONFIGURAZIONE: {config_name}")
    print("=" * 50)

    # Query di test rappresentative
    test_queries = [
        "Qual è la capitale dell'Italia?",
        "Spiega cos'è il machine learning",
        "Come funziona un sistema RAG?",
        "Quali sono i principali algoritmi di machine learning?",
        "Come si ottimizza un modello di deep learning?"
    ]

    results = {
        "config_name": config_name,
        "timestamp": datetime.now().isoformat(),
        "queries_tested": min(num_queries, len(test_queries)),
        "query_results": [],
        "summary": {}
    }

    try:
        # Import e inizializzazione
        from rag.config import load_config
        from rag.pipeline import RAGPipeline

        # Carica configurazione
        config_path = f"rag_local/{config_name}.yaml"
        if not Path(config_path).exists():
            config_path = f"rag_local/config.{config_name}.yaml"

        print(f"📂 Caricamento configurazione: {config_path}")
        cfg = load_config(config_path)

        # Misura memoria iniziale
        initial_memory = get_memory_usage()
        tracemalloc.start()

        # Inizializza pipeline
        init_start = time.time()
        pipe = RAGPipeline(cfg)
        init_time = time.time() - init_start

        init_memory = get_memory_usage()
        print(".1f")

        # Test query
        query_times = []
        memory_peaks = []

        for i, query in enumerate(test_queries[:num_queries]):
            print(f"  🔍 Query {i+1}/{num_queries}: {query[:40]}...")

            # Memoria prima della query
            pre_query_memory = get_memory_usage()

            # Esegui query
            query_start = time.time()
            try:
                result = pipe.answer(query)
                query_time = time.time() - query_start

                # Memoria dopo la query
                post_query_memory = get_memory_usage()
                memory_increase = post_query_memory - pre_query_memory

                query_times.append(query_time)
                memory_peaks.append(memory_increase)

                print(".3f")
                print(".1f")

                # Salva risultati dettagliati
                results["query_results"].append({
                    "query_id": i+1,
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
                    "query_id": i+1,
                    "query": query,
                    "response_time": query_time,
                    "error": str(e),
                    "success": False
                })

        # Calcola statistiche finali
        final_memory = get_memory_usage()
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        results["summary"] = {
            "initialization_time": init_time,
            "initial_memory": initial_memory,
            "init_memory_increase": init_memory - initial_memory,
            "avg_response_time": np.mean([q["response_time"] for q in results["query_results"] if q["success"]]),
            "median_response_time": np.median([q["response_time"] for q in results["query_results"] if q["success"]]),
            "min_response_time": min([q["response_time"] for q in results["query_results"] if q["success"]] or [0]),
            "max_response_time": max([q["response_time"] for q in results["query_results"] if q["success"]] or [0]),
            "std_response_time": np.std([q["response_time"] for q in results["query_results"] if q["success"]] or [0]),
            "avg_memory_increase": np.mean([q["memory_increase"] for q in results["query_results"] if q["success"]] or [0]),
            "peak_memory_usage": final_memory,
            "total_memory_increase": final_memory - initial_memory,
            "tracemalloc_current": current / 1024 / 1024,  # MB
            "tracemalloc_peak": peak / 1024 / 1024,  # MB
            "successful_queries": sum(1 for q in results["query_results"] if q["success"]),
            "failed_queries": sum(1 for q in results["query_results"] if not q["success"])
        }

        # Test ottimizzazioni memoria
        print("  🔧 Test ottimizzazioni memoria...")
        mem_stats = pipe.get_memory_stats()
        results["memory_stats"] = mem_stats

        pipe.optimize_memory()
        optimized_memory = get_memory_usage()
        memory_saved = final_memory - optimized_memory
        results["memory_optimization"] = {
            "memory_before_optimization": final_memory,
            "memory_after_optimization": optimized_memory,
            "memory_saved": memory_saved,
            "optimization_efficiency": memory_saved / final_memory if final_memory > 0 else 0
        }

        print(".1f")

    except Exception as e:
        print(f"❌ Errore benchmark {config_name}: {e}")
        results["error"] = str(e)

    return results

def compare_configurations(results: Dict[str, Any]) -> Dict[str, Any]:
    """Confronta i risultati delle diverse configurazioni"""
    comparison = {
        "ranking": [],
        "best_overall": None,
        "improvements": {}
    }

    if len(results) < 2:
        return comparison

    # Ranking basato su velocità (tempo medio)
    speed_ranking = []
    for config_name, result in results.items():
        if "summary" in result and "avg_response_time" in result["summary"]:
            queries_tested = result.get("queries_tested", len(result.get("query_results", [])))
            successful = result["summary"]["successful_queries"]
            success_rate = successful / queries_tested if queries_tested > 0 else 0

            speed_ranking.append({
                "config": config_name,
                "avg_time": result["summary"]["avg_response_time"],
                "success_rate": success_rate
            })

    speed_ranking.sort(key=lambda x: x["avg_time"])
    comparison["ranking"] = speed_ranking

    if speed_ranking:
        comparison["best_overall"] = speed_ranking[0]["config"]

    # Calcola miglioramenti rispetto alla baseline
    if "config.fast" in results and "config.ultra_fast_optimized" in results:
        baseline = results["config.fast"].get("summary", {})
        optimized = results["config.ultra_fast_optimized"].get("summary", {})

        if "avg_response_time" in baseline and "avg_response_time" in optimized:
            baseline_time = baseline["avg_response_time"]
            optimized_time = optimized["avg_response_time"]

            if baseline_time > 0:
                improvement = (baseline_time - optimized_time) / baseline_time * 100
                memory_improvement = 0
                if "total_memory_increase" in baseline and "total_memory_increase" in optimized:
                    baseline_mem = baseline["total_memory_increase"]
                    optimized_mem = optimized["total_memory_increase"]
                    if baseline_mem > 0:
                        memory_improvement = (baseline_mem - optimized_mem) / baseline_mem * 100

                comparison["improvements"]["ultra_vs_fast"] = {
                    "speed_improvement": improvement,
                    "memory_efficiency": memory_improvement
                }

    return comparison

def generate_report(results: Dict[str, Any], comparison: Dict[str, Any]) -> str:
    """Genera un report dettagliato dei risultati"""
    report = []
    report.append("🚀 REPORT BENCHMARK OTTIMIZZAZIONI RAG")
    report.append("=" * 60)
    report.append(f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("")

    # Risultati individuali
    report.append("📊 RISULTATI PER CONFIGURAZIONE:")
    report.append("-" * 60)

    for config_name, result in results.items():
        report.append(f"\n🔧 {config_name.upper()}:")
        if "summary" in result:
            summary = result["summary"]
            queries_tested = result.get("queries_tested", len(result.get("query_results", [])))

            report.append(".1f")
            report.append(".1f")
            report.append(".1f")
            report.append(".1f")
            report.append(".1f")
            report.append(".1f")
            report.append(f"  ✅ Query riuscite: {summary['successful_queries']}/{queries_tested}")

            if "memory_optimization" in result:
                opt = result["memory_optimization"]
                report.append(".1f")
        else:
            report.append("  ❌ Errore nel benchmark")

    # Confronto
    if comparison["ranking"]:
        report.append("\n🏆 CLASSIFICA PRESTAZIONI:")
        report.append("-" * 60)
        for i, rank in enumerate(comparison["ranking"], 1):
            report.append(".3f")

    # Miglioramenti
    if comparison.get("improvements"):
        report.append("\n📈 MIGLIORAMENTI OTTIMIZZAZIONI:")
        report.append("-" * 60)
        for key, improvement in comparison["improvements"].items():
            report.append(f"🔥 {key.replace('_', ' ').upper()}:")
            report.append(".1f")
            report.append(".1f")

    # Raccomandazioni
    report.append("\n💡 RACCOMANDAZIONI:")
    report.append("-" * 60)
    if comparison.get("best_overall"):
        report.append(f"✅ Configurazione raccomandata: {comparison['best_overall']}")
    report.append("✅ Usa optimize_memory() periodicamente per mantenere prestazioni")
    report.append("✅ Monitora cache stats per ottimizzare dimensioni")
    report.append("✅ In produzione, aumenta cache_size per carichi elevati")

    return "\n".join(report)

def save_results(results: Dict[str, Any], comparison: Dict[str, Any], report: str):
    """Salva risultati su file"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Salva risultati JSON
    output_data = {
        "benchmark_results": results,
        "comparison": comparison,
        "timestamp": timestamp
    }

    with open(f"benchmark_results_{timestamp}.json", 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    # Salva report testuale
    with open(f"benchmark_report_{timestamp}.txt", 'w', encoding='utf-8') as f:
        f.write(report)

    print(f"\n💾 Risultati salvati:")
    print(f"  📄 Report: benchmark_report_{timestamp}.txt")
    print(f"  📊 Dati: benchmark_results_{timestamp}.json")

def main():
    """Esegue benchmark completo"""
    print("🚀 BENCHMARK COMPLETO OTTIMIZZAZIONI RAG")
    print("=" * 60)

    # Configurazioni da testare
    configurations = [
        "config.fast",
        "config.ultra_fast_optimized",
        "config.quality"
    ]

    # Verifica quali configurazioni esistono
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
    results = {}
    for config in available_configs:
        try:
            result = benchmark_configuration(config, num_queries=3)  # Ridotto per velocità
            results[config] = result
        except Exception as e:
            print(f"❌ Errore benchmark {config}: {e}")
            results[config] = {"error": str(e)}

    # Confronta risultati
    comparison = compare_configurations(results)

    # Genera report
    report = generate_report(results, comparison)

    # Salva risultati
    save_results(results, comparison, report)

    # Mostra report finale
    print("\n" + report)

if __name__ == "__main__":
    main()
