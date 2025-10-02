"""
Query Pipeline orchestrator.
"""

from typing import Dict, Any, Optional, List
from pathlib import Path
import json

from ..core.logger import get_logger
from ..core.config import PipelineConfig
from ..core.exceptions import RAGException
from ..retrieval.hybrid_retriever import HybridRetriever
from ..generation.prompt_builder import PromptBuilder
from ..generation.llm_generator import LLMGenerator
from ..generation.validator import ResponseValidator, EnhancedValidationConfig
from ..generation.self_reflection import ReflectionConfig
from ..generation.citation_verifier import CitationConfig
from ..generation.source_scorer import SourceScoringConfig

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
        # Convert core config objects to generation config objects
        # This is necessary because validator expects specific Pydantic models
        self.validator = ResponseValidator(
            config=EnhancedValidationConfig(
                validation=self.config.generation.validation,
                reflection=ReflectionConfig(**self.config.generation.reflection.model_dump()),
                citation=CitationConfig(**self.config.generation.citation.model_dump()),
                source_quality=SourceScoringConfig(
                    use_source_quality=self.config.generation.source_quality.use_source_quality,
                    quality_weight=self.config.generation.source_quality.quality_weight,
                    min_relevance_score=self.config.generation.source_quality.min_relevance_score,
                    density_weight=self.config.generation.source_quality.density_weight,
                    trust_weight=self.config.generation.source_quality.trust_weight,
                    relevance_weight=self.config.generation.source_quality.relevance_weight,
                ),
            ),
            ollama_config=self.config.ollama,
            generator=self.llm_generator,
        )

        self._indexed = False
        logger.info("Query pipeline inizializzata")

    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """
        Aggiunge documenti al retriever per l'indicizzazione.

        Args:
            documents: Lista di documenti con 'id', 'text', 'metadata'

        Raises:
            RAGException: Se l'indicizzazione fallisce
        """
        try:
            logger.info(f"Indicizzazione di {len(documents)} documenti...")
            self.retriever.add_documents(documents)
            self._indexed = True
            logger.info(f"✅ Indicizzazione completata: {len(documents)} documenti")
        except Exception as e:
            logger.error(f"❌ Errore durante l'indicizzazione: {e}")
            raise RAGException(f"Failed to index documents: {e}")

    def load_corpus(self, corpus_path: str) -> None:
        """
        Carica e indicizza un corpus da file JSONL.

        Args:
            corpus_path: Path al file .jsonl

        Raises:
            RAGException: Se il caricamento fallisce
        """
        path = Path(corpus_path)

        if not path.exists():
            raise RAGException(f"Corpus not found: {corpus_path}")

        if not path.suffix == '.jsonl':
            raise RAGException(f"Expected .jsonl file, got: {path.suffix}")

        try:
            logger.info(f"Caricamento corpus da {corpus_path}...")
            documents = []

            with open(path, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    try:
                        doc = json.loads(line.strip())
                        # Ensure required fields
                        if 'text' not in doc:
                            logger.warning(f"Line {line_num}: missing 'text' field")
                            continue
                        documents.append(doc)
                    except json.JSONDecodeError as e:
                        logger.warning(f"Line {line_num}: invalid JSON: {e}")
                        continue

            if not documents:
                raise RAGException(f"No valid documents found in {corpus_path}")

            logger.info(f"Caricati {len(documents)} documenti da {corpus_path}")
            self.add_documents(documents)

        except Exception as e:
            if isinstance(e, RAGException):
                raise
            raise RAGException(f"Failed to load corpus: {e}")

    @property
    def is_indexed(self) -> bool:
        """Verifica se la pipeline è stata indicizzata."""
        return self._indexed

    @property
    def num_documents(self) -> int:
        """Numero di documenti indicizzati."""
        return len(self.retriever.documents) if self._indexed else 0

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
