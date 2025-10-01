"""
CPU optimization for parallel processing.

Features:
- Parallel retrieval (TF-IDF, BM25)
- Thread pool management
- CPU affinity for critical threads
- Numpy vectorization
- Optimal thread count for 8 cores / 16 threads
"""

import os
import psutil
import multiprocessing as mp
from typing import List, Dict, Any, Callable, Optional
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
from dataclasses import dataclass

from ..core.logger import get_logger

logger = get_logger(__name__)


@dataclass
class CPUConfig:
    """CPU optimization configuration."""

    num_threads: int = 12  # Optimal for 8 cores / 16 threads (leave 4 for system)
    use_multiprocessing: bool = True  # Use process pool for CPU-bound tasks
    enable_vectorization: bool = True  # Use numpy vectorization
    set_cpu_affinity: bool = False  # Set affinity for critical threads
    max_workers_ratio: float = 0.75  # Use 75% of available threads


class CPUMonitor:
    """Monitor CPU resources and usage."""

    def __init__(self):
        """Initialize CPU monitor."""
        self.cpu_count = psutil.cpu_count(logical=True)
        self.cpu_count_physical = psutil.cpu_count(logical=False)
        logger.info(
            f"CPU detected: {self.cpu_count} logical cores "
            f"({self.cpu_count_physical} physical)"
        )

    def get_cpu_usage(self) -> Dict[str, float]:
        """
        Get current CPU usage.

        Returns:
            Dict with total_percent, per_cpu, load_avg
        """
        return {
            "total_percent": psutil.cpu_percent(interval=0.1),
            "per_cpu": psutil.cpu_percent(interval=0.1, percpu=True),
            "load_avg": psutil.getloadavg() if hasattr(psutil, "getloadavg") else (0, 0, 0),
        }

    def get_optimal_workers(self, ratio: float = 0.75) -> int:
        """
        Get optimal number of workers.

        Args:
            ratio: Ratio of CPU cores to use (0-1)

        Returns:
            Optimal worker count
        """
        return max(1, int(self.cpu_count * ratio))


class CPUOptimizer:
    """
    CPU optimizer for parallel processing.

    Optimizes thread pools, multiprocessing, and vectorization.
    """

    def __init__(self, config: Optional[CPUConfig] = None):
        """
        Initialize CPU optimizer.

        Args:
            config: CPU optimization config
        """
        self.config = config or CPUConfig()
        self.monitor = CPUMonitor()

        # Adjust config based on available CPUs
        if self.config.num_threads > self.monitor.cpu_count:
            logger.warning(
                f"Requested threads ({self.config.num_threads}) exceeds available "
                f"({self.monitor.cpu_count}). Adjusting to {self.monitor.cpu_count - 2}"
            )
            self.config.num_threads = max(1, self.monitor.cpu_count - 2)

        # Thread pool for I/O-bound tasks
        self._thread_pool: Optional[ThreadPoolExecutor] = None

        # Process pool for CPU-bound tasks
        self._process_pool: Optional[ProcessPoolExecutor] = None

        logger.info(f"CPU optimizer initialized with {self.config.num_threads} threads")

    def get_thread_pool(self) -> ThreadPoolExecutor:
        """
        Get thread pool executor (lazy initialization).

        Returns:
            Thread pool executor
        """
        if self._thread_pool is None:
            self._thread_pool = ThreadPoolExecutor(
                max_workers=self.config.num_threads,
                thread_name_prefix="rag_cpu_",
            )
            logger.debug(f"Thread pool created with {self.config.num_threads} threads")
        return self._thread_pool

    def get_process_pool(self) -> ProcessPoolExecutor:
        """
        Get process pool executor (lazy initialization).

        Returns:
            Process pool executor
        """
        if self._process_pool is None and self.config.use_multiprocessing:
            # Use physical cores for process pool
            num_processes = max(1, self.monitor.cpu_count_physical - 1)
            self._process_pool = ProcessPoolExecutor(
                max_workers=num_processes,
            )
            logger.debug(f"Process pool created with {num_processes} processes")
        return self._process_pool

    def parallel_map(
        self,
        func: Callable,
        items: List[Any],
        use_processes: bool = False,
        show_progress: bool = False,
    ) -> List[Any]:
        """
        Execute function on items in parallel.

        Args:
            func: Function to apply to each item
            items: List of items to process
            use_processes: Use process pool (for CPU-bound) vs thread pool (for I/O-bound)
            show_progress: Show progress bar

        Returns:
            List of results in original order
        """
        if not items:
            return []

        # For small lists, don't bother with parallelization
        if len(items) < 10:
            return [func(item) for item in items]

        # Choose executor
        if use_processes and self.config.use_multiprocessing:
            executor = self.get_process_pool()
            logger.debug(f"Using process pool for {len(items)} items")
        else:
            executor = self.get_thread_pool()
            logger.debug(f"Using thread pool for {len(items)} items")

        # Submit tasks
        futures = {executor.submit(func, item): i for i, item in enumerate(items)}

        # Collect results
        results = [None] * len(items)
        completed = 0

        # Optional progress bar
        if show_progress:
            try:
                from tqdm import tqdm
                iterator = tqdm(as_completed(futures), total=len(items), desc="Processing")
            except ImportError:
                iterator = as_completed(futures)
        else:
            iterator = as_completed(futures)

        for future in iterator:
            idx = futures[future]
            try:
                results[idx] = future.result()
                completed += 1
            except Exception as e:
                logger.error(f"Task {idx} failed: {e}")
                results[idx] = None

        logger.debug(f"Completed {completed}/{len(items)} tasks")
        return results

    def parallel_retrieval(
        self,
        query: str,
        retrievers: Dict[str, Any],
        top_k: int = 5,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Execute multiple retrievers in parallel.

        Args:
            query: Search query
            retrievers: Dict of retriever_name -> retriever_object
            top_k: Number of results per retriever

        Returns:
            Dict of retriever_name -> results
        """
        def retrieve(name_and_retriever):
            name, retriever = name_and_retriever
            try:
                results = retriever.search(query, top_k=top_k)
                return name, results
            except Exception as e:
                logger.error(f"Retriever {name} failed: {e}")
                return name, []

        # Execute retrievers in parallel
        items = list(retrievers.items())
        results_list = self.parallel_map(retrieve, items, use_processes=False)

        # Convert to dict
        return dict(results_list)

    def vectorize_scoring(
        self,
        scores: List[float],
        weights: List[float],
    ) -> float:
        """
        Vectorized scoring operation.

        Args:
            scores: List of scores
            weights: List of weights

        Returns:
            Weighted sum
        """
        if not self.config.enable_vectorization:
            return sum(s * w for s, w in zip(scores, weights))

        try:
            import numpy as np
            return float(np.dot(scores, weights))
        except ImportError:
            return sum(s * w for s, w in zip(scores, weights))

    def set_cpu_affinity(self, cpu_ids: List[int]) -> None:
        """
        Set CPU affinity for current process.

        Args:
            cpu_ids: List of CPU IDs to bind to
        """
        if not self.config.set_cpu_affinity:
            return

        try:
            process = psutil.Process(os.getpid())
            process.cpu_affinity(cpu_ids)
            logger.info(f"CPU affinity set to: {cpu_ids}")
        except Exception as e:
            logger.warning(f"Failed to set CPU affinity: {e}")

    def get_optimization_summary(self) -> Dict[str, Any]:
        """
        Get summary of CPU optimization status.

        Returns:
            Summary dict with CPU info and usage
        """
        usage = self.monitor.get_cpu_usage()

        return {
            "cpu_count": self.monitor.cpu_count,
            "cpu_count_physical": self.monitor.cpu_count_physical,
            "config": {
                "num_threads": self.config.num_threads,
                "use_multiprocessing": self.config.use_multiprocessing,
                "enable_vectorization": self.config.enable_vectorization,
            },
            "current_usage": usage,
            "recommendations": self._get_recommendations(usage),
        }

    def _get_recommendations(self, usage: Dict[str, Any]) -> List[str]:
        """Generate optimization recommendations based on usage."""
        recommendations = []

        total_percent = usage.get("total_percent", 0)

        if total_percent < 30:
            recommendations.append(
                f"CPU usage low ({total_percent:.1f}%). Consider increasing parallelism."
            )
        elif total_percent > 90:
            recommendations.append(
                f"CPU usage high ({total_percent:.1f}%). Consider reducing concurrent tasks."
            )

        if not self.config.use_multiprocessing:
            recommendations.append(
                "Multiprocessing disabled. Enable for CPU-bound tasks (e.g., TF-IDF)."
            )

        if not self.config.enable_vectorization:
            recommendations.append(
                "Vectorization disabled. Enable for faster scoring operations."
            )

        return recommendations

    def cleanup(self) -> None:
        """Clean up thread and process pools."""
        if self._thread_pool is not None:
            self._thread_pool.shutdown(wait=True)
            self._thread_pool = None
            logger.info("Thread pool shut down")

        if self._process_pool is not None:
            self._process_pool.shutdown(wait=True)
            self._process_pool = None
            logger.info("Process pool shut down")

    def __del__(self):
        """Cleanup on deletion."""
        self.cleanup()
