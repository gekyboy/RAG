from __future__ import annotations

import pytest


def _stub_contexts():
    return [
        {
            "id": "c1",
            "text": "Alpha beta gamma. Un piccolo contenuto di esempio per il contesto.",
            "metadata": {"title": "Doc A", "page": 1, "doc_id": "docA"},
            "score": 0.9,
        },
        {
            "id": "c2",
            "text": "Delta epsilon zeta. Altro contenuto utile.",
            "metadata": {"title": "Doc B", "page": 2, "doc_id": "docB"},
            "score": 0.7,
        },
    ]


def test_answer_basic_returns_text_and_contexts(monkeypatch: pytest.MonkeyPatch):
    from rag_local.rag.config import load_config
    from rag_local.rag.pipeline import RAGPipeline

    cfg = load_config("fast")

    # Stub retriever to avoid depending on Chroma/embeddings
    def _fake_search(self, q: str):
        return _stub_contexts()

    monkeypatch.setattr("rag_local.rag.retriever.HybridRetriever.search", _fake_search, raising=True)

    # Stub reranker to be a no-op pass-through and set elapsed ms
    def _fake_rerank(self, q: str, cand, top_k=None):
        self._last_elapsed_ms = 5.0
        return cand[: (top_k or len(cand))]

    monkeypatch.setattr("rag_local.rag.reranker.Reranker.rerank", _fake_rerank, raising=True)

    # Stub generator to avoid hitting Ollama
    def _fake_generate(self, question, ctx, chat_history=None):
        assert ctx and len(ctx) >= 1
        return "risposta sintetica"

    monkeypatch.setattr("rag_local.rag.generator.LLMGenerator.generate", _fake_generate, raising=True)

    pipe = RAGPipeline(cfg)
    out = pipe.answer("Che cos'è alpha?")

    assert isinstance(out, dict)
    assert isinstance(out.get("answer"), str) and len(out["answer"]) > 0
    assert out.get("contexts") and isinstance(out["contexts"], list) and len(out["contexts"]) >= 1
