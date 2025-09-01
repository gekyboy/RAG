from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from .config import get_settings
from .sse import event_source_response_from_fixture

# RAG imports (namespace package, no __init__ at top-level needed on Py3.8+)
from rag_local.rag.config import load_config  # type: ignore
from rag_local.rag.pipeline import RAGPipeline  # type: ignore

router = APIRouter()

settings = get_settings()
API_BASE = settings.api_base

# ---------- Models ----------


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: Optional[List[ChatMessage]] = None
    profile: Optional[str] = "FAST"  # FAST | QUALITY
    scenario: Optional[str] = None  # mock scenario override


# ---------- Helpers ----------


def _fixture_path(name: str) -> Path:
    base = Path(__file__).resolve().parent / "fixtures"
    return base / f"{name}.ndjson"


def _profile_to_alias(profile: Optional[str]) -> str:
    p = (profile or "FAST").strip().lower()
    if p in ("fast", "f", "quick"):
        return "fast"
    if p in ("quality", "q", "best"):
        return "quality"
    return "fast"


def _serialize_sources(selected: List[Dict[str, Any]], limit: int = 5) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for c in (selected or [])[:limit]:
        m = c.get("metadata", {}) or {}
        out.append(
            {
                "id": c.get("id"),
                "score": c.get("score") or c.get("score_rerank") or c.get("score_linear"),
                "text": c.get("text", ""),
                "metadata": {
                    "title": m.get("title") or m.get("source") or m.get("file"),
                    "page": m.get("page"),
                    "doc_id": m.get("doc_id"),
                    "source": m.get("source"),
                    "file": m.get("file"),
                    "is_parent": m.get("is_parent", False),
                    "child_count": m.get("child_count"),
                },
            }
        )
    return out


async def _sse_from_pipeline(req: ChatRequest) -> AsyncGenerator[Dict[str, Any], None]:
    # Build config/pipeline by profile
    cfg_alias = _profile_to_alias(req.profile)
    cfg = load_config(cfg_alias)
    pipe = RAGPipeline(cfg)

    q = req.message
    history = [{"role": h.role, "content": h.content} for h in (req.history or [])]

    # Reproduce selection exactly like pipeline.answer_stream
    cand = pipe.retriever.search(q)
    reranked = pipe.reranker.rerank(q, cand, top_k=cfg.reranker["top_k"])
    if getattr(pipe, "_pc_enabled", False):
        try:
            reranked = pipe._expand_parent_children(reranked)  # type: ignore[attr-defined]
        except Exception:
            pass
    ctx_cfg = getattr(cfg, "context", {}) or {}
    thr = float(ctx_cfg.get("min_relevance_threshold", 0.0))
    dedup = bool(ctx_cfg.get("deduplicate", True))
    max_ctx = ctx_cfg.get("max_contexts")
    if max_ctx is None:
        try:
            max_ctx = int(cfg.reranker.get("top_k", cfg.retrieval.get("fuse_top_k", len(reranked))))
        except Exception:
            max_ctx = len(reranked)
    selected = pipe._filter_and_select_contexts(reranked, thr, dedup, max_ctx)  # type: ignore[attr-defined]

    # Emit sources event early (TTFT target: first event <= 2s by design)
    sources_payload = json.dumps({"sources": _serialize_sources(selected)})
    yield {"event": "sources", "data": sources_payload}

    # Stream tokens
    acc: List[str] = []
    try:
        for chunk in pipe.generator.generate_stream(q, selected, chat_history=history):
            if not chunk:
                # Small sleep to yield control
                await asyncio.sleep(0)
                continue
            acc.append(chunk)
            yield {"event": "token", "data": json.dumps({"text": chunk})}
    except Exception as e:
        # Surface error to client
        yield {"event": "error", "data": json.dumps({"message": str(e)})}
        yield {"event": "done", "data": json.dumps({"ok": False})}
        return

    final_text = "".join(acc)
    yield {"event": "final", "data": json.dumps({"text": final_text})}
    yield {"event": "done", "data": json.dumps({"ok": True})}


# ---------- Routes ----------


@router.post(f"{API_BASE}/chat/stream")
async def chat_stream(body: ChatRequest, request: Request) -> EventSourceResponse:
    """
    SSE chat endpoint.
    Emits events: sources, token, final, done, error.
    Mock mode is enabled when DEV_MODE_MOCKS=1 (config).
    """
    if settings.dev_mode_mocks:
        scenario = (body.scenario or "").strip().lower()
        if scenario not in ("ok", "with_sources", "controlled_error"):
            # default mock
            scenario = "ok"
        fp = _fixture_path(scenario)
        return event_source_response_from_fixture(fp, ping_interval=None)

    # Real pipeline streaming
    async def gen() -> AsyncGenerator[Dict[str, Any], None]:
        # Forward events from pipeline; respect disconnects
        try:
            async for ev in _sse_from_pipeline(body):
                # Client disconnected?
                if await request.is_disconnected():
                    break
                yield ev
        except asyncio.CancelledError:
            # Client terminated connection
            return

    return EventSourceResponse(gen(), ping=None)
