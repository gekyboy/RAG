#!/usr/bin/env python3
"""
Confronta due risultati di benchmark (baseline vs experimental) e decide KEEP o REVERT
in base a soglie: min_quality_gain e max_time_regression.

Uso:
  python benchmark/scripts/compare_and_decide.py \
      --baseline benchmark/results/baseline_quality.json \
      --experimental benchmark/results/experimental_quality.json \
      --min-quality-gain 0.05 \
      --max-time-regression 0.20
"""

import json
import argparse
from pathlib import Path
from typing import Tuple, Dict, Any


def _extract_metrics(results: Dict[str, Any]) -> Tuple[str, float, float]:
    """
    Estrae (config_name, avg_quality_score, avg_response_time) dal file di risultati.
    Si assume che quality_results contenga una sola configurazione (come nelle esecuzioni singole).
    """
    qres = results.get("quality_results", {})
    if not qres:
        raise ValueError("Nessun 'quality_results' presente nel file.")

    # Prendi la prima (e unica) configurazione
    name, data = next(iter(qres.items()))
    if "error" in data:
        raise ValueError(f"Risultati con errore per config '{name}': {data['error']}")

    return name, float(data.get("avg_quality_score", 0.0)), float(data.get("avg_response_time", 0.0))


def decide(baseline_file: Path, experimental_file: Path, min_quality_gain: float, max_time_reg: float) -> str:
    baseline = json.loads(baseline_file.read_text(encoding="utf-8"))
    experimental = json.loads(experimental_file.read_text(encoding="utf-8"))

    b_name, b_q, b_t = _extract_metrics(baseline)
    e_name, e_q, e_t = _extract_metrics(experimental)

    quality_gain = e_q - b_q
    # tempo: regressione positiva se experimental è più lento, negativa se più veloce
    time_regression = (e_t - b_t) / b_t if b_t > 0 else 0.0

    print("=" * 80)
    print("CONFRONTO RISULTATI (BASELINE vs EXPERIMENTAL)")
    print("=" * 80)
    print(f"Baseline      : {b_name}")
    print(f"  avg_quality : {b_q:.3f}")
    print(f"  avg_time    : {b_t:.3f}s")
    print(f"Experimental  : {e_name}")
    print(f"  avg_quality : {e_q:.3f}")
    print(f"  avg_time    : {e_t:.3f}s")
    print("-" * 80)
    print(f"Quality Gain        : {quality_gain:+.3f} (threshold >= {min_quality_gain:.3f})")
    print(f"Time Regression     : {time_regression:+.3f} (threshold <= {max_time_reg:.3f})")
    print("-" * 80)

    # Decisione
    if quality_gain >= min_quality_gain and time_regression <= max_time_reg:
        decision = "KEEP"
    else:
        decision = "REVERT"

    print(f"DECISIONE: {decision}")
    print("=" * 80)
    return decision


def main():
    ap = argparse.ArgumentParser(description="Confronta benchmark baseline vs experimental e decide KEEP/REVERT.")
    ap.add_argument("--baseline", required=True, help="File JSON risultati baseline")
    ap.add_argument("--experimental", required=True, help="File JSON risultati experimental")
    ap.add_argument("--min-quality-gain", type=float, default=0.05, help="Soglia minima incremento qualità")
    ap.add_argument("--max-time-regression", type=float, default=0.20, help="Soglia massima regressione tempo (frazione)")
    ap.add_argument("--decision-file", default="decision.txt", help="File in cui salvare KEEP/REVERT")
    args = ap.parse_args()

    baseline_file = Path(args.baseline)
    experimental_file = Path(args.experimental)

    if not baseline_file.exists():
        raise SystemExit(f"Baseline non trovato: {baseline_file}")
    if not experimental_file.exists():
        raise SystemExit(f"Experimental non trovato: {experimental_file}")

    decision = decide(baseline_file, experimental_file, args.min_quality_gain, args.max_time_regression)

    # Salva su file
    out_path = baseline_file.parent / args.decision_file
    out_path.write_text(decision, encoding="utf-8")
    print(f"Decisione salvata in: {out_path}")


if __name__ == "__main__":
    main()
