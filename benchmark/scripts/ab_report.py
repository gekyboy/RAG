#!/usr/bin/env python3
"""
Genera un report A/B in markdown confrontando baseline vs post per FAST e QUALITY.

Uso:
  python benchmark/scripts/ab_report.py \
    --results-dir benchmark/results \
    --baseline-fast baseline_fast.json \
    --post-fast post_fast.json \
    --baseline-quality baseline_quality.json \
    --post-quality post_quality.json \
    --out ab_report.md
"""
import json
import argparse
from pathlib import Path
from typing import Dict, Any, Tuple, Optional

def _load(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))

def _extract_quality_metrics(results: Dict[str, Any]) -> Tuple[str, float, float, Optional[float], Optional[float], Optional[float]]:
    """
    Ritorna: (config_name, avg_quality, avg_time, ndcg_at_10_mean, recall_at_50_rate, p95_time)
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

def _pct_delta(new: Optional[float], base: Optional[float]) -> Optional[float]:
    if new is None or base is None or base == 0:
        return None
    return (new - base) / base

def _fmt(x: Optional[float], decimals: int = 3) -> str:
    if x is None:
        return "-"
    return f"{x:.{decimals}f}"

def _fmt_pct(x: Optional[float], decimals: int = 1) -> str:
    if x is None:
        return "-"
    return f"{x*100:.{decimals}f}%"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-dir", default="benchmark/results")
    ap.add_argument("--baseline-fast", default="baseline_fast.json")
    ap.add_argument("--post-fast", default="post_fast.json")
    ap.add_argument("--baseline-quality", default="baseline_quality.json")
    ap.add_argument("--post-quality", default="post_quality.json")
    ap.add_argument("--out", default="ab_report.md")
    args = ap.parse_args()

    rdir = Path(args.results_dir)
    out_path = rdir / args.out

    def load_pair(bn: str, pn: str):
        b = _load(rdir / bn)
        p = _load(rdir / pn)
        return b, p

    md = []
    md.append("# A/B Report RAG\n")
    md.append("Questo report confronta baseline vs post-ottimizzazioni per i profili FAST e QUALITY.\n")

    for label, bfile, pfile in [
        ("FAST (no rerank)", args.baseline_fast, args.post_fast),
        ("QUALITY (cross-encoder)", args.baseline_quality, args.post_quality),
    ]:
        try:
            b, p = load_pair(bfile, pfile)
            b_name, b_q, b_t, b_ndcg, b_rec, b_p95 = _extract_quality_metrics(b)
            p_name, p_q, p_t, p_ndcg, p_rec, p_p95 = _extract_quality_metrics(p)

            dq = p_q - b_q
            dt = _pct_delta(p_t, b_t)
            dp95 = _pct_delta(p_p95, b_p95)
            dndcg = None if (p_ndcg is None or b_ndcg is None) else (p_ndcg - b_ndcg)
            drec = None if (p_rec is None or b_rec is None) else (p_rec - b_rec)

            md.append(f"\n## {label}\n")
            md.append("| metrica | baseline | post | delta |\n")
            md.append("|---|---:|---:|---:|\n")
            md.append(f"| avg_quality | {_fmt(b_q)} | {_fmt(p_q)} | {_fmt(dq)} |\n")
            md.append(f"| avg_time (s) | {_fmt(b_t)} | {_fmt(p_t)} | {_fmt_pct(dt)} |\n")
            md.append(f"| p95_time (s) | {_fmt(b_p95)} | {_fmt(p_p95)} | {_fmt_pct(dp95)} |\n")
            md.append(f"| nDCG@10 | {_fmt(b_ndcg)} | {_fmt(p_ndcg)} | {_fmt(dndcg)} |\n")
            md.append(f"| Recall@50 | {_fmt(b_rec)} | {_fmt(p_rec)} | {_fmt(drec)} |\n")
        except Exception as e:
            md.append(f"\n## {label}\n")
            md.append(f"> Errore nel generare la sezione: {e}\n")

    out_path.write_text("\n".join(md), encoding="utf-8")
    print(f"Report scritto in: {out_path}")

if __name__ == "__main__":
    main()
