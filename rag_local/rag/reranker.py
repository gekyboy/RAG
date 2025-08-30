# rag/reranker.py
from typing import List, Dict, Optional, Tuple
import time, hashlib

try:
    from sentence_transformers import CrossEncoder
except Exception:
    CrossEncoder = None

import requests
import numpy as np
import os, threading, re
import concurrent.futures as futures


# ---- Utilità comuni ----
_re_float = re.compile(r"-?\d+(\.\d+)?")

def _safe_float(s: str, default: float = 0.0) -> float:
    try:
        m = _re_float.search((s or "").strip())
        return float(m.group(0)) if m else default
    except Exception:
        return default


# ---- Reranker ----
class Reranker:
    """
    backend:
      - 'off'               -> nessun rerank (più veloce)
      - 'ollama-generate'   -> score [0..1] da un modello Ollama (più lento)
      - 'cross-encoder'     -> CrossEncoder sentence-transformers (consigliato per QUALITY)

    Opzioni chiave in cfg_reranker:
      - top_k (int): quanti passaggi finali restituire dopo il rerank
      - doc_char_limit (int): quanto testo massimo passare al reranker per passaggio
      - debug (bool): se True, stampa log espliciti (backend, modello, timing, ecc.)
      - concurrency/retries/retry_base_sleep_s: solo per backend 'ollama-generate'
    """
    def __init__(self, cfg_reranker: dict, cfg_ollama: dict):
        self.backend         = cfg_reranker.get("backend", "off")
        self.model_name      = cfg_reranker.get("model_name")
        self.top_k           = int(cfg_reranker.get("top_k", 10))
        self.doc_char_limit  = int(cfg_reranker.get("doc_char_limit", 800))
        self.debug           = bool(cfg_reranker.get("debug", False))

        # ---- Ottimizzazioni ----
        self._cache_enabled = bool(cfg_reranker.get("cache_enabled", True))
        self._cache_size    = int(cfg_reranker.get("cache_size", 500))
        self._rerank_cache  = {}  # Cache per risultati reranking
        self._cache_lock    = threading.RLock()

        # ---- Ollama options (solo se usi 'ollama-generate') ----
        self._ollama_url     = f"{cfg_ollama['host']}:{cfg_ollama['port']}/api/generate"
        self._timeout        = int(cfg_ollama.get("timeout_s", 600))
        self._concurrency    = int(cfg_reranker.get("concurrency", max(4, (os.cpu_count() or 8)//2)))
        self._retries        = int(cfg_reranker.get("retries", 2))
        self._base_sleep     = float(cfg_reranker.get("retry_base_sleep_s", 0.3))
        self._fail_open      = bool(cfg_reranker.get("fail_open", True))
        self._prompt_template= cfg_reranker.get("prompt_template", "SCORE: {query} {document}")

        # ---- CrossEncoder init (se serve) ----
        self.ce = None
        if self.backend == "cross-encoder":
            if CrossEncoder is None:
                raise RuntimeError("CrossEncoder non disponibile: installa 'sentence-transformers'.")
            if not self.model_name:
                raise ValueError("Per backend 'cross-encoder' devi impostare 'model_name'.")
            if self.debug:
                print(f"[RERANK] Init CrossEncoder: {self.model_name}")
            self.ce = CrossEncoder(self.model_name)

        # ---- Sessione HTTP per Ollama (thread-local) ----
        self._thread_local = threading.local()

    def _get_cache_key(self, query: str, candidates: List[Dict]) -> str:
        """Genera chiave cache basata su query e candidati."""
        # Crea firma unica basata sui primi N caratteri di ogni candidato
        candidate_sigs = []
        for c in candidates[:10]:  # Limita a primi 10 candidati per chiave ragionevole
            text = c.get("text", "")[:100]  # Primi 100 caratteri
            candidate_sigs.append(text)

        content = f"{self.backend}:{self.model_name}:{query}:{'|'.join(candidate_sigs)}"
        return hashlib.sha256(content.encode('utf-8')).hexdigest()[:16]

    def _get_cached_rerank(self, query: str, candidates: List[Dict], top_k: int) -> Optional[List[Dict]]:
        """Recupera risultati reranking dalla cache."""
        if not self._cache_enabled:
            return None

        key = self._get_cache_key(query, candidates)
        with self._cache_lock:
            cached_result = self._rerank_cache.get(key)
            if cached_result and len(cached_result) >= top_k:
                return cached_result[:top_k]
        return None

    def _cache_rerank_result(self, query: str, candidates: List[Dict], result: List[Dict]):
        """Salva risultati reranking in cache."""
        if not self._cache_enabled:
            return

        key = self._get_cache_key(query, candidates)
        with self._cache_lock:
            if len(self._rerank_cache) >= self._cache_size:
                # Rimuovi elemento più vecchio (LRU semplice)
                oldest_key = next(iter(self._rerank_cache))
                del self._rerank_cache[oldest_key]
            self._rerank_cache[key] = result.copy()

    def clear_cache(self):
        """Svuota la cache dei risultati reranking."""
        with self._cache_lock:
            self._rerank_cache.clear()

    def get_cache_stats(self) -> Dict[str, int]:
        """Restituisce statistiche della cache."""
        with self._cache_lock:
            return {
                "cache_size": len(self._rerank_cache),
                "max_cache_size": self._cache_size,
                "cache_enabled": self._cache_enabled
            }

    # ---- API principale ----
    def rerank(self, query: str, candidates: List[Dict], top_k: int = None) -> List[Dict]:
        k = top_k or self.top_k
        if not candidates:
            return []

        # Controlla cache prima di procedere
        cached = self._get_cached_rerank(query, candidates, k)
        if cached:
            if self.debug:
                print(f"[RERANK] Cache hit! Restituisco {len(cached)} risultati dalla cache")
            return cached

        t0 = time.time()

        # Limita candidati per ridurre latenza (max 20 candidati per reranking)
        candidates_limited = candidates[:min(len(candidates), 20)]
        actual_k = min(k, len(candidates_limited))

        if self.backend == "off":
            out = candidates_limited[:actual_k]
            elapsed = (time.time() - t0) * 1000
            if self.debug:
                print(f"[RERANK] backend=off | top_k={actual_k} | elapsed={elapsed:.1f} ms")
            return out

        if self.backend == "cross-encoder":
            out = self._rerank_cross_encoder(query, candidates_limited, actual_k)
            elapsed = (time.time() - t0) * 1000
            if self.debug:
                print(f"[RERANK] backend=cross-encoder | model={self.model_name} | top_k={actual_k} | elapsed={elapsed:.1f} ms")

            # Salva in cache
            self._cache_rerank_result(query, candidates_limited, out)
            return out

        if self.backend == "ollama-generate":
            try:
                out = self._rerank_ollama_parallel(query, candidates_limited, actual_k)
                # Salva in cache
                self._cache_rerank_result(query, candidates_limited, out)
            except requests.HTTPError as e:
                status = getattr(e.response, "status_code", None)
                text = getattr(e.response, "text", "")
                print(f"[RERANK] Ollama HTTP {status}: {text or e}")
                if status == 404:
                    print(f"[RERANK] Modello assente. Esegui: ollama pull {self.model_name}")
                if self._fail_open:
                    print("[RERANK] fail_open=True → procedo senza rerank (fallback).")
                    out = candidates_limited[:actual_k]
                else:
                    raise
            except Exception as e:
                print(f"[RERANK] Errore Ollama: {e}")
                if self._fail_open:
                    print("[RERANK] fail_open=True → procedo senza rerank (fallback).")
                    out = candidates_limited[:actual_k]
                else:
                    raise
            elapsed = (time.time() - t0) * 1000
            if self.debug:
                print(f"[RERANK] backend=ollama | model={self.model_name} | top_k={actual_k} | elapsed={elapsed:.1f} ms")
            return out

        # Fallback
        if self.debug:
            print(f"[RERANK] backend sconosciuto '{self.backend}', nessun rerank.")
        out = candidates_limited[:actual_k]
        return out

    # ---- Implementazione Cross-Encoder ----
    def _rerank_cross_encoder(self, query: str, candidates: List[Dict], k: int) -> List[Dict]:
        pairs = [(query, (c.get("text") or "")[:self.doc_char_limit]) for c in candidates]
        scores = self.ce.predict(pairs, convert_to_numpy=True, show_progress_bar=False)
        for c, s in zip(candidates, scores):
            c["score_rerank"] = float(s)
        candidates.sort(key=lambda x: x.get("score_rerank", 0.0), reverse=True)
        return candidates[:k]

    # ---- Implementazione Ollama (parallelo) ----
    def _session(self) -> requests.Session:
        s = getattr(self._thread_local, "s", None)
        if s is None:
            s = requests.Session()
            self._thread_local.s = s
        return s

    def _score_one(self, prompt: str) -> float:
        payload = {"model": self.model_name, "prompt": prompt, "stream": False}
        last_exc = None
        for attempt in range(1, self._retries + 1):
            try:
                r = self._session().post(self._ollama_url, json=payload, timeout=self._timeout)
                r.raise_for_status()
                resp = r.json().get("response", "")
                s = _safe_float(resp, 0.0)
                return float(np.clip(s, 0.0, 1.0))
            except Exception as e:
                last_exc = e
                if attempt >= self._retries:
                    break
                time.sleep(min(self._base_sleep * (2 ** (attempt - 1)), 1.5))
        raise RuntimeError(f"Ollama rerank fallito: {last_exc}")

    def _rerank_ollama_parallel(self, query: str, candidates: List[Dict], k: int) -> List[Dict]:
        prompts = []
        for c in candidates:
            doc = (c.get("text") or "")[: self.doc_char_limit]
            prompts.append(self._prompt_template.format(query=query, document=doc))

        scores = [0.0] * len(prompts)

        def _task(idx_prompt):
            i, p = idx_prompt
            scores[i] = self._score_one(p)

        with futures.ThreadPoolExecutor(max_workers=self._concurrency) as ex:
            list(ex.map(_task, enumerate(prompts), chunksize=1))

        for c, s in zip(candidates, scores):
            c["score_rerank"] = s
        candidates.sort(key=lambda x: x.get("score_rerank", 0.0), reverse=True)
        return candidates[:k]
