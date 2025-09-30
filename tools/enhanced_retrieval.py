#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Sistema di retrieval avanzato che combina BM25, TF-IDF e embedding semantici
per migliorare la precisione del recupero documenti per il sistema RAG.
"""

import os
import re
import json
import math
import logging
import argparse
import numpy as np
from tqdm import tqdm
from collections import Counter
from typing import List, Dict, Tuple, Any, Union
import requests

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("enhanced_retrieval.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class TFIDFRetriever:
    """
    Implementazione del retriever basato su TF-IDF.
    """
    
    def __init__(self):
        """
        Inizializza il retriever TF-IDF.
        """
        self.documents = []
        self.doc_freqs = Counter()  # Documento frequenza per ogni termine
        self.term_freqs = []  # Frequenza dei termini per ogni documento
        self.idf = {}  # Inverse Document Frequency per ogni termine
        self.doc_norms = []  # Norme dei vettori dei documenti
        self.tokenizer = self._simple_tokenizer
        self.index_built = False
    
    def _simple_tokenizer(self, text: str) -> List[str]:
        """
        Tokenizza il testo in parole semplici.
        
        Args:
            text (str): Testo da tokenizzare
            
        Returns:
            List[str]: Lista di token
        """
        # Converti in minuscolo e rimuovi la punteggiatura
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)
        # Dividi in token e rimuovi token vuoti
        tokens = [token.strip() for token in text.split() if token.strip()]
        return tokens
    
    def add_documents(self, documents: List[Dict[str, Any]]):
        """
        Aggiunge documenti all'indice.
        
        Args:
            documents (List[Dict]): Lista di documenti con campi 'text' e 'metadata'
        """
        self.documents = documents
        self.term_freqs = []
        
        # Calcola le frequenze dei termini per ogni documento
        for doc in documents:
            text = doc.get('text', '')
            tokens = self.tokenizer(text)
            term_freq = Counter(tokens)
            self.term_freqs.append(term_freq)
            self.doc_freqs.update(term_freq.keys())
        
        # Calcola IDF per ogni termine
        num_docs = len(documents)
        self.idf = {term: math.log((num_docs + 1) / (freq + 1)) + 1 for term, freq in self.doc_freqs.items()}
        
        # Calcola le norme dei vettori dei documenti
        self.doc_norms = []
        for term_freq in self.term_freqs:
            norm = 0.0
            for term, freq in term_freq.items():
                tfidf = freq * self.idf.get(term, 0)
                norm += tfidf ** 2
            self.doc_norms.append(math.sqrt(norm) if norm > 0 else 1.0)
        
        self.index_built = True
        logger.info(f"Indice TF-IDF costruito con {len(documents)} documenti e {len(self.idf)} termini unici")
    
    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Cerca i documenti più rilevanti per la query.
        
        Args:
            query (str): Query di ricerca
            top_k (int): Numero di risultati da restituire
            
        Returns:
            List[Dict]: Lista di documenti rilevanti con punteggi
        """
        if not self.index_built:
            logger.error("Indice non costruito. Chiamare add_documents prima di search.")
            return []
        
        # Tokenizza la query
        query_tokens = self.tokenizer(query)
        query_tf = Counter(query_tokens)
        
        # Calcola i punteggi per ogni documento
        scores = []
        for i, (doc_tf, doc_norm) in enumerate(zip(self.term_freqs, self.doc_norms)):
            score = 0.0
            for term, freq in query_tf.items():
                if term in doc_tf:
                    # TF-IDF per il termine nella query e nel documento
                    query_weight = freq * self.idf.get(term, 0)
                    doc_weight = doc_tf[term] * self.idf.get(term, 0)
                    score += query_weight * doc_weight
            
            # Normalizza il punteggio
            query_norm = math.sqrt(sum((freq * self.idf.get(term, 0)) ** 2 for term, freq in query_tf.items()))
            if query_norm > 0 and doc_norm > 0:
                score /= (query_norm * doc_norm)
            
            scores.append((i, score))
        
        # Ordina i documenti per punteggio
        scores.sort(key=lambda x: x[1], reverse=True)
        
        # Restituisci i top_k documenti
        results = []
        for i, score in scores[:top_k]:
            doc = self.documents[i].copy()
            doc['score'] = float(score)
            results.append(doc)
        
        return results

class BM25Retriever:
    """
    Implementazione del retriever basato su BM25.
    """
    
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        """
        Inizializza il retriever BM25.
        
        Args:
            k1 (float): Parametro k1 di BM25
            b (float): Parametro b di BM25
        """
        self.documents = []
        self.doc_freqs = Counter()  # Documento frequenza per ogni termine
        self.term_freqs = []  # Frequenza dei termini per ogni documento
        self.doc_lens = []  # Lunghezza di ogni documento
        self.avg_doc_len = 0  # Lunghezza media dei documenti
        self.k1 = k1
        self.b = b
        self.tokenizer = self._simple_tokenizer
        self.index_built = False
    
    def _simple_tokenizer(self, text: str) -> List[str]:
        """
        Tokenizza il testo in parole semplici.
        
        Args:
            text (str): Testo da tokenizzare
            
        Returns:
            List[str]: Lista di token
        """
        # Converti in minuscolo e rimuovi la punteggiatura
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)
        # Dividi in token e rimuovi token vuoti
        tokens = [token.strip() for token in text.split() if token.strip()]
        return tokens
    
    def add_documents(self, documents: List[Dict[str, Any]]):
        """
        Aggiunge documenti all'indice.
        
        Args:
            documents (List[Dict]): Lista di documenti con campi 'text' e 'metadata'
        """
        self.documents = documents
        self.term_freqs = []
        self.doc_lens = []
        
        # Calcola le frequenze dei termini e le lunghezze dei documenti
        for doc in documents:
            text = doc.get('text', '')
            tokens = self.tokenizer(text)
            term_freq = Counter(tokens)
            self.term_freqs.append(term_freq)
            self.doc_freqs.update(term_freq.keys())
            self.doc_lens.append(len(tokens))
        
        # Calcola la lunghezza media dei documenti
        self.avg_doc_len = sum(self.doc_lens) / len(self.doc_lens) if self.doc_lens else 0
        
        self.index_built = True
        logger.info(f"Indice BM25 costruito con {len(documents)} documenti e {len(self.doc_freqs)} termini unici")
    
    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Cerca i documenti più rilevanti per la query.
        
        Args:
            query (str): Query di ricerca
            top_k (int): Numero di risultati da restituire
            
        Returns:
            List[Dict]: Lista di documenti rilevanti con punteggi
        """
        if not self.index_built:
            logger.error("Indice non costruito. Chiamare add_documents prima di search.")
            return []
        
        # Tokenizza la query
        query_tokens = self.tokenizer(query)
        query_tf = Counter(query_tokens)
        
        # Calcola i punteggi BM25 per ogni documento
        scores = []
        num_docs = len(self.documents)
        
        for i, (doc_tf, doc_len) in enumerate(zip(self.term_freqs, self.doc_lens)):
            score = 0.0
            for term in query_tf:
                if term in doc_tf:
                    # Frequenza del termine nel documento
                    tf = doc_tf[term]
                    # Inverse Document Frequency
                    idf = math.log((num_docs - self.doc_freqs[term] + 0.5) / (self.doc_freqs[term] + 0.5) + 1.0)
                    # BM25 score per il termine
                    term_score = idf * ((tf * (self.k1 + 1)) / (tf + self.k1 * (1 - self.b + self.b * doc_len / self.avg_doc_len)))
                    score += term_score
            
            scores.append((i, score))
        
        # Ordina i documenti per punteggio
        scores.sort(key=lambda x: x[1], reverse=True)
        
        # Restituisci i top_k documenti
        results = []
        for i, score in scores[:top_k]:
            doc = self.documents[i].copy()
            doc['score'] = float(score)
            results.append(doc)
        
        return results

class EmbeddingRetriever:
    """
    Implementazione del retriever basato su embedding semantici.
    """
    
    def __init__(self, model: str = "llama3:8b", ollama_host: str = "http://localhost:11434"):
        """
        Inizializza il retriever basato su embedding.
        
        Args:
            model (str): Nome del modello Ollama da utilizzare
            ollama_host (str): URL dell'host Ollama
        """
        self.documents = []
        self.embeddings = []
        self.model = model
        self.ollama_host = ollama_host
        self.api_endpoint = f"{ollama_host}/api/embeddings"
        self.index_built = False
        
        # Verifica che Ollama sia raggiungibile
        try:
            requests.get(f"{ollama_host}/api/tags")
            logger.info(f"Connessione a Ollama stabilita su {ollama_host}")
            self.ollama_available = True
        except requests.exceptions.RequestException as e:
            logger.error(f"Impossibile connettersi a Ollama: {e}")
            logger.warning("Retriever basato su embedding non disponibile")
            self.ollama_available = False
    
    def _get_embedding(self, text: str) -> List[float]:
        """
        Ottiene l'embedding di un testo utilizzando Ollama.
        
        Args:
            text (str): Testo da cui ottenere l'embedding
            
        Returns:
            List[float]: Vettore di embedding o None se l'operazione fallisce
        """
        if not self.ollama_available:
            return None
        
        try:
            response = requests.post(
                self.api_endpoint,
                json={
                    "model": self.model,
                    "prompt": text
                },
                timeout=30
            )
            
            response.raise_for_status()
            result = response.json()
            
            # Estrai l'embedding
            embedding = result.get('embedding', [])
            
            return embedding
            
        except Exception as e:
            logger.error(f"Errore nell'ottenere l'embedding: {e}")
            return None
    
    def _normalize(self, vector: List[float]) -> List[float]:
        """
        Normalizza un vettore.
        
        Args:
            vector (List[float]): Vettore da normalizzare
            
        Returns:
            List[float]: Vettore normalizzato
        """
        norm = math.sqrt(sum(x * x for x in vector))
        if norm > 0:
            return [x / norm for x in vector]
        return vector
    
    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        Calcola la similarità del coseno tra due vettori.
        
        Args:
            vec1 (List[float]): Primo vettore
            vec2 (List[float]): Secondo vettore
            
        Returns:
            float: Similarità del coseno
        """
        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        return dot_product
    
    def add_documents(self, documents: List[Dict[str, Any]]):
        """
        Aggiunge documenti all'indice.
        
        Args:
            documents (List[Dict]): Lista di documenti con campi 'text' e 'metadata'
        """
        if not self.ollama_available:
            logger.error("Ollama non disponibile. Impossibile costruire l'indice.")
            return
        
        self.documents = documents
        self.embeddings = []
        
        # Calcola gli embedding per ogni documento
        for doc in tqdm(documents, desc="Calcolo embedding"):
            text = doc.get('text', '')
            embedding = self._get_embedding(text)
            if embedding:
                # Normalizza l'embedding
                embedding = self._normalize(embedding)
                self.embeddings.append(embedding)
            else:
                # Se l'embedding fallisce, usa un vettore nullo
                self.embeddings.append([0.0] * 768)  # Dimensione tipica degli embedding
        
        self.index_built = True
        logger.info(f"Indice di embedding costruito con {len(documents)} documenti")
    
    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Cerca i documenti più rilevanti per la query.
        
        Args:
            query (str): Query di ricerca
            top_k (int): Numero di risultati da restituire
            
        Returns:
            List[Dict]: Lista di documenti rilevanti con punteggi
        """
        if not self.index_built or not self.ollama_available:
            logger.error("Indice non costruito o Ollama non disponibile.")
            return []
        
        # Ottieni l'embedding della query
        query_embedding = self._get_embedding(query)
        if not query_embedding:
            logger.error("Impossibile ottenere l'embedding della query.")
            return []
        
        # Normalizza l'embedding della query
        query_embedding = self._normalize(query_embedding)
        
        # Calcola la similarità con ogni documento
        scores = []
        for i, doc_embedding in enumerate(self.embeddings):
            score = self._cosine_similarity(query_embedding, doc_embedding)
            scores.append((i, score))
        
        # Ordina i documenti per punteggio
        scores.sort(key=lambda x: x[1], reverse=True)
        
        # Restituisci i top_k documenti
        results = []
        for i, score in scores[:top_k]:
            doc = self.documents[i].copy()
            doc['score'] = float(score)
            results.append(doc)
        
        return results

class EnhancedRetriever:
    """
    Retriever avanzato che combina TF-IDF, BM25 e embedding semantici.
    """
    
    def __init__(self, model: str = "llama3:8b", ollama_host: str = "http://localhost:11434"):
        """
        Inizializza il retriever avanzato.
        
        Args:
            model (str): Nome del modello Ollama da utilizzare
            ollama_host (str): URL dell'host Ollama
        """
        self.tfidf_retriever = TFIDFRetriever()
        self.bm25_retriever = BM25Retriever()
        self.embedding_retriever = EmbeddingRetriever(model=model, ollama_host=ollama_host)
        self.documents = []
        self.index_built = False
    
    def add_documents(self, documents: List[Dict[str, Any]]):
        """
        Aggiunge documenti all'indice.
        
        Args:
            documents (List[Dict]): Lista di documenti con campi 'text' e 'metadata'
        """
        self.documents = documents
        
        # Aggiungi documenti a tutti i retriever
        self.tfidf_retriever.add_documents(documents)
        self.bm25_retriever.add_documents(documents)
        
        # Aggiungi documenti al retriever di embedding solo se Ollama è disponibile
        if self.embedding_retriever.ollama_available:
            self.embedding_retriever.add_documents(documents)
        
        self.index_built = True
        logger.info(f"Indice avanzato costruito con {len(documents)} documenti")
    
    def search(self, query: str, top_k: int = 5, weights: Dict[str, float] = None) -> List[Dict[str, Any]]:
        """
        Cerca i documenti più rilevanti per la query.
        
        Args:
            query (str): Query di ricerca
            top_k (int): Numero di risultati da restituire
            weights (Dict[str, float]): Pesi per i diversi retriever (tfidf, bm25, embedding)
            
        Returns:
            List[Dict]: Lista di documenti rilevanti con punteggi
        """
        if not self.index_built:
            logger.error("Indice non costruito. Chiamare add_documents prima di search.")
            return []
        
        # Pesi predefiniti
        if weights is None:
            weights = {
                "tfidf": 0.3,
                "bm25": 0.3,
                "embedding": 0.4
            }
        
        # Normalizza i pesi
        total_weight = sum(weights.values())
        if total_weight > 0:
            weights = {k: v / total_weight for k, v in weights.items()}
        
        # Ottieni i risultati da ogni retriever
        tfidf_results = self.tfidf_retriever.search(query, top_k=top_k*2)
        bm25_results = self.bm25_retriever.search(query, top_k=top_k*2)
        
        # Ottieni i risultati dal retriever di embedding solo se Ollama è disponibile
        if self.embedding_retriever.ollama_available:
            embedding_results = self.embedding_retriever.search(query, top_k=top_k*2)
        else:
            embedding_results = []
        
        # Combina i risultati
        doc_scores = {}
        
        # Aggiungi i punteggi TF-IDF
        for doc in tfidf_results:
            doc_id = doc.get('id', id(doc))
            if doc_id not in doc_scores:
                doc_scores[doc_id] = {'doc': doc, 'score': 0.0}
            doc_scores[doc_id]['score'] += doc['score'] * weights.get('tfidf', 0.0)
        
        # Aggiungi i punteggi BM25
        for doc in bm25_results:
            doc_id = doc.get('id', id(doc))
            if doc_id not in doc_scores:
                doc_scores[doc_id] = {'doc': doc, 'score': 0.0}
            doc_scores[doc_id]['score'] += doc['score'] * weights.get('bm25', 0.0)
        
        # Aggiungi i punteggi di embedding
        for doc in embedding_results:
            doc_id = doc.get('id', id(doc))
            if doc_id not in doc_scores:
                doc_scores[doc_id] = {'doc': doc, 'score': 0.0}
            doc_scores[doc_id]['score'] += doc['score'] * weights.get('embedding', 0.0)
        
        # Ordina i documenti per punteggio
        sorted_docs = sorted(doc_scores.values(), key=lambda x: x['score'], reverse=True)
        
        # Restituisci i top_k documenti
        results = []
        for item in sorted_docs[:top_k]:
            doc = item['doc'].copy()
            doc['score'] = float(item['score'])
            results.append(doc)
        
        return results

def load_documents_from_jsonl(file_path: str) -> List[Dict[str, Any]]:
    """
    Carica documenti da un file JSONL.
    
    Args:
        file_path (str): Percorso del file JSONL
        
    Returns:
        List[Dict]: Lista di documenti
    """
    documents = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                doc = json.loads(line.strip())
                documents.append(doc)
        logger.info(f"Caricati {len(documents)} documenti da {file_path}")
        return documents
    except Exception as e:
        logger.error(f"Errore nel caricamento dei documenti da {file_path}: {e}")
        return []

def main():
    parser = argparse.ArgumentParser(description='Sistema di retrieval avanzato per RAG')
    parser.add_argument('--input', '-i', required=True, help='File JSONL contenente i documenti')
    parser.add_argument('--query', '-q', required=True, help='Query di ricerca')
    parser.add_argument('--top-k', '-k', type=int, default=5, help='Numero di risultati da restituire')
    parser.add_argument('--model', '-m', default='llama3:8b', help='Modello Ollama da utilizzare')
    parser.add_argument('--host', default='http://localhost:11434', help='Host Ollama')
    parser.add_argument('--tfidf-weight', type=float, default=0.3, help='Peso per TF-IDF')
    parser.add_argument('--bm25-weight', type=float, default=0.3, help='Peso per BM25')
    parser.add_argument('--embedding-weight', type=float, default=0.4, help='Peso per embedding')
    parser.add_argument('--output', '-o', help='File di output per i risultati (JSON)')
    
    args = parser.parse_args()
    
    # Carica i documenti
    documents = load_documents_from_jsonl(args.input)
    if not documents:
        logger.error(f"Nessun documento caricato da {args.input}")
        return
    
    # Crea il retriever avanzato
    retriever = EnhancedRetriever(model=args.model, ollama_host=args.host)
    
    # Aggiungi i documenti
    retriever.add_documents(documents)
    
    # Pesi per i diversi retriever
    weights = {
        "tfidf": args.tfidf_weight,
        "bm25": args.bm25_weight,
        "embedding": args.embedding_weight
    }
    
    # Esegui la ricerca
    results = retriever.search(args.query, top_k=args.top_k, weights=weights)
    
    # Stampa i risultati
    print(f"\nRisultati per la query: {args.query}\n")
    for i, doc in enumerate(results):
        print(f"{i+1}. Score: {doc['score']:.4f}")
        print(f"   Testo: {doc['text'][:100]}...")
        print(f"   Metadati: {doc.get('metadata', {})}")
        print()
    
    # Salva i risultati se richiesto
    if args.output:
        try:
            with open(args.output, 'w', encoding='utf-8') as f:
                json.dump({
                    "query": args.query,
                    "results": results
                }, f, ensure_ascii=False, indent=2)
            logger.info(f"Risultati salvati in {args.output}")
        except Exception as e:
            logger.error(f"Errore nel salvataggio dei risultati: {e}")

if __name__ == "__main__":
    main()
