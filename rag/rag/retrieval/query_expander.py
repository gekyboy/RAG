"""
Query Expansion module for generating query variations.

Uses LLM to expand queries into multiple semantically similar variants
to improve retrieval coverage and recall.
"""

from typing import List, Optional
from ..core.ollama_client import OllamaClient
from ..core.config import OllamaConfig
from ..core.logger import get_logger
from ..core.exceptions import OllamaError

logger = get_logger(__name__)


class QueryExpander:
    """
    LLM-based query expansion for broader retrieval.

    Generates semantically similar query variations to improve
    recall by capturing different phrasings of the same intent.
    """

    def __init__(
        self,
        ollama_client: Optional[OllamaClient] = None,
        ollama_config: Optional[OllamaConfig] = None,
        num_expansions: int = 2,
        temperature: float = 0.7,
    ):
        """
        Initialize QueryExpander.

        Args:
            ollama_client: Ollama client instance (creates new if None)
            ollama_config: Ollama configuration (uses default if None)
            num_expansions: Number of query variations to generate
            temperature: LLM temperature for diversity (0.5-1.0 recommended)

        Example:
            >>> expander = QueryExpander(num_expansions=3)
            >>> variants = expander.expand("How to install Python?")
            >>> len(variants)
            4  # Original + 3 expansions
        """
        self.ollama = ollama_client or OllamaClient(ollama_config)
        self.num_expansions = num_expansions
        self.temperature = temperature

    def expand(self, query: str) -> List[str]:
        """
        Expand query into multiple semantically similar variants.

        Args:
            query: Original query string

        Returns:
            List of query variants (includes original query)

        Example:
            >>> expander = QueryExpander()
            >>> variants = expander.expand("What is RAG?")
            >>> print(variants)
            ['What is RAG?', 'Explain Retrieval-Augmented Generation', ...]
        """
        if not query or not query.strip():
            logger.warning("Empty query provided to expander")
            return [query]

        # Always include original query
        variants = [query]

        # Generate expansions
        try:
            prompt = self._build_expansion_prompt(query)
            response = self.ollama.generate(
                prompt=prompt,
                temperature=self.temperature,
                max_tokens=200,
            )

            # Parse variations from response
            expanded = self._parse_variations(response)
            variants.extend(expanded[:self.num_expansions])

            logger.info(f"Expanded query into {len(variants)} variants")

        except Exception as e:
            logger.warning(f"Query expansion failed: {e}. Using original query only.")

        return variants

    def _build_expansion_prompt(self, query: str) -> str:
        """
        Build prompt for query expansion.

        Args:
            query: Original query

        Returns:
            Expansion prompt
        """
        prompt = f"""You are a query expansion assistant. Given a user query, generate {self.num_expansions} semantically similar variations that capture the same intent but use different phrasings.

Original Query: {query}

Generate {self.num_expansions} alternative phrasings. Each variation should:
- Ask the same question using different words
- Maintain the original intent
- Be concise and clear

Provide ONLY the alternative queries, one per line, without numbering or explanations.
"""
        return prompt

    def _parse_variations(self, response: str) -> List[str]:
        """
        Parse query variations from LLM response.

        Args:
            response: LLM response text

        Returns:
            List of parsed query variations
        """
        if not response:
            return []

        # Split by newlines and filter empty lines
        lines = [line.strip() for line in response.strip().split('\n')]
        variations = [
            line for line in lines
            if line and not line.startswith('#') and len(line) > 5
        ]

        # Remove numbering if present (1., 2., -, etc.)
        cleaned = []
        for var in variations:
            # Remove common prefixes
            cleaned_var = var
            for prefix in ['1.', '2.', '3.', '4.', '5.', '-', '*', '•']:
                if cleaned_var.startswith(prefix):
                    cleaned_var = cleaned_var[len(prefix):].strip()

            if cleaned_var:
                cleaned.append(cleaned_var)

        return cleaned

    def expand_batch(self, queries: List[str]) -> List[List[str]]:
        """
        Expand multiple queries in batch.

        Args:
            queries: List of queries to expand

        Returns:
            List of variant lists (one per query)

        Example:
            >>> expander = QueryExpander()
            >>> batch = ["query 1", "query 2"]
            >>> results = expander.expand_batch(batch)
            >>> len(results)
            2
        """
        return [self.expand(query) for query in queries]
