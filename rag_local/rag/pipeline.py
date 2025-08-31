# rag/pipeline.py
from typing import Dict, List
import json
import os
import re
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
        self.vs = VectorStore(cfg.paths["persist_dir"])
        self.retriever = HybridRetriever(
            self.vs,
            self.embedder,
            cfg.retrieval["top_k_dense"],
            cfg.retrieval["top_k_bm25"],
            cfg.retrieval["fuse_top_k"],
            fusion_weights=cfg.retrieval.get("fusion_weights"),
            mmr=cfg.retrieval.get("mmr"),
            score_fusion_mode=cfg.retrieval.get("score_fusion_mode", "weighted"),
        )
        self.reranker = Reranker(cfg.reranker, cfg.ollama)
        self.generator = LLMGenerator(cfg.generator, cfg.ollama)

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
                self.cfg.ingest["chunk_size"],
                self.cfg.ingest["chunk_overlap"],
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
        JACCARD_T = 0.85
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
    def answer(self, question: str) -> Dict:
        cand = self.retriever.search(question)
        reranked = self.reranker.rerank(question, cand, top_k=self.cfg.reranker["top_k"])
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
        return {"answer": answer, "contexts": selected}

    def answer_stream(self, question: str, chat_history=None):
        cand = self.retriever.search(question)
        reranked = self.reranker.rerank(question, cand, top_k=self.cfg.reranker["top_k"])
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
        return self.generator.generate_stream(question, selected, chat_history=chat_history or [])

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
