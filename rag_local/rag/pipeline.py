# rag/pipeline.py
from typing import Dict
import json
import os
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
    def answer(self, question: str) -> Dict:
        cand = self.retriever.search(question)
        reranked = self.reranker.rerank(question, cand, top_k=self.cfg.reranker["top_k"])
        answer = self.generator.generate(question, reranked)
        return {"answer": answer, "contexts": reranked}

    def answer_stream(self, question: str, chat_history=None):
        cand = self.retriever.search(question)
        reranked = self.reranker.rerank(question, cand, top_k=self.cfg.reranker["top_k"])
        return self.generator.generate_stream(question, reranked, chat_history=chat_history or [])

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
