from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple


def _fmt(x: Optional[float], decimals: int = 3) -> str:
    if x is None:
        return "-"
    return f"{x:.{decimals}f}"


def _fmt_pct(x: Optional[float], decimals: int = 1) -> str:
    if x is None:
        return "-"
    return f"{x*100:.{decimals}f}%"


def _pct_delta(new: Optional[float], base: Optional[float]) -> Optional[float]:
    if new is None or base is None or base == 0:
        return None
    return (new - base) / base


def _extract_quality_metrics(results: Dict[str, Any]) -> Tuple[str, float, float, Optional[float], Optional[float], Optional[float]]:
    """
    Returns: (config_name, avg_quality, avg_time, ndcg_at_10_mean, recall_at_50_rate, p95_time)
    """
    qres = results.get("quality_results", {})
    if not qres:
        raise ValueError("quality_results assente")
    name, data = next(iter(qres.items()))
    if "error" in data:
        raise ValueError(f"Errore nei risultati per {name}: {data['error']}")
    avg_q = float(data.get("avg_quality_score", 0.0))
    avg_t = float(data.get("avg_response_time", 0.0))
    ndcg = data.get("ndcg_at_10_mean")
    rec = data.get("recall_at_50_rate")
    p95 = data.get("p95_response_time")
    try:
        ndcg = None if ndcg is None else float(ndcg)
    except Exception:
        ndcg = None
    try:
        rec = None if rec is None else float(rec)
    except Exception:
        rec = None
    try:
        p95 = None if p95 is None else float(p95)
    except Exception:
        p95 = None
    return name, avg_q, avg_t, ndcg, rec, p95


def _extract_optional_metrics(results: Dict[str, Any]) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    """
    Returns: (ttft_ms_mean, tokens_per_sec_mean, rerank_ms_p95) if present; else None.
    Tries quality_results first, then speed_results.aggregate.
    """
    ttft = None
    tps = None
    qres = results.get("quality_results", {})
    if qres:
        _, data = next(iter(qres.items()))
        try:
            v = data.get("ttft_ms_mean")
            ttft = None if v is None else float(v)
        except Exception:
            ttft = None
        try:
            v = data.get("tokens_per_sec_mean")
            tps = None if v is None else float(v)
        except Exception:
            tps = None

    agg = ((results.get("speed_results") or {}).get("aggregate") or {})
    if ttft is None:
        try:
            v = agg.get("ttft_ms_mean")
            ttft = None if v is None else float(v)
        except Exception:
            ttft = None
    if tps is None:
        try:
            v = agg.get("tokens_per_sec_mean")
            tps = None if v is None else float(v)
        except Exception:
            tps = None

    rerank_p95 = None
    try:
        v = agg.get("rerank_ms_p95")
        rerank_p95 = None if v is None else float(v)
    except Exception:
        rerank_p95 = None

    return ttft, tps, rerank_p95


def render_single_summary_md(results: Dict[str, Any]) -> str:
    """
    Renders a simple markdown summary for a single profile results dict
    produced by BenchmarkSuite.{run_speed,run_quality,run_full}.
    """
    lines = []
    dataset = results.get("dataset")
    profile = results.get("profile") or next(iter((results.get("quality_results") or {}).keys()), "unknown")
    lines.append(f"# Benchmark Summary ({profile})\n")
    if dataset:
        lines.append(f"Dataset: {dataset}\n")

    # Speed aggregate if present
    agg = ((results.get("speed_results") or {}).get("aggregate") or {})
    if agg:
        lines.append("## Speed (aggregate)\n")
        lines.append("| metric | value |\n")
        lines.append("|---|---:|\n")
        lines.append(f"| avg_response_time_s | {_fmt(agg.get('avg_response_time_s'))} |\n")
        lines.append(f"| median_response_time_s | {_fmt(agg.get('median_response_time_s'))} |\n")
        lines.append(f"| p95_response_time_s | {_fmt(agg.get('p95_response_time_s'))} |\n")
        lines.append(f"| ttft_ms_mean | {_fmt(agg.get('ttft_ms_mean'))} |\n")
        lines.append(f"| tokens_per_sec_mean | {_fmt(agg.get('tokens_per_sec_mean'))} |\n")
        lines.append(f"| rerank_ms_p95 | {_fmt(agg.get('rerank_ms_p95'))} |\n")
        lines.append(f"| cpu_util_avg | {_fmt(agg.get('cpu_util_avg'))} |\n")
        lines.append(f"| gpu_util_avg | {_fmt(agg.get('gpu_util_avg'))} |\n")
        lines.append(f"| mem_used_mb | {_fmt(agg.get('mem_used_mb'))} |\n")

    # Quality results if present
    qres = results.get("quality_results") or {}
    if qres:
        lines.append("\n## Quality\n")
        name, avg_q, avg_t, ndcg, rec, p95 = _extract_quality_metrics(results)
        ttft, tps, _rp95 = _extract_optional_metrics(results)
        lines.append("| metric | value |\n")
        lines.append("|---|---:|\n")
        lines.append(f"| avg_quality | {_fmt(avg_q)} |\n")
        lines.append(f"| avg_time (s) | {_fmt(avg_t)} |\n")
        lines.append(f"| p95_time (s) | {_fmt(p95)} |\n")
        lines.append(f"| TTFT (ms) | {_fmt(ttft)} |\n")
        lines.append(f"| tokens/sec | {_fmt(tps)} |\n")
        lines.append(f"| nDCG@10 | {_fmt(ndcg)} |\n")
        lines.append(f"| Recall@50 | {_fmt(rec)} |\n")

    return "\n".join(lines)


def render_ab_report_md(baseline_results: Dict[str, Any], post_results: Dict[str, Any], label: str = "A/B Report") -> str:
    """
    Renders an A/B comparison markdown between two results dicts (baseline vs post).
    Mirrors the columns of benchmark/scripts/ab_report.py including optional metrics.
    """
    md = []
    md.append(f"# {label}\n")

    b_name, b_q, b_t, b_ndcg, b_rec, b_p95 = _extract_quality_metrics(baseline_results)
    p_name, p_q, p_t, p_ndcg, p_rec, p_p95 = _extract_quality_metrics(post_results)

    dq = p_q - b_q
    dt = _pct_delta(p_t, b_t)
    dp95 = _pct_delta(p_p95, b_p95)
    dndcg = None if (p_ndcg is None or b_ndcg is None) else (p_ndcg - b_ndcg)
    drec = None if (p_rec is None or b_rec is None) else (p_rec - b_rec)

    b_ttft, b_tps, _b_rp95 = _extract_optional_metrics(baseline_results)
    p_ttft, p_tps, _p_rp95 = _extract_optional_metrics(post_results)
    dttft = _pct_delta(p_ttft, b_ttft)
    dtps = _pct_delta(p_tps, b_tps)

    md.append("| metrica | baseline | post | delta |\n")
    md.append("|---|---:|---:|---:|\n")
    md.append(f"| avg_quality | {_fmt(b_q)} | {_fmt(p_q)} | {_fmt(dq)} |\n")
    md.append(f"| avg_time (s) | {_fmt(b_t)} | {_fmt(p_t)} | {_fmt_pct(dt)} |\n")
    md.append(f"| p95_time (s) | {_fmt(b_p95)} | {_fmt(p_p95)} | {_fmt_pct(dp95)} |\n")
    md.append(f"| TTFT (ms) | {_fmt(b_ttft)} | {_fmt(p_ttft)} | {_fmt_pct(dttft)} |\n")
    md.append(f"| tokens/sec | {_fmt(b_tps)} | {_fmt(p_tps)} | {_fmt_pct(dtps)} |\n")
    md.append(f"| nDCG@10 | {_fmt(b_ndcg)} | {_fmt(p_ndcg)} | {_fmt(dndcg)} |\n")
    md.append(f"| Recall@50 | {_fmt(b_rec)} | {_fmt(p_rec)} | {_fmt(drec)} |\n")

    return "\n".join(md)


def save_markdown(text: str, out_path: str | Path) -> Path:
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def load_json(path: str | Path) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
