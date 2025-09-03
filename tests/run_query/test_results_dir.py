from __future__ import annotations

from pathlib import Path

import run_query.run_queries as rq
import run_query.run_queries_V2 as rq2
import run_query.run_queries_light as rql


def test_results_dir_points_to_repo_run_query_results() -> None:
    # repo root is tests/run_query/../../
    root = Path(__file__).resolve().parents[2]
    expected = root / "run_query" / "results"

    assert isinstance(rq.RESULTS_DIR, Path)
    assert isinstance(rq2.RESULTS_DIR, Path)
    assert isinstance(rql.RESULTS_DIR, Path)

    assert rq.RESULTS_DIR == expected
    assert rq2.RESULTS_DIR == expected
    assert rql.RESULTS_DIR == expected

    # The modules ensure directory creation at import time
    assert expected.exists() and expected.is_dir()
