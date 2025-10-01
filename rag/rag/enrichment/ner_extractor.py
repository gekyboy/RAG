"""
Named Entity Recognition per documenti tecnici.

Combina approccio basato su regex e LLM per estrarre entità specifiche
da documenti tecnici industriali (norme, codici, valori numerici, etc.).
"""

import re
from typing import Dict, List, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..core.logger import get_logger
from ..core.ollama_client import OllamaClient
from ..core.config import OllamaConfig, NERConfig
from ..core.exceptions import EnrichmentError
from .base import BaseEnricher

logger = get_logger(__name__)


class RegexNER:
    """
    Estrattore NER basato su espressioni regolari.

    Estrae entità usando pattern predefiniti per documenti tecnici.
    """

    def __init__(self):
        """Inizializza l'estrattore regex."""
        self._compile_patterns()

    def _compile_patterns(self) -> None:
        """Compila tutte le espressioni regolari."""
        # Norme tecniche (UNI EN ISO XXXX)
        self.standards_pattern = re.compile(
            r'(?:UNI|EN|ISO|IEC|CEI)\s*(?:UNI|EN|ISO|IEC|CEI)*\s*'
            r'(?:UNI|EN|ISO|IEC|CEI)*\s*\d+(?:[-\s]?\d+)*(?:[-:]\d+)*'
        )

        # Codici prodotto (SS, Ns, Np, AA)
        self.product_codes_pattern = re.compile(r'\b(?:SS|Ns|Np|AA)\b')

        # Codici documento (PS-XX_YY, IL-XX_YY, MR-XX_YY, WO-XX_YY)
        self.doc_codes_pattern = re.compile(
            r'(?:PS|IL|MR|WO)[-_](\d+)[-_](\d+)(?:_[uU]\.[rR]\.)?'
        )

        # Valori numerici con unità di misura
        self.numeric_values_pattern = re.compile(
            r'\d+(?:[.,]\d+)?\s*(?:lx|mm|cm|m|kg|g|°C|°|min|sec|A|V|W|Hz|N|MPa|bar|Nm)'
        )

        # Classi di importanza
        self.importance_classes_pattern = re.compile(
            r'\b(?:Rintracciabile|Critico|Importante|Secondaria|Classe [RCIS])\b'
        )

    def extract(self, text: str) -> Dict[str, List[str]]:
        """
        Estrae entità dal testo usando regex.

        Args:
            text: Testo da analizzare

        Returns:
            Dizionario con entità estratte per categoria

        Example:
            >>> ner = RegexNER()
            >>> entities = ner.extract("Norma UNI EN ISO 9712...")
            >>> entities['norme_tecniche']
            ['UNI EN ISO 9712']
        """
        if not text or len(text.strip()) < 10:
            return self._empty_entities()

        # Estrai tutte le entità
        norme_tecniche = [m.group(0).strip() for m in self.standards_pattern.finditer(text)]
        codici_prodotto = [m.group(0) for m in self.product_codes_pattern.finditer(text)]
        codici_documento = [m.group(0) for m in self.doc_codes_pattern.finditer(text)]
        valori_numerici = [m.group(0) for m in self.numeric_values_pattern.finditer(text)]
        classi_importanza = [m.group(0) for m in self.importance_classes_pattern.finditer(text)]

        # Rimuovi duplicati
        return {
            "norme_tecniche": list(set(norme_tecniche)),
            "codici_prodotto": list(set(codici_prodotto)),
            "codici_documento": list(set(codici_documento)),
            "valori_numerici": list(set(valori_numerici)),
            "classi_importanza": list(set(classi_importanza)),
        }

    @staticmethod
    def _empty_entities() -> Dict[str, List[str]]:
        """Ritorna dizionario entità vuoto."""
        return {
            "norme_tecniche": [],
            "codici_prodotto": [],
            "codici_documento": [],
            "valori_numerici": [],
            "classi_importanza": [],
        }


class LLMNER:
    """
    Estrattore NER basato su LLM.

    Usa Ollama per estrarre entità dal testo con comprensione semantica.
    """

    def __init__(
        self,
        ollama_client: OllamaClient,
        config: Optional[NERConfig] = None,
    ):
        """
        Inizializza l'estrattore LLM.

        Args:
            ollama_client: Client Ollama configurato
            config: Configurazione NER (default se None)
        """
        self.client = ollama_client
        self.config = config or NERConfig()

    def extract(self, text: str) -> Optional[Dict[str, List[str]]]:
        """
        Estrae entità dal testo usando LLM.

        Args:
            text: Testo da analizzare

        Returns:
            Dizionario con entità estratte o None se fallisce

        Example:
            >>> ner = LLMNER(ollama_client)
            >>> entities = ner.extract("Testo tecnico...")
            >>> entities['norme_tecniche']
            ['UNI EN ISO 9712']
        """
        if not text or len(text.strip()) < 10:
            return None

        # Limita lunghezza testo
        if len(text) > self.config.max_text_length:
            text = text[:self.config.max_text_length] + "..."
            logger.debug(f"Testo troncato a {self.config.max_text_length} caratteri")

        prompt = self._build_prompt(text)

        try:
            result = self.client.generate_json(
                prompt=prompt,
                temperature=0.1,
            )
            return result
        except Exception as e:
            logger.warning(f"Errore estrazione LLM: {e}")
            return None

    @staticmethod
    def _build_prompt(text: str) -> str:
        """Costruisce prompt per estrazione NER."""
        return f"""Estrai le seguenti entità dal testo tecnico fornito:

1. Norme tecniche (es. UNI EN ISO 9712, UNI EN ISO 17637, ISO 5817)
2. Codici di prodotto (es. SS, Ns, Np, AA)
3. Codici di documento (es. PS-08_06, IL-08_01, MR-08_45)
4. Valori numerici con unità di misura (es. 500 lx, 10°-50°, 5-60 min)
5. Classi di importanza (es. Rintracciabile, Critico, Importante, Secondaria)

Formato di output (JSON):
{{
  "norme_tecniche": ["norma1", "norma2", ...],
  "codici_prodotto": ["codice1", "codice2", ...],
  "codici_documento": ["codice1", "codice2", ...],
  "valori_numerici": ["valore1", "valore2", ...],
  "classi_importanza": ["classe1", "classe2", ...]
}}

Testo da analizzare:
{text}
"""


class NERExtractor(BaseEnricher):
    """
    Estrattore NER ibrido che combina regex e LLM.

    Usa regex per estrazione veloce e LLM per migliorare recall.
    """

    def __init__(
        self,
        ollama_config: Optional[OllamaConfig] = None,
        ner_config: Optional[NERConfig] = None,
    ):
        """
        Inizializza l'estrattore NER ibrido.

        Args:
            ollama_config: Configurazione Ollama
            ner_config: Configurazione NER

        Example:
            >>> extractor = NERExtractor()
            >>> entities = extractor.extract_entities("Testo...")
        """
        self.ner_config = ner_config or NERConfig()

        # Regex NER sempre disponibile
        self.regex_ner = RegexNER()

        # LLM NER opzionale
        self.llm_ner = None
        if self.ner_config.use_llm:
            try:
                ollama_client = OllamaClient(ollama_config)
                self.llm_ner = LLMNER(ollama_client, ner_config)
                logger.info("LLM NER abilitato")
            except Exception as e:
                logger.warning(f"LLM NER non disponibile: {e}")

    def extract_entities(self, text: str) -> Dict[str, List[str]]:
        """
        Estrae entità combinando regex e LLM.

        Args:
            text: Testo da analizzare

        Returns:
            Dizionario con entità estratte

        Example:
            >>> extractor = NERExtractor()
            >>> entities = extractor.extract_entities("Norma UNI EN ISO...")
            >>> print(entities['norme_tecniche'])
        """
        # Estrai con regex
        regex_entities = self.regex_ner.extract(text) if self.ner_config.use_regex else {}

        # Estrai con LLM se disponibile
        llm_entities = None
        if self.llm_ner:
            llm_entities = self.llm_ner.extract(text)

        # Merge risultati
        if llm_entities is None:
            return regex_entities

        return self._merge_entities(regex_entities, llm_entities)

    @staticmethod
    def _merge_entities(
        regex_entities: Dict[str, List[str]],
        llm_entities: Dict[str, List[str]],
    ) -> Dict[str, List[str]]:
        """
        Unisce entità da regex e LLM rimuovendo duplicati.

        Args:
            regex_entities: Entità da regex
            llm_entities: Entità da LLM

        Returns:
            Entità unite
        """
        merged = {}
        all_keys = set(regex_entities.keys()) | set(llm_entities.keys())

        for key in all_keys:
            regex_list = regex_entities.get(key, [])
            llm_list = llm_entities.get(key, [])
            # Unisci e rimuovi duplicati
            merged[key] = list(set(regex_list + llm_list))

        return merged

    def enrich(self, document: Dict[str, Any]) -> Dict[str, Any]:
        """
        Arricchisce documento con entità NER.

        Args:
            document: Documento con 'text' e 'metadata'

        Returns:
            Documento con metadati arricchiti

        Example:
            >>> extractor = NERExtractor()
            >>> doc = {"text": "...", "metadata": {...}}
            >>> enriched = extractor.enrich(doc)
            >>> print(enriched['metadata']['entities'])
        """
        text = document.get("text", "")

        try:
            entities = self.extract_entities(text)

            # Aggiungi entità ai metadati
            if "metadata" not in document:
                document["metadata"] = {}

            document["metadata"]["entities"] = entities

            logger.debug(f"Estratte {sum(len(v) for v in entities.values())} entità")

        except Exception as e:
            logger.error(f"Errore estrazione NER: {e}")
            raise EnrichmentError(
                "Errore durante estrazione NER",
                details={"error": str(e)}
            )

        return document

    def enrich_batch(
        self,
        documents: List[Dict[str, Any]],
        max_workers: int = 4,
        show_progress: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Arricchisce batch di documenti in parallelo.

        Args:
            documents: Lista documenti
            max_workers: Worker paralleli
            show_progress: Mostra progress bar

        Returns:
            Lista documenti arricchiti

        Example:
            >>> extractor = NERExtractor()
            >>> docs = [{"text": "...", "metadata": {...}}, ...]
            >>> enriched = extractor.enrich_batch(docs)
        """
        enriched = []

        # Progress bar opzionale
        iterator = documents
        if show_progress:
            try:
                from tqdm import tqdm
                iterator = tqdm(documents, desc="NER extraction")
            except ImportError:
                pass

        # Elabora in parallelo
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(self.enrich, doc): i
                for i, doc in enumerate(documents)
            }

            results = [None] * len(documents)
            for future in as_completed(futures):
                idx = futures[future]
                try:
                    results[idx] = future.result()
                except Exception as e:
                    logger.error(f"Errore documento {idx}: {e}")
                    results[idx] = documents[idx]  # Mantieni originale

        return results
