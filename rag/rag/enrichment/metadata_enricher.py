"""
Metadata Enricher orchestrator.

Coordina NER, Graph Builder e arricchimento metadati strutturali
per fornire metadati completi per ogni documento.
"""

import re
from pathlib import Path
from typing import Dict, List, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..core.logger import get_logger
from ..core.config import EnrichmentConfig, OllamaConfig
from ..core.exceptions import EnrichmentError
from .base import BaseEnricher
from .ner_extractor import NERExtractor
from .graph_builder import GraphBuilder

logger = get_logger(__name__)


class MetadataEnricher(BaseEnricher):
    """
    Orchestrator per arricchimento completo metadati.

    Combina:
    - Metadati strutturali (tipo doc, capitolo, revisione, etc.)
    - Named Entity Recognition (norme, codici, valori)
    - Knowledge Graph (relazioni tra documenti)

    Attributes:
        config: Configurazione enrichment
        ner_extractor: Estrattore NER
        graph_builder: Builder grafo conoscenza
    """

    def __init__(
        self,
        config: Optional[EnrichmentConfig] = None,
        ollama_config: Optional[OllamaConfig] = None,
    ):
        """
        Inizializza il metadata enricher.

        Args:
            config: Configurazione enrichment
            ollama_config: Configurazione Ollama per NER

        Example:
            >>> enricher = MetadataEnricher()
            >>> doc = {"text": "...", "metadata": {"source": "IL-08_21.pdf"}}
            >>> enriched = enricher.enrich(doc)
        """
        self.config = config or EnrichmentConfig()

        # Inizializza componenti
        self.ner_extractor = NERExtractor(ollama_config, self.config.ner)
        self.graph_builder = GraphBuilder(self.config.graph)

        # Pattern per estrazione metadati strutturali
        self._compile_patterns()

    def _compile_patterns(self) -> None:
        """Compila pattern regex per metadati strutturali."""
        # Titolo documento
        self.title_pattern = re.compile(
            r'(?:Titolo\s+(?:procedura|documento):?\s*)(.*?)(?:\n|$)',
            re.IGNORECASE
        )

        # Revisione
        self.revision_pattern = re.compile(
            r'(?:Revisione\s*:?\s*)(\d+)',
            re.IGNORECASE
        )

        # Data emissione
        self.date_pattern = re.compile(
            r'(?:Data\s+emiss(?:ione)?:?\s*)(\d{2}/\d{2}/\d{2,4})',
            re.IGNORECASE
        )

        # Tipo documento
        self.doc_type_pattern = re.compile(
            r'(Istruzione\s+Di\s+Lavoro|Procedura\s+Sistema)',
            re.IGNORECASE
        )

        # Capitolo
        self.chapter_pattern = re.compile(r'Cap\.\s*(\d+)', re.IGNORECASE)

    def extract_structural_metadata(
        self,
        file_path: str,
        text: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Estrae metadati strutturali da path e testo.

        Args:
            file_path: Path del file
            text: Testo documento (opzionale)

        Returns:
            Dizionario metadati strutturali

        Example:
            >>> enricher = MetadataEnricher()
            >>> metadata = enricher.extract_structural_metadata(
            ...     "data/Cap. 08/IL-08_21_Rev01.pdf",
            ...     "Testo documento..."
            ... )
            >>> metadata['chapter']
            '08'
        """
        path = Path(file_path)
        filename = path.name
        directory = str(path.parent)

        # Estrai capitolo dalla directory
        chapter_match = re.search(r'Cap\.\s*(\d+)', directory)
        chapter = chapter_match.group(1) if chapter_match else None

        # Estrai tipo documento dal nome file
        doc_type_match = re.search(r'^(PS|IL|MR|WO)[-_](\d+)[-_](\d+)', filename)
        if doc_type_match:
            doc_type_code = doc_type_match.group(1)
            doc_type_chapter = doc_type_match.group(2)
            doc_type_number = doc_type_match.group(3)

            doc_types = {
                "PS": "Procedura Sistema",
                "IL": "Istruzione Lavoro",
                "MR": "Modulo Registrazione",
                "WO": "Workplace Organization",
            }

            doc_type = doc_types.get(doc_type_code, "Altro")
            doc_id = f"{doc_type_code}-{doc_type_chapter}-{doc_type_number}"
        else:
            doc_type_code = None
            doc_type = "Sconosciuto"
            doc_id = None

        # Estrai revisione dal nome file
        rev_match = re.search(r'Rev(\d+)', filename, re.IGNORECASE)
        revision = rev_match.group(1) if rev_match else None

        # Determina content type
        extension = path.suffix.lower()
        content_types = {
            '.pdf': 'application/pdf',
            '.doc': 'application/msword',
            '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            '.txt': 'text/plain',
            '.xls': 'application/vnd.ms-excel',
            '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        }
        content_type = content_types.get(extension, 'application/octet-stream')

        # Metadati base
        metadata = {
            "filename": filename,
            "directory": directory,
            "chapter": chapter,
            "doc_type_code": doc_type_code,
            "doc_type": doc_type,
            "doc_id": doc_id,
            "revision": revision,
            "extension": extension,
            "content_type": content_type,
            "file_path": file_path,
        }

        # Estrai metadati dal testo se disponibile
        if text:
            # Titolo
            title_match = self.title_pattern.search(text)
            if title_match:
                metadata["title"] = title_match.group(1).strip()

            # Revisione da testo
            rev_text_match = self.revision_pattern.search(text)
            if rev_text_match and not revision:
                metadata["revision"] = rev_text_match.group(1)

            # Data
            date_match = self.date_pattern.search(text)
            if date_match:
                metadata["date"] = date_match.group(1)

            # Tipo documento da testo
            doc_type_text_match = self.doc_type_pattern.search(text)
            if doc_type_text_match:
                metadata["text_doc_type"] = doc_type_text_match.group(1)

        return metadata

    def determine_domain(
        self,
        structural_metadata: Dict[str, Any],
        entities: Dict[str, List[str]],
        text: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Determina dominio documento.

        Args:
            structural_metadata: Metadati strutturali
            entities: Entità NER
            text: Testo documento (opzionale)

        Returns:
            Informazioni dominio

        Example:
            >>> enricher = MetadataEnricher()
            >>> domain = enricher.determine_domain(metadata, entities, text)
            >>> domain['category']
            'Istruzione Lavoro'
        """
        domain = {
            "category": "Altro",
            "subcategory": None,
            "keywords": [],
        }

        # Categoria da tipo documento
        doc_type = structural_metadata.get("doc_type_code")
        if doc_type == "PS":
            domain["category"] = "Procedura Sistema"
        elif doc_type == "IL":
            domain["category"] = "Istruzione Lavoro"
        elif doc_type == "MR":
            domain["category"] = "Modulo Registrazione"
        elif doc_type == "WO":
            domain["category"] = "Workplace Organization"

        # Sottocategoria da capitolo
        chapter = structural_metadata.get("chapter")
        if chapter:
            chapter_categories = {
                "4": "Direzione e Gestione",
                "6": "Sicurezza e Ambiente",
                "7": "Risorse e Documentazione",
                "8": "Realizzazione Prodotto",
                "9": "Monitoraggio e Miglioramento",
                "10": "Miglioramento Continuo",
            }
            domain["subcategory"] = chapter_categories.get(chapter)

        # Keywords da entità
        keywords = []
        keywords.extend(entities.get("norme_tecniche", []))
        keywords.extend(entities.get("classi_importanza", []))

        # Keywords da testo
        if text:
            common_keywords = [
                "saldatura", "controllo", "qualità", "sicurezza", "ambiente",
                "produzione", "montaggio", "verniciatura", "taglio", "piega",
                "rintracciabilità", "normativa", "procedura", "istruzione",
            ]
            for keyword in common_keywords:
                if re.search(r'\b' + re.escape(keyword) + r'\b', text, re.IGNORECASE):
                    keywords.append(keyword)

        # Rimuovi duplicati e limita
        domain["keywords"] = list(set(keywords))[:10]

        return domain

    def enrich(self, document: Dict[str, Any]) -> Dict[str, Any]:
        """
        Arricchisce documento con metadati completi.

        Estrae:
        - Metadati strutturali
        - Entità NER
        - Metadati grafo
        - Dominio

        Args:
            document: Documento con 'text' e 'metadata'

        Returns:
            Documento con metadati arricchiti completi

        Example:
            >>> enricher = MetadataEnricher()
            >>> doc = {"text": "...", "metadata": {"source": "IL-08_21.pdf"}}
            >>> enriched = enricher.enrich(doc)
            >>> enriched['metadata']['enhanced']
            {'structural': {...}, 'entities': {...}, 'domain': {...}}
        """
        text = document.get("text", "")
        metadata = document.get("metadata", {})
        file_path = metadata.get("source", "")

        try:
            # 1. Metadati strutturali
            structural = self.extract_structural_metadata(file_path, text)

            # 2. NER entities
            enriched_doc = self.ner_extractor.enrich(document.copy())
            entities = enriched_doc.get("metadata", {}).get("entities", {})

            # 3. Graph metadata
            graph_doc = self.graph_builder.enrich(document.copy())
            # Nota: relazioni complete saranno aggiunte in enrich_batch

            # 4. Dominio
            domain = self.determine_domain(structural, entities, text)

            # Aggiungi metadati arricchiti
            if "metadata" not in document:
                document["metadata"] = {}

            document["metadata"]["enhanced"] = {
                "structural": structural,
                "entities": entities,
                "domain": domain,
            }

            # Normalizza source
            if "source" in document["metadata"]:
                source = document["metadata"]["source"]
                filename = Path(source).name
                document["metadata"]["source_normalized"] = filename.replace("-", "_")

            logger.debug(f"Documento arricchito: {structural.get('doc_id')}")

        except Exception as e:
            logger.error(f"Errore arricchimento metadati: {e}")
            raise EnrichmentError(
                "Errore durante arricchimento metadati",
                details={"file_path": file_path, "error": str(e)}
            )

        return document

    def enrich_batch(
        self,
        documents: List[Dict[str, Any]],
        max_workers: Optional[int] = None,
        show_progress: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Arricchisce batch documenti in parallelo.

        Args:
            documents: Lista documenti
            max_workers: Worker paralleli (default da config)
            show_progress: Mostra progress bar

        Returns:
            Lista documenti arricchiti

        Example:
            >>> enricher = MetadataEnricher()
            >>> docs = [{"text": "...", "metadata": {...}}, ...]
            >>> enriched = enricher.enrich_batch(docs)
        """
        if max_workers is None:
            max_workers = self.config.parallel_workers

        # Progress bar opzionale
        iterator = documents
        if show_progress:
            try:
                from tqdm import tqdm
                iterator = tqdm(documents, desc="Enriching metadata")
            except ImportError:
                pass

        # Elabora in parallelo
        enriched = []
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

        # Costruisci grafo completo e aggiungi metadati
        logger.info("Costruzione grafo relazioni...")
        enriched_with_graph = self.graph_builder.enrich_batch(results)

        logger.info(f"Arricchiti {len(enriched_with_graph)} documenti")

        return enriched_with_graph

    def enrich_corpus_jsonl(
        self,
        input_path: Path,
        output_path: Path,
        max_workers: Optional[int] = None,
    ) -> int:
        """
        Arricchisce corpus in formato JSONL.

        Args:
            input_path: Path corpus input
            output_path: Path corpus output
            max_workers: Worker paralleli

        Returns:
            Numero documenti elaborati

        Example:
            >>> enricher = MetadataEnricher()
            >>> count = enricher.enrich_corpus_jsonl(
            ...     Path("data/corpus/corpus.quality.jsonl"),
            ...     Path("data/enriched/corpus.enriched.jsonl")
            ... )
            >>> print(f"Elaborati {count} documenti")
        """
        import json

        if not input_path.exists():
            raise FileNotFoundError(f"File non trovato: {input_path}")

        # Leggi corpus
        documents = []
        with open(input_path, "r", encoding="utf-8") as f:
            for line in f:
                documents.append(json.loads(line.strip()))

        logger.info(f"Letti {len(documents)} documenti da {input_path}")

        # Arricchisci
        enriched_documents = self.enrich_batch(
            documents,
            max_workers=max_workers,
            show_progress=True,
        )

        # Salva
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            for doc in enriched_documents:
                f.write(json.dumps(doc, ensure_ascii=False) + '\n')

        logger.info(f"Corpus arricchito salvato in {output_path}")

        return len(enriched_documents)
