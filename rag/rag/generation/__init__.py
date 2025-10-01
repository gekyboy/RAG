"""
Generation module - Generazione prompt e validazione risposte.

Fornisce prompt builder, LLM generator, response validator,
e advanced features (self-reflection, citation verification, source scoring,
conversation handling, enhanced streaming).
"""

from .prompt_builder import PromptBuilder, PromptTemplate
from .llm_generator import LLMGenerator
from .validator import ResponseValidator, EnhancedValidationConfig, ValidationReport
from .self_reflection import SelfReflectionValidator, ReflectionConfig, CritiqueResult
from .citation_verifier import CitationVerifier, CitationConfig, CitationVerificationResult, Claim
from .source_scorer import SourceScorer, SourceScoringConfig, SourceQualityScore
from .conversation_handler import ConversationHandler, ConversationConfig, ConversationHistory, ConversationTurn
from .streaming_generator import EnhancedStreamingGenerator, StreamingConfig, StreamChunk, StreamingMetrics

__all__ = [
    # Core components
    "PromptBuilder",
    "PromptTemplate",
    "LLMGenerator",
    "ResponseValidator",
    "EnhancedValidationConfig",
    "ValidationReport",
    # Self-reflection
    "SelfReflectionValidator",
    "ReflectionConfig",
    "CritiqueResult",
    # Citation verification
    "CitationVerifier",
    "CitationConfig",
    "CitationVerificationResult",
    "Claim",
    # Source scoring
    "SourceScorer",
    "SourceScoringConfig",
    "SourceQualityScore",
    # Conversation handling
    "ConversationHandler",
    "ConversationConfig",
    "ConversationHistory",
    "ConversationTurn",
    # Enhanced streaming
    "EnhancedStreamingGenerator",
    "StreamingConfig",
    "StreamChunk",
    "StreamingMetrics",
]
