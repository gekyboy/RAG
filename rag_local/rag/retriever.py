from typing import List, Dict
from rank_bm25 import BM25Okapi
from collections import defaultdict
import math, re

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
        qv = self.embedder.encode_query(query)
        dense = self.vs.query_by_vector(qv, self.top_k_dense) or []
        bm25 = self._bm25_search(query, self.top_k_bm25) or []

        by_id = defaultdict(lambda: {"score_dense":0.0, "score_bm25":0.0})
        for d in dense:
            by_id[d["id"]].update(d)
        if bm25:
            smax = max([x["score_bm25"] for x in bm25]) or 1.0
            for b in bm25:
                bid = b["id"]
                if bid not in by_id: by_id[bid] = b
                by_id[bid]["score_bm25"] = b["score_bm25"] / smax

        results = []
        for k_, v in by_id.items():
            score = 0.6 * v.get("score_dense", 0.0) + 0.4 * v.get("score_bm25", 0.0)
            v["score"] = score
            results.append(v)
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:self.fuse_top_k]
