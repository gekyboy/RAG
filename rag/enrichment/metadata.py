#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per l'arricchimento dei metadati dei documenti.
Integra informazioni strutturali, entità estratte e relazioni dal grafo di conoscenza.
"""

import os
import re
import json
import logging
from typing import List, Dict, Any, Optional, Union, Tuple, Set
from dataclasses import dataclass, field

from rag.core.logger import get_component_logger
from rag.enrichment.ner import Entity, extract_entities
from rag.enrichment.knowledge_graph import KnowledgeGraph, DocumentNode

logger = get_component_logger("enrichment.metadata")

@dataclass
class EnrichedMetadata:
    """Rappresentazione dei metadati arricchiti."""
    # Metadati originali
    original: Dict[str, Any] = field(default_factory=dict)
    
    # Metadati strutturali
    doc_type: Optional[str] = None  # PS, IL, MR, WO
    doc_code: Optional[str] = None  # es. IL-08_21
    chapter: Optional[str] = None  # es. 08
    doc_number: Optional[str] = None  # es. 21
    revision: Optional[str] = None  # es. 01
    title: Optional[str] = None
    filename: Optional[str] = None
    path: Optional[str] = None
    
    # Metadati di contenuto
    entities: List[Entity] = field(default_factory=list)
    norms: List[str] = field(default_factory=list)
    doc_codes: List[str] = field(default_factory=list)
    measurements: List[str] = field(default_factory=list)
    
    # Metadati di relazione
    related_docs: List[Dict[str, Any]] = field(default_factory=list)
    hierarchical_path: List[Dict[str, Any]] = field(default_factory=list)
    
    # Metadati semantici
    key_concepts: List[str] = field(default_factory=list)
    categories: List[str] = field(default_factory=list)
    domain: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Converte i metadati in un dizionario.
        
        Returns:
            Dict[str, Any]: Rappresentazione dei metadati come dizionario
        """
        result = {}
        
        # Aggiungi i metadati originali
        result.update(self.original)
        
        # Aggiungi i metadati strutturali
        if self.doc_type:
            result["doc_type"] = self.doc_type
        if self.doc_code:
            result["doc_code"] = self.doc_code
        if self.chapter:
            result["chapter"] = self.chapter
        if self.doc_number:
            result["doc_number"] = self.doc_number
        if self.revision:
            result["revision"] = self.revision
        if self.title:
            result["title"] = self.title
        if self.filename:
            result["filename"] = self.filename
        if self.path:
            result["path"] = self.path
        
        # Aggiungi i metadati di contenuto
        if self.entities:
            result["entities"] = [
                {
                    "text": entity.text,
                    "type": entity.type,
                    "start": entity.start,
                    "end": entity.end,
                    "confidence": entity.confidence
                }
                for entity in self.entities
            ]
        if self.norms:
            result["norms"] = self.norms
        if self.doc_codes:
            result["doc_codes"] = self.doc_codes
        if self.measurements:
            result["measurements"] = self.measurements
        
        # Aggiungi i metadati di relazione
        if self.related_docs:
            result["related_docs"] = self.related_docs
        if self.hierarchical_path:
            result["hierarchical_path"] = self.hierarchical_path
        
        # Aggiungi i metadati semantici
        if self.key_concepts:
            result["key_concepts"] = self.key_concepts
        if self.categories:
            result["categories"] = self.categories
        if self.domain:
            result["domain"] = self.domain
        
        return result


class MetadataEnricher:
    """
    Arricchitore di metadati per documenti.
    """
    
    def __init__(
        self, 
        knowledge_graph: Optional[KnowledgeGraph] = None,
        ner_strategy: str = "hybrid",
        ner_model: str = "llama3:8b",
        extract_doc_structure: bool = True,
        extract_entities: bool = True,
        extract_relations: bool = True,
        extract_semantics: bool = True
    ):
        """
        Inizializza l'arricchitore di metadati.
        
        Args:
            knowledge_graph: Grafo di conoscenza
            ner_strategy: Strategia di estrazione entità ('regex', 'llm', 'hybrid')
            ner_model: Modello LLM da utilizzare per NER
            extract_doc_structure: Se True, estrae la struttura del documento
            extract_entities: Se True, estrae le entità
            extract_relations: Se True, estrae le relazioni
            extract_semantics: Se True, estrae informazioni semantiche
        """
        self.knowledge_graph = knowledge_graph
        self.ner_strategy = ner_strategy
        self.ner_model = ner_model
        
        self.extract_doc_structure = extract_doc_structure
        self.extract_entities = extract_entities
        self.extract_relations = extract_relations
        self.extract_semantics = extract_semantics
        
        # Pattern per l'estrazione di codici documento
        self.doc_pattern = re.compile(r'(PS|IL|MR|WO)-(\d+)[_-](\d+)(?:_Rev(\d+))?', re.IGNORECASE)
        
        # Mappa delle categorie per capitolo
        self.chapter_categories = {
            "04": ["Gestione", "Direzione"],
            "06": ["Sicurezza", "Ambiente"],
            "07": ["Risorse", "Manutenzione", "Documentazione"],
            "08": ["Produzione", "Qualità", "Controllo"],
            "09": ["Monitoraggio", "Misurazione"],
            "10": ["Miglioramento", "Kaizen"]
        }
        
        # Mappa dei domini per tipo documento
        self.type_domains = {
            "PS": "Procedura di Sistema",
            "IL": "Istruzione di Lavoro",
            "MR": "Modulo di Registrazione",
            "WO": "Workplace Organization"
        }
        
        logger.info(f"MetadataEnricher inizializzato: ner_strategy={ner_strategy}, extract_doc_structure={extract_doc_structure}, extract_entities={extract_entities}, extract_relations={extract_relations}")
    
    def enrich_metadata(
        self, 
        text: str, 
        metadata: Dict[str, Any],
        chunk_index: Optional[int] = None
    ) -> EnrichedMetadata:
        """
        Arricchisce i metadati di un documento.
        
        Args:
            text: Testo del documento
            metadata: Metadati originali
            chunk_index: Indice del chunk (se applicabile)
            
        Returns:
            EnrichedMetadata: Metadati arricchiti
        """
        # Crea i metadati arricchiti
        enriched = EnrichedMetadata(original=metadata.copy())
        
        # Estrai la struttura del documento
        if self.extract_doc_structure:
            self._extract_document_structure(enriched, text, metadata)
        
        # Estrai le entità
        if self.extract_entities:
            self._extract_document_entities(enriched, text)
        
        # Estrai le relazioni
        if self.extract_relations and self.knowledge_graph and enriched.doc_code:
            self._extract_document_relations(enriched)
        
        # Estrai informazioni semantiche
        if self.extract_semantics:
            self._extract_semantic_information(enriched, text)
        
        logger.info(f"Metadati arricchiti: doc_code={enriched.doc_code}, entities={len(enriched.entities)}, related_docs={len(enriched.related_docs)}")
        return enriched
    
    def _extract_document_structure(
        self, 
        enriched: EnrichedMetadata, 
        text: str, 
        metadata: Dict[str, Any]
    ) -> None:
        """
        Estrae la struttura del documento.
        
        Args:
            enriched: Metadati arricchiti
            text: Testo del documento
            metadata: Metadati originali
        """
        # Estrai il percorso del file
        path = metadata.get("source", "")
        if path:
            enriched.path = path
            enriched.filename = os.path.basename(path)
        
        # Cerca il codice documento nel nome del file o nei metadati
        doc_code = None
        
        # Cerca nei metadati
        if "doc_code" in metadata:
            doc_code = metadata["doc_code"]
        elif "code" in metadata:
            doc_code = metadata["code"]
        elif enriched.filename:
            # Cerca nel nome del file
            match = self.doc_pattern.search(enriched.filename)
            if match:
                doc_type = match.group(1).upper()
                chapter = match.group(2)
                number = match.group(3)
                revision = match.group(4)
                
                doc_code = f"{doc_type}-{chapter}_{number}"
                
                enriched.doc_type = doc_type
                enriched.chapter = chapter
                enriched.doc_number = number
                enriched.revision = revision
        
        # Se non abbiamo trovato il codice, cerca nel testo
        if not doc_code:
            # Cerca nel testo
            match = self.doc_pattern.search(text[:1000])  # Cerca solo all'inizio
            if match:
                doc_type = match.group(1).upper()
                chapter = match.group(2)
                number = match.group(3)
                revision = match.group(4)
                
                doc_code = f"{doc_type}-{chapter}_{number}"
                
                enriched.doc_type = doc_type
                enriched.chapter = chapter
                enriched.doc_number = number
                enriched.revision = revision
        
        enriched.doc_code = doc_code
        
        # Estrai il titolo
        if "title" in metadata:
            enriched.title = metadata["title"]
        elif enriched.filename:
            # Cerca nel nome del file
            title_match = re.search(r'_([^_]+)\.', enriched.filename)
            if title_match:
                enriched.title = title_match.group(1)
        
        # Se non abbiamo trovato il titolo, cerca nel testo
        if not enriched.title:
            # Cerca la prima riga non vuota
            lines = text.split("\n")
            for line in lines:
                line = line.strip()
                if line and not self.doc_pattern.search(line):
                    enriched.title = line
                    break
    
    def _extract_document_entities(self, enriched: EnrichedMetadata, text: str) -> None:
        """
        Estrae le entità dal documento.
        
        Args:
            enriched: Metadati arricchiti
            text: Testo del documento
        """
        try:
            # Estrai le entità
            entities = extract_entities(
                text,
                strategy=self.ner_strategy,
                model=self.ner_model
            )
            
            enriched.entities = entities
            
            # Raggruppa le entità per tipo
            for entity in entities:
                if entity.type == "NORM":
                    enriched.norms.append(entity.text)
                elif entity.type == "DOC_CODE":
                    enriched.doc_codes.append(entity.text)
                elif entity.type == "MEASUREMENT":
                    enriched.measurements.append(entity.text)
            
            # Rimuovi i duplicati
            enriched.norms = list(set(enriched.norms))
            enriched.doc_codes = list(set(enriched.doc_codes))
            enriched.measurements = list(set(enriched.measurements))
        
        except Exception as e:
            logger.error(f"Errore nell'estrazione delle entità: {e}")
    
    def _extract_document_relations(self, enriched: EnrichedMetadata) -> None:
        """
        Estrae le relazioni del documento.
        
        Args:
            enriched: Metadati arricchiti
        """
        try:
            if not self.knowledge_graph or not enriched.doc_code:
                return
            
            # Cerca il nodo nel grafo
            node_id = self.knowledge_graph.code_to_id.get(enriched.doc_code)
            if not node_id:
                return
            
            # Ottieni i documenti correlati
            related_docs = self.knowledge_graph.get_related_documents(node_id)
            enriched.related_docs = related_docs
            
            # Ottieni il percorso gerarchico
            hierarchical_path = self.knowledge_graph.get_hierarchical_path(node_id)
            enriched.hierarchical_path = hierarchical_path
        
        except Exception as e:
            logger.error(f"Errore nell'estrazione delle relazioni: {e}")
    
    def _extract_semantic_information(self, enriched: EnrichedMetadata, text: str) -> None:
        """
        Estrae informazioni semantiche dal documento.
        
        Args:
            enriched: Metadati arricchiti
            text: Testo del documento
        """
        # Aggiungi le categorie in base al capitolo
        if enriched.chapter and enriched.chapter in self.chapter_categories:
            enriched.categories = self.chapter_categories[enriched.chapter]
        
        # Aggiungi il dominio in base al tipo di documento
        if enriched.doc_type and enriched.doc_type in self.type_domains:
            enriched.domain = self.type_domains[enriched.doc_type]
        
        # Estrai i concetti chiave dai metadati originali
        if "key_concepts" in enriched.original:
            enriched.key_concepts = enriched.original["key_concepts"]
        
        # Se non abbiamo concetti chiave, estrai parole chiave dal testo
        if not enriched.key_concepts:
            # Estrai le parole più frequenti (escluse le stop words)
            keywords = self._extract_keywords(text)
            enriched.key_concepts = keywords[:5]  # Prendi le prime 5 parole chiave
    
    def _extract_keywords(self, text: str, max_keywords: int = 10) -> List[str]:
        """
        Estrae parole chiave dal testo.
        
        Args:
            text: Testo da analizzare
            max_keywords: Numero massimo di parole chiave
            
        Returns:
            List[str]: Lista di parole chiave
        """
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            
            # Lista di stop words italiane
            stop_words = [
                "a", "al", "alla", "allo", "ai", "agli", "alle", "con", "col", "coi", "da", "dal", "dallo", "dalla",
                "dai", "dagli", "dalle", "di", "del", "dello", "della", "dei", "degli", "delle", "in", "nel", "nello",
                "nella", "nei", "negli", "nelle", "su", "sul", "sullo", "sulla", "sui", "sugli", "sulle", "per", "tra",
                "fra", "il", "lo", "la", "i", "gli", "le", "un", "uno", "una", "che", "chi", "cui", "non", "come", "dove",
                "quando", "perché", "quanto", "quale", "quali", "se", "ed", "e", "ma", "né", "o", "oppure", "anche", "è"
            ]
            
            # Crea il vettorizzatore TF-IDF
            vectorizer = TfidfVectorizer(
                max_features=max_keywords,
                stop_words=stop_words,
                ngram_range=(1, 2)  # Considera unigrammi e bigrammi
            )
            
            # Calcola i punteggi TF-IDF
            tfidf_matrix = vectorizer.fit_transform([text])
            
            # Ottieni le parole chiave
            feature_names = vectorizer.get_feature_names_out()
            scores = tfidf_matrix.toarray()[0]
            
            # Ordina le parole chiave per punteggio
            keywords = [(feature_names[i], scores[i]) for i in range(len(feature_names))]
            keywords.sort(key=lambda x: x[1], reverse=True)
            
            # Restituisci le parole chiave
            return [keyword for keyword, _ in keywords[:max_keywords]]
        
        except Exception as e:
            logger.warning(f"Errore nell'estrazione delle parole chiave: {e}")
            return []


def enrich_metadata(
    text: str,
    metadata: Dict[str, Any],
    knowledge_graph: Optional[KnowledgeGraph] = None,
    ner_strategy: str = "hybrid",
    ner_model: str = "llama3:8b",
    extract_doc_structure: bool = True,
    extract_entities: bool = True,
    extract_relations: bool = True,
    extract_semantics: bool = True,
    chunk_index: Optional[int] = None
) -> Dict[str, Any]:
    """
    Arricchisce i metadati di un documento.
    
    Args:
        text: Testo del documento
        metadata: Metadati originali
        knowledge_graph: Grafo di conoscenza
        ner_strategy: Strategia di estrazione entità ('regex', 'llm', 'hybrid')
        ner_model: Modello LLM da utilizzare per NER
        extract_doc_structure: Se True, estrae la struttura del documento
        extract_entities: Se True, estrae le entità
        extract_relations: Se True, estrae le relazioni
        extract_semantics: Se True, estrae informazioni semantiche
        chunk_index: Indice del chunk (se applicabile)
        
    Returns:
        Dict[str, Any]: Metadati arricchiti
    """
    enricher = MetadataEnricher(
        knowledge_graph=knowledge_graph,
        ner_strategy=ner_strategy,
        ner_model=ner_model,
        extract_doc_structure=extract_doc_structure,
        extract_entities=extract_entities,
        extract_relations=extract_relations,
        extract_semantics=extract_semantics
    )
    
    enriched = enricher.enrich_metadata(text, metadata, chunk_index)
    return enriched.to_dict()


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    from rag.enrichment.knowledge_graph import build_document_graph
    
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
    
    # Costruisci il grafo di conoscenza
    graph = build_document_graph(file_paths)
    
    # Esempio di testo
    text = """
    # Controllo visivo delle saldature (IL-08_21)
    
    ## Scopo e campo di applicazione
    
    La presente istruzione definisce le modalità operative per il controllo visivo delle saldature in conformità alle norme UNI EN ISO 9712, UNI EN ISO 17637 e UNI EN ISO 5817.
    
    ## Responsabilità
    
    Il Responsabile del Controllo Qualità è responsabile dell'applicazione della presente istruzione.
    
    ## Riferimenti
    
    - UNI EN ISO 9712: Qualificazione e certificazione del personale addetto alle prove non distruttive
    - UNI EN ISO 17637: Controllo non distruttivo delle saldature - Esame visivo di giunti saldati per fusione
    - UNI EN ISO 5817: Saldatura - Giunti saldati per fusione di acciai, nichel, titanio e loro leghe - Livelli di qualità delle imperfezioni
    
    ## Condizioni ambientali
    
    Il controllo visivo deve essere eseguito con una illuminazione minima di 500 lx. La misura deve essere effettuata con un luxometro calibrato.
    
    ## Procedura
    
    1. Verificare che la temperatura ambiente sia compresa tra 10°C e 40°C.
    2. Misurare l'illuminazione con il luxometro e verificare che sia almeno 500 lx.
    3. Esaminare la saldatura con una lente di ingrandimento 2x.
    4. Verificare l'assenza di difetti secondo la norma UNI EN ISO 5817.
    5. Compilare il modulo MR-08_66 con i risultati del controllo.
    
    ## Revisioni
    
    - Rev01: Prima emissione (01/01/2025)
    """
    
    # Metadati originali
    original_metadata = {
        "source": "data/pdfs/IL-08_21_Rev01_Controllo visivo delle saldature.pdf",
        "page": 1
    }
    
    # Arricchisci i metadati
    enriched_metadata = enrich_metadata(
        text,
        original_metadata,
        knowledge_graph=graph,
        ner_strategy="hybrid",
        extract_doc_structure=True,
        extract_entities=True,
        extract_relations=True,
        extract_semantics=True
    )
    
    # Stampa i metadati arricchiti
    print("Metadati arricchiti:")
    print(json.dumps(enriched_metadata, indent=2, ensure_ascii=False))
