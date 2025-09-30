#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per il reranking dei risultati di ricerca.
Implementa diverse strategie di reranking per migliorare la qualità dei risultati.
"""

import os
import re
import json
import requests
import logging
import numpy as np
from typing import List, Dict, Any, Optional, Union, Tuple, Set, Callable
from dataclasses import dataclass, field

from rag.core.logger import get_component_logger
from rag.retrieval.hybrid_search import SearchResult

logger = get_component_logger("retrieval.reranker")

class Reranker:
    """
    Classe base per il reranking dei risultati di ricerca.
    """
    
    def __init__(self):
        """Inizializza il reranker."""
        pass
    
    def rerank(self, query: str, results: List[SearchResult], k: int = 5) -> List[SearchResult]:
        """
        Riordina i risultati di ricerca.
        
        Args:
            query: Query di ricerca
            results: Lista di risultati
            k: Numero di risultati da restituire
            
        Returns:
            List[SearchResult]: Lista di risultati riordinati
        """
        raise NotImplementedError("Metodo non implementato")


class SimpleReranker(Reranker):
    """
    Reranker semplice che utilizza i punteggi esistenti.
    """
    
    def __init__(self, boost_factors: Optional[Dict[str, float]] = None):
        """
        Inizializza il reranker semplice.
        
        Args:
            boost_factors: Fattori di boost per metadati specifici
        """
        super().__init__()
        
        self.boost_factors = boost_factors or {}
        
        logger.info(f"SimpleReranker inizializzato: boost_factors={boost_factors}")
    
    def rerank(self, query: str, results: List[SearchResult], k: int = 5) -> List[SearchResult]:
        """
        Riordina i risultati di ricerca in base ai punteggi esistenti e ai fattori di boost.
        
        Args:
            query: Query di ricerca
            results: Lista di risultati
            k: Numero di risultati da restituire
            
        Returns:
            List[SearchResult]: Lista di risultati riordinati
        """
        # Applica i fattori di boost
        boosted_results = []
        
        for result in results:
            # Calcola il punteggio boostato
            boosted_score = result.score
            
            # Applica i fattori di boost in base ai metadati
            for key, factor in self.boost_factors.items():
                if key in result.metadata:
                    boosted_score *= factor
            
            # Crea una copia del risultato con il punteggio boostato
            boosted_result = SearchResult(
                id=result.id,
                text=result.text,
                metadata=result.metadata,
                score=boosted_score,
                source=result.source,
                dense_score=result.dense_score,
                sparse_score=result.sparse_score
            )
            
            boosted_results.append(boosted_result)
        
        # Ordina i risultati per punteggio
        boosted_results.sort(key=lambda x: x.score, reverse=True)
        
        # Prendi i primi k risultati
        top_k = boosted_results[:k]
        
        logger.info(f"Riordinati {len(results)} risultati con SimpleReranker, restituiti {len(top_k)}")
        return top_k


class WeightedReranker(Reranker):
    """
    Reranker che utilizza pesi personalizzati per diversi fattori.
    """
    
    def __init__(
        self, 
        content_weight: float = 0.7,
        metadata_weight: float = 0.3,
        recency_weight: float = 0.1,
        metadata_fields: Optional[Dict[str, float]] = None
    ):
        """
        Inizializza il reranker pesato.
        
        Args:
            content_weight: Peso del contenuto
            metadata_weight: Peso dei metadati
            recency_weight: Peso della recenza
            metadata_fields: Pesi per campi specifici dei metadati
        """
        super().__init__()
        
        self.content_weight = content_weight
        self.metadata_weight = metadata_weight
        self.recency_weight = recency_weight
        self.metadata_fields = metadata_fields or {
            "doc_type": 0.5,
            "chapter": 0.3,
            "revision": 0.2
        }
        
        logger.info(f"WeightedReranker inizializzato: content_weight={content_weight}, metadata_weight={metadata_weight}, recency_weight={recency_weight}")
    
    def rerank(self, query: str, results: List[SearchResult], k: int = 5) -> List[SearchResult]:
        """
        Riordina i risultati di ricerca in base a pesi personalizzati.
        
        Args:
            query: Query di ricerca
            results: Lista di risultati
            k: Numero di risultati da restituire
            
        Returns:
            List[SearchResult]: Lista di risultati riordinati
        """
        # Calcola i punteggi pesati
        weighted_results = []
        
        for result in results:
            # Calcola il punteggio di contenuto
            content_score = result.score
            
            # Calcola il punteggio dei metadati
            metadata_score = self._calculate_metadata_score(result.metadata, query)
            
            # Calcola il punteggio di recenza
            recency_score = self._calculate_recency_score(result.metadata)
            
            # Calcola il punteggio totale
            total_score = (
                self.content_weight * content_score +
                self.metadata_weight * metadata_score +
                self.recency_weight * recency_score
            )
            
            # Crea una copia del risultato con il punteggio pesato
            weighted_result = SearchResult(
                id=result.id,
                text=result.text,
                metadata=result.metadata,
                score=total_score,
                source=result.source,
                dense_score=result.dense_score,
                sparse_score=result.sparse_score
            )
            
            weighted_results.append(weighted_result)
        
        # Ordina i risultati per punteggio
        weighted_results.sort(key=lambda x: x.score, reverse=True)
        
        # Prendi i primi k risultati
        top_k = weighted_results[:k]
        
        logger.info(f"Riordinati {len(results)} risultati con WeightedReranker, restituiti {len(top_k)}")
        return top_k
    
    def _calculate_metadata_score(self, metadata: Dict[str, Any], query: str) -> float:
        """
        Calcola il punteggio dei metadati.
        
        Args:
            metadata: Metadati del risultato
            query: Query di ricerca
            
        Returns:
            float: Punteggio dei metadati
        """
        score = 0.0
        
        # Calcola il punteggio per ogni campo dei metadati
        for field, weight in self.metadata_fields.items():
            if field in metadata:
                # Calcola la rilevanza del campo per la query
                field_value = str(metadata[field]).lower()
                query_lower = query.lower()
                
                # Se il campo contiene parti della query, aumenta il punteggio
                if field_value in query_lower or any(word in field_value for word in query_lower.split()):
                    score += weight
        
        # Normalizza il punteggio
        total_weight = sum(self.metadata_fields.values())
        if total_weight > 0:
            score /= total_weight
        
        return score
    
    def _calculate_recency_score(self, metadata: Dict[str, Any]) -> float:
        """
        Calcola il punteggio di recenza.
        
        Args:
            metadata: Metadati del risultato
            
        Returns:
            float: Punteggio di recenza
        """
        # Se non c'è informazione sulla recenza, restituisci un punteggio neutro
        if "revision" not in metadata:
            return 0.5
        
        # Estrai la revisione
        try:
            revision = int(metadata["revision"])
            
            # Normalizza la revisione (assumendo che revisioni più alte siano più recenti)
            # Assumiamo che la revisione massima sia 10
            recency_score = min(1.0, revision / 10.0)
            
            return recency_score
        
        except (ValueError, TypeError):
            return 0.5


class SemanticReranker(Reranker):
    """
    Reranker che utilizza un modello LLM per valutare la rilevanza semantica.
    """
    
    def __init__(
        self, 
        model: str = "llama3:8b",
        host: str = "http://localhost",
        port: int = 11434,
        timeout: int = 30,
        prompt_template: str = "rerank.txt",
        templates_dir: str = "templates"
    ):
        """
        Inizializza il reranker semantico.
        
        Args:
            model: Modello LLM da utilizzare
            host: Host del server Ollama
            port: Porta del server Ollama
            timeout: Timeout per le richieste
            prompt_template: Template per il prompt
            templates_dir: Directory dei template
        """
        super().__init__()
        
        self.model = model
        self.host = host
        self.port = port
        self.timeout = timeout
        self.prompt_template = prompt_template
        self.templates_dir = templates_dir
        
        # Carica il template del prompt
        self.prompt_text = self._load_prompt_template()
        
        logger.info(f"SemanticReranker inizializzato: model={model}")
    
    def _load_prompt_template(self) -> str:
        """
        Carica il template del prompt.
        
        Returns:
            str: Template del prompt
        """
        template_path = os.path.join(self.templates_dir, self.prompt_template)
        
        try:
            with open(template_path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            logger.error(f"Errore nel caricamento del template {template_path}: {e}")
            # Template di fallback
            return """
            Sei un esperto di valutazione della rilevanza. Il tuo compito è valutare la rilevanza di un passaggio di testo rispetto a una query.

            Query: {{query}}

            Passaggio: {{passage}}

            Valuta la rilevanza del passaggio rispetto alla query su una scala da 0 a 10, dove 0 è completamente irrilevante e 10 è perfettamente rilevante.
            Fornisci il risultato in formato JSON:
            {
              "score": punteggio_numerico,
              "explanation": "breve spiegazione"
            }
            """
    
    def _call_llm(self, prompt: str) -> str:
        """
        Chiama il LLM per generare una risposta.
        
        Args:
            prompt: Prompt per il LLM
            
        Returns:
            str: Risposta del LLM
        """
        api_url = f"{self.host}:{self.port}/api/generate"
        
        try:
            response = requests.post(
                api_url,
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=self.timeout
            )
            
            response.raise_for_status()
            result = response.json()
            
            return result.get("response", "")
        
        except Exception as e:
            logger.error(f"Errore nella chiamata al LLM: {e}")
            return ""
    
    def _parse_llm_response(self, response: str) -> Dict[str, Any]:
        """
        Analizza la risposta del LLM.
        
        Args:
            response: Risposta del LLM
            
        Returns:
            Dict[str, Any]: Risultato analizzato
        """
        try:
            # Estrai il JSON dalla risposta
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                json_str = response
            
            # Pulisci il JSON
            json_str = json_str.strip()
            if json_str.startswith('```') and json_str.endswith('```'):
                json_str = json_str[3:-3].strip()
            
            # Analizza il JSON
            result = json.loads(json_str)
            
            return result
        
        except Exception as e:
            logger.error(f"Errore nell'analisi della risposta del LLM: {e}")
            return {"score": 5.0, "explanation": "Errore nell'analisi della risposta"}
    
    def rerank(self, query: str, results: List[SearchResult], k: int = 5) -> List[SearchResult]:
        """
        Riordina i risultati di ricerca in base alla rilevanza semantica.
        
        Args:
            query: Query di ricerca
            results: Lista di risultati
            k: Numero di risultati da restituire
            
        Returns:
            List[SearchResult]: Lista di risultati riordinati
        """
        # Se non ci sono risultati, restituisci una lista vuota
        if not results:
            return []
        
        # Limita il numero di risultati da valutare per efficienza
        results_to_evaluate = results[:min(len(results), k * 2)]
        
        # Valuta la rilevanza semantica di ogni risultato
        semantic_results = []
        
        for result in results_to_evaluate:
            # Prepara il prompt
            prompt = self.prompt_text.replace("{{query}}", query).replace("{{passage}}", result.text)
            
            # Chiama il LLM
            response = self._call_llm(prompt)
            
            # Analizza la risposta
            parsed_response = self._parse_llm_response(response)
            
            # Estrai il punteggio
            semantic_score = parsed_response.get("score", 5.0)
            
            # Normalizza il punteggio tra 0 e 1
            normalized_score = semantic_score / 10.0
            
            # Crea una copia del risultato con il punteggio semantico
            semantic_result = SearchResult(
                id=result.id,
                text=result.text,
                metadata=result.metadata,
                score=normalized_score,
                source="semantic",
                dense_score=result.dense_score,
                sparse_score=result.sparse_score
            )
            
            # Aggiungi la spiegazione ai metadati
            semantic_result.metadata["semantic_explanation"] = parsed_response.get("explanation", "")
            
            semantic_results.append(semantic_result)
        
        # Ordina i risultati per punteggio semantico
        semantic_results.sort(key=lambda x: x.score, reverse=True)
        
        # Prendi i primi k risultati
        top_k = semantic_results[:k]
        
        logger.info(f"Riordinati {len(results_to_evaluate)} risultati con SemanticReranker, restituiti {len(top_k)}")
        return top_k


class DiversityReranker(Reranker):
    """
    Reranker che promuove la diversità nei risultati.
    """
    
    def __init__(
        self, 
        base_reranker: Optional[Reranker] = None,
        diversity_weight: float = 0.3,
        similarity_threshold: float = 0.7
    ):
        """
        Inizializza il reranker di diversità.
        
        Args:
            base_reranker: Reranker di base
            diversity_weight: Peso della diversità
            similarity_threshold: Soglia di similarità
        """
        super().__init__()
        
        self.base_reranker = base_reranker or SimpleReranker()
        self.diversity_weight = diversity_weight
        self.similarity_threshold = similarity_threshold
        
        logger.info(f"DiversityReranker inizializzato: diversity_weight={diversity_weight}, similarity_threshold={similarity_threshold}")
    
    def rerank(self, query: str, results: List[SearchResult], k: int = 5) -> List[SearchResult]:
        """
        Riordina i risultati di ricerca promuovendo la diversità.
        
        Args:
            query: Query di ricerca
            results: Lista di risultati
            k: Numero di risultati da restituire
            
        Returns:
            List[SearchResult]: Lista di risultati riordinati
        """
        # Se non ci sono risultati, restituisci una lista vuota
        if not results:
            return []
        
        # Riordina i risultati con il reranker di base
        base_results = self.base_reranker.rerank(query, results, len(results))
        
        # Applica l'algoritmo di diversificazione
        diverse_results = []
        
        # Aggiungi il primo risultato
        diverse_results.append(base_results[0])
        
        # Aggiungi i risultati successivi, promuovendo la diversità
        for result in base_results[1:]:
            # Se abbiamo già abbastanza risultati, esci
            if len(diverse_results) >= k:
                break
            
            # Calcola la similarità con i risultati già selezionati
            max_similarity = self._calculate_max_similarity(result, diverse_results)
            
            # Se la similarità è inferiore alla soglia, aggiungi il risultato
            if max_similarity < self.similarity_threshold:
                diverse_results.append(result)
        
        # Se non abbiamo abbastanza risultati, aggiungi i risultati rimanenti
        if len(diverse_results) < k:
            # Filtra i risultati già selezionati
            remaining_results = [r for r in base_results if r.id not in [dr.id for dr in diverse_results]]
            
            # Aggiungi i risultati rimanenti fino a raggiungere k
            diverse_results.extend(remaining_results[:k - len(diverse_results)])
        
        logger.info(f"Riordinati {len(results)} risultati con DiversityReranker, restituiti {len(diverse_results)}")
        return diverse_results
    
    def _calculate_max_similarity(self, result: SearchResult, selected_results: List[SearchResult]) -> float:
        """
        Calcola la similarità massima tra un risultato e un insieme di risultati selezionati.
        
        Args:
            result: Risultato da valutare
            selected_results: Risultati già selezionati
            
        Returns:
            float: Similarità massima
        """
        if not selected_results:
            return 0.0
        
        # Calcola la similarità con ogni risultato selezionato
        similarities = []
        
        for selected in selected_results:
            # Calcola la similarità del testo
            text_similarity = self._calculate_text_similarity(result.text, selected.text)
            
            # Calcola la similarità dei metadati
            metadata_similarity = self._calculate_metadata_similarity(result.metadata, selected.metadata)
            
            # Calcola la similarità totale
            total_similarity = (1 - self.diversity_weight) * text_similarity + self.diversity_weight * metadata_similarity
            
            similarities.append(total_similarity)
        
        # Restituisci la similarità massima
        return max(similarities)
    
    def _calculate_text_similarity(self, text1: str, text2: str) -> float:
        """
        Calcola la similarità tra due testi.
        
        Args:
            text1: Primo testo
            text2: Secondo testo
            
        Returns:
            float: Similarità tra i testi
        """
        # Implementazione semplice basata su parole comuni
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        # Calcola il coefficiente di Jaccard
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        return intersection / union if union > 0 else 0.0
    
    def _calculate_metadata_similarity(self, metadata1: Dict[str, Any], metadata2: Dict[str, Any]) -> float:
        """
        Calcola la similarità tra due set di metadati.
        
        Args:
            metadata1: Primo set di metadati
            metadata2: Secondo set di metadati
            
        Returns:
            float: Similarità tra i metadati
        """
        # Campi rilevanti per la similarità
        relevant_fields = ["doc_type", "doc_code", "chapter", "source"]
        
        # Conta i campi corrispondenti
        matching_fields = 0
        total_fields = 0
        
        for field in relevant_fields:
            if field in metadata1 and field in metadata2:
                total_fields += 1
                if metadata1[field] == metadata2[field]:
                    matching_fields += 1
        
        return matching_fields / total_fields if total_fields > 0 else 0.0


def create_reranker(
    strategy: str = "weighted",
    model: str = "llama3:8b",
    host: str = "http://localhost",
    port: int = 11434,
    templates_dir: str = "templates",
    diversity_enabled: bool = True
) -> Reranker:
    """
    Crea un reranker in base alla strategia specificata.
    
    Args:
        strategy: Strategia di reranking ('simple', 'weighted', 'semantic')
        model: Modello LLM da utilizzare per il reranking semantico
        host: Host del server Ollama
        port: Porta del server Ollama
        templates_dir: Directory dei template
        diversity_enabled: Se True, abilita la diversità nei risultati
        
    Returns:
        Reranker: Reranker configurato
    """
    # Crea il reranker di base
    base_reranker = None
    
    if strategy == "simple":
        base_reranker = SimpleReranker(
            boost_factors={
                "doc_type": 1.2,
                "revision": 1.1
            }
        )
    elif strategy == "weighted":
        base_reranker = WeightedReranker(
            content_weight=0.7,
            metadata_weight=0.2,
            recency_weight=0.1
        )
    elif strategy == "semantic":
        base_reranker = SemanticReranker(
            model=model,
            host=host,
            port=port,
            prompt_template="rerank.txt",
            templates_dir=templates_dir
        )
    else:
        logger.warning(f"Strategia di reranking non riconosciuta: {strategy}. Utilizzo 'weighted'.")
        base_reranker = WeightedReranker()
    
    # Se la diversità è abilitata, avvolgi il reranker di base in un DiversityReranker
    if diversity_enabled:
        return DiversityReranker(
            base_reranker=base_reranker,
            diversity_weight=0.3,
            similarity_threshold=0.7
        )
    
    return base_reranker


import re  # Importazione aggiunta per il modulo re utilizzato in _parse_llm_response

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
            metadata={"source": "IL-08_21", "page": 1, "doc_type": "IL", "chapter": "08", "revision": "01"},
            score=0.9,
            source="dense",
            dense_score=0.9,
            sparse_score=0.0
        ),
        SearchResult(
            id="2",
            text="La temperatura ambiente deve essere compresa tra 10°C e 40°C per il controllo con liquidi penetranti.",
            metadata={"source": "IL-08_22", "page": 1, "doc_type": "IL", "chapter": "08", "revision": "01"},
            score=0.8,
            source="dense",
            dense_score=0.8,
            sparse_score=0.0
        ),
        SearchResult(
            id="3",
            text="I provini di saldatura devono essere conservati nel laboratorio di analisi per almeno 1 mese.",
            metadata={"source": "IL-08_12", "page": 1, "doc_type": "IL", "chapter": "08", "revision": "02"},
            score=0.7,
            source="dense",
            dense_score=0.7,
            sparse_score=0.0
        ),
        SearchResult(
            id="4",
            text="Il codice parlante dei particolari a disegno è composto da SS, Ns, Np e AA.",
            metadata={"source": "IL-08_01", "page": 1, "doc_type": "IL", "chapter": "08", "revision": "03"},
            score=0.6,
            source="dense",
            dense_score=0.6,
            sparse_score=0.0
        ),
        SearchResult(
            id="5",
            text="I prodotti non conformi rilevati in processo devono essere trasferiti nel magazzino WIP.",
            metadata={"source": "IL-08_10", "page": 1, "doc_type": "IL", "chapter": "08", "revision": "02"},
            score=0.5,
            source="dense",
            dense_score=0.5,
            sparse_score=0.0
        )
    ]
    
    # Crea i reranker
    rerankers = {
        "simple": create_reranker("simple", diversity_enabled=False),
        "weighted": create_reranker("weighted", diversity_enabled=False),
        "diversity": create_reranker("weighted", diversity_enabled=True)
    }
    
    # Query di esempio
    query = "Qual è il limite di luminosità per il controllo visivo?"
    
    # Esegui il reranking con ogni reranker
    for name, reranker in rerankers.items():
        print(f"\nReranker: {name}")
        
        reranked_results = reranker.rerank(query, results, k=3)
        
        for i, result in enumerate(reranked_results):
            print(f"{i+1}. {result.text}")
            print(f"   Score: {result.score:.4f}")
            print(f"   Fonte: {result.metadata.get('source')}, Revisione: {result.metadata.get('revision')}")
            print()
