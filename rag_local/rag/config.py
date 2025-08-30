from dataclasses import dataclass, field
from typing import Any, Dict
import yaml, os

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
    # Qualsiasi altra chiave non prevista finisce qui
    extras: Dict[str, Any] = field(default_factory=dict)

def load_config(path: str = "config.yaml") -> AppConfig:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Config non trovata: {path}")
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    # chiavi “note” con default vuoti se mancanti
    known_keys = [
        "paths", "ingest", "embedding", "retrieval",
        "reranker", "generator", "logging", "ollama", "index"
    ]
    cfg = {k: data.get(k, {}) for k in known_keys}
    extras = {k: v for k, v in data.items() if k not in known_keys}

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
        extras=extras,
    )
