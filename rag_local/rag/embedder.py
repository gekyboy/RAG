# rag/embedder.py
from typing import List
import os
import time
import threading
import concurrent.futures as futures
import numpy as np
import requests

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

    Config attesi (config.yaml):
      embedding:
        backend: "ollama"
        model_name: "bge-m3"
        prefix_query: "query: "
        prefix_passage: "passage: "
        concurrency: 6           # richieste in parallelo (tipico 4–8)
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

        if self.backend != "ollama":
            raise NotImplementedError("Questa build è ottimizzata per backend 'ollama'.")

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
        """Una richiesta /api/embeddings con retry/backoff."""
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
                return np.asarray(emb, dtype=np.float32)
            except Exception as e:  # ritenta su errori transitori
                last_exc = e
                if attempt >= self.max_retries:
                    break
                time.sleep(min(self.base_sleep * (2 ** (attempt - 1)), 2.5))
        # Se qui, tutti i tentativi sono falliti
        raise RuntimeError(f"Ollama embeddings fallito dopo {self.max_retries} tentativi: {last_exc}")

    def _encode_ollama_concurrent(self, texts: List[str]) -> np.ndarray:
        """Esegue più richieste in parallelo per saturare meglio la pipeline."""
        # Limita la concorrenza per evitare eccesso di connessioni/VRAM
        workers = max(1, self.concurrency)
        results = [None] * len(texts)

        # Funzione wrapper che preserva l'ordine
        def _task(idx_text):
            idx, t = idx_text
            vec = self._embed_one_ollama(t)
            results[idx] = vec

        with futures.ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(_task, enumerate(texts), chunksize=1))

        # Stack in (N, d)
        return np.stack(results, axis=0)
