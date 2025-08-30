from typing import List, Dict, Optional
from rank_bm25 import BM25Okapi
from collections import defaultdict
import math, re, time
import numpy as np

def _tokenize(t: str) -> List[str]:
    return re.findall(r"\w+", (t or "").lower(), re.UNICODE)

class HybridRetriever:
    def __init__(self, vectorstore, embedder, top_k_dense: int = 40, top_k_bm25: int = 40, fuse_top_k: int = 60):
        self.vs = vectorstore
        self.embedder = embedder
        self.top_k_dense = top_k_dense
        self.top_k_bm25 = top_k_bm25
        self.fuse_top_k = fuse_top_k
        self._bm25 = None
        self._bm25_docs = {"ids": [], "texts": []}

        # Cache per risultati query recenti
        self._query_cache = {}
        self._cache_max_size = 100

        # Statistiche per normalizzazione dinamica
        self._dense_stats = {"min": float('inf'), "max": 0.0, "count": 0}
        self._bm25_stats = {"min": float('inf'), "max": 0.0, "count": 0}

    def build_bm25(self, texts: List[str], ids: List[str]):
        # Filtra vuoti per evitare division by zero
        texts_f = [t for t in texts if t and t.strip()]
        ids_f = [i for t, i in zip(texts, ids) if t and t.strip()]

        if not texts_f:
            self._bm25 = None
            self._bm25_docs = {"ids": [], "texts": []}
            print("[BM25] Nessun testo disponibile: BM25 disattivato (ok).")
            return

        tokenized = [_tokenize(t) for t in texts_f]
        self._bm25 = BM25Okapi(tokenized)
        self._bm25_docs = {"ids": ids_f, "texts": texts_f}
        print(f"[BM25] Indicizzati {len(texts_f)} chunk.")

    def _bm25_search(self, query: str, k: int) -> List[Dict]:
        if self._bm25 is None or not self._bm25_docs["texts"]:
            return []
        scores = self._bm25.get_scores(_tokenize(query))
        if not scores.size:
            return []
        top_idx = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
        return [{
            "id": self._bm25_docs["ids"][i],
            "text": self._bm25_docs["texts"][i],
            "metadata": {},
            "score_bm25": float(scores[i])
        } for i in top_idx]

    def search(self, query: str) -> List[Dict]:
        # Controlla cache
        cache_key = hash(query)
        if cache_key in self._query_cache:
            return self._query_cache[cache_key]

        start_time = time.time()

        # Calcola embedding query
        qv = self.embedder.encode_query(query)

        # Ricerca dense
        dense = self.vs.query_by_vector(qv, self.top_k_dense) or []

        # Ricerca BM25
        bm25 = self._bm25_search(query, self.top_k_bm25) or []

        # Fusione intelligente dei risultati
        fused_results = self._fuse_results(dense, bm25, query)

        # Aggiorna statistiche per normalizzazione futura
        self._update_stats(dense, bm25)

        # Salva in cache
        if len(self._query_cache) >= self._cache_max_size:
            # Rimuovi elemento più vecchio
            oldest_key = next(iter(self._query_cache))
            del self._query_cache[oldest_key]
        self._query_cache[cache_key] = fused_results

        return fused_results

    def _fuse_results(self, dense: List[Dict], bm25: List[Dict], query: str) -> List[Dict]:
        """Fusione intelligente dei risultati con normalizzazione adattiva."""
        by_id = defaultdict(lambda: {"score_dense": 0.0, "score_bm25": 0.0})

        # Inserisci risultati dense
        for d in dense:
            by_id[d["id"]].update(d)
            # Aggiorna statistiche dense
            score = d.get("score", 0.0)
            if score > 0:
                self._dense_stats["min"] = min(self._dense_stats["min"], score)
                self._dense_stats["max"] = max(self._dense_stats["max"], score)

        # Inserisci risultati BM25 con normalizzazione
        if bm25:
            bm25_scores = [x["score_bm25"] for x in bm25]
            if bm25_scores:
                bm25_max = max(bm25_scores)
                bm25_min = min(bm25_scores)

                for b in bm25:
                    bid = b["id"]
                    if bid not in by_id:
                        by_id[bid] = b

                    # Normalizzazione min-max per BM25
                    raw_score = b["score_bm25"]
                    if bm25_max > bm25_min:
                        normalized_score = (raw_score - bm25_min) / (bm25_max - bm25_min)
                    else:
                        normalized_score = 1.0 if raw_score > 0 else 0.0

                    by_id[bid]["score_bm25"] = normalized_score

                    # Aggiorna statistiche BM25
                    if raw_score > 0:
                        self._bm25_stats["min"] = min(self._bm25_stats["min"], normalized_score)
                        self._bm25_stats["max"] = max(self._bm25_stats["max"], normalized_score)

        # Calcola punteggio finale con pesi adattivi
        results = []
        for k_, v in by_id.items():
            dense_score = v.get("score_dense", 0.0)
            bm25_score = v.get("score_bm25", 0.0)

            # Pesi adattivi basati sulla disponibilità dei punteggi
            if dense_score > 0 and bm25_score > 0:
                # Entrambi disponibili: fusione bilanciata
                final_score = 0.6 * dense_score + 0.4 * bm25_score
            elif dense_score > 0:
                # Solo dense disponibile
                final_score = dense_score
            elif bm25_score > 0:
                # Solo BM25 disponibile
                final_score = bm25_score
            else:
                final_score = 0.0

            v["score"] = final_score
            results.append(v)

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:self.fuse_top_k]

    def _update_stats(self, dense: List[Dict], bm25: List[Dict]):
        """Aggiorna statistiche per normalizzazione futura."""
        # Aggiorna contatori
        self._dense_stats["count"] += len(dense)
        self._bm25_stats["count"] += len(bm25)

    def clear_cache(self):
        """Svuota la cache delle query."""
        self._query_cache.clear()

    def get_stats(self) -> Dict:
        """Restituisce statistiche del retriever."""
        return {
            "cache_size": len(self._query_cache),
            "dense_stats": self._dense_stats.copy(),
            "bm25_stats": self._bm25_stats.copy(),
            "bm25_docs": len(self._bm25_docs["ids"]) if self._bm25_docs else 0
        }
