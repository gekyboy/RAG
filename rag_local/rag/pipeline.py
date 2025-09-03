# rag/pipeline.py
from typing import Dict, List
import json
import os
import re
import time
from tqdm import tqdm
import numpy as np

from .pdf_ingest import build_corpus
from .embedder import Embedder
from .vectorstore import VectorStore
from .retriever import HybridRetriever
from .reranker import Reranker
from .generator import LLMGenerator


class RAGPipeline:
    def __init__(self, cfg):
        self.cfg = cfg
        # Componenti
        self.embedder = Embedder(cfg.embedding, cfg.ollama)
        collection_name = (getattr(self.cfg, "index", {}) or {}).get("collection_name", "docs")
        self.vs = VectorStore(cfg.paths["persist_dir"], collection_name=collection_name)
        self.retriever = HybridRetriever(
            self.vs,
            self.embedder,
            cfg.retrieval["top_k_dense"],
            cfg.retrieval["top_k_bm25"],
            cfg.retrieval["fuse_top_k"],
            fusion_weights=cfg.retrieval.get("fusion_weights"),
            mmr=cfg.retrieval.get("mmr"),
            score_fusion_mode=cfg.retrieval.get("score_fusion_mode", "weighted"),
            rrf=cfg.retrieval.get("rrf"),
        )
        self.reranker = Reranker(cfg.reranker, cfg.ollama)
        self.generator = LLMGenerator(cfg.generator, cfg.ollama)

        # Configurable thresholds and feature flags
        ctx_cfg = getattr(self.cfg, "context", {}) or {}
        try:
            self._dedup_jaccard_threshold = float(ctx_cfg.get("dedup_jaccard_threshold", 0.85))
        except Exception:
            self._dedup_jaccard_threshold = 0.85

        self._metrics_emit = bool(getattr(self.cfg, "metrics", {}).get("emit_timings", False))

        pc_cfg = (getattr(self.cfg, "ingest", {}) or {}).get("parent_child", {}) or {}
        self._pc_enabled = bool(pc_cfg.get("enabled", False))
        self._parent_cache = {}
        self._parent_cache_ttl_s = 600  # 10 minutes
        self._parent_cache_max = 512

    # -------- FASE 1: Indicizzazione --------
    def index(self):
        corpus_path = self.cfg.paths["corpus_jsonl"]
        if os.path.exists(corpus_path):
            corpus = [json.loads(l) for l in open(corpus_path, "r", encoding="utf-8")]
            print(f"[INDEX] Caricato corpus esistente: {len(corpus)} chunk")
        else:
            use_ocr = bool(self.cfg.ingest.get("ocr_scanned_pdfs", False))
            corpus = build_corpus(
                self.cfg.paths["pdf_dir"],
                corpus_path,
                self.cfg.ingest,
                use_ocr=use_ocr,
            )
            print(f"[INDEX] Corpus nuovo: {len(corpus)} chunk")

        if not corpus:
            raise RuntimeError(
                "Nessun testo indicizzato. Verifica:\n"
                f"- Percorso PDF: {self.cfg.paths['pdf_dir']} (esistono file .pdf?)\n"
                "- Se i PDF sono scannerizzati, abilita ingest.ocr_scanned_pdfs: true e installa Tesseract.\n"
            )

        ids = [r["id"] for r in corpus]
        texts = [r["text"] for r in corpus]
        metas = [r["metadata"] for r in corpus]

        # Batch più grande (usa concorrenza interna dell'Embedder)
        B = int(self.cfg.index.get("batch_size", 96))

        with tqdm(total=len(ids), desc="Indicizzazione", unit="chunk") as pbar:
            for i in range(0, len(ids), B):
                batch_ids = ids[i:i + B]
                batch_texts = texts[i:i + B]
                batch_metas = metas[i:i + B]

                # Embedding in parallelo (ThreadPoolExecutor dentro Embedder)
                embs = self.embedder.encode_docs(batch_texts)  # (B, d)

                # Scrivi su Chroma in blocco
                self.vs.add(batch_ids, batch_texts, batch_metas, embs)

                # Avanza la barra per batch
                pbar.update(len(batch_ids))

        # Costruisci BM25 (robusto a vuoti nella nostra implementazione)
        self.retriever.build_bm25(texts, ids)
        print("✓ Indicizzazione completata.")

        # Libera memoria non necessaria dopo l'indicizzazione
        import gc
        gc.collect()

    # -------- FASE 2: Query --------
    def _filter_and_select_contexts(self, candidates: List[Dict], threshold: float, dedup: bool, max_n) -> List[Dict]:
        """Pruning per soglia, deduplicazione Jaccard e cap massimo."""
        if not candidates:
            return []

        # Punteggio grezzo per gating: preferisci score_final -> score_rerank -> score/score_linear
        vals = []
        for c in candidates:
            s = c.get("score_final")
            if s is None:
                s = c.get("score_rerank")
            if s is None:
                s = c.get("score", c.get("score_linear", 0.0))
            try:
                s = float(s)
            except Exception:
                s = 0.0
            c["_gate_raw"] = s
            vals.append(s)

        vmin = min(vals) if vals else 0.0
        vmax = max(vals) if vals else 1.0

        def _minmax(x, a, b):
            if b > a:
                return (x - a) / (b - a)
            return 1.0 if x > 0 else 0.0

        # Normalizza a [0,1] e filtra per soglia
        filtered = []
        for c in candidates:
            g = _minmax(c.get("_gate_raw", 0.0), vmin, vmax)
            c["_gate_score"] = g
            if g >= threshold:
                filtered.append(c)

        if not dedup:
            return filtered[: (max_n or len(filtered))]

        # Deduplica per Jaccard su token
        def _tokens(t: str) -> set:
            return set(re.findall(r"\w+", (t or "").lower(), re.UNICODE))

        selected = []
        selected_sets = []
        JACCARD_T = float(getattr(self, "_dedup_jaccard_threshold", 0.85))
        for c in filtered:
            tset = _tokens(c.get("text", ""))
            if not tset:
                continue
            dup = False
            for sset in selected_sets:
                inter = len(tset & sset)
                uni = len(tset | sset)
                sim = (inter / uni) if uni > 0 else 0.0
                if sim >= JACCARD_T:
                    dup = True
                    break
            if not dup:
                selected.append(c)
                selected_sets.append(tset)
            if max_n and len(selected) >= max_n:
                break
        return selected

    def _expand_parent_children(self, candidates: List[Dict]) -> List[Dict]:
        groups = {}
        for c in candidates or []:
            m = c.get("metadata", {}) or {}
            doc_id = m.get("doc_id")
            parent_group = m.get("parent_group")
            if doc_id is None or parent_group is None:
                continue
            key = (str(doc_id), int(parent_group))
            if key not in groups:
                groups[key] = {"base": c}

        if not groups:
            return candidates

        out = []
        now = time.time()
        for key, val in groups.items():
            doc_id, parent_group = key
            cache_entry = self._parent_cache.get(key)
            items = None
            if cache_entry:
                ts, cached_items = cache_entry
                if (now - ts) <= self._parent_cache_ttl_s:
                    items = cached_items
            if items is None:
                try:
                    items = self.vs.fetch_parent_group(doc_id, parent_group, limit=512)
                except Exception:
                    items = None
                # cache
                self._parent_cache[key] = (now, items or [])
                if len(self._parent_cache) > self._parent_cache_max:
                    try:
                        oldest_key = min(self._parent_cache.items(), key=lambda kv: kv[1][0])[0]
                        del self._parent_cache[oldest_key]
                    except Exception:
                        pass

            parts = [it.get("text", "") for it in (items or [])]
            if not parts:
                parts = [val["base"].get("text", "")]
            parent_text = "\n".join(p for p in parts if p)

            base = val["base"]
            meta = dict(base.get("metadata", {}) or {})
            meta["is_parent"] = True
            meta["child_count"] = len(items or [])
            parent_rec = {
                "id": base.get("id"),
                "text": parent_text,
                "metadata": meta,
                "score": base.get("score", base.get("score_rerank", base.get("score_linear", 0.0))),
                "score_rerank": base.get("score_rerank"),
            }
            out.append(parent_rec)
        return out or candidates

    def answer(self, question: str) -> Dict:
        t0 = time.time()
        cand = self.retriever.search(question)
        t_retrieval_ms = (time.time() - t0) * 1000.0
        reranked = self.reranker.rerank(question, cand, top_k=self.cfg.reranker["top_k"])
        if getattr(self, "_pc_enabled", False):
            try:
                reranked = self._expand_parent_children(reranked)
            except Exception:
                pass
        t_rerank_ms = getattr(self.reranker, "_last_elapsed_ms", 0.0)
        ctx_cfg = getattr(self.cfg, "context", {}) or {}
        thr = float(ctx_cfg.get("min_relevance_threshold", 0.0))
        dedup = bool(ctx_cfg.get("deduplicate", True))
        max_ctx = ctx_cfg.get("max_contexts")
        if max_ctx is None:
            try:
                max_ctx = int(self.cfg.reranker.get("top_k", self.cfg.retrieval.get("fuse_top_k", len(reranked))))
            except Exception:
                max_ctx = len(reranked)
        selected = self._filter_and_select_contexts(reranked, thr, dedup, max_ctx)
        answer = self.generator.generate(question, selected)
        result = {"answer": answer, "contexts": selected}
        if getattr(self, "_metrics_emit", False):
            timings = {
                "retrieval_ms": t_retrieval_ms,
                "rerank_ms": t_rerank_ms,
            }
            gen_t = getattr(self.generator, "_last_timings", None)
            if isinstance(gen_t, dict) and gen_t:
                try:
                    timings.update(gen_t)
                except Exception:
                    pass
            result["timings"] = timings
            gen_c = getattr(self.generator, "_last_counters", None)
            if isinstance(gen_c, dict) and gen_c:
                result["counters"] = gen_c
        return result

    def answer_stream(self, question: str, chat_history=None):
        t0 = time.time()
        cand = self.retriever.search(question)
        t_retrieval_ms = (time.time() - t0) * 1000.0
        reranked = self.reranker.rerank(question, cand, top_k=self.cfg.reranker["top_k"])
        if getattr(self, "_pc_enabled", False):
            try:
                reranked = self._expand_parent_children(reranked)
            except Exception:
                pass
        t_rerank_ms = getattr(self.reranker, "_last_elapsed_ms", 0.0)
        ctx_cfg = getattr(self.cfg, "context", {}) or {}
        thr = float(ctx_cfg.get("min_relevance_threshold", 0.0))
        dedup = bool(ctx_cfg.get("deduplicate", True))
        max_ctx = ctx_cfg.get("max_contexts")
        if max_ctx is None:
            try:
                max_ctx = int(self.cfg.reranker.get("top_k", self.cfg.retrieval.get("fuse_top_k", len(reranked))))
            except Exception:
                max_ctx = len(reranked)
        selected = self._filter_and_select_contexts(reranked, thr, dedup, max_ctx)

        base_gen = self.generator.generate_stream(question, selected, chat_history=chat_history or [])

        if not getattr(self, "_metrics_emit", False):
            return base_gen

        def _wrapped():
            for chunk in base_gen:
                yield chunk
            # After stream finishes, consolidate timings/counters on pipeline for optional consumers
            try:
                gen_t = getattr(self.generator, "_last_timings", None)
                gen_c = getattr(self.generator, "_last_counters", None)
                self._last_timings = {"retrieval_ms": t_retrieval_ms, "rerank_ms": t_rerank_ms}
                if isinstance(gen_t, dict) and gen_t:
                    self._last_timings.update(gen_t)
                self._last_counters = gen_c if isinstance(gen_c, dict) else None
            except Exception:
                pass
        return _wrapped()

    # -------- Gestione memoria --------
    def clear_caches(self):
        """Svuota tutte le cache per liberare memoria."""
        if hasattr(self.embedder, 'clear_cache'):
            self.embedder.clear_cache()
        if hasattr(self.retriever, 'clear_cache'):
            self.retriever.clear_cache()
        if hasattr(self.reranker, 'clear_cache'):
            self.reranker.clear_cache()
        if hasattr(self.generator, 'clear_cache'):
            self.generator.clear_cache()
        print("✓ Cache svuotate.")

    def get_memory_stats(self) -> Dict:
        """Restituisce statistiche sull'uso della memoria."""
        stats = {
            "embedder_cache": self.embedder.get_cache_stats() if hasattr(self.embedder, 'get_cache_stats') else None,
            "retriever_cache": self.retriever.get_stats() if hasattr(self.retriever, 'get_stats') else None,
            "reranker_cache": self.reranker.get_cache_stats() if hasattr(self.reranker, 'get_cache_stats') else None,
            "generator_cache": self.generator.get_cache_stats() if hasattr(self.generator, 'get_cache_stats') else None,
        }
        return stats

    def optimize_memory(self):
        """Ottimizzazioni di memoria aggressive."""
        # Svuota cache
        self.clear_caches()

        # Forza garbage collection
        import gc
        gc.collect()

        # Ottimizza numpy se disponibile
        try:
            import numpy as np
            # Forza pulizia array numpy inutilizzati
            np._cleanup()
        except:
            pass

        print("✓ Memoria ottimizzata.")
