#!/usr/bin/env python3
"""
Esegue gli smoke test e produce un report con stdout/stderr ed exit code per ciascun test.
Scrive il risultato in benchmark/results/smokes_report.txt

Test eseguiti:
  1) smoke_chat (QUALITY)
  2) smoke_chat (FAST)
  3) smoke_chat_two_turns (QUALITY)
  4) smoke_chat_two_turns (FAST)
  5) direct_test
  6) check_telemetry_noise (subprocess check)

Exit code totale: 0 se tutti i test passano; 1 altrimenti.
"""

import sys
import subprocess
from pathlib import Path
import traceback
import datetime

ROOT = Path(__file__).parent.parent.parent.resolve()
OUT = ROOT / "benchmark" / "results" / "smokes_report.txt"

TESTS = [
    {
        "name": "smoke_chat_quality",
        "cmd": [sys.executable, "benchmark/scripts/smoke_chat.py", "--config", "quality"],
    },
    {
        "name": "smoke_chat_fast",
        "cmd": [sys.executable, "benchmark/scripts/smoke_chat.py", "--config", "fast"],
    },
    {
        "name": "smoke_chat_two_turns_quality",
        "cmd": [sys.executable, "benchmark/scripts/smoke_chat_two_turns.py", "--config", "quality"],
    },
    {
        "name": "smoke_chat_two_turns_fast",
        "cmd": [sys.executable, "benchmark/scripts/smoke_chat_two_turns.py", "--config", "fast"],
    },
    {
        "name": "direct_test_quality",
        "cmd": [sys.executable, "benchmark/scripts/direct_test.py"],
    },
    {
        "name": "check_telemetry_noise",
        "cmd": [sys.executable, "benchmark/scripts/check_telemetry_noise.py"],
    },
]

def run_one(test):
    name = test["name"]
    cmd = test["cmd"]
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        out, err = proc.communicate(timeout=600)
        code = proc.returncode
        return {
            "name": name,
            "cmd": " ".join(cmd),
            "code": code,
            "stdout": out or "",
            "stderr": err or "",
        }
    except Exception as e:
        return {
            "name": name,
            "cmd": " ".join(cmd),
            "code": 1,
            "stdout": "",
            "stderr": f"Exception: {e}\n{traceback.format_exc()}",
        }

def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    results = [run_one(t) for t in TESTS]

    # Scrivi report
    lines = []
    lines.append(f"SMOKES REPORT @ {ts}\n")
    all_ok = True
    for r in results:
        ok = (r["code"] == 0)
        if not ok:
            all_ok = False
        lines.append("=" * 80)
        lines.append(f"TEST: {r['name']}")
        lines.append(f"CMD:  {r['cmd']}")
        lines.append(f"EXIT: {r['code']} ({'OK' if ok else 'FAIL'})")
        lines.append("-" * 80)
        lines.append("STDOUT:")
        lines.append(r["stdout"].strip())
        lines.append("-" * 80)
        lines.append("STDERR:")
        lines.append(r["stderr"].strip())
        lines.append("")

    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"[SMOKES] Report scritto in: {OUT}")
    return 0 if all_ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
