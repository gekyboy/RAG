#!/usr/bin/env python3
"""
Debug script: runs one end-to-end query and logs detailed step outputs and exceptions
to benchmark/results/debug_log.txt so we can diagnose runtime errors.
"""

import json
import traceback
from pathlib import Path
import time

import sys
sys.path.append(str(Path(__file__).parent.parent.parent / "rag_local"))

from rag.config import load_config
from rag.pipeline import RAGPipeline

LOG_PATH = Path(__file__).parent.parent / "results" / "debug_log.txt"

def log(msg: str):
    LOG_PATH.parent.mkdir(exist_ok=True, parents=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(msg.rstrip() + "\n")

def main():
    # Fresh log
    if LOG_PATH.exists():
        LOG_PATH.unlink()

    try:
        cfg_path = Path(__file__).parent.parent.parent / "rag_local" / "config.quality.yaml"
        log(f"[INFO] Loading config: {cfg_path}")
        cfg = load_config(str(cfg_path))
        # Force fast debug: disable reranker and reduce candidates to speed up
        try:
            cfg.reranker["backend"] = "off"
            cfg.retrieval["fuse_top_k"] = min(int(cfg.retrieval.get("fuse_top_k", 10)), 5)
        except Exception:
            pass

        log("[INFO] Initializing pipeline...")
        pipe = RAGPipeline(cfg)

        # Ensure corpus/index exists
        corpus_path = Path(cfg.paths["corpus_jsonl"])
        if not corpus_path.exists():
            log("[INFO] Corpus not found, running index() ... this may take time")
            t0 = time.time()
            try:
                pipe.index()
                log(f"[OK] index() completed in {time.time()-t0:.1f}s")
            except Exception as e:
                log("[ERR] index() failed")
                log(traceback.format_exc())
                return

        # Load a single question (first one)
        test_file = Path(__file__).parent.parent / "test_data" / "test_questions.json"
        q = None
        if test_file.exists():
            data = json.loads(test_file.read_text(encoding="utf-8"))
            q = data["questions"][0]["question"]
        else:
            q = "Quali sono i colori utilizzati per la raccolta differenziata dei rifiuti in azienda secondo le istruzioni IL-06_01?"

        log(f"[INFO] Using question: {q[:120]}")

        # Step 0: direct VS/Embedding smoke test
        try:
            log("[DBG] encoding test query via embedder.encode_query")
            t0 = time.time()
            qv = pipe.embedder.encode_query("prova query diagnostica")
            log(f"[OK] encode_query -> dim={len(qv)} in {time.time()-t0:.3f}s")
            log("[DBG] querying vectorstore directly (top_k=3)")
            t1 = time.time()
            vs_hits = pipe.vs.query_by_vector(qv, 3)
            log(f"[OK] vectorstore.query_by_vector -> {len(vs_hits)} hits in {time.time()-t1:.3f}s")
        except Exception as e:
            log("[ERR] direct VS/Embedding smoke test failed")
            log(traceback.format_exc())
            return

        # Step 1: retriever
        try:
            log("[DBG] starting retriever.search")
            t0 = time.time()
            cand = pipe.retriever.search(q)
            log(f"[OK] retriever.search -> {len(cand)} candidates in {time.time()-t0:.3f}s")
            if cand:
                sample = {k: cand[0].get(k) for k in ["id", "score", "score_dense", "score_bm25"]}
                log(f"[DBG] candidate[0] keys: {list(cand[0].keys())}")
                log(f"[DBG] candidate[0] scores: {sample}")
        except Exception as e:
            log("[ERR] retriever.search failed")
            log(traceback.format_exc())
            return

        # Step 2: reranker
        try:
            t0 = time.time()
            reranked = pipe.reranker.rerank(q, cand, top_k=cfg.reranker.get("top_k", 10))
            log(f"[OK] reranker.rerank -> {len(reranked)} results in {time.time()-t0:.3f}s")
            if reranked:
                log(f"[DBG] top rerank score: {reranked[0].get('score_rerank')}")
        except Exception as e:
            log("[ERR] reranker.rerank failed")
            log(traceback.format_exc())
            return

        # Step 3: generator
        try:
            t0 = time.time()
            answer = pipe.generator.generate(q, reranked)
            log(f"[OK] generator.generate -> answer len={len(answer)} in {time.time()-t0:.3f}s")
            log("[ANS] " + answer[:500].replace("\n", " ") + ("..." if len(answer) > 500 else ""))
        except Exception as e:
            log("[ERR] generator.generate failed")
            log(traceback.format_exc())
            return

        log("[DONE] Debug run completed successfully.")

    except Exception as e:
        log("[FATAL] Unhandled error")
        log(traceback.format_exc())

if __name__ == "__main__":
    main()
