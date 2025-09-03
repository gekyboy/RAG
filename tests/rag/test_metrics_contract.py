from __future__ import annotations

import pytest


def _stub_contexts():
    return [
        {
            "id": "c1",
            "text": "Contenuto rilevante alpha.",
            "metadata": {"title": "Doc A", "page": 1, "doc_id": "docA"},
            "score": 0.9,
        },
        {
            "id": "c2",
            "text": "Contenuto rilevante beta.",
            "metadata": {"title": "Doc B", "page": 2, "doc_id": "docB"},
            "score": 0.7,
        },
    ]


def test_metrics_contract_when_emit_timings_true(monkeypatch: pytest.MonkeyPatch):
    """
    Contract: when cfg.metrics.emit_timings is true, pipeline.answer() should include:
      result["timings"]["retrieval_ms"] and result["timings"]["rerank_ms"] (>= 0).
    TTFT is handled in streaming path and will be instrumented later, so not required here.
    """
    from rag_local.rag.config import load_config
    from rag_local.rag.pipeline import RAGPipeline

    cfg = load_config("fast")
    cfg.metrics = dict(cfg.metrics)
    cfg.metrics["emit_timings"] = True

    # Avoid external dependencies
    monkeypatch.setattr("rag_local.rag.retriever.HybridRetriever.search", lambda self, q: _stub_contexts(), raising=True)

    def _fake_rerank(self, q: str, cand, top_k=None):
        # emulate some elapsed ms captured by pipeline from reranker._last_elapsed_ms
        self._last_elapsed_ms = 4.2
        return cand[: (top_k or len(cand))]

    monkeypatch.setattr("rag_local.rag.reranker.Reranker.rerank", _fake_rerank, raising=True)
    monkeypatch.setattr("rag_local.rag.generator.LLMGenerator.generate", lambda self, question, ctx, chat_history=None: "risposta sintetica", raising=True)

    pipe = RAGPipeline(cfg)
    out = pipe.answer("Domanda di prova?")

    assert isinstance(out, dict)
    assert "timings" in out and isinstance(out["timings"], dict)
    t = out["timings"]
    assert "retrieval_ms" in t and isinstance(t["retrieval_ms"], (int, float)) and t["retrieval_ms"] >= 0
    assert "rerank_ms" in t and isinstance(t["rerank_ms"], (int, float)) and t["rerank_ms"] >= 0
