"""
Integration test for complete RAG pipeline.

Tests end-to-end query flow from question to answer with sources.
"""

import pytest
from pathlib import Path
from typing import List, Dict, Any

from rag.core.config import load_config
from rag.pipeline.query_pipeline import QueryPipeline
from rag.pipeline.indexing_pipeline import IndexingPipeline


@pytest.mark.integration
@pytest.mark.requires_ollama
class TestFullPipeline:
    """Test complete RAG pipeline integration."""

    @pytest.fixture(scope="class")
    def indexed_pipeline(
        self,
        test_config_path: Path,
        sample_corpus: List[Dict[str, Any]],
        temp_index_dir: Path
    ) -> QueryPipeline:
        """Create and index pipeline for testing."""
        # Load config
        config = load_config(str(test_config_path))

        # Update config to use temp index dir
        config.vectorstore.persist_dir = temp_index_dir

        # Index documents
        indexing_pipeline = IndexingPipeline(config)
        indexing_pipeline.index_documents(sample_corpus)

        # Create query pipeline
        query_pipeline = QueryPipeline(config)

        return query_pipeline

    def test_basic_query(self, indexed_pipeline: QueryPipeline):
        """Test basic query returns answer and sources."""
        # Arrange
        query = "What are the steps for system initialization?"

        # Act
        result = indexed_pipeline.run(query)

        # Assert
        assert "question" in result
        assert "answer" in result
        assert "contexts" in result

        assert result["question"] == query
        assert len(result["answer"]) > 0
        assert len(result["contexts"]) > 0

        # Verify answer quality
        answer = result["answer"].lower()
        assert any(word in answer for word in ["network", "auth", "config", "initialization"])

    def test_query_with_multiple_contexts(self, indexed_pipeline: QueryPipeline):
        """Test query retrieves multiple relevant contexts."""
        # Arrange
        query = "How does authentication work?"

        # Act
        result = indexed_pipeline.run(query)

        # Assert
        assert len(result["contexts"]) >= 1

        # Verify contexts have required fields
        for ctx in result["contexts"]:
            assert "content" in ctx
            assert "metadata" in ctx or "doc_id" in ctx
            assert len(ctx["content"]) > 0

    def test_query_with_citations(self, indexed_pipeline: QueryPipeline):
        """Test generated answer includes citations."""
        # Arrange
        query = "What is the OAuth2 authentication flow?"

        # Act
        result = indexed_pipeline.run(query)

        # Assert
        answer = result["answer"]

        # Check for citation patterns [1], [2], etc.
        import re
        citations = re.findall(r'\[(\d+)\]', answer)

        # Should have at least one citation
        assert len(citations) > 0, "Answer should include citations"

        # Citation indices should be valid
        for citation_idx in citations:
            idx = int(citation_idx) - 1
            assert idx < len(result["contexts"]), f"Citation [{citation_idx}] out of range"

    def test_query_relevance_scoring(self, indexed_pipeline: QueryPipeline):
        """Test contexts are scored by relevance."""
        # Arrange
        query = "Database backup procedures"

        # Act
        result = indexed_pipeline.run(query)

        # Assert
        contexts = result["contexts"]

        # Check if contexts have scores
        if "score" in contexts[0]:
            # Verify scores are in descending order
            scores = [ctx["score"] for ctx in contexts]
            assert scores == sorted(scores, reverse=True), "Contexts should be sorted by score"

            # Verify scores are in valid range [0, 1]
            for score in scores:
                assert 0 <= score <= 1, f"Score {score} out of range [0, 1]"

    def test_out_of_scope_query(self, indexed_pipeline: QueryPipeline):
        """Test handling of out-of-scope queries."""
        # Arrange
        query = "What is the capital of France?"

        # Act
        result = indexed_pipeline.run(query)

        # Assert
        answer = result["answer"].lower()

        # Should indicate no relevant information
        # (exact response depends on generation config)
        assert len(result["answer"]) > 0, "Should provide some response"

        # Contexts might be empty or low relevance
        if result["contexts"]:
            # If contexts exist, they should have low scores
            if "score" in result["contexts"][0]:
                top_score = result["contexts"][0]["score"]
                assert top_score < 0.7, "Out-of-scope query should have low context scores"

    def test_complex_query_reasoning(self, indexed_pipeline: QueryPipeline):
        """Test complex query requiring reasoning across documents."""
        # Arrange
        query = "How do I ensure system reliability?"

        # Act
        result = indexed_pipeline.run(query)

        # Assert
        answer = result["answer"].lower()
        contexts = result["contexts"]

        # Should retrieve multiple contexts
        assert len(contexts) >= 2, "Complex query should retrieve multiple contexts"

        # Answer should synthesize information
        assert len(answer.split()) > 20, "Complex answer should be substantive"

        # Check for relevant concepts
        relevant_terms = ["backup", "monitor", "security", "deploy", "test"]
        found_terms = sum(1 for term in relevant_terms if term in answer)
        assert found_terms >= 2, f"Answer should mention multiple relevant concepts"

    def test_query_with_metadata_filtering(self, indexed_pipeline: QueryPipeline):
        """Test query respects metadata filters if implemented."""
        # Arrange
        query = "initialization"

        # Act
        result = indexed_pipeline.run(query)

        # Assert
        contexts = result["contexts"]

        # Verify metadata is preserved
        for ctx in contexts:
            if "metadata" in ctx:
                assert isinstance(ctx["metadata"], dict)
                # Should have at least source
                assert len(ctx["metadata"]) > 0

    @pytest.mark.slow
    def test_multiple_queries_consistency(self, indexed_pipeline: QueryPipeline):
        """Test pipeline consistency across multiple queries."""
        # Arrange
        queries = [
            "What are the steps for system initialization?",
            "How does OAuth2 work?",
            "Database backup procedures"
        ]

        # Act
        results = [indexed_pipeline.run(q) for q in queries]

        # Assert
        for i, result in enumerate(results):
            assert "question" in result
            assert "answer" in result
            assert "contexts" in result
            assert len(result["answer"]) > 0, f"Query {i} failed to generate answer"
            assert len(result["contexts"]) > 0, f"Query {i} failed to retrieve contexts"

    def test_empty_query_handling(self, indexed_pipeline: QueryPipeline):
        """Test handling of edge cases."""
        # Arrange
        query = ""

        # Act & Assert
        # Should either return error or empty result
        try:
            result = indexed_pipeline.run(query)
            # If it doesn't raise, check result is valid
            assert "answer" in result
        except ValueError as e:
            # Expected to raise ValueError for empty query
            assert "empty" in str(e).lower() or "invalid" in str(e).lower()

    def test_very_long_query(self, indexed_pipeline: QueryPipeline):
        """Test handling of very long queries."""
        # Arrange
        query = " ".join([
            "What are the steps for system initialization and how does it relate to",
            "authentication and authorization and what are the security implications",
            "and how should I configure logging and monitoring and what backup",
            "procedures should be in place and how do I deploy safely to production?"
        ])

        # Act
        result = indexed_pipeline.run(query)

        # Assert
        assert "answer" in result
        assert len(result["answer"]) > 0
        # Should retrieve multiple contexts for complex query
        assert len(result["contexts"]) >= 3
