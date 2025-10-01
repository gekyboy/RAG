"""
Response Validator per validazione e rigenerazione risposte.
"""

from typing import List, Optional, Tuple

from ..core.logger import get_logger
from ..core.config import ValidationConfig
from ..core.exceptions import GenerationError
from .llm_generator import LLMGenerator

logger = get_logger(__name__)


class ResponseValidator:
    """
    Validatore risposte RAG.

    Verifica che risposte contengano termini richiesti
    e supporta rigenerazione automatica.
    """

    def __init__(
        self,
        config: Optional[ValidationConfig] = None,
        generator: Optional[LLMGenerator] = None,
    ):
        """
        Inizializza validator.

        Args:
            config: Configurazione validazione
            generator: LLM generator per rigenerazione

        Example:
            >>> validator = ResponseValidator()
            >>> valid, missing = validator.validate("risposta", ["termine1"])
        """
        self.config = config or ValidationConfig()
        self.generator = generator

    def validate(
        self,
        response: str,
        must_include: Optional[List[str]] = None,
    ) -> Tuple[bool, List[str]]:
        """
        Valida risposta.

        Args:
            response: Risposta da validare
            must_include: Termini obbligatori

        Returns:
            (is_valid, missing_terms)

        Example:
            >>> validator = ResponseValidator()
            >>> valid, missing = validator.validate(
            ...     "La norma è UNI EN ISO 9712",
            ...     ["UNI EN ISO"]
            ... )
            >>> valid
            True
        """
        if not self.config.enabled:
            return True, []

        # Usa termini da config se non specificati
        terms_to_check = must_include or self.config.must_include_terms

        if not terms_to_check:
            return True, []

        # Controlla presenza termini
        missing = []
        response_lower = response.lower()

        for term in terms_to_check:
            if term.lower() not in response_lower:
                missing.append(term)

        is_valid = len(missing) == 0

        if not is_valid:
            logger.warning(f"Risposta mancante termini: {missing}")

        return is_valid, missing

    def validate_and_regenerate(
        self,
        prompt: str,
        response: str,
        must_include: Optional[List[str]] = None,
    ) -> Tuple[str, bool, int]:
        """
        Valida e rigenera risposta se necessario.

        Args:
            prompt: Prompt originale
            response: Risposta da validare
            must_include: Termini obbligatori

        Returns:
            (final_response, was_regenerated, num_attempts)

        Example:
            >>> validator = ResponseValidator(generator=llm_gen)
            >>> response, regen, attempts = validator.validate_and_regenerate(
            ...     prompt, response, ["termine"]
            ... )
        """
        if not self.config.enabled:
            return response, False, 0

        # Prima validazione
        is_valid, missing = self.validate(response, must_include)

        if is_valid:
            return response, False, 0

        # Rigenerazione se necessario
        if not self.generator:
            logger.warning("Generator non disponibile per rigenerazione")
            return response, False, 0

        final_response = response
        attempts = 0
        max_attempts = self.config.max_regenerations

        while not is_valid and attempts < max_attempts:
            attempts += 1
            logger.info(f"Rigenerazione tentativo {attempts}/{max_attempts}")

            # Crea prompt migliorato
            improved_prompt = self._create_regeneration_prompt(
                prompt, missing
            )

            try:
                final_response = self.generator.generate(improved_prompt)
                is_valid, missing = self.validate(final_response, must_include)
            except Exception as e:
                logger.error(f"Errore rigenerazione: {e}")
                break

        if is_valid:
            logger.info(f"Risposta valida dopo {attempts} rigenerazioni")
        else:
            logger.warning(f"Risposta ancora invalida dopo {attempts} tentativi")

        return final_response, attempts > 0, attempts

    @staticmethod
    def _create_regeneration_prompt(original_prompt: str, missing_terms: List[str]) -> str:
        """
        Crea prompt per rigenerazione enfatizzando termini mancanti.

        Args:
            original_prompt: Prompt originale
            missing_terms: Termini mancanti

        Returns:
            Prompt migliorato
        """
        terms_str = ", ".join(missing_terms)

        improved_prompt = f"""{original_prompt}

IMPORTANTE: La tua risposta deve includere esplicitamente i seguenti termini/informazioni:
{terms_str}

Assicurati di menzionare questi elementi nella risposta.
"""
        return improved_prompt
