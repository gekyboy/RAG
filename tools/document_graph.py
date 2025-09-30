#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Costruzione di un Knowledge Graph per documenti tecnici.
Questo script analizza la struttura dei documenti tecnici e costruisce un grafo
delle relazioni tra di essi, basandosi sulle convenzioni di denominazione e sui riferimenti incrociati.
"""

import os
import re
import json
import logging
import argparse
import networkx as nx
from tqdm import tqdm
import matplotlib.pyplot as plt
from collections import defaultdict

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("document_graph.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class DocumentGraphBuilder:
    """
    Classe per la costruzione di un grafo delle relazioni tra documenti tecnici.
    """
    
    def __init__(self):
        """
        Inizializza il costruttore del grafo dei documenti.
        """
        self.graph = nx.DiGraph()
        
        # Mappatura delle relazioni tra tipi di documenti
        self.document_types = {
            "PS": "Procedura Sistema",
            "IL": "Istruzione Lavoro",
            "MR": "Modulo Registrazione",
            "WO": "Workplace Organization"
        }
        
        # Modelli regex per l'estrazione di informazioni dai nomi file
        self.doc_pattern = re.compile(r'(PS|IL|MR|WO)[-_](\d+)[-_](\d+)')
        self.rev_pattern = re.compile(r'Rev(\d+)')
        
        # Modello per trovare riferimenti a documenti nel testo
        self.ref_pattern = re.compile(r'(PS|IL|MR|WO)[-_](\d+)[-_](\d+)')
    
    def extract_doc_info(self, filename):
        """
        Estrae informazioni dal nome del file.
        
        Args:
            filename (str): Nome del file
            
        Returns:
            dict: Informazioni estratte dal nome del file o None se non è un documento valido
        """
        # Estrai tipo documento, capitolo e numero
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
            "type_name": self.document_types.get(doc_type, "Altro")
        }
    
    def extract_references(self, text):
        """
        Estrae riferimenti ad altri documenti dal testo.
        
        Args:
            text (str): Testo da analizzare
            
        Returns:
            list: Lista di riferimenti trovati
        """
        references = []
        for match in self.ref_pattern.finditer(text):
            doc_type = match.group(1)
            chapter = match.group(2)
            doc_number = match.group(3)
            ref_id = f"{doc_type}-{chapter}-{doc_number}"
            references.append(ref_id)
        
        return list(set(references))  # Rimuovi duplicati
    
    def add_document(self, file_path, content=None):
        """
        Aggiunge un documento al grafo.
        
        Args:
            file_path (str): Percorso del file
            content (str, optional): Contenuto del file, se disponibile
            
        Returns:
            str: ID del documento o None se non è un documento valido
        """
        filename = os.path.basename(file_path)
        doc_info = self.extract_doc_info(filename)
        
        if not doc_info:
            return None
        
        doc_id = doc_info["doc_id"]
        
        # Aggiungi nodo al grafo se non esiste già
        if not self.graph.has_node(doc_id):
            self.graph.add_node(
                doc_id,
                file_path=file_path,
                filename=filename,
                type=doc_info["type"],
                chapter=doc_info["chapter"],
                number=doc_info["number"],
                revision=doc_info["revision"],
                type_name=doc_info["type_name"]
            )
        
        # Estrai riferimenti dal contenuto se disponibile
        if content:
            references = self.extract_references(content)
            for ref_id in references:
                # Aggiungi arco dal documento corrente al documento referenziato
                self.graph.add_edge(doc_id, ref_id, type="reference")
        
        return doc_id
    
    def build_implicit_relations(self):
        """
        Costruisce relazioni implicite tra documenti basate su convenzioni di denominazione.
        """
        # Raggruppa documenti per capitolo
        chapter_docs = defaultdict(lambda: defaultdict(list))
        for node, data in self.graph.nodes(data=True):
            chapter = data.get("chapter")
            doc_type = data.get("type")
            if chapter and doc_type:
                chapter_docs[chapter][doc_type].append(node)
        
        # Crea relazioni gerarchiche PS -> IL -> MR
        for chapter, types in chapter_docs.items():
            # PS -> IL dello stesso capitolo
            for ps_doc in types.get("PS", []):
                for il_doc in types.get("IL", []):
                    self.graph.add_edge(ps_doc, il_doc, type="hierarchy")
            
            # IL -> MR con stesso numero
            for il_doc in types.get("IL", []):
                il_number = self.graph.nodes[il_doc].get("number")
                for mr_doc in types.get("MR", []):
                    mr_number = self.graph.nodes[mr_doc].get("number")
                    if il_number == mr_number:
                        self.graph.add_edge(il_doc, mr_doc, type="hierarchy")
    
    def process_directory(self, directory_path, extensions=None, read_content=True):
        """
        Elabora tutti i file in una directory e costruisce il grafo dei documenti.
        
        Args:
            directory_path (str): Percorso della directory da elaborare
            extensions (list, optional): Lista di estensioni di file da elaborare
            read_content (bool): Se True, legge il contenuto dei file per estrarre riferimenti
            
        Returns:
            nx.DiGraph: Grafo dei documenti
        """
        if not os.path.isdir(directory_path):
            logger.error(f"La directory {directory_path} non esiste")
            return self.graph
        
        if extensions is None:
            extensions = ['.txt', '.doc', '.docx', '.pdf']
        
        # Trova tutti i file con le estensioni specificate
        files_to_process = []
        for root, _, files in os.walk(directory_path):
            for file in files:
                if any(file.lower().endswith(ext) for ext in extensions):
                    files_to_process.append(os.path.join(root, file))
        
        logger.info(f"Trovati {len(files_to_process)} file da elaborare in {directory_path}")
        
        # Prima passata: aggiungi tutti i documenti al grafo
        for file_path in tqdm(files_to_process, desc="Aggiunta documenti"):
            if read_content:
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    self.add_document(file_path, content)
                except Exception as e:
                    logger.error(f"Errore nella lettura di {file_path}: {e}")
                    self.add_document(file_path)
            else:
                self.add_document(file_path)
        
        # Seconda passata: costruisci relazioni implicite
        logger.info("Costruzione relazioni implicite...")
        self.build_implicit_relations()
        
        logger.info(f"Grafo costruito con {self.graph.number_of_nodes()} nodi e {self.graph.number_of_edges()} archi")
        return self.graph
    
    def save_graph(self, output_file):
        """
        Salva il grafo in formato JSON.
        
        Args:
            output_file (str): Percorso del file di output
        """
        # Converti il grafo in un dizionario
        graph_dict = {
            "nodes": [],
            "edges": []
        }
        
        # Aggiungi nodi
        for node, data in self.graph.nodes(data=True):
            graph_dict["nodes"].append({
                "id": node,
                **data
            })
        
        # Aggiungi archi
        for source, target, data in self.graph.edges(data=True):
            graph_dict["edges"].append({
                "source": source,
                "target": target,
                **data
            })
        
        # Salva il grafo
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(graph_dict, f, ensure_ascii=False, indent=2)
            logger.info(f"Grafo salvato in {output_file}")
        except Exception as e:
            logger.error(f"Errore nel salvataggio del grafo: {e}")
    
    def visualize_graph(self, output_file=None, figsize=(12, 10)):
        """
        Visualizza il grafo.
        
        Args:
            output_file (str, optional): Percorso del file di output per l'immagine
            figsize (tuple): Dimensioni della figura
        """
        plt.figure(figsize=figsize)
        
        # Posizionamento dei nodi
        pos = nx.spring_layout(self.graph, seed=42)
        
        # Colori per i diversi tipi di documento
        node_colors = {
            "PS": "red",
            "IL": "green",
            "MR": "blue",
            "WO": "purple"
        }
        
        # Disegna nodi
        for doc_type, color in node_colors.items():
            nodes = [node for node, data in self.graph.nodes(data=True) if data.get("type") == doc_type]
            nx.draw_networkx_nodes(self.graph, pos, nodelist=nodes, node_color=color, node_size=300, alpha=0.8, label=self.document_types.get(doc_type))
        
        # Disegna archi
        reference_edges = [(u, v) for u, v, d in self.graph.edges(data=True) if d.get("type") == "reference"]
        hierarchy_edges = [(u, v) for u, v, d in self.graph.edges(data=True) if d.get("type") == "hierarchy"]
        
        nx.draw_networkx_edges(self.graph, pos, edgelist=reference_edges, edge_color="gray", alpha=0.5, arrows=True, label="Riferimento")
        nx.draw_networkx_edges(self.graph, pos, edgelist=hierarchy_edges, edge_color="black", style="dashed", alpha=0.7, arrows=True, label="Gerarchia")
        
        # Disegna etichette
        nx.draw_networkx_labels(self.graph, pos, font_size=8)
        
        plt.title("Grafo dei Documenti")
        plt.legend()
        plt.axis("off")
        
        if output_file:
            plt.savefig(output_file, bbox_inches="tight")
            logger.info(f"Visualizzazione salvata in {output_file}")
        else:
            plt.show()
    
    def get_document_metadata(self, doc_id):
        """
        Ottiene i metadati di un documento.
        
        Args:
            doc_id (str): ID del documento
            
        Returns:
            dict: Metadati del documento
        """
        if not self.graph.has_node(doc_id):
            return {}
        
        node_data = self.graph.nodes[doc_id]
        
        # Trova documenti correlati
        references_to = [target for source, target in self.graph.out_edges(doc_id)]
        referenced_by = [source for source, target in self.graph.in_edges(doc_id)]
        
        # Crea una copia del dizionario node_data per evitare di modificare l'originale
        metadata = dict(node_data)
        metadata["references_to"] = references_to
        metadata["referenced_by"] = referenced_by
        
        return metadata
    
    def enrich_document_metadata(self, doc_id, original_metadata=None):
        """
        Arricchisce i metadati di un documento con informazioni dal grafo.
        
        Args:
            doc_id (str): ID del documento
            original_metadata (dict, optional): Metadati originali da arricchire
            
        Returns:
            dict: Metadati arricchiti
        """
        if not self.graph.has_node(doc_id):
            return original_metadata or {}
        
        graph_metadata = self.get_document_metadata(doc_id)
        
        if not original_metadata:
            return graph_metadata
        
        # Converti le liste in tuple per assicurarsi che siano hashable
        references_to = tuple(graph_metadata.get("references_to", []))
        referenced_by = tuple(graph_metadata.get("referenced_by", []))
        
        # Unisci i metadati originali con quelli del grafo
        enriched_metadata = {}
        enriched_metadata.update(original_metadata)  # Usa update invece di **
        enriched_metadata["document_type"] = graph_metadata.get("type_name")
        enriched_metadata["document_chapter"] = graph_metadata.get("chapter")
        enriched_metadata["document_revision"] = graph_metadata.get("revision")
        enriched_metadata["related_documents"] = {
            "references_to": list(references_to),  # Riconverti in lista per l'output
            "referenced_by": list(referenced_by)
        }
        
        return enriched_metadata

def main():
    parser = argparse.ArgumentParser(description='Costruzione di un Knowledge Graph per documenti tecnici')
    parser.add_argument('--input', '-i', required=True, help='Directory di input contenente i documenti')
    parser.add_argument('--output', '-o', help='File di output per il grafo (JSON)')
    parser.add_argument('--extensions', '-e', nargs='+', default=['.txt', '.doc', '.docx', '.pdf'], 
                        help='Estensioni dei file da elaborare')
    parser.add_argument('--no-content', action='store_true', help='Non leggere il contenuto dei file')
    parser.add_argument('--visualize', '-v', action='store_true', help='Visualizza il grafo')
    parser.add_argument('--image', help='File di output per l\'immagine del grafo')
    
    args = parser.parse_args()
    
    builder = DocumentGraphBuilder()
    builder.process_directory(args.input, args.extensions, not args.no_content)
    
    if args.output:
        builder.save_graph(args.output)
    
    if args.visualize or args.image:
        builder.visualize_graph(args.image)

if __name__ == "__main__":
    main()
