"""Regression tests for RAG quality metrics against baseline."""

import pytest
import json
from pathlib import Path
from typing import Dict, Any

from rag.core.config import load_config
from rag.pipeline.query_pipeline import QueryPipeline
from rag.pipeline.indexing_pipeline import IndexingPipeline
from rag.evaluation.ragas_evaluator import RAGASEvaluator


@pytest.mark.regression
@pytest.mark.requires_ollama
@pytest.mark.slow
class TestBaselineQuality:
    """Test quality metrics against baseline."""

    @pytest.fixture(scope="class")
    def baseline_path(self, test_data_dir: Path) -> Path:
        """Path to baseline metrics."""
        return test_data_dir / "baseline_quality.json"

    @pytest.fixture(scope="class")
    def quality_system(self, test_config_path, sample_corpus, temp_index_dir, ollama_client):
        """Setup quality testing system."""
        config = load_config(str(test_config_path))
        config.vectorstore.persist_dir = temp_index_dir

        indexing = IndexingPipeline(config)
        indexing.index_documents(sample_corpus)

        pipeline = QueryPipeline(config)

        if hasattr(config, 'evaluation') and config.evaluation:
            ragas_config = config.evaluation.ragas
        else:
            from rag.core.config import RAGASConfig
            ragas_config = RAGASConfig()

        evaluator = RAGASEvaluator(config.ollama, ragas_config)

        return {"pipeline": pipeline, "evaluator": evaluator}

    def test_evaluate_baseline_metrics(
        self,
        quality_system: Dict[str, Any],
        ground_truth_dataset,
        baseline_path: Path
    ):
        """Evaluate current metrics and compare to baseline."""
        pipeline = quality_system["pipeline"]
        evaluator = quality_system["evaluator"]

        # Evaluate on test set
        all_metrics = []

        for item in ground_truth_dataset[:10]:  # Test on 10 queries
            query = item["query"]
            expected = item.get("expected_answer")

            # Get answer
            result = pipeline.run(query)

            # Evaluate
            metrics = evaluator.evaluate_all(
                question=query,
                answer=result["answer"],
                contexts=[ctx.get("content", "") for ctx in result["contexts"]],
                expected_answer=expected
            )

            all_metrics.append({
                "query": query,
                "metrics": {m.name: m.value for m in metrics}
            })

        # Calculate average metrics
        avg_metrics = {}
        metric_names = all_metrics[0]["metrics"].keys()

        for metric_name in metric_names:
            values = [m["metrics"][metric_name] for m in all_metrics]
            avg_metrics[metric_name] = sum(values) / len(values)

        # Load or create baseline
        if baseline_path.exists():
            with open(baseline_path) as f:
                baseline = json.load(f)

            # Compare to baseline
            degradations = []
            for metric_name, current_value in avg_metrics.items():
                baseline_value = baseline.get(metric_name, current_value)
                diff = current_value - baseline_value
                pct_change = (diff / baseline_value * 100) if baseline_value > 0 else 0

                if pct_change < -5:  # 5% degradation
                    degradations.append({
                        "metric": metric_name,
                        "baseline": baseline_value,
                        "current": current_value,
                        "change_pct": pct_change
                    })

            # Assert no significant degradation
            if degradations:
                print("\n=== Quality Degradations ===")
                for deg in degradations:
                    print(f"{deg['metric']}: {deg['baseline']:.3f} → {deg['current']:.3f} ({deg['change_pct']:+.1f}%)")

                assert False, f"Quality regression detected in {len(degradations)} metrics"

        else:
            # Create new baseline
            with open(baseline_path, "w") as f:
                json.dump(avg_metrics, f, indent=2)

            print(f"\n=== Baseline Created ===")
            print(json.dumps(avg_metrics, indent=2))

    def test_individual_metric_regression(
        self,
        quality_system: Dict[str, Any],
        baseline_path: Path
    ):
        """Test individual metrics don't regress."""
        if not baseline_path.exists():
            pytest.skip("No baseline available")

        pipeline = quality_system["pipeline"]
        evaluator = quality_system["evaluator"]

        with open(baseline_path) as f:
            baseline = json.load(f)

        # Test a single query
        query = "What is OAuth2?"
        result = pipeline.run(query)

        metrics = evaluator.evaluate_all(
            question=query,
            answer=result["answer"],
            contexts=[ctx.get("content", "") for ctx in result["contexts"]]
        )

        # Check each metric
        for metric in metrics:
            if metric.name in baseline:
                baseline_value = baseline[metric.name]
                degradation_pct = ((metric.value - baseline_value) / baseline_value * 100) if baseline_value > 0 else 0

                assert degradation_pct > -10, \
                    f"{metric.name} degraded {degradation_pct:.1f}%: {baseline_value:.3f} → {metric.value:.3f}"

    def test_update_baseline_on_improvement(
        self,
        quality_system: Dict[str, Any],
        ground_truth_dataset,
        baseline_path: Path
    ):
        """Update baseline if current metrics are better."""
        import subprocess

        pipeline = quality_system["pipeline"]
        evaluator = quality_system["evaluator"]

        # Evaluate
        all_metrics = []
        for item in ground_truth_dataset[:5]:
            result = pipeline.run(item["query"])
            metrics = evaluator.evaluate_all(
                question=item["query"],
                answer=result["answer"],
                contexts=[ctx.get("content", "") for ctx in result["contexts"]]
            )
            all_metrics.append({m.name: m.value for m in metrics})

        # Calculate averages
        avg_metrics = {}
        metric_names = all_metrics[0].keys()
        for metric_name in metric_names:
            values = [m[metric_name] for m in all_metrics]
            avg_metrics[metric_name] = sum(values) / len(values)

        # Check if improvement
        if baseline_path.exists():
            with open(baseline_path) as f:
                baseline = json.load(f)

            improvements = []
            for metric_name, current_value in avg_metrics.items():
                baseline_value = baseline.get(metric_name, 0)
                if current_value > baseline_value * 1.05:  # 5% improvement
                    improvements.append(metric_name)

            if improvements:
                print(f"\n=== Improvements Detected ===")
                for metric_name in improvements:
                    print(f"{metric_name}: {baseline[metric_name]:.3f} → {avg_metrics[metric_name]:.3f}")

                # Update baseline
                with open(baseline_path, "w") as f:
                    json.dump(avg_metrics, f, indent=2)

                # Get git commit hash
                try:
                    commit_hash = subprocess.check_output(
                        ["git", "rev-parse", "--short", "HEAD"],
                        stderr=subprocess.DEVNULL
                    ).decode().strip()

                    print(f"Baseline updated at commit: {commit_hash}")
                except:
                    pass
