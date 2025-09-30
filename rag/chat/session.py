#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per la gestione della sessione di chat.
Implementa la logica per l'interazione con l'utente e la generazione di risposte.
"""

import os
import uuid
import time
import json
import logging
from typing import List, Dict, Any, Optional, Union, Tuple, Callable
from dataclasses import dataclass, field
from datetime import datetime

from rag.core.logger import get_component_logger
from rag.core.config import AppConfig
from rag.core.embedder import Embedder
from rag.retrieval.hybrid_search import HybridSearcher, SearchResult
from rag.retrieval.reranker import Reranker
from rag.retrieval.citation import CitationManager
from rag.generation.prompt import PromptManager
from rag.generation.llm import LLMManager
from rag.generation.validator import ResponseValidator
from rag.chat.history import ChatHistory, Message, MessageRole

logger = get_component_logger("chat.session")

@dataclass
class ChatResponse:
    """Risposta di una sessione di chat."""
    text: str
    query: str
    contexts: List[Dict[str, Any]] = field(default_factory=list)
    citations: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    elapsed_time: float = 0.0


class ChatSession:
    """
    Sessione di chat per l'interazione con l'utente.
    """
    
    def __init__(
        self, 
        config: AppConfig,
        embedder: Embedder,
        vector_store: Any,
        llm_manager: LLMManager,
        prompt_manager: PromptManager,
        searcher: Optional[HybridSearcher] = None,
        reranker: Optional[Reranker] = None,
        validator: Optional[ResponseValidator] = None,
        citation_manager: Optional[CitationManager] = None,
        session_id: Optional[str] = None
    ):
        """
        Inizializza la sessione di chat.
        
        Args:
            config: Configurazione dell'applicazione
            embedder: Embedder per il calcolo degli embedding
            vector_store: Vector store per la ricerca
            llm_manager: Gestore di modelli LLM
            prompt_manager: Gestore di prompt
            searcher: Searcher ibrido
            reranker: Reranker
            validator: Validatore di risposte
            citation_manager: Gestore di citazioni
            session_id: ID della sessione
        """
        self.config = config
        self.embedder = embedder
        self.vector_store = vector_store
        self.llm_manager = llm_manager
        self.prompt_manager = prompt_manager
        
        # Crea i componenti se non forniti
        self.searcher = searcher
        self.reranker = reranker
        self.validator = validator
        self.citation_manager = citation_manager or CitationManager()
        
        # Crea l'ID della sessione se non fornito
        self.session_id = session_id or str(uuid.uuid4())
        
        # Crea la cronologia della chat
        self.history = ChatHistory(max_messages=config.chat.max_history_messages)
        
        logger.info(f"ChatSession inizializzata: session_id={self.session_id}")
    
    def chat(
        self, 
        query: str,
        stream: bool = False,
        callback: Optional[Callable[[str], None]] = None,
        **kwargs
    ) -> ChatResponse:
        """
        Processa una query dell'utente e genera una risposta.
        
        Args:
            query: Query dell'utente
            stream: Se True, restituisce la risposta in streaming
            callback: Funzione di callback per lo streaming
            **kwargs: Parametri aggiuntivi
            
        Returns:
            ChatResponse: Risposta della chat
        """
        # Misura il tempo di elaborazione
        start_time = time.time()
        
        # Aggiungi la query alla cronologia
        self.history.add_message(Message(
            role=MessageRole.USER,
            content=query
        ))
        
        try:
            # Recupera i documenti rilevanti
            results = self._retrieve_documents(query)
            
            # Riordina i risultati
            if self.reranker:
                results = self.reranker.rerank(query, results, self.config.retrieval.top_k_rerank)
            
            # Genera la risposta
            response_text, contexts, citations = self._generate_response(
                query=query,
                results=results,
                stream=stream,
                callback=callback,
                **kwargs
            )
            
            # Calcola il tempo trascorso
            elapsed_time = time.time() - start_time
            
            # Crea la risposta
            response = ChatResponse(
                text=response_text,
                query=query,
                contexts=contexts,
                citations=citations,
                metadata={
                    "session_id": self.session_id,
                    "timestamp": datetime.now().isoformat()
                },
                elapsed_time=elapsed_time
            )
            
            # Aggiungi la risposta alla cronologia
            self.history.add_message(Message(
                role=MessageRole.ASSISTANT,
                content=response_text
            ))
            
            logger.info(f"Risposta generata in {elapsed_time:.2f} secondi")
            return response
        
        except Exception as e:
            logger.error(f"Errore nella generazione della risposta: {e}")
            
            # Crea una risposta di errore
            error_response = ChatResponse(
                text=f"Mi dispiace, si è verificato un errore durante l'elaborazione della richiesta: {str(e)}",
                query=query,
                elapsed_time=time.time() - start_time,
                metadata={
                    "session_id": self.session_id,
                    "timestamp": datetime.now().isoformat(),
                    "error": str(e)
                }
            )
            
            # Aggiungi la risposta di errore alla cronologia
            self.history.add_message(Message(
                role=MessageRole.ASSISTANT,
                content=error_response.text
            ))
            
            return error_response
    
    def _retrieve_documents(self, query: str) -> List[SearchResult]:
        """
        Recupera i documenti rilevanti per la query.
        
        Args:
            query: Query dell'utente
            
        Returns:
            List[SearchResult]: Lista di risultati
        """
        try:
            # Se è disponibile un searcher ibrido, utilizzalo
            if self.searcher:
                results = self.searcher.search(
                    query=query,
                    k_dense=self.config.retrieval.top_k_dense,
                    k_sparse=self.config.retrieval.top_k_sparse,
                    k_hybrid=self.config.retrieval.top_k_rerank
                )
                
                logger.info(f"Trovati {len(results)} documenti con ricerca ibrida")
                return results
            
            # Altrimenti, utilizza solo la ricerca densa
            # Calcola l'embedding della query
            query_result = self.embedder.embed_text(query)
            query_embedding = query_result.embedding
            
            # Esegui la ricerca nel vector store
            raw_results = self.vector_store.search(
                query_embedding=query_embedding,
                k=self.config.retrieval.top_k_dense
            )
            
            # Converti i risultati
            results = []
            
            for result in raw_results:
                results.append(SearchResult(
                    id=result.get("id", ""),
                    text=result.get("text", ""),
                    metadata=result.get("metadata", {}),
                    score=result.get("score", 0.0),
                    source="dense",
                    dense_score=result.get("score", 0.0),
                    sparse_score=0.0
                ))
            
            logger.info(f"Trovati {len(results)} documenti con ricerca densa")
            return results
        
        except Exception as e:
            logger.error(f"Errore nel recupero dei documenti: {e}")
            return []
    
    def _generate_response(
        self, 
        query: str,
        results: List[SearchResult],
        stream: bool = False,
        callback: Optional[Callable[[str], None]] = None,
        **kwargs
    ) -> Tuple[str, List[Dict[str, Any]], List[str]]:
        """
        Genera una risposta in base ai risultati di ricerca.
        
        Args:
            query: Query dell'utente
            results: Risultati di ricerca
            stream: Se True, restituisce la risposta in streaming
            callback: Funzione di callback per lo streaming
            **kwargs: Parametri aggiuntivi
            
        Returns:
            Tuple[str, List[Dict[str, Any]], List[str]]: Risposta, contesti e citazioni
        """
        # Prepara i contesti
        contexts = []
        
        for result in results:
            context = {
                "text": result.text,
                "metadata": result.metadata,
                "score": result.score
            }
            contexts.append(context)
        
        # Ottieni il prompt
        template_name = kwargs.get("template_name", "prompt_default.txt")
        prompt = self.prompt_manager.get_prompt(
            query=query,
            results=results,
            template_name=template_name
        )
        
        # Parametri di generazione
        model = kwargs.get("model", self.config.generation.model)
        temperature = kwargs.get("temperature", self.config.generation.temperature)
        max_tokens = kwargs.get("max_tokens", self.config.generation.max_tokens)
        
        # Genera la risposta
        if stream and callback:
            # Streaming
            response = self.llm_manager.generate(
                prompt=prompt,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                callback=callback
            )
            
            response_text = response.text
        else:
            # Non streaming
            response = self.llm_manager.generate(
                prompt=prompt,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            response_text = response.text
        
        # Genera le citazioni
        citations = self.citation_manager.format_citations(results)
        
        return response_text, contexts, citations
    
    def get_history(self) -> List[Dict[str, Any]]:
        """
        Ottiene la cronologia della chat.
        
        Returns:
            List[Dict[str, Any]]: Cronologia della chat
        """
        return self.history.to_list()
    
    def clear_history(self) -> None:
        """Cancella la cronologia della chat."""
        self.history.clear()
        logger.info("Cronologia della chat cancellata")


class ChatSessionManager:
    """
    Gestore di sessioni di chat.
    """
    
    def __init__(
        self, 
        config: AppConfig,
        embedder: Embedder,
        vector_store: Any,
        llm_manager: LLMManager,
        prompt_manager: PromptManager,
        searcher: Optional[HybridSearcher] = None,
        reranker: Optional[Reranker] = None,
        validator: Optional[ResponseValidator] = None,
        citation_manager: Optional[CitationManager] = None
    ):
        """
        Inizializza il gestore di sessioni di chat.
        
        Args:
            config: Configurazione dell'applicazione
            embedder: Embedder per il calcolo degli embedding
            vector_store: Vector store per la ricerca
            llm_manager: Gestore di modelli LLM
            prompt_manager: Gestore di prompt
            searcher: Searcher ibrido
            reranker: Reranker
            validator: Validatore di risposte
            citation_manager: Gestore di citazioni
        """
        self.config = config
        self.embedder = embedder
        self.vector_store = vector_store
        self.llm_manager = llm_manager
        self.prompt_manager = prompt_manager
        self.searcher = searcher
        self.reranker = reranker
        self.validator = validator
        self.citation_manager = citation_manager
        
        # Dizionario delle sessioni attive
        self.sessions = {}
        
        logger.info("ChatSessionManager inizializzato")
    
    def create_session(self, session_id: Optional[str] = None) -> ChatSession:
        """
        Crea una nuova sessione di chat.
        
        Args:
            session_id: ID della sessione
            
        Returns:
            ChatSession: Sessione di chat
        """
        # Crea l'ID della sessione se non fornito
        session_id = session_id or str(uuid.uuid4())
        
        # Crea la sessione
        session = ChatSession(
            config=self.config,
            embedder=self.embedder,
            vector_store=self.vector_store,
            llm_manager=self.llm_manager,
            prompt_manager=self.prompt_manager,
            searcher=self.searcher,
            reranker=self.reranker,
            validator=self.validator,
            citation_manager=self.citation_manager,
            session_id=session_id
        )
        
        # Aggiungi la sessione al dizionario
        self.sessions[session_id] = session
        
        logger.info(f"Sessione creata: {session_id}")
        return session
    
    def get_session(self, session_id: str) -> Optional[ChatSession]:
        """
        Ottiene una sessione di chat.
        
        Args:
            session_id: ID della sessione
            
        Returns:
            Optional[ChatSession]: Sessione di chat o None se non trovata
        """
        return self.sessions.get(session_id)
    
    def delete_session(self, session_id: str) -> bool:
        """
        Elimina una sessione di chat.
        
        Args:
            session_id: ID della sessione
            
        Returns:
            bool: True se la sessione è stata eliminata, False altrimenti
        """
        if session_id in self.sessions:
            del self.sessions[session_id]
            logger.info(f"Sessione eliminata: {session_id}")
            return True
        
        return False
    
    def get_all_sessions(self) -> Dict[str, ChatSession]:
        """
        Ottiene tutte le sessioni di chat.
        
        Returns:
            Dict[str, ChatSession]: Dizionario delle sessioni
        """
        return self.sessions


def create_chat_session(
    config: AppConfig,
    embedder: Embedder,
    vector_store: Any,
    llm_manager: LLMManager,
    prompt_manager: PromptManager,
    searcher: Optional[HybridSearcher] = None,
    reranker: Optional[Reranker] = None,
    validator: Optional[ResponseValidator] = None,
    citation_manager: Optional[CitationManager] = None,
    session_id: Optional[str] = None
) -> ChatSession:
    """
    Crea una sessione di chat.
    
    Args:
        config: Configurazione dell'applicazione
        embedder: Embedder per il calcolo degli embedding
        vector_store: Vector store per la ricerca
        llm_manager: Gestore di modelli LLM
        prompt_manager: Gestore di prompt
        searcher: Searcher ibrido
        reranker: Reranker
        validator: Validatore di risposte
        citation_manager: Gestore di citazioni
        session_id: ID della sessione
        
    Returns:
        ChatSession: Sessione di chat
    """
    return ChatSession(
        config=config,
        embedder=embedder,
        vector_store=vector_store,
        llm_manager=llm_manager,
        prompt_manager=prompt_manager,
        searcher=searcher,
        reranker=reranker,
        validator=validator,
        citation_manager=citation_manager,
        session_id=session_id
    )
