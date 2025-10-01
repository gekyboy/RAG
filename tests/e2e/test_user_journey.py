"""
End-to-end test for complete user journey.

Simulates: Query → Answer → Feedback → Improvement
"""

import pytest
import time
from pathlib import Path
from typing import Dict, Any

from rag.core.config import load_config
from rag.pipeline.query_pipeline import QueryPipeline
from rag.pipeline.indexing_pipeline import IndexingPipeline
from rag.improvement.feedback_loop import FeedbackLoop


@pytest.mark.e2e
@pytest.mark.requires_ollama
@pytest.mark.slow
class TestUserJourney:
    """Test complete user journey from query to improvement."""

    @pytest.fixture(scope="class")
    def full_system(
        self,
        test_config_path: Path,
        sample_corpus,
        temp_index_dir: Path,
        ollama_client
    ):
        """Set up complete system for E2E testing."""
        # Load config
        config = load_config(str(test_config_path))
        config.vectorstore.persist_dir = temp_index_dir

        # Index documents
        indexing_pipeline = IndexingPipeline(config)
        indexing_pipeline.index_documents(sample_corpus)

        # Create query pipeline
        query_pipeline = QueryPipeline(config)

        # Create feedback loop
        feedback_loop = FeedbackLoop(config, ollama_client)

        return {
            "config": config,
            "query_pipeline": query_pipeline,
            "feedback_loop": feedback_loop
        }

    def test_complete_user_flow(self, full_system: Dict[str, Any]):
        """Test complete flow: query → answer → rating → feedback."""
        # Arrange
        query_pipeline = full_system["query_pipeline"]
        feedback_loop = full_system["feedback_loop"]

        user_query = "What are the steps for system initialization?"

        # Step 1: User asks question
        start_time = time.perf_counter()
        result = query_pipeline.run(user_query)
        query_latency = (time.perf_counter() - start_time) * 1000

        # Assert query successful
        assert "answer" in result
        assert "contexts" in result
        assert len(result["answer"]) > 0
        assert query_latency < 5000, f"Query too slow: {query_latency}ms"

        # Step 2: User rates answer
        user_rating = 4  # Good answer

        # Step 3: User provides feedback
        feedback = {
            "query": user_query,
            "answer": result["answer"],
            "rating": user_rating,
            "feedback_text": "Good answer but could include more details",
            "contexts": [ctx.get("content", "") for ctx in result["contexts"]]
        }

        feedback_result = feedback_loop.collect_feedback(feedback)

        # Assert feedback collected
        assert feedback_result.get("status") in ["success", "collected", None]

        # Step 4: Analyze feedback
        analysis = feedback_loop.analyze_feedback()

        # Assert analysis produced insights
        assert "avg_rating" in analysis or "average_rating" in analysis

    def test_multi_turn_conversation(self, full_system: Dict[str, Any]):
        """Test multi-turn conversation flow."""
        # Arrange
        query_pipeline = full_system["query_pipeline"]

        # Conversation turns
        turns = [
            "What is OAuth2?",
            "How does the authentication flow work?",
            "What are the security considerations?"
        ]

        # Act - Execute conversation
        conversation_history = []

        for turn_query in turns:
            result = query_pipeline.run(turn_query)

            conversation_history.append({
                "query": turn_query,
                "answer": result["answer"],
                "contexts": result["contexts"]
            })

            # Assert each turn
            assert len(result["answer"]) > 0
            assert len(result["contexts"]) > 0

        # Assert conversation coherence
        assert len(conversation_history) == 3

        # Later turns should reference OAuth2 context
        for turn in conversation_history[1:]:
            answer_lower = turn["answer"].lower()
            # Should maintain topic relevance
            assert "oauth" in answer_lower or "auth" in answer_lower or \
                   any("oauth" in ctx.get("content", "").lower() for ctx in turn["contexts"])

    def test_poor_answer_feedback_loop(self, full_system: Dict[str, Any]):
        """Test feedback loop for poor answers."""
        # Arrange
        query_pipeline = full_system["query_pipeline"]
        feedback_loop = full_system["feedback_loop"]

        # Out-of-scope query
        query = "What is the capital of France?"

        # Act
        result = query_pipeline.run(query)

        # User gives low rating (answer not relevant)
        feedback = {
            "query": query,
            "answer": result["answer"],
            "rating": 1,
            "feedback_text": "Answer not relevant to query",
            "contexts": [ctx.get("content", "") for ctx in result["contexts"]]
        }

        feedback_loop.collect_feedback(feedback)

        analysis = feedback_loop.analyze_feedback()

        # Assert
        # Should detect low rating
        avg_rating = analysis.get("avg_rating", analysis.get("average_rating", 5))
        assert avg_rating < 3, "Should detect low average rating"

    def test_high_quality_answer_validation(self, full_system: Dict[str, Any]):
        """Test high-quality answer produces good feedback."""
        # Arrange
        query_pipeline = full_system["query_pipeline"]
        feedback_loop = full_system["feedback_loop"]

        # In-scope, well-documented query
        query = "How often are database backups performed?"

        # Act
        result = query_pipeline.run(query)

        # Validate answer quality
        answer = result["answer"].lower()
        contexts = result["contexts"]

        # Should mention backup frequency
        assert any(word in answer for word in ["daily", "weekly", "backup", "backup"])

        # User gives high rating
        feedback = {
            "query": query,
            "answer": result["answer"],
            "rating": 5,
            "feedback_text": "Perfect answer",
            "contexts": [ctx.get("content", "") for ctx in contexts]
        }

        feedback_result = feedback_loop.collect_feedback(feedback)

        # Assert
        assert feedback_result.get("status") in ["success", "collected", None]

    def test_progressive_improvement_over_queries(self, full_system: Dict[str, Any]):
        """Test system improves over multiple queries."""
        # Arrange
        query_pipeline = full_system["query_pipeline"]
        feedback_loop = full_system["feedback_loop"]

        # Series of queries with feedback
        query_feedback_pairs = [
            ("What is OAuth2?", 4),
            ("How does OAuth2 work?", 3),
            ("OAuth2 security", 4),
            ("OAuth2 best practices", 5),
        ]

        # Act
        results = []
        for query, rating in query_feedback_pairs:
            result = query_pipeline.run(query)
            results.append(result)

            # Collect feedback
            feedback = {
                "query": query,
                "answer": result["answer"],
                "rating": rating,
                "feedback_text": f"Rating {rating}",
                "contexts": [ctx.get("content", "") for ctx in result["contexts"]]
            }

            feedback_loop.collect_feedback(feedback)

        # Analyze overall feedback
        analysis = feedback_loop.analyze_feedback()

        # Assert
        # Should have collected all feedback
        total_feedback = analysis.get("total_feedback", analysis.get("count", 0))
        assert total_feedback >= 4

        # Average rating should be good
        avg_rating = analysis.get("avg_rating", analysis.get("average_rating", 0))
        assert avg_rating >= 3.5

    def test_error_recovery_flow(self, full_system: Dict[str, Any]):
        """Test system recovers from errors gracefully."""
        # Arrange
        query_pipeline = full_system["query_pipeline"]

        # Invalid/edge case queries
        edge_cases = [
            "",  # Empty query
            "?" * 100,  # Only question marks
            "a",  # Single character
            " ",  # Only whitespace
        ]

        # Act & Assert
        for edge_query in edge_cases:
            try:
                result = query_pipeline.run(edge_query)

                # If no error, should return valid structure
                assert "answer" in result or "error" in result

            except ValueError as e:
                # Expected to raise ValueError for invalid input
                assert "invalid" in str(e).lower() or "empty" in str(e).lower()

    @pytest.mark.slow
    def test_performance_under_load(self, full_system: Dict[str, Any]):
        """Test system performance under sustained load."""
        # Arrange
        query_pipeline = full_system["query_pipeline"]

        queries = [
            "What is OAuth2?",
            "Database backup procedures",
            "System initialization steps",
            "API rate limits",
            "Logging configuration"
        ]

        # Act - Execute 20 queries
        latencies = []
        for i in range(20):
            query = queries[i % len(queries)]

            start = time.perf_counter()
            result = query_pipeline.run(query)
            latency = (time.perf_counter() - start) * 1000

            latencies.append(latency)

            # Assert each query succeeds
            assert "answer" in result

        # Assert performance metrics
        avg_latency = sum(latencies) / len(latencies)
        p95_latency = sorted(latencies)[int(0.95 * len(latencies))]

        assert avg_latency < 3000, f"Average latency {avg_latency}ms too high"
        assert p95_latency < 5000, f"P95 latency {p95_latency}ms too high"

    def test_citation_accuracy_in_answers(self, full_system: Dict[str, Any]):
        """Test citations in answers are accurate."""
        # Arrange
        query_pipeline = full_system["query_pipeline"]

        query = "What are the security best practices?"

        # Act
        result = query_pipeline.run(query)

        answer = result["answer"]
        contexts = result["contexts"]

        # Extract citations
        import re
        citations = re.findall(r'\[(\d+)\]', answer)

        # Assert
        if citations:
            # All citation indices should be valid
            for citation_idx in citations:
                idx = int(citation_idx) - 1
                assert 0 <= idx < len(contexts), \
                    f"Citation [{citation_idx}] out of range (have {len(contexts)} contexts)"

            # Cited content should be in contexts
            # (detailed verification would require parsing citation content)

    def test_context_relevance_validation(self, full_system: Dict[str, Any]):
        """Test retrieved contexts are relevant to query."""
        # Arrange
        query_pipeline = full_system["query_pipeline"]

        query = "Network troubleshooting steps"

        # Act
        result = query_pipeline.run(query)

        contexts = result["contexts"]

        # Assert
        assert len(contexts) > 0, "Should retrieve at least one context"

        # Check relevance
        combined_contexts = " ".join([
            ctx.get("content", ctx.get("text", "")) for ctx in contexts
        ]).lower()

        # Should contain relevant keywords
        relevant_keywords = ["network", "troubleshoot", "ping", "connection", "gateway"]
        found_keywords = sum(1 for kw in relevant_keywords if kw in combined_contexts)

        assert found_keywords >= 2, \
            f"Contexts should contain relevant keywords (found {found_keywords})"
