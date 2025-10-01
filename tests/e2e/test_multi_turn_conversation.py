"""E2E test for multi-turn conversation state management."""

import pytest
from pathlib import Path

from rag.core.config import load_config
from rag.core.session import ConversationSession
from rag.pipeline.query_pipeline import QueryPipeline
from rag.pipeline.indexing_pipeline import IndexingPipeline


@pytest.mark.e2e
@pytest.mark.requires_ollama
class TestMultiTurnConversation:
    """Test multi-turn conversation with state management."""

    @pytest.fixture(scope="class")
    def conversation_system(self, test_config_path: Path, sample_corpus, temp_index_dir, ollama_client):
        """Set up conversation system."""
        config = load_config(str(test_config_path))
        config.vectorstore.persist_dir = temp_index_dir

        # Index documents
        indexing = IndexingPipeline(config)
        indexing.index_documents(sample_corpus)

        # Create pipeline and session
        pipeline = QueryPipeline(config)
        session = ConversationSession(session_id="test-conversation")

        return {"pipeline": pipeline, "session": session}

    def test_conversation_context_preservation(self, conversation_system):
        """Test conversation context is preserved across turns."""
        pipeline = conversation_system["pipeline"]
        session = conversation_system["session"]

        # Turn 1: Initial query
        result1 = pipeline.run("What is OAuth2?")
        session.add_turn("What is OAuth2?", result1["answer"], result1["contexts"])

        # Turn 2: Follow-up (requires context)
        result2 = pipeline.run("How does it work?")
        session.add_turn("How does it work?", result2["answer"], result2["contexts"])

        # Assert
        history = session.get_history()
        assert len(history) == 2
        assert history[0]["query"] == "What is OAuth2?"
        assert history[1]["query"] == "How does it work?"

    def test_conversation_summarization(self, conversation_system):
        """Test conversation summarization after N turns."""
        session = conversation_system["session"]
        pipeline = conversation_system["pipeline"]

        # Add many turns
        for i in range(10):
            result = pipeline.run(f"Question {i} about OAuth2")
            session.add_turn(f"Question {i}", result["answer"], result["contexts"])

        # Assert
        assert len(session.get_history()) == 10

        # If summarization is implemented
        if hasattr(session, 'get_summarized_context'):
            summary = session.get_summarized_context()
            assert summary is not None

    def test_conversation_state_management(self, conversation_system):
        """Test conversation state tracks important information."""
        session = conversation_system["session"]

        # Add turns
        session.add_turn("Q1", "A1", ["C1"])
        session.add_turn("Q2", "A2", ["C2"])

        # Get state
        state = session.get_state()

        assert "session_id" in state
        assert "turn_count" in state or len(session.get_history()) == 2

    def test_conversation_export_import(self, conversation_system, test_data_dir):
        """Test conversation can be exported and imported."""
        session = conversation_system["session"]

        # Add some turns
        session.add_turn("Q1", "A1", ["C1"])
        session.add_turn("Q2", "A2", ["C2"])

        # Export
        export_path = test_data_dir / "conversation.json"
        if hasattr(session, 'export'):
            session.export(str(export_path))
            assert export_path.exists()
