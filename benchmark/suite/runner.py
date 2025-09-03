from __future__ import annotations

import json
import math
import statistics
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np  # type: ignore

from .config import BenchmarkConfig
from .metrics import MetricsRecord, SystemMetricsCollector

# Lazy imports for pipeline to avoid import-time costs if only tooling is used
def _load_rag_config(alias_or_path: str):
    from rag_local.rag.config import load_config  # type: ignore
    return load_config(alias_or_path)


def _build_pipeline(cfg):
    from rag_local.rag.pipeline import RAGPipeline  # type: ignore
    return RAGPipeline(cfg)


DEFAULT_PROFILE_MAP = {
    "fast_no_rerank": "fast",  # alias resolved by load_config
    "quality_full": "quality",
    "fast_legacy": str(Path("rag_local") / "config.fast.legacy.yaml"),
    "quality_legacy": str(Path("rag_local") / "config.quality.legacy.yaml"),
}


def _p95(values: List[float]) -> Optional[float]:
    if not values:
        return None
    arr = sorted(values)
    idx = int(math.ceil(0.95 * len(arr))) - 1
    idx = min(max(idx, 0), len(arr) - 1)
    return float(arr[idx])


def _mean(values: Iterable[float]) -> Optional[float]:
    vals = [float(x) for x in values if x is not None]
    if not vals:
        return None
    return float(sum(vals) / len(vals))


def _median(values: Iterable[float]) -> Optional[float]:
    vals = [float(x) for x in values if x is not None]
    if not vals:
        return None
    return float(statistics.median(vals))


def _std(values: Iterable[float]) -> Optional[float]:
    vals = [float(x) for x in values if x is not None]
    if len(vals) < 2:
        return 0.0 if vals else None
    return float(statistics.pstdev(vals))


def _load_dataset(fp: Path) -> Dict[str, Any]:
    data = json.loads(fp.read_text(encoding="utf-8"))
    questions = data.get("questions") or []
    return {"name": data.get("test_set", "dataset"), "questions": questions}


def _lexical_quality_score(answer: str, expected_tokens: List[str]) -> float:
    """
    Simple lexical coverage: fraction of expected tokens present in answer (case-insensitive).
    """
    if not expected_tokens:
        return 0.0
    a = (answer or "").lower()
    hits = 0
    for tok in expected_tokens:
        t = (tok or "").lower().strip()
        if not t:
            continue
        if t in a:
            hits += 1
    return float(hits) / float(len(expected_tokens))


@dataclass
class RunResult:
    elapsed_s: float
    ttft_ms: Optional[float]
    tokens_per_sec: Optional[float]
    tokens_emitted: Optional[float]
    prompt_tokens: Optional[float]
    completion_tokens: Optional[float]
    rerank_ms: Optional[float]
    sys_cpu: Optional[float]
    sys_gpu: Optional[float]
    sys_mem_mb: Optional[float]


class BenchmarkSuite:
    def __init__(self, configs_yaml: str | None = None, dataset_path: str | None = None, results_dir: str | None = None):
        self.repo_root = Path(__file__).resolve().parents[2]
        self.results_dir = Path(results_dir or (self.repo_root / "benchmark" / "results"))
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.dataset_path = Path(dataset_path or (self.repo_root / "benchmark" / "test_data" / "test_questions.json"))
        self.profile_map = DEFAULT_PROFILE_MAP.copy()

        # If a custom mapping yaml is provided in future, it can be loaded here (optional)
        # For now we stick with DEFAULT_PROFILE_MAP to avoid coupling.

    def _prepare_pipeline(self, profile: str):
        alias_or_path = self.profile_map.get(profile, profile)
        cfg = _load_rag_config(alias_or_path)
        # Force metrics collection to be on (guarded by cfg.metrics.emit_timings)
        try:
            cfg.metrics = dict(cfg.metrics)
            cfg.metrics["emit_timings"] = True
        except Exception:
            pass
        return _build_pipeline(cfg), cfg

    def _run_stream_once(self, pipe, question: str) -> RunResult:
        # Stream and fully drain to compute TTFT/tokens/sec from generator metrics
        with SystemMetricsCollector(interval_s=0.5) as sm:
            t0 = time.time()
            acc: List[str] = []
            try:
                gen = pipe.answer_stream(question)
                for chunk in gen:
                    acc.append(chunk)
            except Exception:
                # fallback: try non-stream answer to avoid full abort
                try:
                    ans = pipe.answer(question)
                    acc.append(ans.get("answer", ""))
                except Exception:
                    acc.append("")
            elapsed_s = max(0.0, time.time() - t0)
        sys_summary = sm.summary()

        # Collect generator/pipeline metrics (set by our pipeline wrapper)
        ttft_ms = None
        tokens_per_sec = None
        tokens_emitted = None
        prompt_tokens = None
        completion_tokens = None
        rerank_ms = None
        try:
            gen_t = getattr(pipe, "_last_timings", None)
            if isinstance(gen_t, dict):
                ttft_ms = gen_t.get("ttft_ms")
            gen_c = getattr(pipe, "_last_counters", None)
            if isinstance(gen_c, dict):
                tokens_per_sec = gen_c.get("tokens_per_sec")
                tokens_emitted = gen_c.get("tokens_emitted")
                prompt_tokens = gen_c.get("prompt_tokens")
                completion_tokens = gen_c.get("completion_tokens")
        except Exception:
            pass
        try:
            rerank_ms = getattr(pipe.reranker, "_last_elapsed_ms", None)
        except Exception:
            pass

        return RunResult(
            elapsed_s=elapsed_s,
            ttft_ms=ttft_ms,
            tokens_per_sec=tokens_per_sec,
            tokens_emitted=tokens_emitted,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            rerank_ms=rerank_ms,
            sys_cpu=sys_summary.get("cpu_util_avg"),
            sys_gpu=sys_summary.get("gpu_util_avg"),
            sys_mem_mb=sys_summary.get("mem_used_mb"),
        )

    def run_speed(self, profile: str, runs: int = 3) -> Dict[str, Any]:
        pipe, cfg = self._prepare_pipeline(profile)
        ds = _load_dataset(self.dataset_path)
        questions: List[Dict[str, Any]] = ds["questions"]
        if not questions:
            raise RuntimeError(f"No questions found in dataset: {self.dataset_path}")

        # Use a representative subset to estimate speed (first N items)
        qs = [q["question"] for q in questions[: max(1, min(5, len(questions)))]]

        per_run: List[Dict[str, Any]] = []
        elapsed_list: List[float] = []
        ttft_list: List[float] = []
        tps_list: List[float] = []
        rerank_ms_list: List[float] = []
        cpu_list: List[float] = []
        gpu_list: List[float] = []
        mem_list: List[float] = []

        for _ in range(max(1, int(runs))):
            # Use first question for TTFT/pure speed
            rr = self._run_stream_once(pipe, qs[0])
            per_run.append(rr.__dict__)
            if rr.elapsed_s is not None:
                elapsed_list.append(rr.elapsed_s)
            if rr.ttft_ms is not None:
                ttft_list.append(rr.ttft_ms)
            if rr.tokens_per_sec is not None:
                tps_list.append(rr.tokens_per_sec)
            if rr.rerank_ms is not None:
                rerank_ms_list.append(rr.rerank_ms)
            if rr.sys_cpu is not None:
                cpu_list.append(rr.sys_cpu)
            if rr.sys_gpu is not None:
                gpu_list.append(rr.sys_gpu)
            if rr.sys_mem_mb is not None:
                mem_list.append(rr.sys_mem_mb)

        agg = {
            "avg_response_time_s": _mean(elapsed_list),
            "median_response_time_s": _median(elapsed_list),
            "std_response_time_s": _std(elapsed_list),
            "min_response_time_s": min(elapsed_list) if elapsed_list else None,
            "max_response_time_s": max(elapsed_list) if elapsed_list else None,
            "p95_response_time_s": _p95(elapsed_list) if elapsed_list else None,
            "ttft_ms_mean": _mean(ttft_list),
            "tokens_per_sec_mean": _mean(tps_list),
            "rerank_ms_p95": _p95(rerank_ms_list) if rerank_ms_list else None,
            "cpu_util_avg": _mean(cpu_list),
            "gpu_util_avg": _mean(gpu_list),
            "mem_used_mb": _mean(mem_list),
        }

        return {
            "profile": profile,
            "dataset": ds["name"],
            "speed_results": {
                "runs": runs,
                "per_run": per_run,
                "aggregate": agg,
            },
        }

    def run_quality(self, profile: str) -> Dict[str, Any]:
        pipe, cfg = self._prepare_pipeline(profile)
        ds = _load_dataset(self.dataset_path)
        questions: List[Dict[str, Any]] = ds["questions"]
        if not questions:
            raise RuntimeError(f"No questions found in dataset: {self.dataset_path}")

        elapsed: List[float] = []
        q_scores: List[float] = []
        ttft_list: List[float] = []
        tps_list: List[float] = []

        for q in questions:
            q_text = q.get("question", "")
            expected = q.get("expected_answer_contains") or []
            rr = self._run_stream_once(pipe, q_text)
            # We don't have the actual final text here (since we stream through pipeline.answer_stream)
            # Re-run a non-stream generate to retrieve final text cheaply (pipeline caches internally)
            try:
                ans = pipe.answer(q_text)
                answer_text = ans.get("answer", "")
            except Exception:
                answer_text = ""
            elapsed.append(rr.elapsed_s)
            q_scores.append(_lexical_quality_score(answer_text, expected))
            if rr.ttft_ms is not None:
                ttft_list.append(rr.ttft_ms)
            if rr.tokens_per_sec is not None:
                tps_list.append(rr.tokens_per_sec)

        avg_q = _mean(q_scores) or 0.0
        avg_t = _mean(elapsed) or 0.0
        p95_t = _p95(elapsed)

        # Align fields to legacy ab_report expectations with optional new metrics
        result_for_profile = {
            "avg_quality_score": avg_q,
            "avg_response_time": avg_t,
            "p95_response_time": p95_t,
            "ndcg_at_10_mean": None,         # optional, not available without relevance judgements
            "recall_at_50_rate": None,       # optional
            "ttft_ms_mean": _mean(ttft_list),
            "tokens_per_sec_mean": _mean(tps_list),
        }

        return {
            "dataset": ds["name"],
            "quality_results": {
                profile: result_for_profile
            },
        }

    def run_full(self, profiles: List[str], runs: int = 3) -> Dict[str, Any]:
        out: Dict[str, Any] = {"profiles": profiles, "results": {}}
        for p in profiles:
            speed = self.run_speed(p, runs=runs)
            quality = self.run_quality(p)
            merged = {**speed, **quality}
            out["results"][p] = merged
        return out

    def save_results(self, results: Dict[str, Any], output_file: Optional[str] = None) -> Path:
        self.results_dir.mkdir(parents=True, exist_ok=True)
        if output_file is None or not str(output_file).strip():
            ts = time.strftime("%Y%m%d_%H%M%S")
            out_path = self.results_dir / f"bench_{ts}.json"
        else:
            candidate = Path(output_file)
            # If caller provided a path with directories or absolute path, honor it.
            # Otherwise, treat as a filename relative to self.results_dir.
            if candidate.is_absolute() or str(candidate.parent) != ".":
                candidate.parent.mkdir(parents=True, exist_ok=True)
                out_path = candidate
            else:
                out_path = self.results_dir / candidate
        out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        return out_path

    def print_summary(self, results: Dict[str, Any]) -> None:
        print("=== Benchmark Summary ===")
        if "results" in results:
            for prof, data in results["results"].items():
                agg = ((data.get("speed_results") or {}).get("aggregate") or {})
                qres = ((data.get("quality_results") or {}).get(prof) or {})
                print(f"- Profile: {prof}")
                print(f"  * avg_response_time_s: {agg.get('avg_response_time_s')}")
                print(f"  * p95_response_time_s: {agg.get('p95_response_time_s')}")
                print(f"  * ttft_ms_mean: {agg.get('ttft_ms_mean') or qres.get('ttft_ms_mean')}")
                print(f"  * tokens_per_sec_mean: {agg.get('tokens_per_sec_mean') or qres.get('tokens_per_sec_mean')}")
                print(f"  * avg_quality_score: {qres.get('avg_quality_score')}")
        else:
            # single-profile prints
            agg = ((results.get("speed_results") or {}).get("aggregate") or {})
            qres = ((results.get("quality_results") or {}))
            key = next(iter(qres.keys()), None) if qres else None
            qv = qres.get(key, {}) if key else {}
            print(f"- Profile: {results.get('profile')}")
            print(f"  * avg_response_time_s: {agg.get('avg_response_time_s')}")
            print(f"  * p95_response_time_s: {agg.get('p95_response_time_s')}")
            print(f"  * ttft_ms_mean: {agg.get('ttft_ms_mean') or qv.get('ttft_ms_mean')}")
            print(f"  * tokens_per_sec_mean: {agg.get('tokens_per_sec_mean') or qv.get('tokens_per_sec_mean')}")
            print(f"  * avg_quality_score: {qv.get('avg_quality_score')}")
