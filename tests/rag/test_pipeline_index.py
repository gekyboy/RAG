from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pytest


def _make_minimal_corpus(tmp_path: Path, n: int = 3) -> Path:
    corpus_path = tmp_path / "corpus.jsonl"
    rows = [
        {
            "id": f"t{i}",
            "text": f"Questo è un testo di prova numero {i}. Contenuto minimo per indicizzazione.",
            "metadata": {"doc_id": "docX", "page": i + 1, "title": f"Doc {i}"},
        }
        for i in range(n)
    ]
    with open(corpus_path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return corpus_path


@pytest.mark.parametrize("n", [3])
def test_index_minimal_corpus_no_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, n: int):
    from rag_local.rag.config import load_config
    from rag_local.rag.pipeline import RAGPipeline

    # Prepare temp dirs and corpus
    persist_dir = tmp_path / "vs"
    persist_dir.mkdir(parents=True, exist_ok=True)
    corpus_path = _make_minimal_corpus(tmp_path, n=n)

    # Load base config and override paths for an isolated temp index
    cfg = load_config("fast")
    cfg.paths = dict(cfg.paths)
    cfg.paths["persist_dir"] = str(persist_dir)
    cfg.paths["corpus_jsonl"] = str(corpus_path)
    cfg.index = dict(cfg.index)
    cfg.index["batch_size"] = 8  # smaller batch for tests

    # Stub out Ollama-dependent components: Embedder to return fake vectors
    def _fake_encode_docs(self, docs):
        # Chroma doesn't enforce a specific dim; use a stable size
        return np.random.rand(len(docs), 64).astype(np.float32)

    monkeypatch.setattr("rag_local.rag.embedder.Embedder.encode_docs", _fake_encode_docs, raising=True)

    # Build pipeline and index; should not raise
    pipe = RAGPipeline(cfg)
    pipe.index()

    # Basic sanity: BM25 built or at least vectorstore directory created
    assert os.path.isdir(cfg.paths["persist_dir"])
