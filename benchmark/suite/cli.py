from __future__ import annotations

import argparse
from pathlib import Path
from typing import List, Optional

from .runner import BenchmarkSuite


def cmd_speed(args: argparse.Namespace) -> int:
    suite = BenchmarkSuite(results_dir=args.results_dir, dataset_path=args.dataset)
    res = suite.run_speed(profile=args.profile, runs=args.runs)
    out = suite.save_results(res, output_file=args.out)
    suite.print_summary(res)
    print(f"Saved: {out}")
    return 0


def cmd_quality(args: argparse.Namespace) -> int:
    suite = BenchmarkSuite(results_dir=args.results_dir, dataset_path=args.dataset)
    res = suite.run_quality(profile=args.profile)
    out = suite.save_results(res, output_file=args.out)
    suite.print_summary(res)
    print(f"Saved: {out}")
    return 0


def cmd_full(args: argparse.Namespace) -> int:
    profiles: List[str] = args.profiles or []
    if not profiles:
        profiles = ["fast_no_rerank", "quality_full"]
    suite = BenchmarkSuite(results_dir=args.results_dir, dataset_path=args.dataset)
    res = suite.run_full(profiles=profiles, runs=args.runs)
    out = suite.save_results(res, output_file=args.out)
    suite.print_summary(res)
    print(f"Saved: {out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="benchmark.suite", description="Unified RAG benchmark suite CLI")
    p.add_argument("--results-dir", default=str(Path("benchmark") / "results"), help="Directory for JSON results output")
    p.add_argument("--dataset", default=str(Path("benchmark") / "test_data" / "test_questions.json"), help="Dataset questions JSON path")

    sub = p.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("speed", help="Run speed benchmarks for a single profile")
    sp.add_argument("--profile", required=True, choices=["fast_no_rerank", "quality_full", "fast_legacy", "quality_legacy"])
    sp.add_argument("--runs", type=int, default=3)
    sp.add_argument("--out", default=None, help="Output filename (default: bench_YYYYMMDD_HHMMSS.json)")
    sp.set_defaults(func=cmd_speed)

    qp = sub.add_parser("quality", help="Run quality benchmarks for a single profile")
    qp.add_argument("--profile", required=True, choices=["fast_no_rerank", "quality_full", "fast_legacy", "quality_legacy"])
    qp.add_argument("--out", default=None)
    qp.set_defaults(func=cmd_quality)

    fp = sub.add_parser("full", help="Run speed+quality for multiple profiles")
    fp.add_argument("--profiles", nargs="*", default=["fast_no_rerank", "quality_full"], help="Profiles list")
    fp.add_argument("--runs", type=int, default=3)
    fp.add_argument("--out", default=None)
    fp.set_defaults(func=cmd_full)

    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)  # type: ignore[attr-defined]


if __name__ == "__main__":
    raise SystemExit(main())
