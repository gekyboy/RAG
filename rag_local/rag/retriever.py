from typing import List, Dict, Optional, Any
from rank_bm25 import BM25Okapi
from collections import defaultdict
import math, re, time
import numpy as np

def _tokenize(t: str) -> List[str]:
    return re.findall(r"\w+", (t or "").lower(), re.UNICODE)

class HybridRetriever:
    def __init__(
        self,
        vectorstore,
        embedder,
        top_k_dense: int = 40,
        top_k_bm25: int = 40,
        fuse_top_k: int = 60,
        fusion_weights: Optional[Dict[str, float]] = None,
        mmr: Optional[Dict[str, Any]] = None,
        score_fusion_mode: str = "weighted",
        rrf: Optional[Dict[str, Any]] = None,
    ):
        self.vs = vectorstore
        self.embedder = embedder
        self.top_k_dense = top_k_dense
        self.top_k_bm25 = top_k_bm25
        self.fuse_top_k = fuse_top_k
        self._bm25 = None
        self._bm25_docs = {"ids": [], "texts": []}
        # RRF settings
        rrf = rrf or {}
        self._use_rrf = bool(rrf.get("use_rrf", False))
        try:
            self._rrf_k = int(rrf.get("k", 60))
        except Exception:
            self._rrf_k = 60

        # Configurable fusion weights and optional MMR
        self.fusion_weights = {"dense": 0.6, "bm25": 0.4}
        if fusion_weights:
            try:
                self.fusion_weights.update({k: float(v) for k, v in fusion_weights.items() if k in ("dense", "bm25")})
            except Exception:
                pass
        mmr = mmr or {}
        self._mmr_enabled = bool(mmr.get("enabled", False))
        self._mmr_lambda = float(mmr.get("lambda", 0.7))
        self._mmr_k = int(mmr.get("k", fuse_top_k))

        # Modalità di fusione dei punteggi
        mode = (score_fusion_mode or "weighted").lower()
        if mode not in ("weighted", "sum_norm", "zscore"):
            mode = "weighted"
        self._fusion_mode = mode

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

        # Fusione risultati (RRF se abilitato, altrimenti modalità classiche)
        if self._use_rrf:
            fused_results = self._rrf_fuse(dense, bm25, self._rrf_k, self.fuse_top_k, query)
        else:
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
        """Fusione risultati con modalità: 'weighted' | 'sum_norm' | 'zscore' + MMR opzionale."""
        by_id: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"score_dense": 0.0, "score_bm25_raw": 0.0})

        # Inserisci risultati dense
        for d in dense:
            by_id[d["id"]].update(d)
            # Aggiorna statistiche dense (grezze)
            s = d.get("score_dense", 0.0)
            if s > 0:
                self._dense_stats["min"] = min(self._dense_stats["min"], s)
                self._dense_stats["max"] = max(self._dense_stats["max"], s)

        # Inserisci risultati BM25 (mantieni raw; normalizza a seconda della modalità)
        bm25_raw_scores = []
        for b in bm25 or []:
            bid = b["id"]
            # Mantieni i campi principali
            if bid not in by_id:
                by_id[bid].update(b)
            # Registra lo score raw BM25
            raw = float(b.get("score_bm25", 0.0))
            by_id[bid]["score_bm25_raw"] = raw
            bm25_raw_scores.append(raw)

        # Prepara vettori per normalizzazione
        dense_vals = [v.get("score_dense", 0.0) for v in by_id.values() if v.get("score_dense", 0.0) is not None]
        bm25_vals = [v.get("score_bm25_raw", 0.0) for v in by_id.values() if v.get("score_bm25_raw", 0.0) is not None]

        def _minmax(vals):
            if not vals:
                return (0.0, 1.0)
            return (min(vals), max(vals))

        def _norm_minmax(x, vmin, vmax):
            if vmax > vmin:
                return (x - vmin) / (vmax - vmin)
            return 1.0 if x > 0 else 0.0

        def _zscore_params(vals):
            if not vals:
                return (0.0, 1.0)
            arr = np.array(vals, dtype=float)
            mu = float(np.mean(arr))
            sigma = float(np.std(arr))
            if sigma <= 1e-9:
                sigma = 1.0
            return (mu, sigma)

        mode = self._fusion_mode

        # Parametri normalizzazione
        dmin, dmax = _minmax(dense_vals)
        bmin, bmax = _minmax(bm25_vals)
        dmu, dsig = _zscore_params(dense_vals)
        bmu, bsig = _zscore_params(bm25_vals)

        results = []
        # Calcola punteggi finali secondo modalità
        tmp_linear_scores = []  # per zscore -> minmax finale
        for k_, v in by_id.items():
            d = float(v.get("score_dense", 0.0) or 0.0)
            b_raw = float(v.get("score_bm25_raw", 0.0) or 0.0)

            if mode == "weighted":
                # Dense già in [0,1]; BM25 min-max su segnali BM25
                b = _norm_minmax(b_raw, bmin, bmax) if bm25_vals else 0.0
                w_d = float(self.fusion_weights.get("dense", 0.6))
                w_b = float(self.fusion_weights.get("bm25", 0.4))
                if (w_d + w_b) <= 0:
                    w_d, w_b = 0.5, 0.5
                s = (w_d * d) + (w_b * b) if (d > 0 and b > 0) else (d if d > 0 else b)
                v["score_bm25"] = b

            elif mode == "sum_norm":
                # Min-max per entrambe i segnali poi somma (pesi uguali)
                d_n = _norm_minmax(d, dmin, dmax) if dense_vals else 0.0
                b_n = _norm_minmax(b_raw, bmin, bmax) if bm25_vals else 0.0
                s = 0.5 * d_n + 0.5 * b_n if (d_n > 0 and b_n > 0) else (d_n if d_n > 0 else b_n)
                v["score_bm25"] = b_n
                v["score_dense_norm"] = d_n

            elif mode == "zscore":
                # Z-score per ciascun segnale (media 0, std 1) e somma
                d_z = (d - dmu) / dsig if dense_vals else 0.0
                b_z = (b_raw - bmu) / bsig if bm25_vals else 0.0
                s = d_z + b_z if (d_z != 0.0 or b_z != 0.0) else 0.0
                v["score_dense_z"] = d_z
                v["score_bm25_z"] = b_z
                tmp_linear_scores.append(s)

            else:
                # Fallback sicuro
                s = d if d > 0 else (_norm_minmax(b_raw, bmin, bmax) if bm25_vals else 0.0)

            v["score_linear"] = s
            results.append(v)

        # Se zscore, rimappa i punteggi lineari a [0,1] per coerenza con soglie downstream
        if mode == "zscore":
            vals = [r.get("score_linear", 0.0) for r in results]
            vmin, vmax = _minmax(vals)
            for r in results:
                r["score"] = _norm_minmax(r.get("score_linear", 0.0), vmin, vmax)
        else:
            for r in results:
                r["score"] = r.get("score_linear", 0.0)

        # Ordina e applica MMR
        results.sort(key=lambda x: x.get("score", 0.0), reverse=True)
        top = results[: self.fuse_top_k]
        if self._mmr_enabled and len(top) > 1:
            top = self._mmr_diversify(query, top, self._mmr_k, self._mmr_lambda)
        return top

    def _rrf_fuse(self, dense: List[Dict], bm25: List[Dict], k_param: int, top_k: int, query: str) -> List[Dict]:
        """
        Reciprocal Rank Fusion:
          score_rrf = Σ_i 1 / (k + rank_i)
        where rank_i starts from 1 within each list (dense, bm25).
        After fusion, apply optional MMR and return top_k.
        """
        if not dense and not bm25:
            return []

        # Build rank maps
        rank_dense: Dict[str, int] = {}
        rank_bm25: Dict[str, int] = {}
        for idx, d in enumerate(dense or [], start=1):
            rank_dense[d.get("id", f"d{idx}")] = idx
        for idx, b in enumerate(bm25 or [], start=1):
            rank_bm25[b.get("id", f"b{idx}")] = idx

        # Merge info by id
        by_id: Dict[str, Dict[str, Any]] = {}
        for d in dense or []:
            by_id.setdefault(d["id"], {}).update(d)
        for b in bm25 or []:
            by_id.setdefault(b["id"], {}).update(b)

        # Compute RRF score
        results: List[Dict] = []
        for doc_id, rec in by_id.items():
            r1 = rank_dense.get(doc_id)
            r2 = rank_bm25.get(doc_id)
            s = 0.0
            if r1 is not None:
                s += 1.0 / (k_param + r1)
            if r2 is not None:
                s += 1.0 / (k_param + r2)
            rec["score_rrf"] = s
            rec["score"] = s  # downstream gating expects 'score' in [0, +)
            results.append(rec)

        # Sort by RRF score desc and cut
        results.sort(key=lambda x: x.get("score_rrf", 0.0), reverse=True)
        top = results[: top_k]

        # Optional MMR for diversification
        if self._mmr_enabled and len(top) > 1:
            top = self._mmr_diversify(query, top, self._mmr_k, self._mmr_lambda)
        return top

    def _mmr_diversify(self, query: str, candidates: List[Dict], k: int, lambda_param: float) -> List[Dict]:
        """Diversificazione MMR semplice basata su similarità Jaccard dei token."""
        selected: List[Dict] = []
        selected_ids = set()
        remaining = candidates.copy()

        # Precompute token sets
        token_map = {c.get("id", ""): set(_tokenize(c.get("text", ""))) for c in remaining}

        # Normalizza punteggi di rilevanza a [0,1]
        scores = [c.get("score", 0.0) for c in remaining]
        s_max = max(scores) if scores else 1.0
        s_min = min(scores) if scores else 0.0

        def rel(c: Dict) -> float:
            s = c.get("score", 0.0)
            return (s - s_min) / (s_max - s_min) if s_max > s_min else s

        def sim(c1: Dict, c2: Dict) -> float:
            a = token_map.get(c1.get("id", ""), set())
            b = token_map.get(c2.get("id", ""), set())
            if not a or not b:
                return 0.0
            inter = len(a & b)
            uni = len(a | b)
            return (inter / uni) if uni > 0 else 0.0

        while remaining and len(selected) < k:
            best = None
            best_score = -1e9
            for c in remaining:
                redundancy = max((sim(c, s) for s in selected), default=0.0)
                mmr_score = (lambda_param * rel(c)) - ((1.0 - lambda_param) * redundancy)
                if mmr_score > best_score:
                    best_score = mmr_score
                    best = c
            selected.append(best)
            selected_ids.add(best.get("id"))
            remaining = [c for c in remaining if c.get("id") not in selected_ids]

        return selected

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
