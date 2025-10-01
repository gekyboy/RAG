"""
Automated Testing Pipeline for RAG Evaluation.

Orchestrates end-to-end evaluation:
1. Load test set
2. Run RAG pipeline on all questions
3. Compute RAGAS metrics
4. Compare against baseline
5. Generate reports
"""

from typing import Dict, List, Any, Optional
from pathlib import Path
import json
import time
from datetime import datetime
from statistics import mean
import subprocess

from ..core.logger import get_logger
from ..core.config import PipelineConfig, EvaluationConfig
from ..pipeline.query_pipeline import QueryPipeline
from .ragas_evaluator import RAGASEvaluator
from .metrics import (
    EvaluationMetrics,
    QuestionEvaluation,
    BaselineMetrics,
    RegressionResult,
)

logger = get_logger(__name__)


class TestPipeline:
    """
    Automated testing pipeline for RAG evaluation.

    Runs comprehensive evaluation on test sets.
    """

    def __init__(
        self,
        pipeline_config: PipelineConfig,
        query_pipeline: Optional[QueryPipeline] = None,
    ):
        """
        Initialize test pipeline.

        Args:
            pipeline_config: Complete pipeline configuration
            query_pipeline: Pre-initialized query pipeline (optional)
        """
        self.pipeline_config = pipeline_config
        self.eval_config = pipeline_config.evaluation
        self.query_pipeline = query_pipeline or QueryPipeline(pipeline_config)

        # Initialize evaluator
        self.evaluator = RAGASEvaluator(
            pipeline_config.ollama,
            pipeline_config.evaluation.ragas,
        )

        logger.info("Test pipeline initialized")

    def run_evaluation(
        self,
        test_set_path: Path,
        config_name: str = "default",
        output_path: Optional[Path] = None,
    ) -> EvaluationMetrics:
        """
        Run complete evaluation on test set.

        Args:
            test_set_path: Path to test set JSONL
            config_name: Configuration name for identification
            output_path: Optional path to save results

        Returns:
            Evaluation metrics
        """
        logger.info(f"Starting evaluation with config: {config_name}")
        logger.info(f"Test set: {test_set_path}")

        # Load test set
        test_set = self._load_test_set(test_set_path)
        logger.info(f"Loaded {len(test_set)} questions")

        # Ensure pipeline is indexed
        if not self.query_pipeline.is_indexed:
            raise ValueError("Query pipeline not indexed. Call load_corpus() first.")

        # Evaluate all questions
        question_results = []
        latencies = []

        for idx, test_item in enumerate(test_set, 1):
            logger.info(f"Evaluating question {idx}/{len(test_set)}")

            try:
                result = self._evaluate_single_question(test_item)
                question_results.append(result)
                latencies.append(result.latency_ms)

            except Exception as e:
                logger.error(f"Error evaluating question {idx}: {e}")
                continue

        if not question_results:
            raise ValueError("No questions were successfully evaluated")

        # Compute aggregate metrics
        metrics = self._compute_aggregate_metrics(
            question_results,
            latencies,
            config_name,
        )

        # Add git commit if available
        metrics.git_commit = self._get_git_commit()

        # Save if path provided
        if output_path:
            metrics.save(output_path)
            logger.info(f"Results saved to: {output_path}")

        # Log summary
        self._log_summary(metrics)

        return metrics

    def _evaluate_single_question(
        self,
        test_item: Dict[str, Any],
    ) -> QuestionEvaluation:
        """
        Evaluate single question.

        Args:
            test_item: Test item with question and expected answer

        Returns:
            Question evaluation result
        """
        question = test_item["question"]
        expected_answer = test_item.get("expected_answer")
        question_id = test_item.get("id", "unknown")

        # Run RAG pipeline
        start_time = time.perf_counter()
        rag_result = self.query_pipeline.run(question)
        latency_ms = (time.perf_counter() - start_time) * 1000

        # Extract components
        answer = rag_result["answer"]
        contexts = [ctx["text"] for ctx in rag_result["contexts"]]

        # Evaluate with RAGAS
        metric_results = self.evaluator.evaluate_all(
            question=question,
            answer=answer,
            contexts=contexts,
            expected_answer=expected_answer,
        )

        return QuestionEvaluation(
            question_id=question_id,
            question=question,
            answer=answer,
            expected_answer=expected_answer,
            contexts=contexts,
            metrics=metric_results,
            latency_ms=latency_ms,
            metadata=rag_result.get("metadata", {}),
        )

    def _compute_aggregate_metrics(
        self,
        question_results: List[QuestionEvaluation],
        latencies: List[float],
        config_name: str,
    ) -> EvaluationMetrics:
        """
        Compute aggregate metrics from question results.

        Args:
            question_results: Individual question results
            latencies: List of latencies
            config_name: Configuration name

        Returns:
            Aggregate evaluation metrics
        """
        # Extract metric values by name
        def get_metric_values(metric_name: str) -> List[float]:
            values = []
            for qr in question_results:
                for metric in qr.metrics:
                    if metric.name == metric_name:
                        values.append(metric.value)
            return values

        faithfulness_values = get_metric_values("faithfulness")
        relevancy_values = get_metric_values("answer_relevancy")
        precision_values = get_metric_values("context_precision")
        recall_values = get_metric_values("context_recall")

        # Compute averages (default to 0.5 if metric not computed)
        avg_faithfulness = mean(faithfulness_values) if faithfulness_values else 0.5
        avg_relevancy = mean(relevancy_values) if relevancy_values else 0.5
        avg_precision = mean(precision_values) if precision_values else 0.5
        avg_recall = mean(recall_values) if recall_values else 0.5

        # Latency percentiles
        sorted_latencies = sorted(latencies)
        p95_idx = int(len(sorted_latencies) * 0.95)
        p99_idx = int(len(sorted_latencies) * 0.99)

        return EvaluationMetrics(
            config_name=config_name,
            num_questions=len(question_results),
            faithfulness=avg_faithfulness,
            answer_relevancy=avg_relevancy,
            context_precision=avg_precision,
            context_recall=avg_recall,
            avg_latency_ms=mean(latencies),
            p95_latency_ms=sorted_latencies[p95_idx] if p95_idx < len(sorted_latencies) else sorted_latencies[-1],
            p99_latency_ms=sorted_latencies[p99_idx] if p99_idx < len(sorted_latencies) else sorted_latencies[-1],
            questions=question_results,
        )

    def run_regression_test(
        self,
        test_set_path: Path,
        baseline_path: Optional[Path] = None,
        config_name: str = "default",
    ) -> RegressionResult:
        """
        Run regression test against baseline.

        Args:
            test_set_path: Path to test set
            baseline_path: Path to baseline metrics (None = from config)
            config_name: Configuration name

        Returns:
            Regression test result
        """
        logger.info("Running regression test...")

        # Use baseline from config if not provided
        if baseline_path is None:
            baseline_path = self.eval_config.regression.baseline_path

        # Load baseline
        if not baseline_path.exists():
            raise FileNotFoundError(f"Baseline not found: {baseline_path}")

        baseline = BaselineMetrics.load(baseline_path)
        logger.info(f"Loaded baseline from {baseline.timestamp}")

        # Run current evaluation
        current = self.run_evaluation(test_set_path, config_name)

        # Compute deltas
        delta_faithfulness = current.faithfulness - baseline.faithfulness
        delta_relevancy = current.answer_relevancy - baseline.answer_relevancy
        delta_precision = current.context_precision - baseline.context_precision
        delta_recall = current.context_recall - baseline.context_recall
        delta_latency = ((current.avg_latency_ms - baseline.avg_latency_ms) / baseline.avg_latency_ms) * 100

        # Check thresholds
        thresholds = self.eval_config.regression.alert_threshold
        alerts = []

        if delta_faithfulness < thresholds.get("faithfulness", -0.05):
            alerts.append(f"Faithfulness degraded by {abs(delta_faithfulness):.3f}")

        if delta_relevancy < thresholds.get("answer_relevancy", -0.05):
            alerts.append(f"Answer relevancy degraded by {abs(delta_relevancy):.3f}")

        if delta_precision < thresholds.get("context_precision", -0.05):
            alerts.append(f"Context precision degraded by {abs(delta_precision):.3f}")

        if delta_recall < thresholds.get("context_recall", -0.05):
            alerts.append(f"Context recall degraded by {abs(delta_recall):.3f}")

        if delta_latency > thresholds.get("latency", 20):
            alerts.append(f"Latency increased by {delta_latency:.1f}%")

        passed = len(alerts) == 0

        result = RegressionResult(
            baseline=baseline,
            current=current,
            delta_faithfulness=delta_faithfulness,
            delta_answer_relevancy=delta_relevancy,
            delta_context_precision=delta_precision,
            delta_context_recall=delta_recall,
            delta_latency=delta_latency,
            alerts=alerts,
            passed=passed,
        )

        # Log result
        if passed:
            logger.info("Regression test PASSED")
        else:
            logger.warning("Regression test FAILED")
            for alert in alerts:
                logger.warning(f"  - {alert}")

        return result

    def create_baseline(
        self,
        test_set_path: Path,
        config_name: str = "default",
        output_path: Optional[Path] = None,
    ) -> BaselineMetrics:
        """
        Create new baseline from current evaluation.

        Args:
            test_set_path: Path to test set
            config_name: Configuration name
            output_path: Path to save baseline (None = from config)

        Returns:
            Baseline metrics
        """
        logger.info("Creating new baseline...")

        # Run evaluation
        metrics = self.run_evaluation(test_set_path, config_name)

        # Create baseline
        baseline = BaselineMetrics(
            timestamp=datetime.now(),
            config_name=config_name,
            git_commit=metrics.git_commit or "unknown",
            faithfulness=metrics.faithfulness,
            answer_relevancy=metrics.answer_relevancy,
            context_precision=metrics.context_precision,
            context_recall=metrics.context_recall,
            avg_latency_ms=metrics.avg_latency_ms,
            test_set_path=str(test_set_path),
            num_questions=metrics.num_questions,
        )

        # Save
        if output_path is None:
            output_path = self.eval_config.regression.baseline_path

        baseline.save(output_path)
        logger.info(f"Baseline saved to: {output_path}")

        return baseline

    # ============================================================================
    # Helper Methods
    # ============================================================================

    def _load_test_set(self, test_set_path: Path) -> List[Dict[str, Any]]:
        """Load test set from JSONL file."""
        test_set = []

        with open(test_set_path, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    item = json.loads(line.strip())
                    if 'question' in item:
                        test_set.append(item)
                except json.JSONDecodeError as e:
                    logger.warning(f"Invalid JSON line: {e}")

        return test_set

    def _get_git_commit(self) -> Optional[str]:
        """Get current git commit hash."""
        try:
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception as e:
            logger.debug(f"Could not get git commit: {e}")

        return None

    def _log_summary(self, metrics: EvaluationMetrics) -> None:
        """Log evaluation summary."""
        logger.info("\n" + "=" * 60)
        logger.info("EVALUATION SUMMARY")
        logger.info("=" * 60)
        logger.info(f"Config: {metrics.config_name}")
        logger.info(f"Questions: {metrics.num_questions}")
        logger.info("")
        logger.info("RAGAS Metrics:")
        logger.info(f"  Faithfulness:       {metrics.faithfulness:.3f}")
        logger.info(f"  Answer Relevancy:   {metrics.answer_relevancy:.3f}")
        logger.info(f"  Context Precision:  {metrics.context_precision:.3f}")
        logger.info(f"  Context Recall:     {metrics.context_recall:.3f}")
        logger.info("")
        logger.info("Performance Metrics:")
        logger.info(f"  Avg Latency:  {metrics.avg_latency_ms:.1f}ms")
        logger.info(f"  P95 Latency:  {metrics.p95_latency_ms:.1f}ms")
        logger.info(f"  P99 Latency:  {metrics.p99_latency_ms:.1f}ms")
        logger.info("=" * 60)

    def close(self) -> None:
        """Close resources."""
        self.evaluator.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
        return False
