from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = REPO_ROOT / "benchmark" / "results"
PERSIST_DIR = REPO_ROOT / "data" / "chroma_new"


def run(cmd: list[str], cwd: Path | None = None) -> int:
    print("> Running:", " ".join(cmd))
    try:
        return subprocess.call(cmd, cwd=str(cwd or REPO_ROOT))
    except FileNotFoundError as e:
        print("[ERROR] Command not found:", cmd[0], e)
        return 127
    except Exception as e:
        print("[ERROR] Failed to run command:", e)
        return 1


def ensure_index_if_needed() -> int:
    if PERSIST_DIR.exists() and any(PERSIST_DIR.iterdir()):
        print(f"[1/5] Persisted vector store found at {PERSIST_DIR} - skipping indexing.")
        return 0
    print("[1/5] Indexing corpus (FAST profile) to ensure vector store is ready...")
    code = run([sys.executable, "-c",
                "from rag_local.rag.config import load_config; from rag_local.rag.pipeline import RAGPipeline; cfg=load_config('fast'); RAGPipeline(cfg).index()"])
    if code != 0:
        print("[ERROR] Indexing failed. Aborting.")
    return code


def cli_quality(profile: str, out_name: str) -> int:
    return run([
        sys.executable, "-m", "benchmark.suite.cli",
        "--results-dir", str(RESULTS_DIR),
        "quality",
        "--profile", profile,
        "--out", str(RESULTS_DIR / out_name),
    ])


def gen_reports() -> int:
    return run([
        sys.executable, "-m", "benchmark.suite.gen_reports",
        "--baseline-fast", str(RESULTS_DIR / "baseline_fast.json"),
        "--post-fast", str(RESULTS_DIR / "post_fast.json"),
        "--baseline-quality", str(RESULTS_DIR / "baseline_quality.json"),
        "--post-quality", str(RESULTS_DIR / "post_quality.json"),
        "--out", str(RESULTS_DIR / "ab_report.md"),
        "--decision-quality", str(RESULTS_DIR / "decision_quality.txt"),
        "--decision-fast", str(RESULTS_DIR / "decision_fast.txt"),
    ])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Unified Benchmark Runner (Python, cross-shell)")
    parser.parse_args(argv)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1) Index if needed
    if ensure_index_if_needed() != 0:
        return 1

    # 2) QUALITY baseline (legacy)
    print("[2/5] Running baseline QUALITY (legacy)...")
    if cli_quality("quality_legacy", "baseline_quality.json") != 0:
        return 1

    # 3) QUALITY post (current)
    print("[3/5] Running post QUALITY (current)...")
    if cli_quality("quality_full", "post_quality.json") != 0:
        return 1

    # 4) FAST baseline + post (optional info)
    print("[4/5] Running FAST baselines and post...")
    if cli_quality("fast_legacy", "baseline_fast.json") != 0:
        return 1
    if cli_quality("fast_no_rerank", "post_fast.json") != 0:
        return 1

    # 5) A/B report + decisions
    print("[5/5] Generating A/B report and decisions...")
    if gen_reports() != 0:
        return 1

    print("==========================================")
    print("Benchmark run completed.")
    print(f"- Results dir: {RESULTS_DIR}")
    print(f"- A/B report : {RESULTS_DIR / 'ab_report.md'}")
    print(f"- Decisions  : {RESULTS_DIR / 'decision_quality.txt'}, {RESULTS_DIR / 'decision_fast.txt'}")
    print("==========================================")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
