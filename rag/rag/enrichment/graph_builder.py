"""
Knowledge Graph Builder per documenti tecnici.

Costruisce un grafo delle relazioni tra documenti basandosi su:
- Struttura gerarchica (PS -> IL -> MR -> WO)
- Riferimenti espliciti nel contenuto
- Similarità semantica (opzionale)
"""

import re
import json
import networkx as nx
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Set
from collections import defaultdict

from ..core.logger import get_logger
from ..core.config import GraphConfig
from ..core.exceptions import EnrichmentError
from .base import BaseEnricher

logger = get_logger(__name__)


class GraphBuilder(BaseEnricher):
    """
    Costruttore knowledge graph per documenti tecnici.

    Crea relazioni gerarchiche e semantiche tra documenti basandosi
    su convenzioni di denominazione e contenuto.

    Attributes:
        config: Configurazione graph building
        graph: NetworkX DiGraph contenente i documenti e relazioni
    """

    # Mapping tipi documento
    DOCUMENT_TYPES = {
        "PS": "Procedura Sistema",
        "IL": "Istruzione Lavoro",
        "MR": "Modulo Registrazione",
        "WO": "Workplace Organization",
    }

    def __init__(self, config: Optional[GraphConfig] = None):
        """
        Inizializza il graph builder.

        Args:
            config: Configurazione graph building

        Example:
            >>> builder = GraphBuilder()
            >>> doc = {"text": "...", "metadata": {"source": "IL-08_21.pdf"}}
            >>> enriched = builder.enrich(doc)
        """
        self.config = config or GraphConfig()
        self.graph = nx.DiGraph()

        # Pattern per parsing nomi file
        self.doc_pattern = re.compile(r'(PS|IL|MR|WO)[-_](\d+)[-_](\d+)')
        self.rev_pattern = re.compile(r'Rev(\d+)', re.IGNORECASE)
        self.ref_pattern = re.compile(r'(PS|IL|MR|WO)[-_](\d+)[-_](\d+)')

    def extract_doc_info(self, filename: str) -> Optional[Dict[str, str]]:
        """
        Estrae informazioni dal nome file.

        Args:
            filename: Nome del file

        Returns:
            Dict con info documento o None se non valido

        Example:
            >>> builder = GraphBuilder()
            >>> info = builder.extract_doc_info("IL-08_21_Rev01.pdf")
            >>> info['doc_id']
            'IL-08-21'
        """
        # Estrai tipo, capitolo, numero
        doc_match = self.doc_pattern.search(filename)
        if not doc_match:
            return None

        doc_type = doc_match.group(1)
        chapter = doc_match.group(2)
        doc_number = doc_match.group(3)

        # Estrai revisione
        rev_match = self.rev_pattern.search(filename)
        revision = rev_match.group(1) if rev_match else "00"

        return {
            "doc_id": f"{doc_type}-{chapter}-{doc_number}",
            "type": doc_type,
            "chapter": chapter,
            "number": doc_number,
            "revision": revision,
            "type_name": self.DOCUMENT_TYPES.get(doc_type, "Altro"),
        }

    def extract_references(self, text: str) -> List[str]:
        """
        Estrae riferimenti ad altri documenti dal testo.

        Args:
            text: Testo da analizzare

        Returns:
            Lista di doc_id referenziati

        Example:
            >>> builder = GraphBuilder()
            >>> refs = builder.extract_references("Vedi IL-08_21 e MR-08_45")
            >>> refs
            ['IL-08-21', 'MR-08-45']
        """
        references = []
        for match in self.ref_pattern.finditer(text):
            doc_type = match.group(1)
            chapter = match.group(2)
            doc_number = match.group(3)
            ref_id = f"{doc_type}-{chapter}-{doc_number}"
            references.append(ref_id)

        return list(set(references))  # Rimuovi duplicati

    def add_document_to_graph(
        self,
        doc_id: str,
        doc_info: Dict[str, str],
        file_path: str,
        references: Optional[List[str]] = None,
    ) -> None:
        """
        Aggiunge documento al grafo.

        Args:
            doc_id: ID univoco documento
            doc_info: Informazioni documento
            file_path: Path del file
            references: Lista riferimenti (opzionale)

        Example:
            >>> builder = GraphBuilder()
            >>> builder.add_document_to_graph(
            ...     "IL-08-21",
            ...     {"type": "IL", "chapter": "08", ...},
            ...     "path/to/file.pdf",
            ...     ["MR-08-45"]
            ... )
        """
        # Aggiungi nodo se non esiste
        if not self.graph.has_node(doc_id):
            self.graph.add_node(
                doc_id,
                file_path=file_path,
                type=doc_info["type"],
                chapter=doc_info["chapter"],
                number=doc_info["number"],
                revision=doc_info["revision"],
                type_name=doc_info["type_name"],
            )

        # Aggiungi archi per riferimenti
        if references and self.config.build_references:
            for ref_id in references:
                self.graph.add_edge(doc_id, ref_id, type="reference")

    def build_hierarchy(self) -> None:
        """
        Costruisce relazioni gerarchiche: PS -> IL -> MR -> WO.

        Le relazioni sono create per documenti dello stesso capitolo.

        Example:
            >>> builder = GraphBuilder()
            >>> # ... aggiungi documenti ...
            >>> builder.build_hierarchy()
        """
        if not self.config.build_hierarchy:
            return

        # Raggruppa documenti per capitolo
        chapter_docs = defaultdict(lambda: defaultdict(list))
        for node, data in self.graph.nodes(data=True):
            chapter = data.get("chapter")
            doc_type = data.get("type")
            if chapter and doc_type:
                chapter_docs[chapter][doc_type].append(node)

        # Crea relazioni gerarchiche
        relations_count = 0
        for chapter, types in chapter_docs.items():
            # PS -> IL dello stesso capitolo
            for ps_doc in types.get("PS", []):
                for il_doc in types.get("IL", []):
                    self.graph.add_edge(ps_doc, il_doc, type="hierarchy")
                    relations_count += 1

            # IL -> MR con stesso numero
            for il_doc in types.get("IL", []):
                il_number = self.graph.nodes[il_doc].get("number")
                for mr_doc in types.get("MR", []):
                    mr_number = self.graph.nodes[mr_doc].get("number")
                    if il_number == mr_number:
                        self.graph.add_edge(il_doc, mr_doc, type="hierarchy")
                        relations_count += 1

            # MR -> WO dello stesso capitolo
            for mr_doc in types.get("MR", []):
                for wo_doc in types.get("WO", []):
                    self.graph.add_edge(mr_doc, wo_doc, type="hierarchy")
                    relations_count += 1

        logger.info(f"Create {relations_count} relazioni gerarchiche")

    def get_document_metadata(self, doc_id: str) -> Dict[str, Any]:
        """
        Ottiene metadati documento dal grafo.

        Args:
            doc_id: ID documento

        Returns:
            Metadati completi con relazioni

        Example:
            >>> builder = GraphBuilder()
            >>> metadata = builder.get_document_metadata("IL-08-21")
            >>> metadata['references_to']
            ['MR-08-45', 'MR-08-46']
        """
        if not self.graph.has_node(doc_id):
            return {}

        node_data = dict(self.graph.nodes[doc_id])

        # Trova documenti correlati
        references_to = [target for source, target in self.graph.out_edges(doc_id)]
        referenced_by = [source for source, target in self.graph.in_edges(doc_id)]

        node_data["references_to"] = references_to
        node_data["referenced_by"] = referenced_by

        return node_data

    def enrich(self, document: Dict[str, Any]) -> Dict[str, Any]:
        """
        Arricchisce documento con metadati del grafo.

        Args:
            document: Documento con 'text' e 'metadata'

        Returns:
            Documento con metadati grafo arricchiti

        Example:
            >>> builder = GraphBuilder()
            >>> doc = {
            ...     "text": "Contenuto...",
            ...     "metadata": {"source": "IL-08_21_Rev01.pdf"}
            ... }
            >>> enriched = builder.enrich(doc)
            >>> print(enriched['metadata']['graph'])
        """
        metadata = document.get("metadata", {})
        text = document.get("text", "")
        source = metadata.get("source", "")

        try:
            # Estrai info dal nome file
            filename = Path(source).name if source else ""
            doc_info = self.extract_doc_info(filename)

            if not doc_info:
                logger.debug(f"Nome file non valido: {filename}")
                return document

            doc_id = doc_info["doc_id"]

            # Estrai riferimenti dal contenuto
            references = []
            if self.config.build_references and text:
                references = self.extract_references(text)

            # Aggiungi al grafo
            self.add_document_to_graph(doc_id, doc_info, source, references)

            # Aggiungi metadati base
            if "metadata" not in document:
                document["metadata"] = {}

            document["metadata"]["doc_id"] = doc_id
            document["metadata"]["doc_type"] = doc_info["type_name"]
            document["metadata"]["chapter"] = doc_info["chapter"]
            document["metadata"]["revision"] = doc_info["revision"]

        except Exception as e:
            logger.error(f"Errore graph building: {e}")
            raise EnrichmentError(
                "Errore durante costruzione grafo",
                details={"error": str(e)}
            )

        return document

    def enrich_batch(
        self,
        documents: List[Dict[str, Any]],
        build_relations: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Arricchisce batch documenti e costruisce grafo completo.

        Args:
            documents: Lista documenti
            build_relations: Se True, costruisce relazioni dopo l'aggiunta

        Returns:
            Lista documenti arricchiti con metadati grafo

        Example:
            >>> builder = GraphBuilder()
            >>> docs = [{"text": "...", "metadata": {...}}, ...]
            >>> enriched = builder.enrich_batch(docs)
        """
        # Prima passata: aggiungi tutti i documenti
        enriched = []
        for doc in documents:
            try:
                enriched_doc = self.enrich(doc)
                enriched.append(enriched_doc)
            except Exception as e:
                logger.error(f"Errore arricchimento documento: {e}")
                enriched.append(doc)  # Mantieni originale

        # Seconda passata: costruisci relazioni
        if build_relations:
            self.build_hierarchy()

            # Aggiungi metadati grafo completi
            for doc in enriched:
                doc_id = doc.get("metadata", {}).get("doc_id")
                if doc_id:
                    graph_metadata = self.get_document_metadata(doc_id)
                    doc["metadata"]["graph"] = graph_metadata

        logger.info(
            f"Grafo costruito: {self.graph.number_of_nodes()} nodi, "
            f"{self.graph.number_of_edges()} archi"
        )

        return enriched

    def save_graph(self, output_path: Path) -> None:
        """
        Salva grafo in formato JSON.

        Args:
            output_path: Path file output

        Example:
            >>> builder = GraphBuilder()
            >>> builder.save_graph(Path("data/graphs/document_graph.json"))
        """
        graph_dict = {
            "nodes": [
                {"id": node, **data}
                for node, data in self.graph.nodes(data=True)
            ],
            "edges": [
                {"source": source, "target": target, **data}
                for source, target, data in self.graph.edges(data=True)
            ],
        }

        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(graph_dict, f, ensure_ascii=False, indent=2)

        logger.info(f"Grafo salvato in {output_path}")

    def load_graph(self, input_path: Path) -> None:
        """
        Carica grafo da file JSON.

        Args:
            input_path: Path file input

        Example:
            >>> builder = GraphBuilder()
            >>> builder.load_graph(Path("data/graphs/document_graph.json"))
        """
        with open(input_path, "r", encoding="utf-8") as f:
            graph_dict = json.load(f)

        self.graph = nx.DiGraph()

        # Aggiungi nodi
        for node in graph_dict["nodes"]:
            node_id = node.pop("id")
            self.graph.add_node(node_id, **node)

        # Aggiungi archi
        for edge in graph_dict["edges"]:
            source = edge.pop("source")
            target = edge.pop("target")
            self.graph.add_edge(source, target, **edge)

        logger.info(
            f"Grafo caricato: {self.graph.number_of_nodes()} nodi, "
            f"{self.graph.number_of_edges()} archi"
        )
