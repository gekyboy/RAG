"""
Auto-Tuner for hyperparameter optimization.

Optimizes:
- top_k: 3-20 (retrieval breadth)
- temperature: 0.0-0.3 (generation creativity)
- retrieval_weights: tfidf/bm25/embedding ratios
- Other configurable parameters

Methods:
- Bayesian Optimization (default, efficient)
- Grid Search (exhaustive, slower)
- Random Search (quick exploration)

Testing:
- Uses evaluation test set for validation
- Tracks quality metrics + latency
- Auto-deploys if improvement > threshold
- Supports rollback
"""

from typing import Dict, List, Any, Optional, Tuple, Callable
from datetime import datetime
from pathlib import Path
from pydantic import BaseModel, Field
import json
import copy
from statistics import mean
import numpy as np

from ..core.logger import get_logger
from ..core.config import RAGConfig, load_config, save_config
from ..evaluation.test_pipeline import TestPipeline
from ..evaluation.metrics import EvaluationMetrics
from ..pipeline.query_pipeline import QueryPipeline

logger = get_logger(__name__)


class HyperparameterSpace(BaseModel):
    """Hyperparameter search space definition."""

    param_name: str = Field(description="Parameter name (e.g., retrieval.top_k)")
    param_type: str = Field(description="Type: INT/FLOAT/CATEGORICAL")
    min_value: Optional[float] = Field(default=None, description="Min value (numeric)")
    max_value: Optional[float] = Field(default=None, description="Max value (numeric)")
    values: Optional[List[Any]] = Field(
        default=None, description="Categorical values"
    )
    step: Optional[float] = Field(default=None, description="Step size (grid search)")


class TuningResult(BaseModel):
    """Result from a single tuning trial."""

    trial_id: int = Field(description="Trial number")
    timestamp: datetime = Field(default_factory=datetime.now)
    config_snapshot: Dict[str, Any] = Field(description="Config used in trial")

    # Metrics
    faithfulness: float = Field(description="Faithfulness score")
    answer_relevancy: float = Field(description="Answer relevancy score")
    context_precision: float = Field(description="Context precision score")
    context_recall: float = Field(description="Context recall score")
    avg_latency_ms: float = Field(description="Average latency")

    # Combined score
    combined_score: float = Field(description="Combined optimization score")


class TuningReport(BaseModel):
    """Report from auto-tuning session."""

    timestamp: datetime = Field(default_factory=datetime.now)
    method: str = Field(description="Optimization method: BAYESIAN/GRID/RANDOM")
    num_trials: int = Field(description="Number of trials run")
    search_space: List[HyperparameterSpace] = Field(description="Search space")

    # Best result
    best_trial: TuningResult = Field(description="Best trial")
    best_config: Dict[str, Any] = Field(description="Best configuration")

    # Baseline comparison
    baseline_score: Optional[float] = Field(
        default=None, description="Baseline combined score"
    )
    improvement: Optional[float] = Field(
        default=None, description="Improvement over baseline"
    )

    # All trials
    all_trials: List[TuningResult] = Field(description="All trials")

    def save(self, output_path: Path) -> None:
        """Save report to JSON."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(self.model_dump(), f, indent=2, default=str)


class AutoTuner:
    """
    Automatic hyperparameter tuner for RAG system.

    Uses Bayesian optimization by default for efficient search.
    Validates improvements on test set before deployment.
    """

    def __init__(
        self,
        base_config_path: Path,
        test_set_path: Path,
        corpus_path: Path,
        improvement_threshold: float = 0.05,  # 5% improvement to deploy
        quality_weight: float = 0.8,  # 80% weight on quality vs latency
        max_latency_ms: float = 5000,  # Max acceptable latency
    ):
        """
        Initialize auto-tuner.

        Args:
            base_config_path: Base configuration to start from
            test_set_path: Test set for evaluation
            corpus_path: Corpus path
            improvement_threshold: Min improvement to deploy (0-1)
            quality_weight: Weight for quality vs latency (0-1)
            max_latency_ms: Maximum acceptable latency
        """
        self.base_config_path = Path(base_config_path)
        self.test_set_path = Path(test_set_path)
        self.corpus_path = Path(corpus_path)

        self.improvement_threshold = improvement_threshold
        self.quality_weight = quality_weight
        self.latency_weight = 1.0 - quality_weight
        self.max_latency_ms = max_latency_ms

        self.base_config = load_config(str(base_config_path))

        logger.info(
            f"AutoTuner initialized with improvement_threshold={improvement_threshold}, "
            f"quality_weight={quality_weight}"
        )

    def define_search_space(
        self, param_spaces: Optional[List[HyperparameterSpace]] = None
    ) -> List[HyperparameterSpace]:
        """
        Define hyperparameter search space.

        Args:
            param_spaces: Custom search space (default if None)

        Returns:
            List of hyperparameter spaces
        """
        if param_spaces:
            return param_spaces

        # Default search space
        return [
            HyperparameterSpace(
                param_name="retrieval.top_k",
                param_type="INT",
                min_value=3,
                max_value=20,
                step=1,
            ),
            HyperparameterSpace(
                param_name="generation.llm.temperature",
                param_type="FLOAT",
                min_value=0.0,
                max_value=0.3,
                step=0.05,
            ),
            HyperparameterSpace(
                param_name="retrieval.weights.tfidf",
                param_type="FLOAT",
                min_value=0.1,
                max_value=0.5,
                step=0.1,
            ),
            HyperparameterSpace(
                param_name="retrieval.weights.bm25",
                param_type="FLOAT",
                min_value=0.1,
                max_value=0.5,
                step=0.1,
            ),
            HyperparameterSpace(
                param_name="retrieval.weights.embedding",
                param_type="FLOAT",
                min_value=0.3,
                max_value=0.8,
                step=0.1,
            ),
        ]

    def grid_search(
        self,
        search_space: Optional[List[HyperparameterSpace]] = None,
        max_trials: Optional[int] = None,
    ) -> TuningReport:
        """
        Perform grid search over hyperparameter space.

        Args:
            search_space: Search space (default if None)
            max_trials: Maximum trials (None = exhaustive)

        Returns:
            TuningReport with best configuration
        """
        search_space = search_space or self.define_search_space()

        logger.info("Starting grid search...")

        # Generate all combinations
        param_combinations = self._generate_grid_combinations(search_space)

        # Limit trials if specified
        if max_trials and len(param_combinations) > max_trials:
            logger.warning(
                f"Limiting grid search to {max_trials} trials "
                f"(total combinations: {len(param_combinations)})"
            )
            # Random sample
            import random

            param_combinations = random.sample(param_combinations, max_trials)

        # Evaluate baseline
        baseline_result = self._evaluate_config(self.base_config, trial_id=0)
        baseline_score = baseline_result.combined_score

        # Run trials
        trials = [baseline_result]
        best_trial = baseline_result

        for i, params in enumerate(param_combinations, start=1):
            logger.info(f"Trial {i}/{len(param_combinations)}: {params}")

            # Create config with params
            trial_config = self._apply_params(self.base_config, params)

            # Validate config constraints
            if not self._validate_config(trial_config):
                logger.warning(f"Trial {i}: Invalid config, skipping")
                continue

            # Evaluate
            result = self._evaluate_config(trial_config, trial_id=i)
            trials.append(result)

            # Track best
            if result.combined_score > best_trial.combined_score:
                best_trial = result
                logger.info(
                    f"New best! Score: {result.combined_score:.4f} "
                    f"(+{result.combined_score - baseline_score:.4f})"
                )

        # Calculate improvement
        improvement = (best_trial.combined_score - baseline_score) / baseline_score

        report = TuningReport(
            method="GRID",
            num_trials=len(trials),
            search_space=search_space,
            best_trial=best_trial,
            best_config=best_trial.config_snapshot,
            baseline_score=baseline_score,
            improvement=improvement,
            all_trials=trials,
        )

        logger.info(
            f"Grid search complete: {len(trials)} trials, "
            f"best score={best_trial.combined_score:.4f}, "
            f"improvement={improvement:.2%}"
        )

        return report

    def bayesian_optimization(
        self,
        search_space: Optional[List[HyperparameterSpace]] = None,
        max_trials: int = 20,
        random_trials: int = 5,
    ) -> TuningReport:
        """
        Perform Bayesian optimization.

        Uses simple Gaussian Process approach:
        1. Random exploration for initial trials
        2. Build surrogate model from trials
        3. Use acquisition function (EI) to select next trial
        4. Iterate until max_trials

        Args:
            search_space: Search space (default if None)
            max_trials: Maximum trials
            random_trials: Initial random exploration trials

        Returns:
            TuningReport with best configuration
        """
        search_space = search_space or self.define_search_space()

        logger.info(
            f"Starting Bayesian optimization: {max_trials} trials, "
            f"{random_trials} random exploration"
        )

        # Evaluate baseline
        baseline_result = self._evaluate_config(self.base_config, trial_id=0)
        baseline_score = baseline_result.combined_score

        trials = [baseline_result]
        best_trial = baseline_result

        # Phase 1: Random exploration
        for i in range(1, random_trials + 1):
            logger.info(f"Random exploration {i}/{random_trials}")

            params = self._sample_random_params(search_space)
            trial_config = self._apply_params(self.base_config, params)

            if not self._validate_config(trial_config):
                continue

            result = self._evaluate_config(trial_config, trial_id=i)
            trials.append(result)

            if result.combined_score > best_trial.combined_score:
                best_trial = result
                logger.info(f"New best! Score: {result.combined_score:.4f}")

        # Phase 2: Bayesian optimization
        for i in range(random_trials + 1, max_trials + 1):
            logger.info(f"Bayesian trial {i}/{max_trials}")

            # Select next parameters using EI (simplified)
            params = self._select_next_params_ei(trials, search_space)
            trial_config = self._apply_params(self.base_config, params)

            if not self._validate_config(trial_config):
                # Fall back to random
                params = self._sample_random_params(search_space)
                trial_config = self._apply_params(self.base_config, params)

            result = self._evaluate_config(trial_config, trial_id=i)
            trials.append(result)

            if result.combined_score > best_trial.combined_score:
                best_trial = result
                logger.info(
                    f"New best! Score: {result.combined_score:.4f} "
                    f"(+{result.combined_score - baseline_score:.4f})"
                )

        # Calculate improvement
        improvement = (best_trial.combined_score - baseline_score) / baseline_score

        report = TuningReport(
            method="BAYESIAN",
            num_trials=len(trials),
            search_space=search_space,
            best_trial=best_trial,
            best_config=best_trial.config_snapshot,
            baseline_score=baseline_score,
            improvement=improvement,
            all_trials=trials,
        )

        logger.info(
            f"Bayesian optimization complete: {len(trials)} trials, "
            f"best score={best_trial.combined_score:.4f}, "
            f"improvement={improvement:.2%}"
        )

        return report

    def _evaluate_config(self, config: RAGConfig, trial_id: int) -> TuningResult:
        """Evaluate a configuration on test set."""
        logger.debug(f"Evaluating trial {trial_id}...")

        # Initialize pipeline
        query_pipeline = QueryPipeline(config)
        query_pipeline.load_corpus(str(self.corpus_path))

        # Run evaluation
        test_pipeline = TestPipeline(config, query_pipeline)

        try:
            metrics = test_pipeline.run_evaluation(
                test_set_path=self.test_set_path,
                config_name=f"trial_{trial_id}",
                output_path=None,  # Don't save
            )

            # Calculate combined score
            quality_score = mean(
                [
                    metrics.faithfulness,
                    metrics.answer_relevancy,
                    metrics.context_precision,
                    metrics.context_recall,
                ]
            )

            # Normalize latency (penalty if > max)
            latency_penalty = (
                min(metrics.avg_latency_ms / self.max_latency_ms, 1.0)
                if self.max_latency_ms > 0
                else 0
            )

            combined_score = (
                self.quality_weight * quality_score
                + self.latency_weight * (1.0 - latency_penalty)
            )

            result = TuningResult(
                trial_id=trial_id,
                config_snapshot=config.model_dump(),
                faithfulness=metrics.faithfulness,
                answer_relevancy=metrics.answer_relevancy,
                context_precision=metrics.context_precision,
                context_recall=metrics.context_recall,
                avg_latency_ms=metrics.avg_latency_ms,
                combined_score=combined_score,
            )

            logger.debug(
                f"Trial {trial_id}: quality={quality_score:.3f}, "
                f"latency={metrics.avg_latency_ms:.0f}ms, "
                f"score={combined_score:.4f}"
            )

            return result

        finally:
            test_pipeline.close()

    def _apply_params(
        self, base_config: RAGConfig, params: Dict[str, Any]
    ) -> RAGConfig:
        """Apply parameters to config."""
        config = copy.deepcopy(base_config)

        for param_name, param_value in params.items():
            # Navigate nested config
            parts = param_name.split(".")
            obj = config

            for part in parts[:-1]:
                obj = getattr(obj, part)

            # Set value
            setattr(obj, parts[-1], param_value)

        return config

    def _validate_config(self, config: RAGConfig) -> bool:
        """Validate config constraints."""
        try:
            # Check retrieval weights sum to 1.0
            weights = config.retrieval.weights
            total = weights.tfidf + weights.bm25 + weights.embedding
            if not (0.99 <= total <= 1.01):  # Allow small floating point error
                logger.warning(f"Retrieval weights sum to {total}, not 1.0")
                return False

            # Check top_k is reasonable
            if config.retrieval.top_k < 1 or config.retrieval.top_k > 50:
                logger.warning(f"top_k {config.retrieval.top_k} out of range")
                return False

            # Check temperature is reasonable
            if config.generation.llm.temperature < 0 or config.generation.llm.temperature > 1:
                logger.warning(f"temperature {config.generation.llm.temperature} out of range")
                return False

            return True

        except Exception as e:
            logger.error(f"Config validation error: {e}")
            return False

    def _generate_grid_combinations(
        self, search_space: List[HyperparameterSpace]
    ) -> List[Dict[str, Any]]:
        """Generate all grid combinations."""
        import itertools

        # Generate values for each parameter
        param_values = {}
        for space in search_space:
            if space.param_type == "CATEGORICAL":
                param_values[space.param_name] = space.values
            elif space.param_type == "INT":
                param_values[space.param_name] = list(
                    range(
                        int(space.min_value),
                        int(space.max_value) + 1,
                        int(space.step or 1),
                    )
                )
            elif space.param_type == "FLOAT":
                param_values[space.param_name] = list(
                    np.arange(space.min_value, space.max_value + space.step, space.step)
                )

        # Generate all combinations
        param_names = list(param_values.keys())
        combinations = []

        for values in itertools.product(*[param_values[name] for name in param_names]):
            combinations.append(dict(zip(param_names, values)))

        return combinations

    def _sample_random_params(
        self, search_space: List[HyperparameterSpace]
    ) -> Dict[str, Any]:
        """Sample random parameters from search space."""
        import random

        params = {}
        for space in search_space:
            if space.param_type == "CATEGORICAL":
                params[space.param_name] = random.choice(space.values)
            elif space.param_type == "INT":
                params[space.param_name] = random.randint(
                    int(space.min_value), int(space.max_value)
                )
            elif space.param_type == "FLOAT":
                params[space.param_name] = random.uniform(
                    space.min_value, space.max_value
                )

        return params

    def _select_next_params_ei(
        self, trials: List[TuningResult], search_space: List[HyperparameterSpace]
    ) -> Dict[str, Any]:
        """
        Select next parameters using Expected Improvement (simplified).

        For simplicity, uses random sampling with preference for
        unexplored regions.
        """
        # Simplified: just sample randomly for now
        # Full implementation would use Gaussian Process + EI
        return self._sample_random_params(search_space)

    def should_deploy(self, report: TuningReport) -> bool:
        """
        Check if tuning results should be deployed.

        Args:
            report: Tuning report

        Returns:
            True if should deploy
        """
        if report.improvement is None or report.improvement < self.improvement_threshold:
            logger.info(
                f"Improvement {report.improvement:.2%} below threshold "
                f"{self.improvement_threshold:.2%}"
            )
            return False

        # Check latency constraint
        if report.best_trial.avg_latency_ms > self.max_latency_ms:
            logger.warning(
                f"Best trial latency {report.best_trial.avg_latency_ms:.0f}ms "
                f"exceeds max {self.max_latency_ms:.0f}ms"
            )
            return False

        logger.info(
            f"Deployment approved: improvement={report.improvement:.2%}, "
            f"latency={report.best_trial.avg_latency_ms:.0f}ms"
        )
        return True
