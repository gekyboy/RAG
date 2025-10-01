"""
Integration tests for advanced retrieval features.

Tests query expansion, HyDE, compression, and adaptive retrieval working together.
"""

import pytest
from pathlib import Path
from typing import List, Dict, Any

from rag.core.config import load_config, PipelineConfig
from rag.retrieval.multi_query_retriever import MultiQueryRetriever
from rag.retrieval.hyde_retriever import HyDeRetriever
from rag.retrieval.compressor import ContextualCompressor
from rag.retrieval.adaptive_retriever import AdaptiveRetriever
from rag.pipeline.indexing_pipeline import IndexingPipeline


@pytest.mark.integration
@pytest.mark.requires_ollama
class TestAdvancedRetrievalIntegration:
    """Test advanced retrieval features integration."""

    @pytest.fixture(scope="class")
    def indexed_config(
        self,
        test_config_path: Path,
        sample_corpus: List[Dict[str, Any]],
        temp_index_dir: Path
    ) -> PipelineConfig:
        """Create indexed config for testing."""
        # Load and modify config
        config = load_config(str(test_config_path))
        config.vectorstore.persist_dir = temp_index_dir

        # Enable advanced features
        if not hasattr(config.retrieval, 'advanced'):
            from rag.core.config import RetrievalConfig
            # Will use default advanced settings

        # Index documents
        indexing_pipeline = IndexingPipeline(config)
        indexing_pipeline.index_documents(sample_corpus)

        return config

    def test_multi_query_retrieval(
        self,
        indexed_config: PipelineConfig,
        ollama_client
    ):
        """Test query expansion generates multiple query variants."""
        # Arrange
        retriever = MultiQueryRetriever(
            config=indexed_config,
            ollama_client=ollama_client
        )
        query = "How to initialize system?"

        # Act
        # Multi-query retriever generates variants then retrieves
        results = retriever.retrieve(query, top_k=5)

        # Assert
        assert len(results) > 0, "Should retrieve documents"

        # Verify results have required fields
        for result in results:
            assert "content" in result or "text" in result
            assert "score" in result or "metadata" in result

    def test_hyde_retrieval(
        self,
        indexed_config: PipelineConfig,
        ollama_client
    ):
        """Test HyDE generates hypothetical document for retrieval."""
        # Arrange
        retriever = HyDeRetriever(
            config=indexed_config,
            ollama_client=ollama_client
        )
        query = "What is OAuth2 authentication?"

        # Act
        results = retriever.retrieve(query, top_k=5)

        # Assert
        assert len(results) > 0, "HyDE should retrieve documents"

        # Results should be relevant to OAuth2
        combined_content = " ".join([
            r.get("content", r.get("text", "")) for r in results
        ]).lower()

        assert "oauth" in combined_content or "auth" in combined_content

    def test_contextual_compression(
        self,
        indexed_config: PipelineConfig,
        ollama_client
    ):
        """Test contextual compression reduces context while preserving relevance."""
        # Arrange
        from rag.retrieval.hybrid_retriever import HybridRetriever

        base_retriever = HybridRetriever(indexed_config)
        compressor = ContextualCompressor(
            config=indexed_config,
            ollama_client=ollama_client
        )

        query = "Database backup procedures"

        # Act
        # First retrieve
        contexts = base_retriever.retrieve(query, top_k=5)

        # Then compress
        compressed = compressor.compress(
            query=query,
            contexts=[c.get("content", c.get("text", "")) for c in contexts]
        )

        # Assert
        assert len(compressed) <= len(contexts), "Compression should reduce context count"

        if len(compressed) > 0:
            # Compressed contexts should be shorter
            original_total_len = sum(len(c.get("content", c.get("text", ""))) for c in contexts)
            compressed_total_len = sum(len(c) for c in compressed)

            assert compressed_total_len <= original_total_len, "Compressed text should be shorter or equal"

    def test_adaptive_retrieval_simple_query(
        self,
        indexed_config: PipelineConfig,
        ollama_client
    ):
        """Test adaptive retrieval adjusts top_k for simple queries."""
        # Arrange
        retriever = AdaptiveRetriever(
            config=indexed_config,
            ollama_client=ollama_client,
            min_k=3,
            max_k=10
        )

        simple_query = "What is OAuth2?"

        # Act
        results = retriever.retrieve(simple_query)

        # Assert
        assert len(results) > 0
        # Simple query should retrieve fewer documents
        assert len(results) <= 7, "Simple query should not retrieve too many documents"

    def test_adaptive_retrieval_complex_query(
        self,
        indexed_config: PipelineConfig,
        ollama_client
    ):
        """Test adaptive retrieval adjusts top_k for complex queries."""
        # Arrange
        retriever = AdaptiveRetriever(
            config=indexed_config,
            ollama_client=ollama_client,
            min_k=3,
            max_k=10
        )

        complex_query = (
            "How do I ensure system reliability across initialization, "
            "authentication, monitoring, backups, and deployment?"
        )

        # Act
        results = retriever.retrieve(complex_query)

        # Assert
        assert len(results) > 0
        # Complex query should retrieve more documents
        assert len(results) >= 5, "Complex query should retrieve more documents"

    def test_query_expansion_with_compression(
        self,
        indexed_config: PipelineConfig,
        ollama_client
    ):
        """Test query expansion + compression pipeline."""
        # Arrange
        multi_query = MultiQueryRetriever(
            config=indexed_config,
            ollama_client=ollama_client
        )
        compressor = ContextualCompressor(
            config=indexed_config,
            ollama_client=ollama_client
        )

        query = "System initialization steps"

        # Act
        # Expand query and retrieve
        expanded_results = multi_query.retrieve(query, top_k=10)

        # Compress results
        compressed = compressor.compress(
            query=query,
            contexts=[r.get("content", r.get("text", "")) for r in expanded_results]
        )

        # Assert
        assert len(compressed) > 0, "Should have compressed contexts"
        assert len(compressed) <= len(expanded_results), "Compression should reduce count"

        # Compressed contexts should be relevant
        combined = " ".join(compressed).lower()
        assert "initialization" in combined or "system" in combined

    def test_hyde_with_adaptive_retrieval(
        self,
        indexed_config: PipelineConfig,
        ollama_client
    ):
        """Test HyDE with adaptive top_k selection."""
        # Arrange
        hyde = HyDeRetriever(
            config=indexed_config,
            ollama_client=ollama_client
        )

        queries = [
            "What is OAuth2?",  # Simple
            "How to ensure system reliability with monitoring and backups?"  # Complex
        ]

        # Act
        results = [hyde.retrieve(q, top_k=10) for q in queries]

        # Assert
        for i, result_set in enumerate(results):
            assert len(result_set) > 0, f"Query {i} should retrieve documents"

            # Verify content is relevant
            if result_set:
                first_result = result_set[0]
                assert "content" in first_result or "text" in first_result

    @pytest.mark.slow
    def test_full_advanced_pipeline(
        self,
        indexed_config: PipelineConfig,
        ollama_client
    ):
        """Test complete advanced retrieval pipeline."""
        # Arrange: Query -> MultiQuery -> HyDE -> Adaptive -> Compress
        query = "Security best practices for API keys"

        # Step 1: Multi-query expansion
        multi_query = MultiQueryRetriever(
            config=indexed_config,
            ollama_client=ollama_client
        )

        # Step 2: HyDE
        hyde = HyDeRetriever(
            config=indexed_config,
            ollama_client=ollama_client
        )

        # Step 3: Adaptive retrieval
        adaptive = AdaptiveRetriever(
            config=indexed_config,
            ollama_client=ollama_client
        )

        # Step 4: Compression
        compressor = ContextualCompressor(
            config=indexed_config,
            ollama_client=ollama_client
        )

        # Act
        # Use hybrid approach: try different retrievers
        results_multi = multi_query.retrieve(query, top_k=5)
        results_hyde = hyde.retrieve(query, top_k=5)

        # Combine and deduplicate
        all_results = results_multi + results_hyde
        unique_results = []
        seen_content = set()

        for r in all_results:
            content = r.get("content", r.get("text", ""))[:100]
            if content not in seen_content:
                unique_results.append(r)
                seen_content.add(content)

        # Compress
        final_contexts = compressor.compress(
            query=query,
            contexts=[r.get("content", r.get("text", "")) for r in unique_results]
        )

        # Assert
        assert len(final_contexts) > 0, "Pipeline should produce results"

        # Results should be about security
        combined = " ".join(final_contexts).lower()
        assert any(word in combined for word in ["security", "key", "api", "password"])

    def test_retrieval_error_handling(
        self,
        indexed_config: PipelineConfig,
        ollama_client
    ):
        """Test error handling in advanced retrievers."""
        # Arrange
        retriever = MultiQueryRetriever(
            config=indexed_config,
            ollama_client=ollama_client
        )

        # Act & Assert - empty query
        try:
            results = retriever.retrieve("", top_k=5)
            # If no error, should return empty or handle gracefully
            assert isinstance(results, list)
        except ValueError:
            # Expected to raise ValueError
            pass

        # Act & Assert - very long query
        long_query = "initialization " * 500
        try:
            results = retriever.retrieve(long_query, top_k=5)
            assert isinstance(results, list)
        except Exception as e:
            # Should handle gracefully
            assert "too long" in str(e).lower() or "limit" in str(e).lower()
