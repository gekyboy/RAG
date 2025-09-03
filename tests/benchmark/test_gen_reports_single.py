from __future__ import annotations

import json
from pathlib import Path

import pytest

import benchmark.suite.gen_reports as gen_reports


def _write_quality_json(path: Path, avg_q: float, avg_t: float, p95: float) -> None:
    data = {
        "quality_results": {
            # name is arbitrary; the suite reads first key
            "quality_profile": {
                "avg_quality_score": avg_q,
                "avg_response_time": avg_t,
                "p95_response_time": p95,
                # optional fields tolerated by the report module
                "ttft_ms_mean": 123.0,
                "tokens_per_sec_mean": 456.0,
            }
        }
    }
    path.write_text(json.dumps(data), encoding="utf-8")


def test_single_report_generation(tmp_path: Path) -> None:
    # Prepare minimal baseline/post files for QUALITY and FAST
    baseline_quality = tmp_path / "baseline_quality.json"
    post_quality = tmp_path / "post_quality.json"
    baseline_fast = tmp_path / "baseline_fast.json"
    post_fast = tmp_path / "post_fast.json"

    _write_quality_json(baseline_quality, avg_q=0.50, avg_t=1.0, p95=2.0)
    _write_quality_json(post_quality, avg_q=0.60, avg_t=0.9, p95=1.8)
    _write_quality_json(baseline_fast, avg_q=0.40, avg_t=0.8, p95=1.5)
    _write_quality_json(post_fast, avg_q=0.45, avg_t=0.75, p95=1.4)

    out_md = tmp_path / "benchmark_report.md"

    # Invoke CLI main with --single-report; decision files should not be required
    code = gen_reports.main([
        "--baseline-fast", str(baseline_fast),
        "--post-fast", str(post_fast),
        "--baseline-quality", str(baseline_quality),
        "--post-quality", str(post_quality),
        "--out", str(out_md),
        "--single-report",
    ])
    assert code == 0, "gen_reports.main returned non-zero exit code"
    assert out_md.exists(), "Single benchmark report not generated"

    content = out_md.read_text(encoding="utf-8")
    # Basic sanity checks
    assert "# A/B Report" in content
    assert "## Decisions" in content
    assert "QUALITY" in content
    assert "FAST" in content
