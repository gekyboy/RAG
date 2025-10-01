"""
Data models for evaluation metrics.

Provides structured types for metric results, baselines, and aggregations.
"""

from typing import Dict, List, Any, Optional
from datetime import datetime
from pathlib import Path
from pydantic import BaseModel, Field
import json


class MetricResult(BaseModel):
    """Individual metric result."""

    name: str = Field(description="Metric name (e.g., faithfulness)")
    value: float = Field(description="Metric value (0-1)")
    details: Optional[Dict[str, Any]] = Field(default=None, description="Additional details")


class QuestionEvaluation(BaseModel):
    """Evaluation result for a single question."""

    question_id: str = Field(description="Question identifier")
    question: str = Field(description="Question text")
    answer: str = Field(description="Generated answer")
    expected_answer: Optional[str] = Field(default=None, description="Expected answer (if available)")
    contexts: List[str] = Field(description="Retrieved contexts")
    metrics: List[MetricResult] = Field(description="Metric results")
    latency_ms: float = Field(description="Query latency in milliseconds")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class EvaluationMetrics(BaseModel):
    """Aggregated evaluation metrics."""

    timestamp: datetime = Field(default_factory=datetime.now)
    config_name: str = Field(description="Configuration name")
    num_questions: int = Field(description="Number of questions evaluated")

    # RAGAS Metrics (averages)
    faithfulness: float = Field(description="Average faithfulness (0-1)")
    answer_relevancy: float = Field(description="Average answer relevancy (0-1)")
    context_precision: float = Field(description="Average context precision (0-1)")
    context_recall: float = Field(description="Average context recall (0-1)")

    # Performance Metrics
    avg_latency_ms: float = Field(description="Average latency in milliseconds")
    p95_latency_ms: float = Field(description="P95 latency in milliseconds")
    p99_latency_ms: float = Field(description="P99 latency in milliseconds")

    # Individual question results
    questions: List[QuestionEvaluation] = Field(default_factory=list)

    # Metadata
    git_commit: Optional[str] = Field(default=None, description="Git commit hash")
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return self.model_dump()

    def save(self, output_path: Path) -> None:
        """Save metrics to JSON file."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, indent=2, default=str)

    @classmethod
    def load(cls, input_path: Path) -> "EvaluationMetrics":
        """Load metrics from JSON file."""
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return cls(**data)


class BaselineMetrics(BaseModel):
    """Baseline metrics for regression testing."""

    timestamp: datetime = Field(description="When baseline was created")
    config_name: str = Field(description="Configuration name")
    git_commit: str = Field(description="Git commit hash")

    # Baseline values
    faithfulness: float = Field(description="Baseline faithfulness")
    answer_relevancy: float = Field(description="Baseline answer relevancy")
    context_precision: float = Field(description="Baseline context precision")
    context_recall: float = Field(description="Baseline context recall")
    avg_latency_ms: float = Field(description="Baseline average latency")

    # Test set info
    test_set_path: str = Field(description="Path to test set used")
    num_questions: int = Field(description="Number of questions in baseline")

    metadata: Dict[str, Any] = Field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return self.model_dump()

    def save(self, output_path: Path) -> None:
        """Save baseline to JSON file."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, indent=2, default=str)

    @classmethod
    def load(cls, input_path: Path) -> "BaselineMetrics":
        """Load baseline from JSON file."""
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return cls(**data)


class RegressionResult(BaseModel):
    """Result of regression testing."""

    timestamp: datetime = Field(default_factory=datetime.now)
    baseline: BaselineMetrics = Field(description="Baseline metrics")
    current: EvaluationMetrics = Field(description="Current metrics")

    # Deltas (current - baseline)
    delta_faithfulness: float = Field(description="Change in faithfulness")
    delta_answer_relevancy: float = Field(description="Change in answer relevancy")
    delta_context_precision: float = Field(description="Change in context precision")
    delta_context_recall: float = Field(description="Change in context recall")
    delta_latency: float = Field(description="Change in latency (%)")

    # Alerts
    alerts: List[str] = Field(default_factory=list, description="Regression alerts")
    passed: bool = Field(description="Whether regression test passed")

    metadata: Dict[str, Any] = Field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return self.model_dump()

    def save(self, output_path: Path) -> None:
        """Save regression result to JSON file."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, indent=2, default=str)


class ABComparisonResult(BaseModel):
    """Result of A/B comparison."""

    timestamp: datetime = Field(default_factory=datetime.now)
    config_a_name: str = Field(description="Configuration A name")
    config_b_name: str = Field(description="Configuration B name")

    metrics_a: EvaluationMetrics = Field(description="Metrics for config A")
    metrics_b: EvaluationMetrics = Field(description="Metrics for config B")

    # Statistical significance
    significant_differences: Dict[str, bool] = Field(
        default_factory=dict,
        description="Which metrics show significant differences"
    )
    p_values: Dict[str, float] = Field(
        default_factory=dict,
        description="P-values for each metric comparison"
    )

    # Winner determination
    winner: Optional[str] = Field(default=None, description="Which config is better (A, B, or tie)")
    winner_reasoning: str = Field(default="", description="Explanation of winner selection")

    metadata: Dict[str, Any] = Field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return self.model_dump()

    def save(self, output_path: Path) -> None:
        """Save A/B comparison result to JSON file."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, indent=2, default=str)
