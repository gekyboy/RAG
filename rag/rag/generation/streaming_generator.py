"""
Enhanced streaming generator with comprehensive metrics tracking.

This module provides token-by-token streaming with detailed metrics
including TTFT, tokens/sec, and metadata chunks.
"""

import time
import json
from typing import Iterator, Dict, Any, List, Optional
from pydantic import BaseModel, Field
from dataclasses import dataclass, field

from ..core.logger import get_logger
from ..core.config import OllamaConfig, LLMConfig
from ..core.exceptions import GenerationError
from ..core.ollama_client import OllamaClient

logger = get_logger(__name__)


class StreamingConfig(BaseModel):
    """Configuration for enhanced streaming."""

    track_metrics: bool = Field(
        default=True,
        description="Track streaming metrics"
    )
    emit_metadata_chunks: bool = Field(
        default=True,
        description="Emit metadata chunks with contexts and scores"
    )
    include_citations_inline: bool = Field(
        default=True,
        description="Include citation markers in stream"
    )
    buffer_size: int = Field(
        default=1,
        description="Token buffer size (1 = no buffering)",
        ge=1
    )


@dataclass
class StreamingMetrics:
    """Metrics tracked during streaming generation."""

    start_time: float = field(default_factory=time.time)
    first_token_time: Optional[float] = None
    end_time: Optional[float] = None
    total_tokens: int = 0
    tokens_per_second: float = 0.0
    time_to_first_token: float = 0.0  # TTFT in seconds
    total_duration: float = 0.0

    def record_first_token(self) -> None:
        """Record when first token was received."""
        if self.first_token_time is None:
            self.first_token_time = time.time()
            self.time_to_first_token = self.first_token_time - self.start_time

    def record_token(self) -> None:
        """Record a token was received."""
        self.total_tokens += 1

    def finalize(self) -> None:
        """Finalize metrics at end of generation."""
        self.end_time = time.time()
        self.total_duration = self.end_time - self.start_time

        if self.total_duration > 0:
            self.tokens_per_second = self.total_tokens / self.total_duration

    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary."""
        return {
            "total_tokens": self.total_tokens,
            "tokens_per_second": round(self.tokens_per_second, 2),
            "time_to_first_token_ms": round(self.time_to_first_token * 1000, 2),
            "total_duration_ms": round(self.total_duration * 1000, 2)
        }


class StreamChunk(BaseModel):
    """A chunk emitted during streaming."""

    type: str = Field(description="Chunk type: token, metadata, metrics")
    content: str = Field(default="", description="Token content for token chunks")
    data: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Data for metadata/metrics chunks"
    )


class EnhancedStreamingGenerator:
    """
    Enhanced streaming generator with comprehensive metrics.

    Provides token-by-token streaming with TTFT tracking, tokens/sec
    calculation, and optional metadata chunks for contexts and quality scores.
    """

    def __init__(
        self,
        ollama_config: Optional[OllamaConfig] = None,
        llm_config: Optional[LLMConfig] = None,
        streaming_config: Optional[StreamingConfig] = None
    ):
        """
        Initialize enhanced streaming generator.

        Args:
            ollama_config: Ollama client configuration
            llm_config: LLM generation configuration
            streaming_config: Streaming-specific configuration

        Example:
            >>> generator = EnhancedStreamingGenerator()
            >>> for chunk in generator.generate_stream(prompt):
            ...     print(chunk.content, end='', flush=True)
        """
        self.client = OllamaClient(ollama_config)
        self.llm_config = llm_config or LLMConfig()
        self.config = streaming_config or StreamingConfig()

    def generate_stream(
        self,
        prompt: str,
        contexts: Optional[List[Dict[str, Any]]] = None,
        temperature: Optional[float] = None
    ) -> Iterator[StreamChunk]:
        """
        Generate response with enhanced streaming.

        Args:
            prompt: Input prompt
            contexts: Retrieved contexts (for metadata emission)
            temperature: Override temperature

        Yields:
            StreamChunk objects (tokens, metadata, metrics)

        Example:
            >>> generator = EnhancedStreamingGenerator()
            >>> for chunk in generator.generate_stream("What is X?"):
            ...     if chunk.type == "token":
            ...         print(chunk.content, end='')
            ...     elif chunk.type == "metrics":
            ...         print(f"\\nMetrics: {chunk.data}")
        """
        metrics = StreamingMetrics()

        try:
            # Emit metadata chunk first (if enabled and contexts provided)
            if self.config.emit_metadata_chunks and contexts:
                yield self._create_metadata_chunk(contexts)

            # Get model
            model = self.llm_config.model or self.client.config.generation_model

            # Start streaming generation
            token_stream = self.client.generate(
                prompt=prompt,
                model=model,
                temperature=temperature or self.llm_config.temperature,
                top_p=self.llm_config.top_p,
                max_tokens=self.llm_config.max_tokens,
                stream=True
            )

            # Stream tokens with metrics tracking
            for token in token_stream:
                if not token:
                    continue

                # Record first token timing
                if metrics.total_tokens == 0:
                    metrics.record_first_token()

                # Record token
                metrics.record_token()

                # Emit token chunk
                yield StreamChunk(type="token", content=token)

            # Finalize metrics
            metrics.finalize()

            # Emit metrics chunk
            if self.config.track_metrics:
                yield self._create_metrics_chunk(metrics)

            logger.info(
                f"Streaming complete: {metrics.total_tokens} tokens, "
                f"TTFT: {metrics.time_to_first_token*1000:.0f}ms, "
                f"Speed: {metrics.tokens_per_second:.1f} tok/s"
            )

        except Exception as e:
            logger.error(f"Streaming generation failed: {e}")
            raise GenerationError(
                "Error during streaming generation",
                details={"error": str(e)}
            )

    def generate_stream_with_citations(
        self,
        prompt: str,
        contexts: List[Dict[str, Any]],
        temperature: Optional[float] = None
    ) -> Iterator[StreamChunk]:
        """
        Generate stream with inline citation support.

        This method ensures citation markers like [1], [2] are properly
        included in the stream without breaking tokens.

        Args:
            prompt: Input prompt
            contexts: Retrieved contexts
            temperature: Override temperature

        Yields:
            StreamChunk objects with citation markers preserved

        Example:
            >>> generator = EnhancedStreamingGenerator()
            >>> for chunk in generator.generate_stream_with_citations(prompt, contexts):
            ...     if chunk.type == "token":
            ...         print(chunk.content, end='')
        """
        # Ensure prompt requests citations
        if self.config.include_citations_inline:
            if "[" not in prompt:  # Simple check if citations mentioned
                prompt += "\n\nInclude citations like [1], [2] from the contexts."

        # Use regular streaming
        yield from self.generate_stream(prompt, contexts, temperature)

    def _create_metadata_chunk(
        self,
        contexts: List[Dict[str, Any]]
    ) -> StreamChunk:
        """Create metadata chunk with context information."""
        metadata = {
            "contexts": [
                {
                    "index": i,
                    "score": ctx.get("score", 0.0),
                    "source": ctx.get("metadata", {}).get("source", "Unknown"),
                    "doc_id": ctx.get("metadata", {}).get("doc_id", ""),
                    "quality_score": ctx.get("quality_score"),
                    "text_preview": ctx.get("text", "")[:100] + "..."
                }
                for i, ctx in enumerate(contexts)
            ]
        }

        return StreamChunk(type="metadata", data=metadata)

    def _create_metrics_chunk(self, metrics: StreamingMetrics) -> StreamChunk:
        """Create metrics chunk."""
        return StreamChunk(type="metrics", data=metrics.to_dict())

    def generate_complete(
        self,
        prompt: str,
        temperature: Optional[float] = None
    ) -> tuple[str, StreamingMetrics]:
        """
        Generate complete response (non-streaming) with metrics.

        Args:
            prompt: Input prompt
            temperature: Override temperature

        Returns:
            (complete_response, metrics)

        Example:
            >>> generator = EnhancedStreamingGenerator()
            >>> response, metrics = generator.generate_complete("What is X?")
            >>> print(f"Response: {response}")
            >>> print(f"Tokens: {metrics.total_tokens}")
        """
        metrics = StreamingMetrics()
        tokens = []

        try:
            # Use streaming internally to track metrics
            model = self.llm_config.model or self.client.config.generation_model

            token_stream = self.client.generate(
                prompt=prompt,
                model=model,
                temperature=temperature or self.llm_config.temperature,
                top_p=self.llm_config.top_p,
                max_tokens=self.llm_config.max_tokens,
                stream=True
            )

            for token in token_stream:
                if not token:
                    continue

                if metrics.total_tokens == 0:
                    metrics.record_first_token()

                metrics.record_token()
                tokens.append(token)

            metrics.finalize()

            response = "".join(tokens)

            logger.info(
                f"Generation complete: {metrics.total_tokens} tokens, "
                f"TTFT: {metrics.time_to_first_token*1000:.0f}ms"
            )

            return response, metrics

        except Exception as e:
            logger.error(f"Generation failed: {e}")
            raise GenerationError(
                "Error during generation",
                details={"error": str(e)}
            )

    def stream_to_string(
        self,
        stream: Iterator[StreamChunk],
        include_metadata: bool = False
    ) -> tuple[str, Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        Consume stream and return complete string with metadata.

        Args:
            stream: Stream of chunks
            include_metadata: Whether to collect metadata

        Returns:
            (complete_text, metadata_dict, metrics_dict)

        Example:
            >>> generator = EnhancedStreamingGenerator()
            >>> stream = generator.generate_stream(prompt, contexts)
            >>> text, metadata, metrics = generator.stream_to_string(stream, True)
        """
        tokens = []
        metadata = None
        metrics = None

        for chunk in stream:
            if chunk.type == "token":
                tokens.append(chunk.content)
            elif chunk.type == "metadata" and include_metadata:
                metadata = chunk.data
            elif chunk.type == "metrics" and include_metadata:
                metrics = chunk.data

        return "".join(tokens), metadata, metrics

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
