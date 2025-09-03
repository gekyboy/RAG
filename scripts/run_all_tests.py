from __future__ import annotations

"""
Unified test runner for the monorepo (Python + UI E2E).

Features:
- Runs pytest test suite under `tests/`
- Runs Playwright E2E under `apps/ui/e2e` via `pnpm e2e`
- Allows filtering (pytest -m/-k, Playwright -g or spec paths)
- Each suite can be run individually or together
- Windows-friendly, no shells/scripts required beyond this file and run_tests.bat

Usage examples:
  python scripts/run_all_tests.py
  python scripts/run_all_tests.py --py-only -k health
  python scripts/run_all_tests.py --ui-only --ui-grep "Smoke"
  python scripts/run_all_tests.py --py-path tests/server/test_health.py
  python scripts/run_all_tests.py --ui-spec e2e/smoke.spec.ts
"""

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Optional


REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = REPO_ROOT / "tests" / "results"


def run_cmd(cmd: List[str], cwd: Optional[Path] = None) -> int:
    print(f"\n> Running: {' '.join(cmd)}  (cwd={cwd or REPO_ROOT})")
    try:
        completed = subprocess.run(cmd, cwd=str(cwd or REPO_ROOT))
        return int(completed.returncode or 0)
    except FileNotFoundError as e:
        print(f"[ERROR] Command not found: {cmd[0]} ({e})")
        return 127
    except Exception as e:
        print(f"[ERROR] Failed to run command: {e}")
        return 1


def run_pytests(paths: List[str], markers: Optional[str], kexpr: Optional[str]) -> int:
    # Ensure results directory exists
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    junit_path = str(RESULTS_DIR / "pytest-junit.xml")
    cov_xml_path = str(RESULTS_DIR / "coverage.xml")

    args = [
        "pytest",
        "--junitxml", junit_path,
        "--cov=rag_local",
        "--cov=apps/server",
        f"--cov-report=xml:{cov_xml_path}",
    ]

    if paths:
        args.extend(paths)
    else:
        args.append("tests")

    if markers:
        args.extend(["-m", markers])
    if kexpr:
        args.extend(["-k", kexpr])

    return run_cmd(args, cwd=REPO_ROOT)


def run_playwright(specs: List[str], grep: Optional[str]) -> int:
    """
    Run Playwright E2E with robust fallbacks:
    1) Prefer local node_modules/.bin/playwright (most reliable in CI/Windows)
    2) Then use pnpm script if available
    3) Finally fallback to npx playwright
    All executions run with cwd=apps/ui and write artifacts under tests/results/e2e via config.
    """
    ui_dir = REPO_ROOT / "apps" / "ui"

    # Build forwarded args for Playwright CLI
    forwarded: List[str] = []
    if grep:
        forwarded.extend(["-g", grep])
    if specs:
        forwarded.extend(specs)

    # Preferred: local playwright binary from node_modules/.bin
    pw_win = ui_dir / "node_modules" / ".bin" / "playwright.cmd"
    pw_nix = ui_dir / "node_modules" / ".bin" / "playwright"
    pw_bin: Optional[Path] = None
    if pw_win.exists():
        pw_bin = pw_win
    elif pw_nix.exists():
        pw_bin = pw_nix

    if pw_bin is not None:
        args = [str(pw_bin), "test", "-c", "e2e"]
        if forwarded:
            args.extend(forwarded)
        return run_cmd(args, cwd=ui_dir)

    # Fallback 1: pnpm script (if present on PATH)
    if shutil.which("pnpm") is not None:
        args = ["pnpm", "-C", str(ui_dir), "e2e"]
        if forwarded:
            args.append("--")
            args.extend(forwarded)
        return run_cmd(args, cwd=ui_dir)

    # Fallback 2: npx
    if shutil.which("npx") is not None:
        args = ["npx", "playwright", "test", "-c", "e2e"]
        if forwarded:
            args.extend(forwarded)
        return run_cmd(args, cwd=ui_dir)

    print("[ERROR] Neither local Playwright (node_modules/.bin), nor pnpm, nor npx is available. Ensure UI deps are installed (pnpm -C apps/ui install).")
    return 127


def main(argv: List[str]) -> int:
    p = argparse.ArgumentParser(description="Run Python tests and UI E2E tests")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--py-only", action="store_true", help="Run only Python tests (pytest)")
    g.add_argument("--ui-only", action="store_true", help="Run only UI E2E tests (Playwright)")

    p.add_argument("--py-path", action="append", default=[], help="Specific pytest path(s) or files to run (repeatable)")
    p.add_argument("--markers", "--m", dest="markers", default=None, help="Pytest markers filter (e.g., unit, integration, e2e, smoke)")
    p.add_argument("-k", dest="kexpr", default=None, help="Pytest -k expression")

    p.add_argument("--ui-grep", dest="ui_grep", default=None, help="Playwright -g grep pattern")
    p.add_argument("--ui-spec", action="append", default=[], help="Playwright spec path(s) relative to apps/ui (repeatable), e.g., e2e/smoke.spec.ts")

    args = p.parse_args(argv)

    want_py = True
    want_ui = True
    if args.py_only:
        want_ui = False
    if args.ui_only:
        want_py = False

    code_py = 0
    code_ui = 0

    t0 = time.time()
    if want_py:
        print("\n=== Running PYTHON tests (pytest) ===")
        code_py = run_pytests(paths=args.py_path, markers=args.markers, kexpr=args.kexpr)
    t1 = time.time()

    if want_ui:
        print("\n=== Running UI E2E tests (Playwright) ===")
        # If @playwright/test isn't installed yet, this will fail; user should run `pnpm i` in apps/ui
        code_ui = run_playwright(specs=args.ui_spec, grep=args.ui_grep)
    t2 = time.time()

    print("\n=== Test Summary ===")
    if want_py:
        print(f"- Pytest exit code: {code_py} (elapsed: {t1 - t0:.1f}s)")
    if want_ui:
        print(f"- Playwright exit code: {code_ui} (elapsed: {t2 - t1:.1f}s)")
    print(f"- Total elapsed: {t2 - t0:.1f}s")

    # Write consolidated test report (single file)
    try:
        report_md = RESULTS_DIR / "test_report.md"
        e2e_junit = RESULTS_DIR / "e2e" / "junit.xml"
        lines = [
            "# Test Report",
            "",
            (f"- Pytest exit code: {code_py}" if want_py else "- Pytest skipped"),
            (f"- Playwright exit code: {code_ui}" if want_ui else "- Playwright skipped"),
            f"- Total elapsed: {t2 - t0:.1f}s",
            "",
            "Artifacts:",
            (f"- PyTest JUnit: {RESULTS_DIR / 'pytest-junit.xml'}" if want_py else ""),
            (f"- Coverage XML: {RESULTS_DIR / 'coverage.xml'}" if want_py else ""),
            (f"- E2E JUnit: {e2e_junit}" if want_ui else ""),
            (f"- E2E HTML: {RESULTS_DIR / 'e2e' / 'html'}" if want_ui else ""),
        ]
        content = "\n".join([ln for ln in lines if ln != ""])
        report_md.write_text(content, encoding="utf-8")
        print(f"Wrote consolidated test report: {report_md}")
    except Exception as e:
        print(f"[WARN] Failed to write consolidated test report: {e}")

    combined = 0
    for c in (code_py, code_ui):
        if c != 0:
            combined = 1
    return combined


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
