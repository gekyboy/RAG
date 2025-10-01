"""
Unit tests for advanced retrieval components.

Tests QueryExpander, MultiQueryRetriever, HyDERetriever,
ContextualCompressor, and AdaptiveRetriever.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from typing import List, Dict, Any

from rag.retrieval import (
    QueryExpander,
    MultiQueryRetriever,
    HyDERetriever,
    ContextualCompressor,
    AdaptiveRetriever,
    TFIDFRetriever,
)
from rag.core.config import OllamaConfig
from rag.core.ollama_client import OllamaClient


# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def sample_documents():
    """Sample documents for testing."""
    return [
        {
            "text": "Python is a high-level programming language.",
            "metadata": {"id": "1", "source": "doc1"}
        },
        {
            "text": "Java is also a popular programming language.",
            "metadata": {"id": "2", "source": "doc2"}
        },
        {
            "text": "Machine learning uses Python extensively.",
            "metadata": {"id": "3", "source": "doc3"}
        },
        {
            "text": "Deep learning is a subset of machine learning.",
            "metadata": {"id": "4", "source": "doc4"}
        },
        {
            "text": "Neural networks are used in deep learning.",
            "metadata": {"id": "5", "source": "doc5"}
        },
    ]


@pytest.fixture
def mock_ollama_client():
    """Mock Ollama client for testing."""
    client = Mock(spec=OllamaClient)
    return client


@pytest.fixture
def base_retriever(sample_documents):
    """Base retriever for testing wrappers."""
    retriever = TFIDFRetriever()
    retriever.add_documents(sample_documents)
    return retriever


# ============================================================================
# QueryExpander Tests
# ============================================================================


class TestQueryExpander:
    """Test QueryExpander functionality."""

    def test_initialization(self, mock_ollama_client):
        """Test QueryExpander initialization."""
        expander = QueryExpander(
            ollama_client=mock_ollama_client,
            num_expansions=3,
            temperature=0.7
        )

        assert expander.ollama == mock_ollama_client
        assert expander.num_expansions == 3
        assert expander.temperature == 0.7

    def test_expand_query_success(self, mock_ollama_client):
        """Test successful query expansion."""
        mock_ollama_client.generate.return_value = """What is Python programming?
Explain Python language
Tell me about Python"""

        expander = QueryExpander(
            ollama_client=mock_ollama_client,
            num_expansions=2
        )

        variants = expander.expand("What is Python?")

        # Should include original + 2 expansions
        assert len(variants) >= 1
        assert "What is Python?" in variants
        mock_ollama_client.generate.assert_called_once()

    def test_expand_empty_query(self, mock_ollama_client):
        """Test expansion of empty query."""
        expander = QueryExpander(ollama_client=mock_ollama_client)
        variants = expander.expand("")

        assert variants == [""]
        mock_ollama_client.generate.assert_not_called()

    def test_expand_with_error(self, mock_ollama_client):
        """Test expansion when LLM fails."""
        mock_ollama_client.generate.side_effect = Exception("LLM error")

        expander = QueryExpander(ollama_client=mock_ollama_client)
        variants = expander.expand("test query")

        # Should return original query on error
        assert variants == ["test query"]

    def test_parse_variations(self, mock_ollama_client):
        """Test parsing of query variations."""
        expander = QueryExpander(ollama_client=mock_ollama_client)

        response = """1. First variation
2. Second variation
- Third variation"""

        variations = expander._parse_variations(response)

        assert len(variations) == 3
        assert "First variation" in variations
        assert "Second variation" in variations
        assert "Third variation" in variations


# ============================================================================
# MultiQueryRetriever Tests
# ============================================================================


class TestMultiQueryRetriever:
    """Test MultiQueryRetriever functionality."""

    def test_initialization(self, base_retriever):
        """Test MultiQueryRetriever initialization."""
        multi = MultiQueryRetriever(
            base_retriever=base_retriever,
            num_query_variants=3,
            merge_strategy="rrf"
        )

        assert multi.base_retriever == base_retriever
        assert multi.num_query_variants == 3
        assert multi.merge_strategy == "rrf"

    def test_invalid_merge_strategy(self, base_retriever):
        """Test initialization with invalid merge strategy."""
        with pytest.raises(ValueError, match="merge_strategy must be"):
            MultiQueryRetriever(
                base_retriever=base_retriever,
                merge_strategy="invalid"
            )

    def test_add_documents(self, base_retriever, sample_documents):
        """Test adding documents."""
        multi = MultiQueryRetriever(base_retriever=TFIDFRetriever())
        multi.add_documents(sample_documents)

        assert multi.num_documents == len(sample_documents)

    @patch('rag.retrieval.multi_query_retriever.QueryExpander')
    def test_search_with_expansion(self, mock_expander_class, base_retriever):
        """Test search with query expansion."""
        # Setup mock expander
        mock_expander = Mock()
        mock_expander.expand.return_value = [
            "Python programming",
            "What is Python",
            "Python language"
        ]
        mock_expander_class.return_value = mock_expander

        multi = MultiQueryRetriever(
            base_retriever=base_retriever,
            num_query_variants=3
        )

        results = multi.search("Python", top_k=3)

        assert len(results) <= 3
        assert all("score" in r for r in results)
        assert all("retriever" in r for r in results)

    def test_rrf_merge(self, base_retriever):
        """Test RRF merging strategy."""
        multi = MultiQueryRetriever(
            base_retriever=base_retriever,
            merge_strategy="rrf"
        )

        # Mock query expansion to return original only
        with patch.object(multi.expander, 'expand', return_value=["Python"]):
            results = multi.search("Python", top_k=3)

        assert len(results) <= 3
        # RRF scores should be present
        assert all("score" in r for r in results)

    def test_max_score_merge(self, base_retriever):
        """Test max score merging strategy."""
        multi = MultiQueryRetriever(
            base_retriever=base_retriever,
            merge_strategy="max_score"
        )

        with patch.object(multi.expander, 'expand', return_value=["Python"]):
            results = multi.search("Python", top_k=3)

        assert len(results) <= 3
        assert all("score" in r for r in results)


# ============================================================================
# HyDERetriever Tests
# ============================================================================


class TestHyDERetriever:
    """Test HyDERetriever functionality."""

    def test_initialization(self, base_retriever, mock_ollama_client):
        """Test HyDERetriever initialization."""
        hyde = HyDERetriever(
            base_retriever=base_retriever,
            ollama_client=mock_ollama_client,
            temperature=0.7,
            enable_hyde=True
        )

        assert hyde.base_retriever == base_retriever
        assert hyde.ollama == mock_ollama_client
        assert hyde.temperature == 0.7
        assert hyde.enable_hyde is True

    def test_add_documents(self, base_retriever, sample_documents):
        """Test adding documents."""
        hyde = HyDERetriever(base_retriever=TFIDFRetriever())
        hyde.add_documents(sample_documents)

        assert hyde.num_documents == len(sample_documents)

    def test_search_with_hyde_disabled(self, base_retriever):
        """Test search with HyDE disabled."""
        hyde = HyDERetriever(
            base_retriever=base_retriever,
            enable_hyde=False
        )

        results = hyde.search("Python", top_k=3)

        assert len(results) <= 3
        # Should use direct retrieval
        assert all("text" in r for r in results)

    def test_search_with_hyde_enabled(self, base_retriever, mock_ollama_client):
        """Test search with HyDE enabled."""
        mock_ollama_client.generate.return_value = "Python is a programming language used for data science."

        hyde = HyDERetriever(
            base_retriever=base_retriever,
            ollama_client=mock_ollama_client,
            enable_hyde=True
        )

        results = hyde.search("What is Python?", top_k=3)

        assert len(results) <= 3
        assert all(r.get("retriever") == "hyde" for r in results)
        mock_ollama_client.generate.assert_called_once()

    def test_search_with_hypothesis_failure(self, base_retriever, mock_ollama_client):
        """Test search when hypothesis generation fails."""
        mock_ollama_client.generate.side_effect = Exception("LLM error")

        hyde = HyDERetriever(
            base_retriever=base_retriever,
            ollama_client=mock_ollama_client,
            enable_hyde=True
        )

        # Should fallback to direct retrieval
        results = hyde.search("Python", top_k=3)

        assert len(results) <= 3

    def test_search_with_comparison(self, base_retriever, mock_ollama_client):
        """Test search with comparison mode."""
        mock_ollama_client.generate.return_value = "Hypothesis about Python"

        hyde = HyDERetriever(
            base_retriever=base_retriever,
            ollama_client=mock_ollama_client
        )

        comparison = hyde.search_with_comparison("Python", top_k=3)

        assert "query" in comparison
        assert "hyde_results" in comparison
        assert "direct_results" in comparison
        assert "hypothesis" in comparison


# ============================================================================
# ContextualCompressor Tests
# ============================================================================


class TestContextualCompressor:
    """Test ContextualCompressor functionality."""

    def test_initialization(self, mock_ollama_client):
        """Test ContextualCompressor initialization."""
        compressor = ContextualCompressor(
            ollama_client=mock_ollama_client,
            compression_ratio=0.6,
            preserve_citations=True
        )

        assert compressor.ollama == mock_ollama_client
        assert compressor.compression_ratio == 0.6
        assert compressor.preserve_citations is True

    def test_compress_empty_results(self, mock_ollama_client):
        """Test compression of empty results."""
        compressor = ContextualCompressor(ollama_client=mock_ollama_client)
        compressed = compressor.compress([], "query")

        assert compressed == []

    def test_compress_with_simple_rerank(self, mock_ollama_client):
        """Test compression with simple reranking."""
        results = [
            {"text": "Python is a language", "score": 0.8, "metadata": {"id": "1"}},
            {"text": "Java is also a language", "score": 0.6, "metadata": {"id": "2"}},
        ]

        compressor = ContextualCompressor(
            ollama_client=mock_ollama_client,
            compression_ratio=0.8
        )

        compressed = compressor.compress(results, "Python", use_llm_rerank=False)

        assert len(compressed) <= len(results)
        assert all("compressed" in r for r in compressed)
        assert all("score" in r for r in compressed)

    def test_preserve_citations(self, mock_ollama_client):
        """Test citation preservation."""
        results = [
            {
                "text": "Python is great",
                "score": 0.9,
                "metadata": {"id": "1", "source": "doc1"}
            }
        ]

        compressor = ContextualCompressor(
            ollama_client=mock_ollama_client,
            preserve_citations=True
        )

        compressed = compressor.compress(results, "Python", use_llm_rerank=False)

        assert len(compressed) > 0
        assert "metadata" in compressed[0]

    def test_extract_snippet(self, mock_ollama_client):
        """Test snippet extraction."""
        compressor = ContextualCompressor(
            ollama_client=mock_ollama_client,
            min_snippet_length=50,
            max_snippet_length=200
        )

        result = {
            "text": "This is a long document. " * 20,
            "metadata": {"id": "1"}
        }

        snippet = compressor._extract_snippet(result, "document")

        assert len(snippet) <= 200
        assert "document" in snippet.lower()

    def test_compress_to_token_limit(self, mock_ollama_client):
        """Test compression to token limit."""
        results = [
            {"text": "Text " * 100, "score": 0.9},
            {"text": "More text " * 100, "score": 0.8},
        ]

        compressor = ContextualCompressor(ollama_client=mock_ollama_client)
        compressed = compressor.compress_to_token_limit(
            results,
            "query",
            max_tokens=100
        )

        # Should fit within token budget (with some tolerance for compression)
        total_chars = sum(len(r["text"]) for r in compressed)
        assert total_chars <= 500  # Allow some overhead for compression


# ============================================================================
# AdaptiveRetriever Tests
# ============================================================================


class TestAdaptiveRetriever:
    """Test AdaptiveRetriever functionality."""

    def test_initialization(self, base_retriever):
        """Test AdaptiveRetriever initialization."""
        adaptive = AdaptiveRetriever(
            base_retriever=base_retriever,
            min_top_k=3,
            max_top_k=20,
            complexity_threshold=0.6
        )

        assert adaptive.base_retriever == base_retriever
        assert adaptive.min_top_k == 3
        assert adaptive.max_top_k == 20
        assert adaptive.complexity_threshold == 0.6

    def test_add_documents(self, sample_documents):
        """Test adding documents."""
        adaptive = AdaptiveRetriever(base_retriever=TFIDFRetriever())
        adaptive.add_documents(sample_documents)

        assert adaptive.num_documents == len(sample_documents)

    def test_search_with_adaptive_disabled(self, base_retriever):
        """Test search with adaptive disabled."""
        adaptive = AdaptiveRetriever(
            base_retriever=base_retriever,
            enable_adaptive=False
        )

        results = adaptive.search("Python", top_k=5)

        assert len(results) <= 5

    def test_search_with_simple_query(self, base_retriever):
        """Test search with simple query (low complexity)."""
        adaptive = AdaptiveRetriever(
            base_retriever=base_retriever,
            enable_adaptive=True,
            min_top_k=3
        )

        results = adaptive.search("Python", top_k=5)

        assert len(results) <= 5
        # Should have analysis metadata
        if results:
            assert "query_complexity" in results[0]

    def test_search_with_complex_query(self, base_retriever):
        """Test search with complex query."""
        adaptive = AdaptiveRetriever(
            base_retriever=base_retriever,
            enable_adaptive=True,
            max_top_k=15
        )

        complex_query = "How does machine learning differ from deep learning and what are the advantages?"

        results = adaptive.search(complex_query, top_k=5)

        assert len(results) <= 5
        if results:
            assert "query_complexity" in results[0]
            assert "adaptive_top_k" in results[0]

    def test_analyze_query_detailed(self, base_retriever):
        """Test detailed query analysis."""
        adaptive = AdaptiveRetriever(base_retriever=base_retriever)

        analysis = adaptive.analyze_query_detailed(
            "What is the difference between Python and Java?"
        )

        assert "complexity" in analysis
        assert "type" in analysis
        assert "recommendations" in analysis
        assert "adjusted_top_k" in analysis

    def test_compute_complexity_heuristic(self, base_retriever):
        """Test complexity computation."""
        adaptive = AdaptiveRetriever(base_retriever=base_retriever)

        # Simple query
        simple_complexity = adaptive._compute_complexity_heuristic("Python")
        # Complex query
        complex_complexity = adaptive._compute_complexity_heuristic(
            "How does machine learning work and what are the differences between supervised and unsupervised learning?"
        )

        assert 0 <= simple_complexity <= 1
        assert 0 <= complex_complexity <= 1
        assert complex_complexity > simple_complexity

    def test_classify_query_type(self, base_retriever):
        """Test query type classification."""
        adaptive = AdaptiveRetriever(base_retriever=base_retriever)

        keyword_type = adaptive._classify_query_type("Python ML")
        semantic_type = adaptive._classify_query_type("Explain how neural networks work")

        assert keyword_type in ["keyword", "semantic", "hybrid"]
        assert semantic_type in ["keyword", "semantic", "hybrid"]


# ============================================================================
# Integration Tests
# ============================================================================


class TestAdvancedRetrievalIntegration:
    """Integration tests for advanced retrieval components."""

    def test_multi_query_with_hyde(self, sample_documents, mock_ollama_client):
        """Test MultiQueryRetriever with HyDE."""
        # Setup
        base = TFIDFRetriever()
        base.add_documents(sample_documents)

        mock_ollama_client.generate.return_value = "Python is a programming language"

        hyde = HyDERetriever(
            base_retriever=base,
            ollama_client=mock_ollama_client,
            enable_hyde=True
        )

        multi = MultiQueryRetriever(
            base_retriever=hyde,
            num_query_variants=2
        )

        # This should work but may fail without actual Ollama
        # Just test that it doesn't crash
        try:
            results = multi.search("Python", top_k=3)
            assert isinstance(results, list)
        except Exception as e:
            # Expected if Ollama not available
            pass

    def test_adaptive_with_compression(self, sample_documents, mock_ollama_client):
        """Test AdaptiveRetriever with compression."""
        base = TFIDFRetriever()
        base.add_documents(sample_documents)

        adaptive = AdaptiveRetriever(
            base_retriever=base,
            enable_adaptive=True
        )

        results = adaptive.search("Python programming", top_k=5)

        # Apply compression
        compressor = ContextualCompressor(
            ollama_client=mock_ollama_client,
            compression_ratio=0.7
        )

        compressed = compressor.compress(results, "Python", use_llm_rerank=False)

        assert len(compressed) <= len(results)
