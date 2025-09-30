from dataclasses import dataclass, field
from typing import Any, Dict
import yaml, os
from pathlib import Path

@dataclass
class AppConfig:
    paths: Dict[str, str]
    ingest: Dict[str, Any]
    embedding: Dict[str, Any]
    retrieval: Dict[str, Any]
    reranker: Dict[str, Any]
    generator: Dict[str, Any]
    logging: Dict[str, Any]
    # Nuove sezioni supportate
    ollama: Dict[str, Any] = field(default_factory=dict)
    index: Dict[str, Any] = field(default_factory=dict)
    context: Dict[str, Any] = field(default_factory=dict)
    metrics: Dict[str, Any] = field(default_factory=dict)
    # Sezioni per smart chunking e metadata
    splitter: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    # Qualsiasi altra chiave non prevista finisce qui
    extras: Dict[str, Any] = field(default_factory=dict)

def load_config(path: str = "fast") -> AppConfig:
    """
    Carica una configurazione YAML indipendentemente dalla current working directory.
    Supporta alias:
      - "fast"     -> rag_local/config.fast.yaml
      - "quality"  -> rag_local/config.quality.yaml
      - "default"  -> rag_local/config.fast.yaml
    Accetta anche path relativi/assoluti (es: "config.fast.yaml", "rag_local/config.fast.yaml").
    """
    def _alias_to_filename(s: str) -> str:
        if s is None or str(s).strip() == "" or str(s).lower() in ("default",):
            return "config.fast.yaml"
        sl = str(s).lower()
        if sl == "fast":
            return "config.fast.yaml"
        if sl == "quality":
            return "config.quality.yaml"
        if sl == "quality.custom":
            return "config.quality.custom.yaml"
        if sl == "fast.plus":
            return "config.fast.plus.yaml"
        return str(s)

    path_str = _alias_to_filename(path)
    p = Path(path_str)

    chosen: Path | None = None
    candidates = []

    if p.is_absolute():
        candidates = [p]
    else:
        base_rag = Path(__file__).resolve().parent.parent  # .../rag_local
        candidates = [
            Path.cwd() / p,           # relativo alla CWD
            base_rag / p,             # relativo a rag_local/
            base_rag.parent / p,      # relativo alla root del repo
        ]
        # Se è un semplice filename, prova anche direttamente in rag_local
        if p.name == str(p):
            candidates.append(base_rag / p.name)

    for c in candidates:
        if c.exists():
            chosen = c
            break

    if chosen is None:
        raise FileNotFoundError(
            f"Config non trovata: {path} | Tentativi: " + " | ".join(str(c) for c in candidates)
        )

    with open(chosen, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    # chiavi "note" con default vuoti se mancanti
    known_keys = [
        "paths", "ingest", "embedding", "retrieval",
        "reranker", "generator", "logging", "ollama", "index", "context", "metrics",
        "splitter", "metadata"
    ]
    cfg = {k: data.get(k, {}) for k in known_keys}
    extras = {k: v for k, v in data.items() if k not in known_keys}

    # Defaults e normalizzazione per nuove chiavi (backward compatible)
    # retrieval
    retrieval = cfg.get("retrieval") or {}
    retrieval.setdefault("score_fusion_mode", "weighted")
    # RRF config (feature flag, disabled by default)
    rrf = retrieval.get("rrf")
    if not isinstance(rrf, dict):
        rrf = {}
    rrf["use_rrf"] = bool(rrf.get("use_rrf", False))
    try:
        rrf["k"] = int(rrf.get("k", 60))
    except Exception:
        rrf["k"] = 60
    retrieval["rrf"] = rrf
    # reranker.mix_with_retrieval
    reranker = cfg.get("reranker") or {}
    mix = reranker.get("mix_with_retrieval")
    if not isinstance(mix, dict):
        mix = {}
    mix.setdefault("enabled", False)
    try:
        mix["alpha"] = float(mix.get("alpha", 0.5))
    except Exception:
        mix["alpha"] = 0.5
    reranker["mix_with_retrieval"] = mix
    # Final sort only (feature flag)
    reranker["final_sort_only"] = bool(reranker.get("final_sort_only", False))
    cfg["reranker"] = reranker
    # generator.citation_style
    generator = cfg.get("generator") or {}
    generator.setdefault("citation_style", "title_page")
    cfg["generator"] = generator
    # context
    context = cfg.get("context") or {}
    # threshold in [0,1]
    try:
        thr = float(context.get("min_relevance_threshold", 0.0))
        context["min_relevance_threshold"] = max(0.0, min(1.0, thr))
    except Exception:
        context["min_relevance_threshold"] = 0.0
    # boolean deduplicate
    context["deduplicate"] = bool(context.get("deduplicate", True))
    # Jaccard dedup threshold [0,1]
    try:
        jt = float(context.get("dedup_jaccard_threshold", 0.85))
        context["dedup_jaccard_threshold"] = max(0.0, min(1.0, jt))
    except Exception:
        context["dedup_jaccard_threshold"] = 0.85
    # max_contexts opzionale (None -> fallback in pipeline)
    if "max_contexts" in context:
        try:
            context["max_contexts"] = int(context["max_contexts"])
        except Exception:
            context["max_contexts"] = None
    else:
        context["max_contexts"] = None
    cfg["context"] = context
    cfg["retrieval"] = retrieval

    # ingest: parent_child feature flag
    ingest = cfg.get("ingest") or {}
    pc = ingest.get("parent_child")
    if not isinstance(pc, dict):
        pc = {}
    pc["enabled"] = bool(pc.get("enabled", False))
    ingest["parent_child"] = pc
    cfg["ingest"] = ingest

    # metrics: emit_timings flag
    metrics = cfg.get("metrics") or {}
    metrics["emit_timings"] = bool(metrics.get("emit_timings", False))
    cfg["metrics"] = metrics

    # --- Normalize important paths relative to repository root (CWD-agnostic) ---
    base_rag = Path(__file__).resolve().parent.parent  # .../rag_local
    repo_root = base_rag.parent

    def _resolve_path(s: str) -> str:
        p = Path(s)
        return str((repo_root / p).resolve()) if not p.is_absolute() else str(p)

    # Normalize core paths used by ingest/vector store
    paths_dict = cfg.get("paths") or {}
    for k in ("pdf_dir", "persist_dir", "corpus_jsonl"):
        v = paths_dict.get(k)
        if isinstance(v, str) and v:
            paths_dict[k] = _resolve_path(v)
    cfg["paths"] = paths_dict

    # Normalize reranker local model path if provided
    rer_conf = cfg.get("reranker") or {}
    lmp = rer_conf.get("local_model_path")
    if isinstance(lmp, str) and lmp:
        rer_conf["local_model_path"] = _resolve_path(lmp)
    cfg["reranker"] = rer_conf

    return AppConfig(
        paths=cfg["paths"],
        ingest=cfg["ingest"],
        embedding=cfg["embedding"],
        retrieval=cfg["retrieval"],
        reranker=cfg["reranker"],
        generator=cfg["generator"],
        logging=cfg["logging"],
        ollama=cfg.get("ollama", {}),
        index=cfg.get("index", {}),
        context=cfg.get("context", {}),
        metrics=cfg.get("metrics", {}),
        splitter=cfg.get("splitter", {}),
        metadata=cfg.get("metadata", {}),
        extras=extras,
    )
