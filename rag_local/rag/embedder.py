# rag/embedder.py
from typing import List, Dict, Optional
import os
import time
import threading
import hashlib
import concurrent.futures as futures
import numpy as np
import requests
from functools import lru_cache

# (opzionale) fallback se un giorno vorrai usare sentence-transformers
try:
    from sentence_transformers import SentenceTransformer  # noqa: F401
except Exception:
    SentenceTransformer = None  # type: ignore

# Sessione HTTP per-thread (le Session NON sono thread-safe condivise)
_thread_local = threading.local()
def _get_session() -> requests.Session:
    s = getattr(_thread_local, "session", None)
    if s is None:
        s = requests.Session()
        _thread_local.session = s
    return s

def _l2norm(x: np.ndarray) -> np.ndarray:
    x = x.astype(np.float32, copy=False)
    n = np.linalg.norm(x, axis=1, keepdims=True) + 1e-12
    return x / n


class Embedder:
    """
    Backend: 'ollama' (consigliato qui)
    - Concorrenza controllata (thread) per saturare meglio CPU/GPU.
    - Retry con backoff su errori transitori.
    - Cache thread-safe per evitare ricalcoli.

    Config attesi (config.yaml):
      embedding:
        backend: "ollama"
        model_name: "bge-m3"
        prefix_query: "query: "
        prefix_passage: "passage: "
        concurrency: 6           # richieste in parallelo (tipico 4–8)
        cache_size: 10000        # dimensione cache embedding (default: 10000)
      ollama:
        host: "http://localhost"
        port: 11434
        timeout_s: 600
    """
    def __init__(self, cfg_embedding: dict, cfg_ollama: dict):
        self.backend = cfg_embedding.get("backend", "ollama")
        self.model_name = cfg_embedding["model_name"]
        self.prefix_q = cfg_embedding.get("prefix_query", "")
        self.prefix_p = cfg_embedding.get("prefix_passage", "")
        # concorr. di default: metà dei core, minimo 4
        default_workers = max(4, (os.cpu_count() or 8) // 2)
        self.concurrency = int(cfg_embedding.get("concurrency", default_workers))

        self.ollama_url = f"{cfg_ollama['host']}:{cfg_ollama['port']}/api/embeddings"
        self.timeout = int(cfg_ollama.get("timeout_s", 600))

        # Retry
        self.max_retries = int(cfg_embedding.get("retries", 3))
        self.base_sleep = float(cfg_embedding.get("retry_base_sleep_s", 0.4))

        # Cache per embedding
        self.cache_size = int(cfg_embedding.get("cache_size", 10000))
        self._embedding_cache: Dict[str, np.ndarray] = {}
        self._cache_lock = threading.RLock()

        if self.backend != "ollama":
            raise NotImplementedError("Questa build è ottimizzata per backend 'ollama'.")

    def _get_cache_key(self, text: str) -> str:
        """Genera chiave cache basata su testo e modello."""
        content = f"{self.model_name}:{text}"
        return hashlib.sha256(content.encode('utf-8')).hexdigest()[:16]

    def _get_cached_embedding(self, text: str) -> Optional[np.ndarray]:
        """Recupera embedding dalla cache se disponibile."""
        key = self._get_cache_key(text)
        with self._cache_lock:
            return self._embedding_cache.get(key)

    def _cache_embedding(self, text: str, embedding: np.ndarray):
        """Salva embedding nella cache."""
        key = self._get_cache_key(text)
        with self._cache_lock:
            if len(self._embedding_cache) >= self.cache_size:
                # Rimuovi elemento più vecchio (semplice strategia LRU approssimata)
                oldest_key = next(iter(self._embedding_cache))
                del self._embedding_cache[oldest_key]
            self._embedding_cache[key] = embedding.copy()

    def clear_cache(self):
        """Svuota la cache degli embedding."""
        with self._cache_lock:
            self._embedding_cache.clear()

    def get_cache_stats(self) -> Dict[str, int]:
        """Restituisce statistiche della cache."""
        with self._cache_lock:
            return {
                "cache_size": len(self._embedding_cache),
                "max_cache_size": self.cache_size,
                "cache_hit_ratio": 0  # TODO: implementare contatori hit/miss
            }

    # -------- API pubblica --------
    def encode_docs(self, docs: List[str]) -> np.ndarray:
        if not docs:
            return np.zeros((0, 1), dtype=np.float32)
        if self.backend == "ollama":
            # Prepara i prompt in formato 'passage: ...'
            texts = [f"{self.prefix_p}{t}" for t in docs]
            vecs = self._encode_ollama_concurrent(texts)
            return _l2norm(vecs)
        raise NotImplementedError("Solo backend 'ollama' abilitato in questa versione.")

    def encode_query(self, q: str) -> np.ndarray:
        v = self.encode_docs([f"{self.prefix_q}{q}"])
        return v[0]

    # -------- Implementazione Ollama --------
    def _embed_one_ollama(self, text: str) -> np.ndarray:
        """Una richiesta /api/embeddings con retry/backoff e cache."""
        # Controlla cache prima di fare richiesta
        cached = self._get_cached_embedding(text)
        if cached is not None:
            return cached

        payload = {"model": self.model_name, "prompt": text}
        last_exc = None
        for attempt in range(1, self.max_retries + 1):
            try:
                s = _get_session()
                r = s.post(self.ollama_url, json=payload, timeout=self.timeout)
                r.raise_for_status()
                emb = r.json().get("embedding")
                if emb is None:
                    raise RuntimeError("Risposta Ollama priva di 'embedding'.")
                vec = np.asarray(emb, dtype=np.float32)
                # Salva in cache
                self._cache_embedding(text, vec)
                return vec
            except Exception as e:  # ritenta su errori transitori
                last_exc = e
                if attempt >= self.max_retries:
                    break
                time.sleep(min(self.base_sleep * (2 ** (attempt - 1)), 2.5))
        # Se qui, tutti i tentativi sono falliti
        raise RuntimeError(f"Ollama embeddings fallito dopo {self.max_retries} tentativi: {last_exc}")

    def _encode_ollama_concurrent(self, texts: List[str]) -> np.ndarray:
        """Esegue più richieste in parallelo per saturare meglio la pipeline."""
        if len(texts) == 1:
            # Per singolo testo, chiamata diretta senza overhead concorrenza
            vec = self._embed_one_ollama(texts[0])
            return np.array([vec])

        # Prima controlla cache per tutti i testi
        cached_results = []
        texts_to_compute = []
        indices_to_compute = []

        for i, text in enumerate(texts):
            cached = self._get_cached_embedding(text)
            if cached is not None:
                cached_results.append((i, cached))
            else:
                texts_to_compute.append(text)
                indices_to_compute.append(i)

        # Se tutti sono in cache, restituisci direttamente
        if not texts_to_compute:
            results = [None] * len(texts)
            for idx, vec in cached_results:
                results[idx] = vec
            return np.stack(results, axis=0)

        # Calcola embedding mancanti in parallelo
        computed_embeddings = self._encode_ollama_batch(texts_to_compute)

        # Ricostruisci risultati nell'ordine originale
        results = [None] * len(texts)

        # Inserisci risultati dalla cache
        for idx, vec in cached_results:
            results[idx] = vec

        # Inserisci risultati calcolati
        for i, vec in enumerate(computed_embeddings):
            original_idx = indices_to_compute[i]
            results[original_idx] = vec

        # Verifica che tutti i risultati siano validi
        for i, result in enumerate(results):
            if result is None:
                print(f"Embedding fallito per testo {i}, uso fallback")
                results[i] = np.zeros(1024, dtype=np.float32)

        # Stack in (N, d)
        return np.stack(results, axis=0)

    def _encode_ollama_batch(self, texts: List[str]) -> List[np.ndarray]:
        """Calcola embedding per testi non in cache."""
        if not texts:
            return []

        # Limita la concorrenza per evitare eccesso di connessioni/VRAM
        workers = max(1, min(self.concurrency, len(texts)))
        results = [None] * len(texts)

        # Funzione wrapper che preserva l'ordine
        def _task(idx_text):
            idx, t = idx_text
            try:
                vec = self._embed_one_ollama(t)
                results[idx] = vec
            except Exception as e:
                print(f"Errore embedding testo {idx}: {e}")
                # Fallback: vettore zero
                results[idx] = np.zeros(1024, dtype=np.float32)  # dimensione tipica

        # Usa ThreadPoolExecutor con chunksize ottimizzato
        chunksize = max(1, len(texts) // (workers * 4))
        with futures.ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(_task, enumerate(texts), chunksize=chunksize))

        return results
