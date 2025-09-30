#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per la costruzione e gestione del grafo di conoscenza.
Rappresenta le relazioni tra documenti, capitoli, procedure e istruzioni.
"""

import os
import re
import json
import logging
import networkx as nx
from typing import List, Dict, Any, Optional, Union, Tuple, Set
from dataclasses import dataclass, field
import matplotlib.pyplot as plt

from rag.core.logger import get_component_logger

logger = get_component_logger("enrichment.knowledge_graph")

# Documentazione chiara per i tipi di documenti
DOCUMENT_TYPES = {
    "PS": "Procedure Sistema",
    "IL": "Istruzioni Lavoro",
    "MR": "Moduli Registrazione",
    "WO": "Workplace Organization"
}

@dataclass
class DocumentNode:
    """Rappresentazione di un nodo documento nel grafo."""
    id: str
    type: str  # PS, IL, MR, WO
    code: str  # es. IL-08_21
    chapter: str  # es. 08
    number: str  # es. 21
    revision: Optional[str] = None  # es. 01
    title: Optional[str] = None
    path: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DocumentRelation:
    """Rappresentazione di una relazione tra documenti."""
    source_id: str
    target_id: str
    type: str  # hierarchical, reference, semantic
    weight: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)


class KnowledgeGraph:
    """
    Grafo di conoscenza per rappresentare le relazioni tra documenti.
    """
    
    def __init__(self):
        """Inizializza il grafo di conoscenza."""
        # Crea il grafo diretto
        self.graph = nx.DiGraph()
        
        # Dizionario per mappare codici documento a ID
        self.code_to_id = {}
        
        logger.info("KnowledgeGraph inizializzato")
    
    def add_node(self, node: DocumentNode) -> str:
        """
        Aggiunge un nodo al grafo.
        
        Args:
            node: Nodo documento
            
        Returns:
            str: ID del nodo
        """
        # Aggiungi il nodo al grafo
        self.graph.add_node(
            node.id,
            type=node.type,
            code=node.code,
            chapter=node.chapter,
            number=node.number,
            revision=node.revision,
            title=node.title,
            path=node.path,
            **node.metadata
        )
        
        # Aggiorna la mappa codice -> ID
        self.code_to_id[node.code] = node.id
        
        logger.debug(f"Aggiunto nodo: {node.id} ({node.code})")
        return node.id
    
    def add_relation(self, relation: DocumentRelation) -> bool:
        """
        Aggiunge una relazione al grafo.
        
        Args:
            relation: Relazione tra documenti
            
        Returns:
            bool: True se la relazione è stata aggiunta, False altrimenti
        """
        # Verifica che i nodi esistano
        if not self.graph.has_node(relation.source_id) or not self.graph.has_node(relation.target_id):
            logger.warning(f"Impossibile aggiungere relazione: nodo non trovato ({relation.source_id} -> {relation.target_id})")
            return False
        
        # Aggiungi la relazione al grafo
        self.graph.add_edge(
            relation.source_id,
            relation.target_id,
            type=relation.type,
            weight=relation.weight,
            **relation.metadata
        )
        
        logger.debug(f"Aggiunta relazione: {relation.source_id} -> {relation.target_id} ({relation.type})")
        return True
    
    def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        """
        Ottiene un nodo dal grafo.
        
        Args:
            node_id: ID del nodo
            
        Returns:
            Optional[Dict[str, Any]]: Attributi del nodo o None se non trovato
        """
        if not self.graph.has_node(node_id):
            return None
        
        return dict(self.graph.nodes[node_id])
    
    def get_node_by_code(self, code: str) -> Optional[Dict[str, Any]]:
        """
        Ottiene un nodo dal grafo tramite il codice documento.
        
        Args:
            code: Codice documento
            
        Returns:
            Optional[Dict[str, Any]]: Attributi del nodo o None se non trovato
        """
        if code not in self.code_to_id:
            return None
        
        node_id = self.code_to_id[code]
        return self.get_node(node_id)
    
    def get_relations(self, node_id: str, direction: str = "outgoing") -> List[Dict[str, Any]]:
        """
        Ottiene le relazioni di un nodo.
        
        Args:
            node_id: ID del nodo
            direction: Direzione delle relazioni ('outgoing', 'incoming', 'both')
            
        Returns:
            List[Dict[str, Any]]: Lista di relazioni
        """
        if not self.graph.has_node(node_id):
            return []
        
        relations = []
        
        if direction in ["outgoing", "both"]:
            for target_id in self.graph.successors(node_id):
                edge_data = self.graph.get_edge_data(node_id, target_id)
                relations.append({
                    "source_id": node_id,
                    "target_id": target_id,
                    "direction": "outgoing",
                    **edge_data
                })
        
        if direction in ["incoming", "both"]:
            for source_id in self.graph.predecessors(node_id):
                edge_data = self.graph.get_edge_data(source_id, node_id)
                relations.append({
                    "source_id": source_id,
                    "target_id": node_id,
                    "direction": "incoming",
                    **edge_data
                })
        
        return relations
    
    def get_related_documents(self, node_id: str, relation_type: Optional[str] = None, max_depth: int = 1) -> List[Dict[str, Any]]:
        """
        Ottiene i documenti correlati a un nodo.
        
        Args:
            node_id: ID del nodo
            relation_type: Tipo di relazione (None per tutti)
            max_depth: Profondità massima di esplorazione
            
        Returns:
            List[Dict[str, Any]]: Lista di documenti correlati
        """
        if not self.graph.has_node(node_id):
            return []
        
        # Esplora il grafo fino alla profondità massima
        visited = {node_id}
        frontier = [(node_id, 0)]
        related = []
        
        while frontier:
            current_id, depth = frontier.pop(0)
            
            # Se abbiamo raggiunto la profondità massima, non esplorare oltre
            if depth >= max_depth:
                continue
            
            # Esplora i successori
            for target_id in self.graph.successors(current_id):
                edge_data = self.graph.get_edge_data(current_id, target_id)
                
                # Se è specificato un tipo di relazione, filtra
                if relation_type and edge_data.get("type") != relation_type:
                    continue
                
                if target_id not in visited:
                    visited.add(target_id)
                    frontier.append((target_id, depth + 1))
                    
                    # Aggiungi il documento correlato
                    node_data = self.get_node(target_id)
                    related.append({
                        "id": target_id,
                        "relation": {
                            "type": edge_data.get("type"),
                            "weight": edge_data.get("weight", 1.0),
                            "path": [current_id, target_id],
                            "depth": depth + 1
                        },
                        **node_data
                    })
        
        return related
    
    def get_hierarchical_path(self, node_id: str) -> List[Dict[str, Any]]:
        """
        Ottiene il percorso gerarchico di un nodo.
        
        Args:
            node_id: ID del nodo
            
        Returns:
            List[Dict[str, Any]]: Lista di nodi nel percorso gerarchico
        """
        if not self.graph.has_node(node_id):
            return []
        
        # Cerca il percorso verso l'alto nella gerarchia
        path = []
        current_id = node_id
        
        while True:
            # Cerca i predecessori con relazione gerarchica
            hierarchical_parents = []
            
            for source_id in self.graph.predecessors(current_id):
                edge_data = self.graph.get_edge_data(source_id, current_id)
                if edge_data.get("type") == "hierarchical":
                    hierarchical_parents.append((source_id, edge_data.get("weight", 1.0)))
            
            if not hierarchical_parents:
                break
            
            # Prendi il genitore con il peso maggiore
            parent_id, _ = max(hierarchical_parents, key=lambda x: x[1])
            
            # Aggiungi il genitore al percorso
            node_data = self.get_node(parent_id)
            path.append({
                "id": parent_id,
                **node_data
            })
            
            # Aggiorna l'ID corrente
            current_id = parent_id
        
        # Inverti il percorso per avere l'ordine corretto
        path.reverse()
        
        # Aggiungi il nodo corrente alla fine
        node_data = self.get_node(node_id)
        path.append({
            "id": node_id,
            **node_data
        })
        
        return path
    
    def search_nodes(self, query: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Cerca nodi nel grafo in base a criteri.
        
        Args:
            query: Criteri di ricerca
            
        Returns:
            List[Dict[str, Any]]: Lista di nodi che corrispondono ai criteri
        """
        results = []
        
        for node_id in self.graph.nodes:
            node_data = self.get_node(node_id)
            match = True
            
            for key, value in query.items():
                if key not in node_data or node_data[key] != value:
                    match = False
                    break
            
            if match:
                results.append({
                    "id": node_id,
                    **node_data
                })
        
        return results
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Converte il grafo in un dizionario.
        
        Returns:
            Dict[str, Any]: Rappresentazione del grafo come dizionario
        """
        nodes = []
        for node_id in self.graph.nodes:
            node_data = self.get_node(node_id)
            nodes.append({
                "id": node_id,
                **node_data
            })
        
        edges = []
        for source_id, target_id in self.graph.edges:
            edge_data = self.graph.get_edge_data(source_id, target_id)
            edges.append({
                "source_id": source_id,
                "target_id": target_id,
                **edge_data
            })
        
        return {
            "nodes": nodes,
            "edges": edges
        }
    
    def from_dict(self, data: Dict[str, Any]) -> None:
        """
        Carica il grafo da un dizionario.
        
        Args:
            data: Rappresentazione del grafo come dizionario
        """
        # Resetta il grafo
        self.graph = nx.DiGraph()
        self.code_to_id = {}
        
        # Aggiungi i nodi
        for node_data in data.get("nodes", []):
            node_id = node_data.pop("id")
            code = node_data.get("code")
            
            self.graph.add_node(node_id, **node_data)
            
            if code:
                self.code_to_id[code] = node_id
        
        # Aggiungi le relazioni
        for edge_data in data.get("edges", []):
            source_id = edge_data.pop("source_id")
            target_id = edge_data.pop("target_id")
            
            if self.graph.has_node(source_id) and self.graph.has_node(target_id):
                self.graph.add_edge(source_id, target_id, **edge_data)
        
        logger.info(f"Grafo caricato: {len(self.graph.nodes)} nodi, {len(self.graph.edges)} relazioni")
    
    def save(self, file_path: str) -> bool:
        """
        Salva il grafo su file.
        
        Args:
            file_path: Percorso del file
            
        Returns:
            bool: True se il salvataggio è riuscito, False altrimenti
        """
        try:
            # Converti il grafo in dizionario
            data = self.to_dict()
            
            # Crea la directory se non esiste
            os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
            
            # Salva il dizionario come JSON
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            logger.info(f"Grafo salvato: {file_path}")
            return True
        
        except Exception as e:
            logger.error(f"Errore nel salvataggio del grafo: {e}")
            return False
    
    def load(self, file_path: str) -> bool:
        """
        Carica il grafo da file.
        
        Args:
            file_path: Percorso del file
            
        Returns:
            bool: True se il caricamento è riuscito, False altrimenti
        """
        try:
            # Carica il dizionario da JSON
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            # Carica il grafo dal dizionario
            self.from_dict(data)
            
            logger.info(f"Grafo caricato: {file_path}")
            return True
        
        except Exception as e:
            logger.error(f"Errore nel caricamento del grafo: {e}")
            return False
    
    def visualize(self, output_file: Optional[str] = None, show: bool = True) -> None:
        """
        Visualizza il grafo.
        
        Args:
            output_file: Percorso del file di output (None per non salvare)
            show: Se True, mostra il grafo
        """
        try:
            # Crea un grafo di visualizzazione
            plt.figure(figsize=(12, 8))
            
            # Posiziona i nodi
            pos = nx.spring_layout(self.graph)
            
            # Colori per i tipi di nodi
            node_colors = {
                "PS": "red",
                "IL": "blue",
                "MR": "green",
                "WO": "orange"
            }
            
            # Disegna i nodi
            for node_type, color in node_colors.items():
                node_list = [n for n, d in self.graph.nodes(data=True) if d.get("type") == node_type]
                nx.draw_networkx_nodes(self.graph, pos, nodelist=node_list, node_color=color, node_size=500, alpha=0.8, label=node_type)
            
            # Colori per i tipi di relazioni
            edge_colors = {
                "hierarchical": "black",
                "reference": "gray",
                "semantic": "lightblue"
            }
            
            # Disegna le relazioni
            for edge_type, color in edge_colors.items():
                edge_list = [(u, v) for u, v, d in self.graph.edges(data=True) if d.get("type") == edge_type]
                nx.draw_networkx_edges(self.graph, pos, edgelist=edge_list, edge_color=color, width=1.5, alpha=0.7, label=edge_type)
            
            # Disegna le etichette dei nodi
            labels = {n: d.get("code", n) for n, d in self.graph.nodes(data=True)}
            nx.draw_networkx_labels(self.graph, pos, labels=labels, font_size=10)
            
            # Aggiungi la legenda
            plt.legend()
            
            # Rimuovi gli assi
            plt.axis("off")
            
            # Salva l'immagine
            if output_file:
                plt.savefig(output_file, bbox_inches="tight")
                logger.info(f"Grafo visualizzato: {output_file}")
            
            # Mostra il grafo
            if show:
                plt.show()
            
            plt.close()
        
        except Exception as e:
            logger.error(f"Errore nella visualizzazione del grafo: {e}")


class DocumentGraphBuilder:
    """
    Costruttore del grafo di conoscenza per documenti.
    """
    
    def __init__(self):
        """Inizializza il costruttore del grafo."""
        self.graph = KnowledgeGraph()
        
        # Pattern per l'estrazione di codici documento standard
        self.doc_pattern = re.compile(r'(PS|IL|MR|WO)-(\d+)[_-](\d+)(?:_Rev(\d+)|_R(\d+(?:\.\d+)?))?', re.IGNORECASE)
        
        # Pattern per i tools WO che non seguono il formato standard
        self.wo_tools_pattern = re.compile(r'^(-)?WO_([A-Za-z0-9]+)(?:_R(\d+(?:\.\d+)?))?(?:_([A-Za-z]+))?\.pdf$', re.IGNORECASE)
        
        # Pattern per estrazione revisione
        self.rev_patterns = [
            re.compile(r'_Rev(\d+)', re.IGNORECASE),  # Pattern Rev01
            re.compile(r'_R(\d+(?:\.\d+)?)', re.IGNORECASE),  # Pattern R01 o r1.3
        ]
        
        logger.info("DocumentGraphBuilder inizializzato con supporto avanzato per WO tools")
    
    def _extract_title_from_filename(self, filename: str, doc_code: str = None, rev_part: str = None) -> str:
        """
        Estrae il titolo dal nome del file in modo intelligente.
        
        Args:
            filename: Nome del file
            doc_code: Codice documento se disponibile
            rev_part: Parte della revisione se disponibile
            
        Returns:
            str: Titolo estratto
        """
        # Rimuovi estensione
        name_without_ext = os.path.splitext(filename)[0]
        
        # Casi specifici: file WO tools
        wo_match = self.wo_tools_pattern.match(filename)
        if wo_match:
            # Per i tools WO, usa la parte dopo WO_ come titolo
            tool_name = wo_match.group(2)
            # Converti CamelCase in spazi (es: SpaghettiChart -> Spaghetti Chart)
            tool_name = re.sub(r'(?<!^)(?=[A-Z])', ' ', tool_name)
            return f"Tool WO - {tool_name}"
        
        # Estrazione per file standard
        if doc_code and rev_part:
            # Rimuovi il codice e la revisione dal nome file per ottenere il titolo
            title_part = name_without_ext.replace(doc_code, "").replace(rev_part, "")
            # Pulisci underscore e trattini iniziali/finali
            title_part = title_part.strip("_-")
            
            # Se ancora c'è un underscore all'inizio, probabilmente è il separatore dopo la revisione
            if title_part.startswith("_"):
                title_part = title_part[1:]
                
            # Sostituisci underscore con spazi e pulisci
            title_part = title_part.replace("_", " ").strip()
            
            if title_part:
                return title_part
        
        # Fallback: se non troviamo un titolo in modo strutturato, prova a estrarre l'ultima parte
        parts = name_without_ext.split("_")
        if len(parts) > 1:
            # Prendi l'ultima parte come titolo potenziale
            return parts[-1].replace("_", " ").strip()
        
        # Fallback finale: usa il nome file senza estensione
        return name_without_ext
    
    def build_from_paths(self, file_paths: List[str]) -> KnowledgeGraph:
        """
        Costruisce il grafo di conoscenza dai percorsi dei file.
        
        Args:
            file_paths: Lista di percorsi dei file
            
        Returns:
            KnowledgeGraph: Grafo di conoscenza
        """
        # Estrai i nodi dai percorsi
        nodes = self._extract_nodes_from_paths(file_paths)
        
        # Aggiungi i nodi al grafo
        for node in nodes:
            self.graph.add_node(node)
        
        # Crea le relazioni gerarchiche
        self._create_hierarchical_relations()
        
        # Crea le relazioni di riferimento
        self._create_reference_relations(file_paths)
        
        logger.info(f"Grafo costruito: {len(self.graph.graph.nodes)} nodi, {len(self.graph.graph.edges)} relazioni")
        return self.graph
    
    def _extract_nodes_from_paths(self, file_paths: List[str]) -> List[DocumentNode]:
        """
        Estrae i nodi dai percorsi dei file con supporto avanzato per diversi formati.
        
        Args:
            file_paths: Lista di percorsi dei file
            
        Returns:
            List[DocumentNode]: Lista di nodi documento
        """
        nodes = []
        
        for path in file_paths:
            # Estrai il nome del file
            filename = os.path.basename(path)
            
            # Prima prova con il pattern standard
            match = self.doc_pattern.search(filename)
            if match:
                doc_type = match.group(1).upper()
                chapter = match.group(2)
                number = match.group(3)
                revision = match.group(4) if match.group(4) else match.group(5)  # Supporta entrambi i formati di revisione
                
                # Crea il codice documento
                code = f"{doc_type}-{chapter}_{number}"
                
                # Crea l'ID del nodo
                node_id = f"{code}_{revision}" if revision else code
                
                # Trova la parte di revisione completa nel nome file per aiutare l'estrazione del titolo
                rev_part = ""
                for rev_pattern in self.rev_patterns:
                    rev_match = rev_pattern.search(filename)
                    if rev_match:
                        rev_start, rev_end = rev_match.span()
                        rev_part = filename[rev_start:rev_end]
                        break
                
                # Estrai il titolo in modo intelligente
                title = self._extract_title_from_filename(filename, code, rev_part)
                
                # Aggiungi il tipo documento in forma leggibile ai metadati
                doc_type_description = DOCUMENT_TYPES.get(doc_type, doc_type)
                
                # Crea il nodo con metadati arricchiti
                node = DocumentNode(
                    id=node_id,
                    type=doc_type,
                    code=code,
                    chapter=chapter,
                    number=number,
                    revision=revision,
                    title=title,
                    path=path,
                    metadata={
                        "filename": filename,
                        "tipo_documento": doc_type_description,
                        "capitolo": f"Capitolo {chapter}"
                    }
                )
                
                nodes.append(node)
                continue
            
            # Se non è un documento standard, controlla se è un tool WO
            wo_match = self.wo_tools_pattern.match(filename)
            if wo_match:
                tool_name = wo_match.group(2)
                revision = wo_match.group(3)
                language = wo_match.group(4) or "ITA"
                
                # Crea un codice artificiale per i tools WO
                code = f"WO-TOOL_{tool_name}"
                
                # Crea l'ID del nodo
                node_id = f"{code}_{revision}" if revision else code
                
                # Estrai il titolo in modo intelligente
                title = self._extract_title_from_filename(filename)
                
                # Capitolo 10 è dove si trovano tutti i tools WO
                chapter = "10"
                
                # Crea il nodo
                node = DocumentNode(
                    id=node_id,
                    type="WO",
                    code=code,
                    chapter=chapter,
                    number="TOOL",
                    revision=revision,
                    title=title,
                    path=path,
                    metadata={
                        "filename": filename,
                        "tipo_documento": DOCUMENT_TYPES.get("WO"),
                        "capitolo": f"Capitolo {chapter}",
                        "tool_name": tool_name,
                        "language": language
                    }
                )
                
                nodes.append(node)
        
        logger.info(f"Estratti {len(nodes)} nodi dai percorsi")
        return nodes
    
    def _create_hierarchical_relations(self) -> None:
        """Crea le relazioni gerarchiche tra i nodi."""
        # Mappa per i nodi per tipo e capitolo
        nodes_by_type_chapter = {}
        
        # Raggruppa i nodi per tipo e capitolo
        for node_id in self.graph.graph.nodes:
            node_data = self.graph.get_node(node_id)
            type_chapter = (node_data["type"], node_data["chapter"])
            
            if type_chapter not in nodes_by_type_chapter:
                nodes_by_type_chapter[type_chapter] = []
            
            nodes_by_type_chapter[type_chapter].append(node_id)
        
        # Crea le relazioni gerarchiche
        # PS -> IL -> MR -> WO
        hierarchy = ["PS", "IL", "MR", "WO"]
        
        for i in range(len(hierarchy) - 1):
            parent_type = hierarchy[i]
            child_type = hierarchy[i + 1]
            
            for chapter in set(ch for t, ch in nodes_by_type_chapter.keys()):
                parent_key = (parent_type, chapter)
                child_key = (child_type, chapter)
                
                if parent_key in nodes_by_type_chapter and child_key in nodes_by_type_chapter:
                    for parent_id in nodes_by_type_chapter[parent_key]:
                        for child_id in nodes_by_type_chapter[child_key]:
                            # Crea la relazione gerarchica
                            relation = DocumentRelation(
                                source_id=parent_id,
                                target_id=child_id,
                                type="hierarchical",
                                weight=1.0
                            )
                            
                            self.graph.add_relation(relation)
    
    def _create_reference_relations(self, file_paths: List[str]) -> None:
        """
        Crea le relazioni di riferimento tra i nodi.
        
        Args:
            file_paths: Lista di percorsi dei file
        """
        # Mappa dei codici documento
        doc_codes = {node_id: data["code"] for node_id, data in self.graph.graph.nodes(data=True)}
        
        # Per ogni file, cerca riferimenti ad altri documenti
        for path in file_paths:
            try:
                # Leggi il contenuto del file
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                
                # Estrai il codice del documento corrente
                filename = os.path.basename(path)
                current_match = self.doc_pattern.search(filename)
                
                if not current_match:
                    continue
                
                current_code = f"{current_match.group(1)}-{current_match.group(2)}_{current_match.group(3)}"
                current_id = None
                
                # Trova l'ID del nodo corrente
                for node_id, code in doc_codes.items():
                    if code == current_code:
                        current_id = node_id
                        break
                
                if not current_id:
                    continue
                
                # Cerca riferimenti ad altri documenti nel contenuto
                for match in self.doc_pattern.finditer(content):
                    ref_type = match.group(1).upper()
                    ref_chapter = match.group(2)
                    ref_number = match.group(3)
                    
                    ref_code = f"{ref_type}-{ref_chapter}_{ref_number}"
                    
                    # Salta i riferimenti al documento stesso
                    if ref_code == current_code:
                        continue
                    
                    # Trova l'ID del nodo di riferimento
                    ref_id = None
                    for node_id, code in doc_codes.items():
                        if code == ref_code:
                            ref_id = node_id
                            break
                    
                    if not ref_id:
                        continue
                    
                    # Crea la relazione di riferimento
                    relation = DocumentRelation(
                        source_id=current_id,
                        target_id=ref_id,
                        type="reference",
                        weight=1.0
                    )
                    
                    self.graph.add_relation(relation)
            
            except Exception as e:
                logger.warning(f"Errore nell'analisi del file {path}: {e}")


def build_document_graph(file_paths: List[str], output_file: Optional[str] = None) -> KnowledgeGraph:
    """
    Costruisce un grafo di conoscenza dai percorsi dei file.
    
    Args:
        file_paths: Lista di percorsi dei file
        output_file: Percorso del file di output (None per non salvare)
        
    Returns:
        KnowledgeGraph: Grafo di conoscenza
    """
    builder = DocumentGraphBuilder()
    graph = builder.build_from_paths(file_paths)
    
    if output_file:
        graph.save(output_file)
    
    return graph


def load_document_graph(file_path: str) -> Optional[KnowledgeGraph]:
    """
    Carica un grafo di conoscenza da file.
    
    Args:
        file_path: Percorso del file
        
    Returns:
        Optional[KnowledgeGraph]: Grafo di conoscenza o None se il caricamento fallisce
    """
    graph = KnowledgeGraph()
    
    if graph.load(file_path):
        return graph
    
    return None


def print_document_info(graph: KnowledgeGraph) -> None:
    """
    Visualizza informazioni chiare sui documenti nel grafo.
    
    Args:
        graph: Grafo di conoscenza
    """
    print("\nInformazioni sui documenti nel grafo:")
    print("-" * 80)
    print(f"{'Codice':<15} {'Tipo':<25} {'Capitolo':<10} {'Revisione':<10} {'Titolo':<30}")
    print("-" * 80)
    
    for node_id in graph.graph.nodes:
        node_data = graph.get_node(node_id)
        doc_type = node_data.get("type", "")
        doc_type_desc = DOCUMENT_TYPES.get(doc_type, doc_type)
        
        print(f"{node_data.get('code', ''):<15} "
              f"{doc_type_desc:<25} "
              f"{node_data.get('chapter', ''):<10} "
              f"{node_data.get('revision', ''):<10} "
              f"{(node_data.get('title', '') or '')[:30]:<30}")
    
    print("-" * 80)


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Esempio di percorsi di file
    file_paths = [
        "data/pdfs/PS-08_01_Rev02_Pianificazione dei processi.pdf",
        "data/pdfs/IL-08_21_Rev01_Controllo visivo delle saldature.pdf",
        "data/pdfs/IL-08_22_Rev01_Controlli liquidi penetranti.pdf",
        "data/pdfs/MR-08_66_Rev01_Referto giunti ad arco.pdf",
        "data/pdfs/MR-08_67_Rev01_Limiti accettabilità imperfezioni saldatura.pdf"
    ]
    
    # Costruisci il grafo
    graph = build_document_graph(file_paths, "data/knowledge_graph.json")
    
    # Visualizza il grafo
    graph.visualize("data/knowledge_graph.png")
    
    # Esempio di utilizzo del grafo
    print("\nNodi nel grafo:")
    for node_id in graph.graph.nodes:
        node_data = graph.get_node(node_id)
        print(f"  {node_id}: {node_data['code']} ({node_data['type']})")
    
    print("\nRelazioni nel grafo:")
    for source_id, target_id in graph.graph.edges:
        edge_data = graph.graph.get_edge_data(source_id, target_id)
        source_data = graph.get_node(source_id)
        target_data = graph.get_node(target_id)
        print(f"  {source_data['code']} -> {target_data['code']} ({edge_data['type']})")
    
    # Esempio di ricerca
    print("\nDocumenti correlati a IL-08_21:")
    related = graph.get_related_documents(graph.code_to_id.get("IL-08_21"))
    for doc in related:
        print(f"  {doc['code']} ({doc['relation']['type']})")
    
    # Esempio di percorso gerarchico
    print("\nPercorso gerarchico di MR-08_66:")
    path = graph.get_hierarchical_path(graph.code_to_id.get("MR-08_66"))
    for node in path:
        print(f"  {node['code']} ({node['type']})")
