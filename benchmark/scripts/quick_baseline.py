#!/usr/bin/env python3
"""
Quick baseline benchmark runner (independent of benchmark_runner.py)
- Loads rag_local/config.quality.yaml (baseline QUALITY config)
- Uses quick_test_questions.json (2 questions)
- Computes simple quality keyword score
- Saves JSON to benchmark/results/baseline_quick.json
"""

import json
import time
from pathlib import Path
from datetime import datetime

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "rag_local"))

from rag.config import load_config
from rag.pipeline import RAGPipeline


def main():
    base_dir = Path(__file__).parent.parent
    results_dir = base_dir / "results"
    results_dir.mkdir(exist_ok=True)

    # Paths
    cfg_path = base_dir.parent / "rag_local" / "config.quality.yaml"
    quick_questions = base_dir / "test_data" / "quick_test_questions.json"
    out_path = results_dir / "baseline_quick.json"

    # Load config and pipeline
    cfg = load_config(str(cfg_path))
    pipe = RAGPipeline(cfg)

    # Load questions
    with open(quick_questions, "r", encoding="utf-8") as f:
        data = json.load(f)
    questions = data["questions"]

    detailed = []
    times = []

    for i, qd in enumerate(questions, 1):
        q = qd["question"]
        expected = [x.lower() for x in qd.get("expected_answer_contains", [])]
        t0 = time.time()
        try:
            result = pipe.answer(q)
            dt = time.time() - t0
            times.append(dt)
            ans = (result.get("answer", "") or "")
            ans_lower = ans.lower()

            # keyword score
            found = [k for k in expected if k in ans_lower]
            score = (len(found) / len(expected)) if expected else 0.0

            detailed.append({
                "question_id": qd["id"],
                "question": q,
                "answer": ans,
                "response_time": dt,
                "quality_score": score,
                "keywords_found": found,
                "total_keywords": len(expected),
                "contexts_used": len(result.get("contexts", []))
            })
            print(f"[{i}/{len(questions)}] time={dt:.3f}s score={score:.2f}")
        except Exception as e:
            dt = time.time() - t0
            times.append(float('inf'))
            detailed.append({
                "question_id": qd["id"],
                "question": q,
                "error": str(e),
                "quality_score": 0.0,
                "response_time": float('inf')
            })
            print(f"[{i}/{len(questions)}] ERROR: {e}")

    # Aggregate
    valid = [r for r in detailed if "error" not in r]
    avg_quality = sum(r["quality_score"] for r in valid) / len(valid) if valid else 0.0
    avg_time = sum(r["response_time"] for r in valid) / len(valid) if valid else 0.0

    results = {
        "benchmark_info": {
            "timestamp": datetime.now().isoformat(),
            "configs_tested": ["quality_full_quick"],
            "num_questions": len(questions),
            "speed_runs_per_question": 1
        },
        "speed_results": {
            "quality_full_quick": {
                "config_name": "quality_full_quick",
                "avg_response_time": avg_time if valid else 0.0,
                "median_response_time": avg_time if valid else 0.0,
                "std_response_time": 0.0,
                "min_response_time": min((r["response_time"] for r in valid), default=0.0),
                "max_response_time": max((r["response_time"] for r in valid), default=0.0),
                "questions_tested": len(questions),
                "failed_runs": len([r for r in detailed if "error" in r])
            }
        },
        "quality_results": {
            "quality_full_quick": {
                "config_name": "quality_full_quick",
                "avg_quality_score": avg_quality,
                "avg_response_time": avg_time,
                "questions_tested": len(valid),
                "failed_questions": len(detailed) - len(valid),
                "detailed_results": detailed
            }
        },
        "comparison": {
            "speed_ranking": [{"config": "quality_full_quick", "avg_time": avg_time}],
            "quality_ranking": [{"config": "quality_full_quick", "quality_score": avg_quality}],
            "overall_ranking": [{"config": "quality_full_quick", "overall_score": (avg_quality)/2, "speed_score": 0.0, "quality_score": avg_quality}]
        }
    }

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"[OK] Saved quick baseline results to: {out_path}")


if __name__ == "__main__":
    main()
