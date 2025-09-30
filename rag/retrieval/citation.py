#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per la gestione delle citazioni nei risultati di ricerca.
Formatta le citazioni in modo standardizzato e le collega ai documenti originali.
"""

import os
import re
import logging
from typing import List, Dict, Any, Optional, Union, Tuple

from rag.core.logger import get_component_logger
from rag.retrieval.hybrid_search import SearchResult

logger = get_component_logger("retrieval.citation")

class CitationFormatter:
    """
    Formattatore di citazioni per i risultati di ricerca.
    """
    
    def __init__(
        self, 
        format_template: str = "{doc_code} (p. {page})",
        include_page_ranges: bool = True,
        include_revision: bool = True
    ):
        """
        Inizializza il formattatore di citazioni.
        
        Args:
            format_template: Template per il formato delle citazioni
            include_page_ranges: Se True, include gli intervalli di pagina
            include_revision: Se True, include le revisioni
        """
        self.format_template = format_template
        self.include_page_ranges = include_page_ranges
        self.include_revision = include_revision
        
        logger.info(f"CitationFormatter inizializzato: format_template={format_template}, include_page_ranges={include_page_ranges}, include_revision={include_revision}")
    
    def format_citation(self, result: SearchResult) -> str:
        """
        Formatta una citazione per un risultato di ricerca.
        
        Args:
            result: Risultato di ricerca
            
        Returns:
            str: Citazione formattata
        """
        # Estrai i metadati rilevanti
        metadata = result.metadata
        
        # Estrai il codice documento
        doc_code = metadata.get("doc_code", "")
        if not doc_code:
            # Prova a estrarre dal source
            source = metadata.get("source", "")
            if source:
                # Estrai il nome del file senza estensione
                filename = os.path.basename(source)
                filename_no_ext = os.path.splitext(filename)[0]
                
                # Cerca un codice documento nel nome del file
                doc_code_match = re.search(r'(PS|IL|MR|WO)-(\d+)[_-](\d+)', filename_no_ext)
                if doc_code_match:
                    doc_code = doc_code_match.group(0)
        
        # Se non abbiamo trovato un codice documento, usa il source
        if not doc_code:
            doc_code = metadata.get("source", "")
            if doc_code:
                doc_code = os.path.basename(doc_code)
        
        # Estrai la pagina
        page = metadata.get("page", "")
        
        # Estrai la revisione
        revision = metadata.get("revision", "")
        
        # Formatta la citazione
        citation_data = {
            "doc_code": doc_code,
            "page": page
        }
        
        # Aggiungi la revisione se richiesto
        if self.include_revision and revision:
            citation_data["revision"] = f"Rev{revision}"
        
        # Formatta la citazione
        try:
            citation = self.format_template.format(**citation_data)
        except KeyError as e:
            logger.warning(f"Errore nella formattazione della citazione: chiave mancante {e}")
            citation = f"{doc_code} (p. {page})"
        
        return citation
    
    def format_citations(self, results: List[SearchResult]) -> List[str]:
        """
        Formatta le citazioni per una lista di risultati di ricerca.
        
        Args:
            results: Lista di risultati di ricerca
            
        Returns:
            List[str]: Lista di citazioni formattate
        """
        citations = []
        
        for result in results:
            citation = self.format_citation(result)
            citations.append(citation)
        
        return citations
    
    def add_citations_to_text(self, text: str, results: List[SearchResult]) -> str:
        """
        Aggiunge citazioni a un testo.
        
        Args:
            text: Testo a cui aggiungere le citazioni
            results: Lista di risultati di ricerca
            
        Returns:
            str: Testo con citazioni
        """
        # Formatta le citazioni
        citations = self.format_citations(results)
        
        # Se non ci sono citazioni, restituisci il testo originale
        if not citations:
            return text
        
        # Aggiungi le citazioni alla fine del testo
        text_with_citations = text
        
        if not text_with_citations.endswith("\n"):
            text_with_citations += "\n"
        
        text_with_citations += "\n**Fonti:**\n"
        
        for i, citation in enumerate(citations):
            text_with_citations += f"[{i+1}] {citation}\n"
        
        return text_with_citations


class CitationManager:
    """
    Gestore di citazioni per i risultati di ricerca.
    """
    
    def __init__(
        self, 
        formatter: Optional[CitationFormatter] = None,
        deduplicate: bool = True,
        max_citations: int = 5
    ):
        """
        Inizializza il gestore di citazioni.
        
        Args:
            formatter: Formattatore di citazioni
            deduplicate: Se True, deduplicare le citazioni
            max_citations: Numero massimo di citazioni
        """
        self.formatter = formatter or CitationFormatter()
        self.deduplicate = deduplicate
        self.max_citations = max_citations
        
        logger.info(f"CitationManager inizializzato: deduplicate={deduplicate}, max_citations={max_citations}")
    
    def process_results(self, results: List[SearchResult]) -> Tuple[List[SearchResult], List[str]]:
        """
        Elabora i risultati di ricerca per generare citazioni.
        
        Args:
            results: Lista di risultati di ricerca
            
        Returns:
            Tuple[List[SearchResult], List[str]]: Risultati elaborati e citazioni
        """
        # Limita il numero di risultati
        limited_results = results[:min(len(results), self.max_citations)]
        
        # Deduplicare i risultati se richiesto
        if self.deduplicate:
            limited_results = self._deduplicate_results(limited_results)
        
        # Formatta le citazioni
        citations = self.formatter.format_citations(limited_results)
        
        return limited_results, citations
    
    def _deduplicate_results(self, results: List[SearchResult]) -> List[SearchResult]:
        """
        Deduplicare i risultati di ricerca.
        
        Args:
            results: Lista di risultati di ricerca
            
        Returns:
            List[SearchResult]: Lista di risultati deduplicati
        """
        # Usa un set per tenere traccia dei documenti già visti
        seen_docs = set()
        deduplicated = []
        
        for result in results:
            # Crea una chiave di deduplicazione
            doc_code = result.metadata.get("doc_code", "")
            source = result.metadata.get("source", "")
            page = result.metadata.get("page", "")
            
            dedup_key = f"{doc_code}_{source}_{page}"
            
            # Se non abbiamo ancora visto questo documento, aggiungilo
            if dedup_key not in seen_docs:
                seen_docs.add(dedup_key)
                deduplicated.append(result)
        
        return deduplicated
    
    def add_citations_to_text(self, text: str, results: List[SearchResult]) -> str:
        """
        Aggiunge citazioni a un testo.
        
        Args:
            text: Testo a cui aggiungere le citazioni
            results: Lista di risultati di ricerca
            
        Returns:
            str: Testo con citazioni
        """
        # Elabora i risultati
        processed_results, _ = self.process_results(results)
        
        # Aggiungi le citazioni al testo
        return self.formatter.add_citations_to_text(text, processed_results)
    
    def get_citation_map(self, results: List[SearchResult]) -> Dict[str, str]:
        """
        Ottiene una mappa di citazioni per i risultati di ricerca.
        
        Args:
            results: Lista di risultati di ricerca
            
        Returns:
            Dict[str, str]: Mappa di ID risultato a citazione
        """
        # Elabora i risultati
        processed_results, citations = self.process_results(results)
        
        # Crea la mappa
        citation_map = {}
        
        for result, citation in zip(processed_results, citations):
            citation_map[result.id] = citation
        
        return citation_map


def format_citation(result: SearchResult, format_template: str = "{doc_code} (p. {page})") -> str:
    """
    Formatta una citazione per un risultato di ricerca.
    
    Args:
        result: Risultato di ricerca
        format_template: Template per il formato delle citazioni
        
    Returns:
        str: Citazione formattata
    """
    formatter = CitationFormatter(format_template=format_template)
    return formatter.format_citation(result)


def add_citations_to_text(text: str, results: List[SearchResult], max_citations: int = 5) -> str:
    """
    Aggiunge citazioni a un testo.
    
    Args:
        text: Testo a cui aggiungere le citazioni
        results: Lista di risultati di ricerca
        max_citations: Numero massimo di citazioni
        
    Returns:
        str: Testo con citazioni
    """
    manager = CitationManager(max_citations=max_citations)
    return manager.add_citations_to_text(text, results)


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Crea alcuni risultati di esempio
    results = [
        SearchResult(
            id="1",
            text="Il controllo visivo delle saldature deve essere eseguito con una illuminazione minima di 500 lx.",
            metadata={"source": "data/pdfs/IL-08_21_Rev01_Controllo visivo delle saldature.pdf", "page": 1, "doc_code": "IL-08_21", "revision": "01"},
            score=0.9,
            source="dense",
            dense_score=0.9,
            sparse_score=0.0
        ),
        SearchResult(
            id="2",
            text="La temperatura ambiente deve essere compresa tra 10°C e 40°C per il controllo con liquidi penetranti.",
            metadata={"source": "data/pdfs/IL-08_22_Rev01_Controlli liquidi penetranti.pdf", "page": 1, "doc_code": "IL-08_22", "revision": "01"},
            score=0.8,
            source="dense",
            dense_score=0.8,
            sparse_score=0.0
        ),
        SearchResult(
            id="3",
            text="I provini di saldatura devono essere conservati nel laboratorio di analisi per almeno 1 mese.",
            metadata={"source": "data/pdfs/IL-08_12_Rev02_Gestione del laboratorio di analisi.pdf", "page": 2, "doc_code": "IL-08_12", "revision": "02"},
            score=0.7,
            source="dense",
            dense_score=0.7,
            sparse_score=0.0
        )
    ]
    
    # Crea un formattatore di citazioni
    formatter = CitationFormatter(
        format_template="{doc_code} (p. {page}, {revision})",
        include_page_ranges=True,
        include_revision=True
    )
    
    # Formatta le citazioni
    print("Citazioni:")
    for result in results:
        citation = formatter.format_citation(result)
        print(f"- {citation}")
    
    # Crea un gestore di citazioni
    manager = CitationManager(
        formatter=formatter,
        deduplicate=True,
        max_citations=2
    )
    
    # Elabora i risultati
    processed_results, citations = manager.process_results(results)
    
    print("\nRisultati elaborati:")
    for result, citation in zip(processed_results, citations):
        print(f"- {result.text}")
        print(f"  Citazione: {citation}")
    
    # Aggiungi citazioni a un testo
    text = "Per il controllo visivo delle saldature è necessaria un'illuminazione adeguata. La temperatura ambiente deve essere controllata durante il processo."
    
    text_with_citations = manager.add_citations_to_text(text, results)
    
    print("\nTesto con citazioni:")
    print(text_with_citations)
