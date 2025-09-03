from __future__ import annotations

from typing import Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


VALID_PROFILES = {"fast_no_rerank", "quality_full", "fast_legacy", "quality_legacy"}


class BenchmarkConfig(BaseModel):
    profiles: List[str] = Field(default_factory=lambda: ["fast_no_rerank", "quality_full"])
    speed_runs: int = 3
    dataset_version: str = "v1"
    metrics: Dict[str, bool] = Field(
        default_factory=lambda: {
            "ttft": True,
            "tokens_sec": True,
            "ndcg": False,
            "recall": False,
            "rerank_p95": True,
            "gpu": True,
            "cpu_mem": True,
        }
    )

    @field_validator("profiles")
    @classmethod
    def validate_profiles(cls, v: List[str]) -> List[str]:
        bad = [p for p in v if p not in VALID_PROFILES]
        if bad:
            raise ValueError(f"Invalid profiles: {bad}. Allowed: {sorted(VALID_PROFILES)}")
        return v

    @field_validator("speed_runs")
    @classmethod
    def validate_runs(cls, v: int) -> int:
        if v < 1:
            raise ValueError("speed_runs must be >= 1")
        return v

    @field_validator("metrics")
    @classmethod
    def validate_metrics(cls, v: Dict[str, bool]) -> Dict[str, bool]:
        # Allow only known keys; ignore extras
        allowed = {"ttft", "tokens_sec", "ndcg", "recall", "rerank_p95", "gpu", "cpu_mem"}
        out = {}
        for k, val in v.items():
            if k in allowed:
                out[k] = bool(val)
        # Ensure mandatory keys exist with defaults if missing
        for k in allowed:
            out.setdefault(k, False)
        return out
