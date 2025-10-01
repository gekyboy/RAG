"""
Multi-turn conversation handler with context management.

This module manages conversation history, context window limits,
and automatic summarization for multi-turn RAG conversations.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field
from enum import Enum

from ..core.logger import get_logger
from ..core.config import OllamaConfig
from ..core.exceptions import GenerationError
from ..core.ollama_client import OllamaClient

logger = get_logger(__name__)


class ConversationState(str, Enum):
    """State of the conversation."""
    ON_TOPIC = "on_topic"
    OFF_TOPIC = "off_topic"
    CLARIFICATION_NEEDED = "clarification_needed"
    COMPLETED = "completed"


class ConversationConfig(BaseModel):
    """Configuration for conversation management."""

    max_context_turns: int = Field(
        default=5,
        description="Maximum turns to keep in context",
        ge=1,
        le=20
    )
    summarize_after_n_turns: int = Field(
        default=10,
        description="Summarize history after N turns",
        ge=2
    )
    max_tokens_per_turn: int = Field(
        default=500,
        description="Max tokens per turn",
        ge=50
    )
    track_conversation_state: bool = Field(
        default=True,
        description="Track conversation state (on/off topic)"
    )
    enable_auto_summarization: bool = Field(
        default=True,
        description="Enable automatic history summarization"
    )


class ConversationTurn(BaseModel):
    """A single turn in the conversation."""

    turn_id: int = Field(description="Turn number (1-indexed)")
    timestamp: datetime = Field(default_factory=datetime.now)
    user_message: str = Field(description="User query/message")
    assistant_response: str = Field(description="Assistant response")
    contexts_used: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Contexts retrieved for this turn"
    )
    state: ConversationState = Field(
        default=ConversationState.ON_TOPIC,
        description="State of conversation at this turn"
    )


class ConversationHistory(BaseModel):
    """Complete conversation history."""

    conversation_id: str = Field(description="Unique conversation identifier")
    turns: List[ConversationTurn] = Field(
        default_factory=list,
        description="List of conversation turns"
    )
    summary: Optional[str] = Field(
        default=None,
        description="Summary of conversation so far"
    )
    created_at: datetime = Field(default_factory=datetime.now)
    last_updated: datetime = Field(default_factory=datetime.now)


class ConversationHandler:
    """
    Manages multi-turn conversations with context management.

    Handles conversation history, context window limits, automatic
    summarization, and conversation state tracking.
    """

    SUMMARIZATION_PROMPT = """Summarize the following conversation history concisely.
Focus on key questions asked, main topics discussed, and important information provided.
Keep the summary under 200 words.

Conversation history:
{history}

Provide a concise summary:"""

    STATE_DETECTION_PROMPT = """Analyze the conversation state.

Previous conversation summary:
{summary}

Current user message:
{message}

Determine if:
1. ON_TOPIC: Message relates to previous discussion
2. OFF_TOPIC: Message is unrelated to previous discussion
3. CLARIFICATION_NEEDED: Message is unclear or ambiguous
4. COMPLETED: User indicates conversation is done

Respond ONLY with valid JSON:
{{
    "state": "on_topic",
    "confidence": 0.9,
    "explanation": "Brief explanation"
}}
"""

    def __init__(
        self,
        config: Optional[ConversationConfig] = None,
        ollama_config: Optional[OllamaConfig] = None
    ):
        """
        Initialize conversation handler.

        Args:
            config: Conversation configuration
            ollama_config: Ollama client configuration

        Example:
            >>> handler = ConversationHandler()
            >>> history = handler.create_conversation("conv_001")
        """
        self.config = config or ConversationConfig()
        self.client = OllamaClient(ollama_config)
        self.conversations: Dict[str, ConversationHistory] = {}

    def create_conversation(self, conversation_id: str) -> ConversationHistory:
        """
        Create a new conversation.

        Args:
            conversation_id: Unique identifier for conversation

        Returns:
            New ConversationHistory object

        Example:
            >>> handler = ConversationHandler()
            >>> history = handler.create_conversation("conv_001")
        """
        history = ConversationHistory(conversation_id=conversation_id)
        self.conversations[conversation_id] = history
        logger.info(f"Created conversation: {conversation_id}")
        return history

    def add_turn(
        self,
        conversation_id: str,
        user_message: str,
        assistant_response: str,
        contexts: Optional[List[Dict[str, Any]]] = None
    ) -> ConversationTurn:
        """
        Add a turn to the conversation.

        Args:
            conversation_id: Conversation identifier
            user_message: User's message
            assistant_response: Assistant's response
            contexts: Contexts used for this turn

        Returns:
            The created ConversationTurn

        Raises:
            ValueError: If conversation doesn't exist

        Example:
            >>> handler = ConversationHandler()
            >>> handler.create_conversation("conv_001")
            >>> turn = handler.add_turn("conv_001", "What is X?", "X is Y")
        """
        if conversation_id not in self.conversations:
            raise ValueError(f"Conversation not found: {conversation_id}")

        history = self.conversations[conversation_id]

        # Detect conversation state
        state = self._detect_state(history, user_message)

        # Create turn
        turn = ConversationTurn(
            turn_id=len(history.turns) + 1,
            user_message=user_message,
            assistant_response=assistant_response,
            contexts_used=contexts or [],
            state=state
        )

        # Add to history
        history.turns.append(turn)
        history.last_updated = datetime.now()

        logger.info(
            f"Added turn {turn.turn_id} to {conversation_id} "
            f"(state: {state})"
        )

        # Check if summarization needed
        if (self.config.enable_auto_summarization and
            len(history.turns) % self.config.summarize_after_n_turns == 0):
            self._summarize_history(history)

        return turn

    def get_context_window(
        self,
        conversation_id: str,
        max_turns: Optional[int] = None
    ) -> List[ConversationTurn]:
        """
        Get recent conversation context window.

        Args:
            conversation_id: Conversation identifier
            max_turns: Maximum turns to include (default from config)

        Returns:
            List of recent turns

        Example:
            >>> handler = ConversationHandler()
            >>> context = handler.get_context_window("conv_001")
        """
        if conversation_id not in self.conversations:
            return []

        history = self.conversations[conversation_id]
        max_turns = max_turns or self.config.max_context_turns

        # Return most recent turns
        return history.turns[-max_turns:]

    def build_context_prompt(
        self,
        conversation_id: str,
        current_query: str
    ) -> str:
        """
        Build prompt with conversation context.

        Args:
            conversation_id: Conversation identifier
            current_query: Current user query

        Returns:
            Formatted prompt with conversation context

        Example:
            >>> handler = ConversationHandler()
            >>> prompt = handler.build_context_prompt("conv_001", "What about Y?")
        """
        if conversation_id not in self.conversations:
            return current_query

        history = self.conversations[conversation_id]

        # Get recent context
        recent_turns = self.get_context_window(conversation_id)

        if not recent_turns and not history.summary:
            return current_query

        # Build context string
        context_parts = []

        # Add summary if exists
        if history.summary:
            context_parts.append(f"Conversation summary: {history.summary}")

        # Add recent turns
        if recent_turns:
            context_parts.append("\nRecent conversation:")
            for turn in recent_turns:
                context_parts.append(f"User: {turn.user_message}")
                context_parts.append(f"Assistant: {turn.assistant_response}")

        # Add current query
        context_parts.append(f"\nCurrent question: {current_query}")

        return "\n".join(context_parts)

    def _detect_state(
        self,
        history: ConversationHistory,
        message: str
    ) -> ConversationState:
        """Detect conversation state for current message."""
        if not self.config.track_conversation_state:
            return ConversationState.ON_TOPIC

        # If first turn, always on-topic
        if not history.turns:
            return ConversationState.ON_TOPIC

        # Check for completion indicators
        completion_keywords = [
            "thank", "thanks", "bye", "goodbye", "done",
            "grazie", "ciao", "arrivederci", "basta"
        ]
        if any(kw in message.lower() for kw in completion_keywords):
            return ConversationState.COMPLETED

        # Check for clarification needs (very short or vague)
        if len(message.strip()) < 10:
            return ConversationState.CLARIFICATION_NEEDED

        # Use LLM for more sophisticated state detection
        try:
            summary = history.summary or self._create_quick_summary(history)

            prompt = self.STATE_DETECTION_PROMPT.format(
                summary=summary,
                message=message
            )

            result = self.client.generate_json(prompt, temperature=0.0)
            state_str = result.get("state", "on_topic")

            return ConversationState(state_str)

        except Exception as e:
            logger.error(f"State detection failed: {e}")
            return ConversationState.ON_TOPIC

    def _summarize_history(self, history: ConversationHistory) -> None:
        """Summarize conversation history."""
        try:
            # Format history for summarization
            history_text = []
            for turn in history.turns:
                history_text.append(f"User: {turn.user_message}")
                history_text.append(f"Assistant: {turn.assistant_response}")

            history_str = "\n".join(history_text)

            # Generate summary
            prompt = self.SUMMARIZATION_PROMPT.format(history=history_str)
            summary = self.client.generate(
                prompt=prompt,
                temperature=0.3
            )

            history.summary = summary.strip()
            logger.info(
                f"Summarized conversation {history.conversation_id} "
                f"({len(history.turns)} turns)"
            )

        except Exception as e:
            logger.error(f"Summarization failed: {e}")

    def _create_quick_summary(self, history: ConversationHistory) -> str:
        """Create quick summary from recent turns."""
        recent = history.turns[-3:] if len(history.turns) >= 3 else history.turns

        topics = []
        for turn in recent:
            # Extract first sentence of user message as topic
            first_sentence = turn.user_message.split('.')[0]
            topics.append(first_sentence)

        return "Discussion about: " + "; ".join(topics)

    def get_conversation(self, conversation_id: str) -> Optional[ConversationHistory]:
        """Get conversation history by ID."""
        return self.conversations.get(conversation_id)

    def clear_conversation(self, conversation_id: str) -> None:
        """Clear a conversation from memory."""
        if conversation_id in self.conversations:
            del self.conversations[conversation_id]
            logger.info(f"Cleared conversation: {conversation_id}")

    def close(self) -> None:
        """Close Ollama client."""
        self.client.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
        return False
