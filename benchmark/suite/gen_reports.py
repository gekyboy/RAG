from __future__ import annotations

import argparse
from pathlib import Path
from typing import Tuple

from .report import (
    render_ab_report_md,
    save_markdown,
    load_json,
    _extract_quality_metrics,  # type: ignore
)


def _pct_delta(new: float | None, base: float | None) -> float | None:
    if new is None or base is None or base == 0:
        return None
    return (new - base) / base


def decide_quality(baseline_path: Path, post_path: Path, max_p95_regression: float = 0.10) -> Tuple[str, str]:
    """
    Decision policy:
    - KEEP if avg_quality does not decrease AND p95_time does not regress by more than max_p95_regression (default 10%)
    - Otherwise REVERT
    Returns (decision, details_text)
    """
    b = load_json(baseline_path)
    p = load_json(post_path)

    _, b_q, b_t, _b_ndcg, _b_rec, b_p95 = _extract_quality_metrics(b)
    _, p_q, p_t, _p_ndcg, _p_rec, p_p95 = _extract_quality_metrics(p)

    dq = p_q - b_q
    dp95 = _pct_delta(p_p95, b_p95)

    keep_quality = dq >= 0.0
    keep_latency = (dp95 is None) or (dp95 <= max_p95_regression)

    decision = "KEEP" if (keep_quality and keep_latency) else "REVERT"

    details_lines = [
        f"baseline_avg_quality={b_q:.4f} post_avg_quality={p_q:.4f} delta={dq:.4f}",
        f"baseline_p95_time={b_p95} post_p95_time={p_p95} p95_regression_pct={(dp95 * 100.0):.2f}%"
        if dp95 is not None
        else "p95_regression_pct=NA",
        f"policy: max_p95_regression={max_p95_regression*100:.1f}%, require quality non-decreasing",
        f"decision={decision}",
    ]
    return decision, "\n".join(details_lines)


def write_text(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Generate A/B report and decision files using new benchmark suite")
    p.add_argument("--baseline-fast", required=True, type=Path)
    p.add_argument("--post-fast", required=True, type=Path)
    p.add_argument("--baseline-quality", required=True, type=Path)
    p.add_argument("--post-quality", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path, help="Path to write ab_report.md")
    p.add_argument("--decision-quality", type=Path)
    p.add_argument("--decision-fast", type=Path)
    p.add_argument("--single-report", action="store_true", help="Write a single markdown report including decisions; do not write separate decision files")
    p.add_argument("--max-p95-regression", type=float, default=0.10)
    args = p.parse_args(argv)

    # Load results
    bq = load_json(args.baseline_quality)
    pq = load_json(args.post_quality)

    # Render A/B report (quality-oriented)
    md = render_ab_report_md(bq, pq, label="A/B Report (QUALITY)")

    # Decisions (QUALITY and FAST use the same policy over their respective results)
    dq_decision, dq_text = decide_quality(
        args.baseline_quality, args.post_quality, max_p95_regression=args.max_p95_regression
    )
    df_decision, df_text = decide_quality(
        args.baseline_fast, args.post_fast, max_p95_regression=args.max_p95_regression
    )

    if args.single_report:
        # Append decisions into a single markdown file
        md_full = (
            md
            + "\n\n## Decisions\n\n### QUALITY\n\n```\n"
            + dq_text
            + "\n```\n\n### FAST\n\n```\n"
            + df_text
            + "\n```\n"
        )
        save_markdown(md_full, args.out)
        print(f"Saved single benchmark report: {args.out}")
    else:
        # Backward compatibility: write separate decision files if provided
        save_markdown(md, args.out)
        if args.decision_quality is None or args.decision_fast is None:
            print("[ERROR] decision-quality and decision-fast are required when not using --single-report")
            return 2
        write_text(args.decision_quality, dq_text)
        write_text(args.decision_fast, df_text)
        print(f"Saved A/B report: {args.out}")
        print(f"Decision QUALITY ({dq_decision}): {args.decision_quality}")
        print(f"Decision FAST ({df_decision}): {args.decision_fast}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
