"""
Prompt Builder per generazione prompt RAG ottimizzati.
"""

from typing import List, Dict, Any, Optional
from pathlib import Path

from ..core.logger import get_logger
from ..core.config import PromptConfig

logger = get_logger(__name__)


class PromptTemplate:
    """Template prompt con variabili sostituibili."""

    def __init__(self, name: str, template: str):
        """
        Inizializza template.

        Args:
            name: Nome template
            template: Stringa template con {variabili}
        """
        self.name = name
        self.template = template

    def format(self, **kwargs) -> str:
        """Formatta template con variabili."""
        try:
            return self.template.format(**kwargs)
        except KeyError as e:
            raise ValueError(f"Variabile mancante nel template: {e}")


class PromptBuilder:
    """
    Builder per prompt RAG ottimizzati.

    Fornisce template predefiniti e permette personalizzazione.
    """

    TEMPLATES = {
        "base": """Rispondi alla seguente domanda in italiano, utilizzando SOLO le informazioni fornite nei contesti.
Se le informazioni nei contesti non sono sufficienti, rispondi "Non ho abbastanza informazioni per rispondere a questa domanda".
Non inventare informazioni che non sono presenti nei contesti.

Domanda: {question}

Contesti:
{contexts}

Risposta:""",

        "detailed": """Sei un assistente esperto in documentazione tecnica industriale. Il tuo compito è rispondere a domande specifiche utilizzando ESCLUSIVAMENTE le informazioni fornite nei contesti.

Domanda: {question}

Contesti:
{contexts}

Segui queste istruzioni con attenzione:
1. Basa la tua risposta SOLO sulle informazioni presenti nei contesti forniti
2. Cita specificamente i documenti di origine (es. "Secondo IL-08_21...")
3. Includi tutti i dettagli tecnici rilevanti (norme, valori numerici, codici)
4. Se i contesti contengono informazioni contraddittorie, segnalalo
5. Se i contesti non contengono informazioni sufficienti, rispondi "Non ho abbastanza informazioni per rispondere a questa domanda"
6. NON inventare o dedurre informazioni che non sono esplicitamente presenti nei contesti

Risposta:""",

        "concise": """Rispondi in modo conciso alla domanda usando solo i contesti forniti.

Domanda: {question}

Contesti: {contexts}

Risposta breve:""",
    }

    def __init__(self, config: Optional[PromptConfig] = None):
        """
        Inizializza prompt builder.

        Args:
            config: Configurazione prompt
        """
        self.config = config or PromptConfig()
        self.custom_templates = {}

    def add_template(self, name: str, template: str) -> None:
        """
        Aggiunge template personalizzato.

        Args:
            name: Nome template
            template: Stringa template

        Example:
            >>> builder = PromptBuilder()
            >>> builder.add_template("custom", "Question: {question}\\nContext: {contexts}")
        """
        self.custom_templates[name] = PromptTemplate(name, template)
        logger.info(f"Template '{name}' aggiunto")

    def build(
        self,
        question: str,
        contexts: List[Dict[str, Any]],
        template_name: Optional[str] = None,
    ) -> str:
        """
        Costruisce prompt completo.

        Args:
            question: Domanda utente
            contexts: Lista risultati retrieval
            template_name: Nome template (default da config)

        Returns:
            Prompt formattato

        Example:
            >>> builder = PromptBuilder()
            >>> contexts = [{"text": "...", "metadata": {...}}, ...]
            >>> prompt = builder.build("Domanda?", contexts)
        """
        # Seleziona template
        template_name = template_name or self.config.template

        if template_name in self.custom_templates:
            template = self.custom_templates[template_name]
        elif template_name in self.TEMPLATES:
            template = PromptTemplate(template_name, self.TEMPLATES[template_name])
        else:
            logger.warning(f"Template '{template_name}' non trovato, uso 'base'")
            template = PromptTemplate("base", self.TEMPLATES["base"])

        # Formatta contesti
        contexts_text = self._format_contexts(contexts)

        # Tronca se troppo lungo
        if len(contexts_text) > self.config.max_context_length:
            contexts_text = contexts_text[:self.config.max_context_length] + "\n[...]"

        # Formatta prompt
        prompt = template.format(
            question=question,
            contexts=contexts_text,
        )

        return prompt

    def _format_contexts(self, contexts: List[Dict[str, Any]]) -> str:
        """
        Formatta contesti in stringa leggibile.

        Args:
            contexts: Lista risultati retrieval

        Returns:
            Contesti formattati
        """
        formatted = []

        for i, context in enumerate(contexts, 1):
            text = context.get('text', '')
            metadata = context.get('metadata', {})
            score = context.get('score', 0)

            # Estrai source
            source = metadata.get('source', 'Sconosciuto')
            if isinstance(source, str):
                source = Path(source).stem  # Solo nome file

            # Formatta context
            if self.config.include_citations:
                formatted.append(
                    f"[{i}] Documento: {source} (rilevanza: {score:.2f})\n{text}\n"
                )
            else:
                formatted.append(f"[{i}] {text}\n")

        return "\n".join(formatted)
