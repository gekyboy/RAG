"""Performance tests for query throughput (queries per second)."""

import pytest
import time
import threading
from pathlib import Path

from rag.core.config import load_config
from rag.pipeline.query_pipeline import QueryPipeline
from rag.pipeline.indexing_pipeline import IndexingPipeline


@pytest.mark.performance
@pytest.mark.requires_ollama
@pytest.mark.slow
class TestThroughput:
    """Test query throughput performance."""

    @pytest.fixture(scope="class")
    def throughput_pipeline(self, test_config_path, sample_corpus, temp_index_dir):
        config = load_config(str(test_config_path))
        config.vectorstore.persist_dir = temp_index_dir

        indexing = IndexingPipeline(config)
        indexing.index_documents(sample_corpus)

        return QueryPipeline(config)

    def test_sequential_throughput(self, throughput_pipeline, benchmark_queries):
        """Test sequential query throughput."""
        num_queries = 20

        start_time = time.perf_counter()

        for i in range(num_queries):
            query = benchmark_queries[i % len(benchmark_queries)]
            throughput_pipeline.run(query)

        elapsed = time.perf_counter() - start_time
        qps = num_queries / elapsed

        print(f"\n=== Sequential Throughput ===")
        print(f"Queries: {num_queries}")
        print(f"Time: {elapsed:.2f}s")
        print(f"QPS: {qps:.2f}")

        assert qps > 0.5, f"Throughput {qps:.2f} QPS too low"

    def test_concurrent_throughput(self, throughput_pipeline, benchmark_queries):
        """Test concurrent query throughput."""
        num_threads = 3
        queries_per_thread = 5
        results = []
        errors = []

        def run_queries(thread_id):
            try:
                for i in range(queries_per_thread):
                    query = benchmark_queries[(thread_id + i) % len(benchmark_queries)]
                    result = throughput_pipeline.run(query)
                    results.append(result)
            except Exception as e:
                errors.append(e)

        # Run concurrent queries
        start_time = time.perf_counter()

        threads = []
        for i in range(num_threads):
            t = threading.Thread(target=run_queries, args=(i,))
            t.start()
            threads.append(t)

        for t in threads:
            t.join()

        elapsed = time.perf_counter() - start_time
        total_queries = num_threads * queries_per_thread
        qps = total_queries / elapsed

        print(f"\n=== Concurrent Throughput ===")
        print(f"Threads: {num_threads}")
        print(f"Total queries: {total_queries}")
        print(f"Time: {elapsed:.2f}s")
        print(f"QPS: {qps:.2f}")
        print(f"Errors: {len(errors)}")

        assert len(errors) == 0, f"Had {len(errors)} errors during concurrent execution"
        assert len(results) == total_queries

    def test_sustained_throughput(self, throughput_pipeline, benchmark_queries):
        """Test sustained throughput over time."""
        duration_seconds = 30
        query_count = 0

        start_time = time.perf_counter()

        while (time.perf_counter() - start_time) < duration_seconds:
            query = benchmark_queries[query_count % len(benchmark_queries)]
            throughput_pipeline.run(query)
            query_count += 1

        elapsed = time.perf_counter() - start_time
        qps = query_count / elapsed

        print(f"\n=== Sustained Throughput ({duration_seconds}s) ===")
        print(f"Total queries: {query_count}")
        print(f"Average QPS: {qps:.2f}")

        assert qps > 0.5, f"Sustained throughput {qps:.2f} QPS too low"
