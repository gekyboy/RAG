"""
LLM Generator per generazione risposte RAG.
"""

from typing import Optional, Iterator

from ..core.logger import get_logger
from ..core.ollama_client import OllamaClient
from ..core.config import OllamaConfig, LLMConfig
from ..core.exceptions import GenerationError

logger = get_logger(__name__)


class LLMGenerator:
    """
    Generator per risposte LLM via Ollama.

    Supporta generazione standard e streaming.
    """

    def __init__(
        self,
        ollama_config: Optional[OllamaConfig] = None,
        llm_config: Optional[LLMConfig] = None,
    ):
        """
        Inizializza LLM generator.

        Args:
            ollama_config: Configurazione Ollama
            llm_config: Configurazione LLM

        Example:
            >>> generator = LLMGenerator()
            >>> response = generator.generate("Prompt here")
        """
        self.client = OllamaClient(ollama_config)
        self.config = llm_config or LLMConfig()

    def generate(self, prompt: str, stream: bool = False) -> str:
        """
        Genera risposta da prompt.

        Args:
            prompt: Prompt input
            stream: Se True, ritorna generator

        Returns:
            Risposta generata (o generator se stream=True)

        Raises:
            GenerationError: Se generazione fallisce

        Example:
            >>> generator = LLMGenerator()
            >>> response = generator.generate("Prompt qui")
        """
        try:
            model = self.config.model or self.client.config.generation_model

            if stream or self.config.stream:
                return self._generate_stream(prompt, model)
            else:
                return self._generate_complete(prompt, model)

        except Exception as e:
            logger.error(f"Errore generazione: {e}")
            raise GenerationError(
                "Errore durante generazione LLM",
                details={"error": str(e)}
            )

    def _generate_complete(self, prompt: str, model: str) -> str:
        """Generazione completa (non streaming)."""
        response = self.client.generate(
            prompt=prompt,
            model=model,
            temperature=self.config.temperature,
            top_p=self.config.top_p,
            max_tokens=self.config.max_tokens,
            stream=False,
        )

        if not response or not response.strip():
            raise GenerationError("Risposta vuota dal modello")

        return response.strip()

    def _generate_stream(self, prompt: str, model: str) -> Iterator[str]:
        """Generazione streaming."""
        return self.client.generate(
            prompt=prompt,
            model=model,
            temperature=self.config.temperature,
            top_p=self.config.top_p,
            max_tokens=self.config.max_tokens,
            stream=True,
        )

    def __call__(self, prompt: str, stream: bool = False) -> str:
        """Permette uso come callable."""
        return self.generate(prompt, stream)
