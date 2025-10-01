"""
Comprehensive benchmark suite for RAG system optimization.

Benchmarks:
- GPU: VRAM usage, batch processing, quantization impact
- CPU: Parallel retrieval, vectorization speedup
- Memory: Cache efficiency, garbage collection
- Index: Search latency, quantization quality
- API: Response compression, connection pooling

Outputs detailed performance report with recommendations.
"""

import time
import json
import argparse
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime

import numpy as np

# Import optimization modules
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from rag.core.logger import get_logger
from rag.core.config import load_config
from rag.optimization.gpu_optimizer import GPUOptimizer, GPUConfig, GPUMonitor
from rag.optimization.cpu_optimizer import CPUOptimizer, CPUConfig
from rag.optimization.memory_optimizer import MemoryOptimizer, MemoryConfig
from rag.optimization.index_optimizer import IndexOptimizer, IndexConfig, IndexType, QuantizationType
from rag.optimization.api_optimizer import APIOptimizer, APIConfig

logger = get_logger(__name__)


class BenchmarkResult:
    """Store benchmark results."""

    def __init__(self, name: str):
        """
        Initialize benchmark result.

        Args:
            name: Benchmark name
        """
        self.name = name
        self.metrics: Dict[str, Any] = {}
        self.timings: List[float] = []
        self.success = True
        self.error: str = ""

    def add_metric(self, key: str, value: Any) -> None:
        """Add metric to results."""
        self.metrics[key] = value

    def add_timing(self, duration: float) -> None:
        """Add timing measurement."""
        self.timings.append(duration)

    def get_avg_timing(self) -> float:
        """Get average timing."""
        return sum(self.timings) / len(self.timings) if self.timings else 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "success": self.success,
            "error": self.error,
            "metrics": self.metrics,
            "timings": {
                "avg_ms": self.get_avg_timing() * 1000,
                "min_ms": min(self.timings) * 1000 if self.timings else 0,
                "max_ms": max(self.timings) * 1000 if self.timings else 0,
                "count": len(self.timings),
            },
        }


class SystemBenchmark:
    """Comprehensive system benchmark."""

    def __init__(self, output_dir: Path):
        """
        Initialize benchmark suite.

        Args:
            output_dir: Directory for output reports
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.results: List[BenchmarkResult] = []
        self.system_info: Dict[str, Any] = {}

        logger.info("Benchmark suite initialized")

    def collect_system_info(self) -> None:
        """Collect system information."""
        logger.info("Collecting system information...")

        # GPU info
        gpu_monitor = GPUMonitor()
        self.system_info["gpu"] = {
            "available": gpu_monitor.has_gpu,
            "info": gpu_monitor.gpu_info,
            "memory": gpu_monitor.get_memory_usage() if gpu_monitor.has_gpu else {},
        }

        # CPU info
        cpu_optimizer = CPUOptimizer()
        self.system_info["cpu"] = {
            "logical_cores": cpu_optimizer.monitor.cpu_count,
            "physical_cores": cpu_optimizer.monitor.cpu_count_physical,
            "usage": cpu_optimizer.monitor.get_cpu_usage(),
        }

        # Memory info
        mem_optimizer = MemoryOptimizer()
        self.system_info["memory"] = mem_optimizer.monitor.get_memory_info()

        logger.info(f"System info collected: {json.dumps(self.system_info, indent=2)}")

    def benchmark_gpu(self) -> None:
        """Benchmark GPU optimization."""
        logger.info("=== GPU Benchmark ===")

        result = BenchmarkResult("GPU Optimization")

        try:
            gpu_optimizer = GPUOptimizer(GPUConfig())

            # Test batch size optimization
            for num_items in [100, 500, 1000]:
                batch_size = gpu_optimizer.optimize_batch_size(num_items, item_size_mb=0.5)
                result.add_metric(f"optimal_batch_size_{num_items}_items", batch_size)

            # Test embedding batching
            dummy_texts = [f"text {i}" for i in range(100)]

            def dummy_embed(texts):
                time.sleep(0.001 * len(texts))  # Simulate embedding
                return [[0.1] * 1024 for _ in texts]

            start = time.time()
            embeddings = gpu_optimizer.batch_embeddings(dummy_texts, dummy_embed)
            duration = time.time() - start
            result.add_timing(duration)

            # Get optimization summary
            summary = gpu_optimizer.get_optimization_summary()
            result.add_metric("gpu_summary", summary)

            result.success = True

        except Exception as e:
            result.success = False
            result.error = str(e)
            logger.error(f"GPU benchmark failed: {e}")

        self.results.append(result)

    def benchmark_cpu(self) -> None:
        """Benchmark CPU optimization."""
        logger.info("=== CPU Benchmark ===")

        result = BenchmarkResult("CPU Optimization")

        try:
            cpu_optimizer = CPUOptimizer(CPUConfig())

            # Test parallel map
            def cpu_intensive(x):
                return sum(i ** 2 for i in range(1000))

            items = list(range(100))

            # Sequential
            start = time.time()
            sequential_results = [cpu_intensive(x) for x in items]
            sequential_time = time.time() - start

            # Parallel
            start = time.time()
            parallel_results = cpu_optimizer.parallel_map(cpu_intensive, items, use_processes=False)
            parallel_time = time.time() - start

            speedup = sequential_time / parallel_time if parallel_time > 0 else 1.0

            result.add_metric("sequential_time_ms", sequential_time * 1000)
            result.add_metric("parallel_time_ms", parallel_time * 1000)
            result.add_metric("speedup", speedup)

            # Get optimization summary
            summary = cpu_optimizer.get_optimization_summary()
            result.add_metric("cpu_summary", summary)

            result.success = True

        except Exception as e:
            result.success = False
            result.error = str(e)
            logger.error(f"CPU benchmark failed: {e}")

        self.results.append(result)

    def benchmark_memory(self) -> None:
        """Benchmark memory optimization."""
        logger.info("=== Memory Benchmark ===")

        result = BenchmarkResult("Memory Optimization")

        try:
            mem_optimizer = MemoryOptimizer(MemoryConfig())

            # Test embedding cache
            dummy_texts = [f"text {i}" for i in range(100)]
            dummy_embeddings = [[0.1 * i] * 1024 for i in range(100)]

            # Cache embeddings
            for text, embedding in zip(dummy_texts, dummy_embeddings):
                mem_optimizer.cache_embedding(text, embedding)

            # Test cache hits
            hits = 0
            for text in dummy_texts[:50]:  # Test first 50
                if mem_optimizer.get_cached_embedding(text) is not None:
                    hits += 1

            result.add_metric("cache_hit_rate", hits / 50)

            # Get cache stats
            cache_stats = mem_optimizer.embedding_cache.get_stats()
            result.add_metric("cache_stats", cache_stats)

            # Get optimization summary
            summary = mem_optimizer.get_optimization_summary()
            result.add_metric("memory_summary", summary)

            result.success = True

        except Exception as e:
            result.success = False
            result.error = str(e)
            logger.error(f"Memory benchmark failed: {e}")

        self.results.append(result)

    def benchmark_index(self) -> None:
        """Benchmark index optimization."""
        logger.info("=== Index Benchmark ===")

        result = BenchmarkResult("Index Optimization")

        try:
            # Test different index types
            num_vectors = 1000
            dimension = 1024
            embeddings = np.random.randn(num_vectors, dimension).astype(np.float32)
            query = np.random.randn(dimension).astype(np.float32)

            for index_type in [IndexType.FLAT, IndexType.HNSW]:
                for quantization in [QuantizationType.NONE, QuantizationType.SQ8]:
                    config = IndexConfig(
                        index_type=index_type,
                        quantization=quantization,
                        dimension=dimension,
                    )

                    optimizer = IndexOptimizer(config)

                    # Build index
                    start = time.time()
                    optimizer.build_index(embeddings)
                    build_time = time.time() - start

                    # Search
                    start = time.time()
                    for _ in range(10):
                        doc_ids, scores = optimizer.search(query, top_k=5)
                    search_time = (time.time() - start) / 10

                    key = f"{index_type.value}_{quantization.value}"
                    result.add_metric(f"{key}_build_time_ms", build_time * 1000)
                    result.add_metric(f"{key}_search_time_ms", search_time * 1000)

                    # Get summary
                    summary = optimizer.get_optimization_summary()
                    result.add_metric(f"{key}_summary", summary)

            result.success = True

        except Exception as e:
            result.success = False
            result.error = str(e)
            logger.error(f"Index benchmark failed: {e}")

        self.results.append(result)

    def benchmark_api(self) -> None:
        """Benchmark API optimization."""
        logger.info("=== API Benchmark ===")

        result = BenchmarkResult("API Optimization")

        try:
            api_optimizer = APIOptimizer(APIConfig())

            # Test compression
            dummy_responses = [
                b"small response",
                b"a" * 2000,  # 2KB
                b"b" * 10000,  # 10KB
            ]

            for i, response in enumerate(dummy_responses):
                compressed = api_optimizer.compress_response(response)
                compression_ratio = len(response) / len(compressed) if len(compressed) > 0 else 1.0
                result.add_metric(
                    f"compression_ratio_{len(response)}_bytes",
                    compression_ratio,
                )

            # Get optimization summary
            summary = api_optimizer.get_optimization_summary()
            result.add_metric("api_summary", summary)

            result.success = True

        except Exception as e:
            result.success = False
            result.error = str(e)
            logger.error(f"API benchmark failed: {e}")

        self.results.append(result)

    def run_all_benchmarks(self) -> None:
        """Run all benchmarks."""
        logger.info("Starting comprehensive system benchmark...")

        self.collect_system_info()

        benchmarks = [
            self.benchmark_gpu,
            self.benchmark_cpu,
            self.benchmark_memory,
            self.benchmark_index,
            self.benchmark_api,
        ]

        for benchmark_func in benchmarks:
            try:
                benchmark_func()
            except Exception as e:
                logger.error(f"Benchmark {benchmark_func.__name__} failed: {e}")

        logger.info("All benchmarks completed")

    def generate_report(self) -> Dict[str, Any]:
        """
        Generate benchmark report.

        Returns:
            Report dictionary
        """
        report = {
            "timestamp": datetime.now().isoformat(),
            "system_info": self.system_info,
            "benchmarks": [r.to_dict() for r in self.results],
            "summary": self._generate_summary(),
        }

        return report

    def _generate_summary(self) -> Dict[str, Any]:
        """Generate summary and recommendations."""
        summary = {
            "total_benchmarks": len(self.results),
            "successful": sum(1 for r in self.results if r.success),
            "failed": sum(1 for r in self.results if not r.success),
            "recommendations": [],
        }

        # Collect all recommendations
        for result in self.results:
            for metric_key, metric_value in result.metrics.items():
                if isinstance(metric_value, dict) and "recommendations" in metric_value:
                    summary["recommendations"].extend(metric_value["recommendations"])

        # Add overall recommendations
        gpu_available = self.system_info.get("gpu", {}).get("available", False)
        if not gpu_available:
            summary["recommendations"].append(
                "No GPU detected. Consider using a system with GPU for better performance."
            )

        return summary

    def save_report(self) -> Path:
        """
        Save report to file.

        Returns:
            Path to report file
        """
        report = self.generate_report()

        # JSON report
        json_path = self.output_dir / f"benchmark_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(json_path, "w") as f:
            json.dump(report, f, indent=2)

        logger.info(f"Report saved to {json_path}")

        # Human-readable report
        txt_path = self.output_dir / f"benchmark_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with open(txt_path, "w") as f:
            f.write("=" * 80 + "\n")
            f.write("RAG SYSTEM BENCHMARK REPORT\n")
            f.write("=" * 80 + "\n\n")

            f.write(f"Timestamp: {report['timestamp']}\n\n")

            # System info
            f.write("SYSTEM INFORMATION:\n")
            f.write("-" * 80 + "\n")
            f.write(json.dumps(report["system_info"], indent=2) + "\n\n")

            # Benchmarks
            f.write("BENCHMARK RESULTS:\n")
            f.write("-" * 80 + "\n")
            for benchmark in report["benchmarks"]:
                f.write(f"\n{benchmark['name']}:\n")
                f.write(f"  Success: {benchmark['success']}\n")
                if not benchmark['success']:
                    f.write(f"  Error: {benchmark['error']}\n")
                f.write(f"  Timings: {benchmark['timings']}\n")
                f.write(f"  Metrics:\n")
                for key, value in benchmark["metrics"].items():
                    if not isinstance(value, dict):
                        f.write(f"    {key}: {value}\n")

            # Summary
            f.write("\n" + "=" * 80 + "\n")
            f.write("SUMMARY & RECOMMENDATIONS:\n")
            f.write("-" * 80 + "\n")
            f.write(f"Total: {report['summary']['total_benchmarks']}\n")
            f.write(f"Successful: {report['summary']['successful']}\n")
            f.write(f"Failed: {report['summary']['failed']}\n\n")

            f.write("Recommendations:\n")
            for rec in report['summary']['recommendations']:
                f.write(f"  - {rec}\n")

        logger.info(f"Human-readable report saved to {txt_path}")

        return json_path


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Benchmark RAG system optimization")
    parser.add_argument(
        "--output-dir",
        type=str,
        default="data/benchmark",
        help="Output directory for reports",
    )

    args = parser.parse_args()

    # Run benchmarks
    benchmark = SystemBenchmark(Path(args.output_dir))
    benchmark.run_all_benchmarks()

    # Generate and save report
    report_path = benchmark.save_report()

    print("\n" + "=" * 80)
    print("BENCHMARK COMPLETE")
    print("=" * 80)
    print(f"Report saved to: {report_path}")
    print("\nKey findings:")

    report = benchmark.generate_report()
    summary = report["summary"]

    print(f"  - Total benchmarks: {summary['total_benchmarks']}")
    print(f"  - Successful: {summary['successful']}")
    print(f"  - Failed: {summary['failed']}")

    if summary["recommendations"]:
        print("\nTop recommendations:")
        for i, rec in enumerate(summary["recommendations"][:5], 1):
            print(f"  {i}. {rec}")


if __name__ == "__main__":
    main()
