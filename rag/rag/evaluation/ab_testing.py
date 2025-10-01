"""
A/B Testing Framework for RAG Configuration Comparison.

Compare two configurations side-by-side:
- Run same test set through both configs
- Compute statistical significance
- Generate comparison reports
"""

from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
import concurrent.futures
from statistics import mean, stdev
from scipy import stats

from ..core.logger import get_logger
from ..core.config import PipelineConfig, load_config
from ..pipeline.query_pipeline import QueryPipeline
from .test_pipeline import TestPipeline
from .metrics import EvaluationMetrics, ABComparisonResult

logger = get_logger(__name__)


class ABTester:
    """
    A/B testing framework for configuration comparison.

    Compares two RAG configurations statistically.
    """

    def __init__(self):
        """Initialize A/B tester."""
        logger.info("A/B Tester initialized")

    def compare_configs(
        self,
        config_a_path: Path,
        config_b_path: Path,
        test_set_path: Path,
        corpus_path: Path,
        output_path: Optional[Path] = None,
    ) -> ABComparisonResult:
        """
        Compare two configurations on same test set.

        Args:
            config_a_path: Path to configuration A YAML
            config_b_path: Path to configuration B YAML
            test_set_path: Path to test set JSONL
            corpus_path: Path to corpus JSONL
            output_path: Optional path to save comparison result

        Returns:
            A/B comparison result
        """
        logger.info("Starting A/B comparison...")
        logger.info(f"Config A: {config_a_path}")
        logger.info(f"Config B: {config_b_path}")
        logger.info(f"Test set: {test_set_path}")

        # Load configurations
        config_a = load_config(config_a_path)
        config_b = load_config(config_b_path)

        config_a_name = config_a_path.stem
        config_b_name = config_b_path.stem

        # Check if parallel execution is enabled
        parallel = config_a.evaluation.ab_testing.parallel_execution

        if parallel:
            logger.info("Running evaluations in parallel...")
            metrics_a, metrics_b = self._run_parallel_evaluations(
                config_a, config_b,
                config_a_name, config_b_name,
                test_set_path, corpus_path,
            )
        else:
            logger.info("Running evaluations sequentially...")
            metrics_a = self._run_single_evaluation(
                config_a, config_a_name,
                test_set_path, corpus_path,
            )
            metrics_b = self._run_single_evaluation(
                config_b, config_b_name,
                test_set_path, corpus_path,
            )

        # Compute statistical significance
        significant_diffs, p_values = self._compute_statistical_significance(
            metrics_a, metrics_b,
            config_a.evaluation.ab_testing.significance_level,
        )

        # Determine winner
        winner, reasoning = self._determine_winner(
            metrics_a, metrics_b,
            significant_diffs,
        )

        # Create result
        result = ABComparisonResult(
            config_a_name=config_a_name,
            config_b_name=config_b_name,
            metrics_a=metrics_a,
            metrics_b=metrics_b,
            significant_differences=significant_diffs,
            p_values=p_values,
            winner=winner,
            winner_reasoning=reasoning,
        )

        # Save if path provided
        if output_path:
            result.save(output_path)
            logger.info(f"Comparison saved to: {output_path}")

        # Log summary
        self._log_comparison_summary(result)

        return result

    def _run_parallel_evaluations(
        self,
        config_a: PipelineConfig,
        config_b: PipelineConfig,
        config_a_name: str,
        config_b_name: str,
        test_set_path: Path,
        corpus_path: Path,
    ) -> Tuple[EvaluationMetrics, EvaluationMetrics]:
        """
        Run evaluations in parallel.

        Args:
            config_a: Configuration A
            config_b: Configuration B
            config_a_name: Name for config A
            config_b_name: Name for config B
            test_set_path: Test set path
            corpus_path: Corpus path

        Returns:
            Tuple of (metrics_a, metrics_b)
        """
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            future_a = executor.submit(
                self._run_single_evaluation,
                config_a, config_a_name,
                test_set_path, corpus_path,
            )

            future_b = executor.submit(
                self._run_single_evaluation,
                config_b, config_b_name,
                test_set_path, corpus_path,
            )

            metrics_a = future_a.result()
            metrics_b = future_b.result()

        return metrics_a, metrics_b

    def _run_single_evaluation(
        self,
        config: PipelineConfig,
        config_name: str,
        test_set_path: Path,
        corpus_path: Path,
    ) -> EvaluationMetrics:
        """
        Run single evaluation.

        Args:
            config: Pipeline configuration
            config_name: Configuration name
            test_set_path: Test set path
            corpus_path: Corpus path

        Returns:
            Evaluation metrics
        """
        logger.info(f"Evaluating config: {config_name}")

        # Initialize query pipeline
        query_pipeline = QueryPipeline(config)
        query_pipeline.load_corpus(str(corpus_path))

        # Initialize test pipeline
        test_pipeline = TestPipeline(config, query_pipeline)

        try:
            # Run evaluation
            metrics = test_pipeline.run_evaluation(
                test_set_path=test_set_path,
                config_name=config_name,
            )

            return metrics

        finally:
            test_pipeline.close()

    def _compute_statistical_significance(
        self,
        metrics_a: EvaluationMetrics,
        metrics_b: EvaluationMetrics,
        significance_level: float = 0.05,
    ) -> Tuple[Dict[str, bool], Dict[str, float]]:
        """
        Compute statistical significance of differences.

        Uses paired t-test for metric comparisons.

        Args:
            metrics_a: Metrics for config A
            metrics_b: Metrics for config B
            significance_level: Significance level (default 0.05)

        Returns:
            Tuple of (significant_differences dict, p_values dict)
        """
        significant_diffs = {}
        p_values = {}

        # Extract per-question metric values
        metric_names = ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]

        for metric_name in metric_names:
            values_a = self._extract_metric_values(metrics_a, metric_name)
            values_b = self._extract_metric_values(metrics_b, metric_name)

            # Ensure same length (paired test)
            min_len = min(len(values_a), len(values_b))
            values_a = values_a[:min_len]
            values_b = values_b[:min_len]

            if len(values_a) < 2 or len(values_b) < 2:
                # Not enough data for statistical test
                significant_diffs[metric_name] = False
                p_values[metric_name] = 1.0
                continue

            # Paired t-test
            try:
                t_stat, p_value = stats.ttest_rel(values_a, values_b)
                significant_diffs[metric_name] = p_value < significance_level
                p_values[metric_name] = p_value

                logger.debug(f"{metric_name}: t={t_stat:.3f}, p={p_value:.4f}, significant={significant_diffs[metric_name]}")

            except Exception as e:
                logger.warning(f"Could not compute significance for {metric_name}: {e}")
                significant_diffs[metric_name] = False
                p_values[metric_name] = 1.0

        # Latency comparison (independent t-test)
        latencies_a = [q.latency_ms for q in metrics_a.questions]
        latencies_b = [q.latency_ms for q in metrics_b.questions]

        try:
            t_stat, p_value = stats.ttest_ind(latencies_a, latencies_b)
            significant_diffs["latency"] = p_value < significance_level
            p_values["latency"] = p_value
        except Exception as e:
            logger.warning(f"Could not compute latency significance: {e}")
            significant_diffs["latency"] = False
            p_values["latency"] = 1.0

        return significant_diffs, p_values

    def _extract_metric_values(
        self,
        metrics: EvaluationMetrics,
        metric_name: str,
    ) -> List[float]:
        """
        Extract per-question metric values.

        Args:
            metrics: Evaluation metrics
            metric_name: Name of metric to extract

        Returns:
            List of metric values
        """
        values = []

        for question in metrics.questions:
            for metric in question.metrics:
                if metric.name == metric_name:
                    values.append(metric.value)
                    break

        return values

    def _determine_winner(
        self,
        metrics_a: EvaluationMetrics,
        metrics_b: EvaluationMetrics,
        significant_diffs: Dict[str, bool],
    ) -> Tuple[Optional[str], str]:
        """
        Determine which configuration is better.

        Args:
            metrics_a: Metrics for config A
            metrics_b: Metrics for config B
            significant_diffs: Significant differences dict

        Returns:
            Tuple of (winner, reasoning)
        """
        # Count wins per config
        wins_a = 0
        wins_b = 0
        reasoning_parts = []

        # Quality metrics (higher is better)
        quality_metrics = {
            "faithfulness": (metrics_a.faithfulness, metrics_b.faithfulness),
            "answer_relevancy": (metrics_a.answer_relevancy, metrics_b.answer_relevancy),
            "context_precision": (metrics_a.context_precision, metrics_b.context_precision),
            "context_recall": (metrics_a.context_recall, metrics_b.context_recall),
        }

        for metric_name, (value_a, value_b) in quality_metrics.items():
            diff = abs(value_a - value_b)
            is_significant = significant_diffs.get(metric_name, False)

            if is_significant:
                if value_a > value_b:
                    wins_a += 1
                    reasoning_parts.append(
                        f"Config A has significantly better {metric_name} ({value_a:.3f} vs {value_b:.3f})"
                    )
                else:
                    wins_b += 1
                    reasoning_parts.append(
                        f"Config B has significantly better {metric_name} ({value_b:.3f} vs {value_a:.3f})"
                    )
            else:
                reasoning_parts.append(
                    f"{metric_name}: no significant difference ({value_a:.3f} vs {value_b:.3f})"
                )

        # Latency (lower is better, but weighted less than quality)
        latency_a = metrics_a.avg_latency_ms
        latency_b = metrics_b.avg_latency_ms
        latency_significant = significant_diffs.get("latency", False)

        if latency_significant:
            if latency_a < latency_b:
                wins_a += 0.5  # Half weight
                reasoning_parts.append(
                    f"Config A is significantly faster ({latency_a:.1f}ms vs {latency_b:.1f}ms)"
                )
            else:
                wins_b += 0.5
                reasoning_parts.append(
                    f"Config B is significantly faster ({latency_b:.1f}ms vs {latency_a:.1f}ms)"
                )
        else:
            reasoning_parts.append(
                f"Latency: no significant difference ({latency_a:.1f}ms vs {latency_b:.1f}ms)"
            )

        # Determine winner
        if wins_a > wins_b:
            winner = "A"
        elif wins_b > wins_a:
            winner = "B"
        else:
            winner = "tie"

        reasoning = "\n".join(reasoning_parts)

        return winner, reasoning

    def _log_comparison_summary(self, result: ABComparisonResult) -> None:
        """Log A/B comparison summary."""
        logger.info("\n" + "=" * 60)
        logger.info("A/B COMPARISON SUMMARY")
        logger.info("=" * 60)
        logger.info(f"Config A: {result.config_a_name}")
        logger.info(f"Config B: {result.config_b_name}")
        logger.info("")
        logger.info("Quality Metrics:")
        logger.info(f"  Faithfulness:      A={result.metrics_a.faithfulness:.3f}  B={result.metrics_b.faithfulness:.3f}  {'*' if result.significant_differences.get('faithfulness') else ''}")
        logger.info(f"  Answer Relevancy:  A={result.metrics_a.answer_relevancy:.3f}  B={result.metrics_b.answer_relevancy:.3f}  {'*' if result.significant_differences.get('answer_relevancy') else ''}")
        logger.info(f"  Context Precision: A={result.metrics_a.context_precision:.3f}  B={result.metrics_b.context_precision:.3f}  {'*' if result.significant_differences.get('context_precision') else ''}")
        logger.info(f"  Context Recall:    A={result.metrics_a.context_recall:.3f}  B={result.metrics_b.context_recall:.3f}  {'*' if result.significant_differences.get('context_recall') else ''}")
        logger.info("")
        logger.info("Performance:")
        logger.info(f"  Avg Latency:       A={result.metrics_a.avg_latency_ms:.1f}ms  B={result.metrics_b.avg_latency_ms:.1f}ms  {'*' if result.significant_differences.get('latency') else ''}")
        logger.info("")
        logger.info(f"Winner: {result.winner.upper()}")
        logger.info("")
        logger.info("Reasoning:")
        for line in result.winner_reasoning.split('\n'):
            logger.info(f"  {line}")
        logger.info("=" * 60)
        logger.info("* = statistically significant difference")
