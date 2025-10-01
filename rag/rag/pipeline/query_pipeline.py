"""
Query Pipeline orchestrator.
"""

from typing import Dict, Any, Optional

from ..core.logger import get_logger
from ..core.config import PipelineConfig
from ..retrieval.hybrid_retriever import HybridRetriever
from ..generation.prompt_builder import PromptBuilder
from ..generation.llm_generator import LLMGenerator
from ..generation.validator import ResponseValidator

logger = get_logger(__name__)


class QueryPipeline:
    """
    Pipeline per query RAG end-to-end.

    Input: query string
    Steps: retrieval → prompt building → generation → validation
    Output: answer + contexts + metadata
    """

    def __init__(
        self,
        config: Optional[PipelineConfig] = None,
        retriever: Optional[HybridRetriever] = None,
    ):
        """
        Inizializza query pipeline.

        Args:
            config: Configurazione completa
            retriever: Retriever pre-inizializzato (opzionale)
        """
        self.config = config or PipelineConfig()

        # Componenti
        self.retriever = retriever or HybridRetriever(
            self.config.retrieval,
            self.config.ollama,
        )

        self.prompt_builder = PromptBuilder(self.config.generation.prompt)
        self.llm_generator = LLMGenerator(
            self.config.ollama,
            self.config.generation.llm,
        )
        self.validator = ResponseValidator(
            self.config.generation.validation,
            self.llm_generator,
        )

        logger.info("Query pipeline inizializzata")

    def run(self, query: str) -> Dict[str, Any]:
        """
        Esegue query pipeline completa.

        Args:
            query: Domanda utente

        Returns:
            Risultato con answer, contexts, metadata

        Example:
            >>> pipeline = QueryPipeline()
            >>> result = pipeline.run("Qual è il limite di luminosità?")
            >>> print(result['answer'])
        """
        logger.info(f"Query: {query}")

        # 1. Retrieval
        logger.debug("Step 1: Retrieval")
        contexts = self.retriever.search(
            query,
            top_k=self.config.retrieval.top_k,
        )

        logger.info(f"Recuperati {len(contexts)} documenti")

        # 2. Prompt building
        logger.debug("Step 2: Prompt building")
        prompt = self.prompt_builder.build(query, contexts)

        # 3. Generation
        logger.debug("Step 3: Generation")
        response = self.llm_generator.generate(prompt)

        # 4. Validation
        logger.debug("Step 4: Validation")
        final_response, was_regenerated, attempts = \
            self.validator.validate_and_regenerate(
                prompt,
                response,
            )

        # Risultato
        result = {
            "question": query,
            "answer": final_response,
            "contexts": contexts,
            "metadata": {
                "num_contexts": len(contexts),
                "was_regenerated": was_regenerated,
                "regeneration_attempts": attempts,
                "retriever_config": {
                    "top_k": self.config.retrieval.top_k,
                    "weights": {
                        "tfidf": self.config.retrieval.weights.tfidf,
                        "bm25": self.config.retrieval.weights.bm25,
                        "embedding": self.config.retrieval.weights.embedding,
                    },
                },
            },
        }

        logger.info("Query pipeline completata")
        return result
