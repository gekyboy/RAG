"""
Feedback Loop for collecting and analyzing user feedback.

Collects:
- Explicit feedback (thumbs up/down, ratings)
- Implicit signals (query abandonment, reformulation)
- Quality metrics from RAGAS evaluator

Analyzes:
- Low-quality response patterns
- Common failure modes
- Improvement opportunities
"""

from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict
import json
from pydantic import BaseModel, Field
from statistics import mean, median

from ..core.logger import get_logger
from ..evaluation.metrics import MetricResult

logger = get_logger(__name__)


class FeedbackRecord(BaseModel):
    """Individual feedback record."""

    feedback_id: str = Field(description="Unique feedback ID")
    timestamp: datetime = Field(default_factory=datetime.now)
    session_id: str = Field(description="Session identifier")
    question: str = Field(description="User question")
    answer: str = Field(description="Generated answer")
    contexts: List[str] = Field(description="Retrieved contexts")

    # Explicit feedback
    rating: Optional[int] = Field(default=None, description="User rating (1-5)")
    thumbs: Optional[str] = Field(default=None, description="Thumbs up/down")
    comment: Optional[str] = Field(default=None, description="User comment")

    # Implicit signals
    query_abandoned: bool = Field(default=False, description="User abandoned query")
    query_reformulated: bool = Field(default=False, description="User reformulated query")
    time_to_feedback_sec: Optional[float] = Field(default=None, description="Time to feedback")

    # Quality metrics
    ragas_metrics: Optional[List[MetricResult]] = Field(
        default=None, description="RAGAS metrics"
    )
    latency_ms: float = Field(description="Query latency")

    # Config snapshot
    config_snapshot: Dict[str, Any] = Field(
        default_factory=dict, description="Config at time of query"
    )

    def get_metric_value(self, metric_name: str) -> Optional[float]:
        """Get value of a specific RAGAS metric."""
        if not self.ragas_metrics:
            return None
        for metric in self.ragas_metrics:
            if metric.name == metric_name:
                return metric.value
        return None

    def is_low_quality(self, threshold: float = 0.5) -> bool:
        """Check if response is low quality based on metrics."""
        if self.thumbs == "down":
            return True
        if self.rating is not None and self.rating <= 2:
            return True

        # Check RAGAS metrics
        if self.ragas_metrics:
            for metric in self.ragas_metrics:
                if metric.value < threshold:
                    return True

        return False


class FailurePattern(BaseModel):
    """Identified failure pattern."""

    pattern_type: str = Field(description="Type of failure pattern")
    description: str = Field(description="Pattern description")
    frequency: int = Field(description="Number of occurrences")
    examples: List[str] = Field(description="Example questions")
    suggested_fix: str = Field(description="Suggested improvement")
    priority: str = Field(description="Priority: HIGH/MEDIUM/LOW")


class ImprovementSuggestion(BaseModel):
    """Suggested improvement based on feedback."""

    suggestion_type: str = Field(
        description="Type: RETRIEVAL/GENERATION/CONTEXT/CONFIG"
    )
    description: str = Field(description="Suggestion description")
    config_changes: Dict[str, Any] = Field(
        default_factory=dict, description="Suggested config changes"
    )
    expected_impact: str = Field(description="Expected impact")
    priority: str = Field(description="Priority: HIGH/MEDIUM/LOW")
    evidence: List[str] = Field(description="Feedback IDs supporting this")


class FeedbackAnalysis(BaseModel):
    """Analysis results from feedback data."""

    timestamp: datetime = Field(default_factory=datetime.now)
    period_start: datetime = Field(description="Analysis period start")
    period_end: datetime = Field(description="Analysis period end")

    total_feedback: int = Field(description="Total feedback records")
    low_quality_count: int = Field(description="Low quality responses")
    low_quality_rate: float = Field(description="Low quality percentage")

    # Metric statistics
    avg_faithfulness: float = Field(description="Average faithfulness")
    avg_answer_relevancy: float = Field(description="Average answer relevancy")
    avg_context_precision: float = Field(description="Average context precision")
    avg_context_recall: float = Field(description="Average context recall")
    avg_latency_ms: float = Field(description="Average latency")

    # User satisfaction
    avg_rating: Optional[float] = Field(default=None, description="Average rating")
    thumbs_up_rate: Optional[float] = Field(
        default=None, description="Thumbs up percentage"
    )

    # Patterns and suggestions
    failure_patterns: List[FailurePattern] = Field(default_factory=list)
    improvement_suggestions: List[ImprovementSuggestion] = Field(default_factory=list)

    def save(self, output_path: Path) -> None:
        """Save analysis to JSON."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(self.model_dump(), f, indent=2, default=str)


class FeedbackLoop:
    """
    Feedback loop for collecting and analyzing user feedback.

    Provides:
    - Feedback collection (explicit + implicit)
    - Low-quality response identification
    - Failure pattern analysis
    - Improvement suggestions
    """

    def __init__(self, storage_path: Path):
        """
        Initialize feedback loop.

        Args:
            storage_path: Path to store feedback records
        """
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.feedback_file = self.storage_path / "feedback_records.jsonl"

        logger.info(f"FeedbackLoop initialized with storage: {self.storage_path}")

    def record_feedback(
        self,
        feedback_id: str,
        session_id: str,
        question: str,
        answer: str,
        contexts: List[str],
        latency_ms: float,
        config_snapshot: Dict[str, Any],
        rating: Optional[int] = None,
        thumbs: Optional[str] = None,
        comment: Optional[str] = None,
        query_abandoned: bool = False,
        query_reformulated: bool = False,
        time_to_feedback_sec: Optional[float] = None,
        ragas_metrics: Optional[List[MetricResult]] = None,
    ) -> FeedbackRecord:
        """
        Record user feedback.

        Args:
            feedback_id: Unique feedback identifier
            session_id: Session identifier
            question: User question
            answer: Generated answer
            contexts: Retrieved contexts
            latency_ms: Query latency
            config_snapshot: Config at time of query
            rating: User rating (1-5)
            thumbs: Thumbs up/down
            comment: User comment
            query_abandoned: Whether user abandoned query
            query_reformulated: Whether user reformulated query
            time_to_feedback_sec: Time to feedback
            ragas_metrics: RAGAS metrics

        Returns:
            FeedbackRecord
        """
        record = FeedbackRecord(
            feedback_id=feedback_id,
            session_id=session_id,
            question=question,
            answer=answer,
            contexts=contexts,
            latency_ms=latency_ms,
            config_snapshot=config_snapshot,
            rating=rating,
            thumbs=thumbs,
            comment=comment,
            query_abandoned=query_abandoned,
            query_reformulated=query_reformulated,
            time_to_feedback_sec=time_to_feedback_sec,
            ragas_metrics=ragas_metrics,
        )

        # Append to JSONL file
        with open(self.feedback_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(record.model_dump(), default=str) + "\n")

        logger.info(f"Recorded feedback: {feedback_id}")
        return record

    def load_feedback(
        self, start_date: Optional[datetime] = None, end_date: Optional[datetime] = None
    ) -> List[FeedbackRecord]:
        """
        Load feedback records from storage.

        Args:
            start_date: Filter by start date
            end_date: Filter by end date

        Returns:
            List of feedback records
        """
        if not self.feedback_file.exists():
            return []

        records = []
        with open(self.feedback_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                data = json.loads(line)
                record = FeedbackRecord(**data)

                # Filter by date range
                if start_date and record.timestamp < start_date:
                    continue
                if end_date and record.timestamp > end_date:
                    continue

                records.append(record)

        return records

    def analyze_feedback(
        self, lookback_days: int = 7, quality_threshold: float = 0.5
    ) -> FeedbackAnalysis:
        """
        Analyze feedback to identify patterns and suggest improvements.

        Args:
            lookback_days: Number of days to analyze
            quality_threshold: Threshold for low quality detection

        Returns:
            FeedbackAnalysis with patterns and suggestions
        """
        end_date = datetime.now()
        start_date = end_date - timedelta(days=lookback_days)

        logger.info(f"Analyzing feedback from {start_date} to {end_date}")

        # Load feedback
        records = self.load_feedback(start_date=start_date, end_date=end_date)

        if not records:
            logger.warning("No feedback records found in period")
            return FeedbackAnalysis(
                period_start=start_date,
                period_end=end_date,
                total_feedback=0,
                low_quality_count=0,
                low_quality_rate=0.0,
                avg_faithfulness=0.0,
                avg_answer_relevancy=0.0,
                avg_context_precision=0.0,
                avg_context_recall=0.0,
                avg_latency_ms=0.0,
            )

        # Calculate statistics
        low_quality_records = [r for r in records if r.is_low_quality(quality_threshold)]
        low_quality_rate = len(low_quality_records) / len(records)

        # Calculate average metrics
        faithfulness_values = [
            r.get_metric_value("faithfulness") for r in records if r.ragas_metrics
        ]
        relevancy_values = [
            r.get_metric_value("answer_relevancy") for r in records if r.ragas_metrics
        ]
        precision_values = [
            r.get_metric_value("context_precision") for r in records if r.ragas_metrics
        ]
        recall_values = [
            r.get_metric_value("context_recall") for r in records if r.ragas_metrics
        ]

        avg_faithfulness = mean([v for v in faithfulness_values if v is not None]) if faithfulness_values else 0.0
        avg_answer_relevancy = mean([v for v in relevancy_values if v is not None]) if relevancy_values else 0.0
        avg_context_precision = mean([v for v in precision_values if v is not None]) if precision_values else 0.0
        avg_context_recall = mean([v for v in recall_values if v is not None]) if recall_values else 0.0
        avg_latency_ms = mean([r.latency_ms for r in records])

        # User satisfaction
        ratings = [r.rating for r in records if r.rating is not None]
        avg_rating = mean(ratings) if ratings else None

        thumbs = [r.thumbs for r in records if r.thumbs is not None]
        thumbs_up_rate = (
            (sum(1 for t in thumbs if t == "up") / len(thumbs)) if thumbs else None
        )

        # Identify failure patterns
        failure_patterns = self._identify_failure_patterns(low_quality_records)

        # Generate improvement suggestions
        suggestions = self._generate_suggestions(
            records, low_quality_records, failure_patterns
        )

        analysis = FeedbackAnalysis(
            period_start=start_date,
            period_end=end_date,
            total_feedback=len(records),
            low_quality_count=len(low_quality_records),
            low_quality_rate=low_quality_rate,
            avg_faithfulness=avg_faithfulness,
            avg_answer_relevancy=avg_answer_relevancy,
            avg_context_precision=avg_context_precision,
            avg_context_recall=avg_context_recall,
            avg_latency_ms=avg_latency_ms,
            avg_rating=avg_rating,
            thumbs_up_rate=thumbs_up_rate,
            failure_patterns=failure_patterns,
            improvement_suggestions=suggestions,
        )

        logger.info(
            f"Analysis complete: {len(records)} records, "
            f"{low_quality_rate:.1%} low quality, "
            f"{len(failure_patterns)} patterns, "
            f"{len(suggestions)} suggestions"
        )

        return analysis

    def _identify_failure_patterns(
        self, low_quality_records: List[FeedbackRecord]
    ) -> List[FailurePattern]:
        """Identify common failure patterns in low-quality responses."""
        patterns = []

        if not low_quality_records:
            return patterns

        # Pattern 1: Low faithfulness (hallucination)
        low_faithfulness = [
            r
            for r in low_quality_records
            if r.get_metric_value("faithfulness") is not None
            and r.get_metric_value("faithfulness") < 0.5
        ]
        if len(low_faithfulness) >= 3:
            patterns.append(
                FailurePattern(
                    pattern_type="HALLUCINATION",
                    description="Model generating unfaithful answers not grounded in context",
                    frequency=len(low_faithfulness),
                    examples=[r.question for r in low_faithfulness[:3]],
                    suggested_fix="Reduce generation temperature, enable self-reflection",
                    priority="HIGH",
                )
            )

        # Pattern 2: Low context recall (insufficient retrieval)
        low_recall = [
            r
            for r in low_quality_records
            if r.get_metric_value("context_recall") is not None
            and r.get_metric_value("context_recall") < 0.5
        ]
        if len(low_recall) >= 3:
            patterns.append(
                FailurePattern(
                    pattern_type="INSUFFICIENT_CONTEXT",
                    description="Retrieval not finding relevant documents",
                    frequency=len(low_recall),
                    examples=[r.question for r in low_recall[:3]],
                    suggested_fix="Increase top_k, enable query expansion, adjust retrieval weights",
                    priority="HIGH",
                )
            )

        # Pattern 3: Low answer relevancy (off-topic answers)
        low_relevancy = [
            r
            for r in low_quality_records
            if r.get_metric_value("answer_relevancy") is not None
            and r.get_metric_value("answer_relevancy") < 0.5
        ]
        if len(low_relevancy) >= 3:
            patterns.append(
                FailurePattern(
                    pattern_type="OFF_TOPIC",
                    description="Answers not addressing the question",
                    frequency=len(low_relevancy),
                    examples=[r.question for r in low_relevancy[:3]],
                    suggested_fix="Improve prompt engineering, enable answer validation",
                    priority="MEDIUM",
                )
            )

        # Pattern 4: High latency
        high_latency = [r for r in low_quality_records if r.latency_ms > 5000]
        if len(high_latency) >= 3:
            patterns.append(
                FailurePattern(
                    pattern_type="HIGH_LATENCY",
                    description="Queries taking too long to respond",
                    frequency=len(high_latency),
                    examples=[r.question for r in high_latency[:3]],
                    suggested_fix="Reduce top_k, enable caching, optimize retrieval",
                    priority="MEDIUM",
                )
            )

        return patterns

    def _generate_suggestions(
        self,
        all_records: List[FeedbackRecord],
        low_quality_records: List[FeedbackRecord],
        patterns: List[FailurePattern],
    ) -> List[ImprovementSuggestion]:
        """Generate improvement suggestions based on patterns."""
        suggestions = []

        # Map patterns to suggestions
        pattern_types = {p.pattern_type for p in patterns}

        if "HALLUCINATION" in pattern_types:
            suggestions.append(
                ImprovementSuggestion(
                    suggestion_type="GENERATION",
                    description="Reduce temperature and enable self-reflection to reduce hallucinations",
                    config_changes={
                        "generation.llm.temperature": 0.05,
                        "generation.validation.enabled": True,
                        "generation.self_reflection.enabled": True,
                    },
                    expected_impact="Improve faithfulness by 15-25%",
                    priority="HIGH",
                    evidence=[
                        r.feedback_id
                        for r in low_quality_records
                        if r.get_metric_value("faithfulness") is not None
                        and r.get_metric_value("faithfulness") < 0.5
                    ][:5],
                )
            )

        if "INSUFFICIENT_CONTEXT" in pattern_types:
            suggestions.append(
                ImprovementSuggestion(
                    suggestion_type="RETRIEVAL",
                    description="Increase retrieval breadth and enable query expansion",
                    config_changes={
                        "retrieval.top_k": 10,
                        "retrieval.multi_query.enabled": True,
                        "retrieval.adaptive.enabled": True,
                    },
                    expected_impact="Improve context recall by 20-30%",
                    priority="HIGH",
                    evidence=[
                        r.feedback_id
                        for r in low_quality_records
                        if r.get_metric_value("context_recall") is not None
                        and r.get_metric_value("context_recall") < 0.5
                    ][:5],
                )
            )

        if "HIGH_LATENCY" in pattern_types:
            # Calculate average latency for priority
            avg_latency = mean([r.latency_ms for r in all_records])

            suggestions.append(
                ImprovementSuggestion(
                    suggestion_type="CONFIG",
                    description="Optimize performance by reducing top_k and enabling caching",
                    config_changes={
                        "retrieval.top_k": 5,
                        "cache.enabled": True,
                        "cache.ttl_seconds": 3600,
                    },
                    expected_impact=f"Reduce latency from {avg_latency:.0f}ms to <2000ms",
                    priority="MEDIUM",
                    evidence=[
                        r.feedback_id for r in low_quality_records if r.latency_ms > 5000
                    ][:5],
                )
            )

        # Check if context precision is low (irrelevant results)
        low_precision_records = [
            r
            for r in low_quality_records
            if r.get_metric_value("context_precision") is not None
            and r.get_metric_value("context_precision") < 0.5
        ]
        if len(low_precision_records) >= 3:
            suggestions.append(
                ImprovementSuggestion(
                    suggestion_type="RETRIEVAL",
                    description="Adjust retrieval weights to favor semantic similarity",
                    config_changes={
                        "retrieval.weights.tfidf": 0.2,
                        "retrieval.weights.bm25": 0.2,
                        "retrieval.weights.embedding": 0.6,
                    },
                    expected_impact="Improve context precision by 10-20%",
                    priority="MEDIUM",
                    evidence=[r.feedback_id for r in low_precision_records[:5]],
                )
            )

        return suggestions

    def get_low_quality_responses(
        self, lookback_days: int = 7, quality_threshold: float = 0.5
    ) -> List[FeedbackRecord]:
        """
        Get low-quality responses for manual review.

        Args:
            lookback_days: Number of days to look back
            quality_threshold: Quality threshold

        Returns:
            List of low-quality feedback records
        """
        end_date = datetime.now()
        start_date = end_date - timedelta(days=lookback_days)

        records = self.load_feedback(start_date=start_date, end_date=end_date)
        low_quality = [r for r in records if r.is_low_quality(quality_threshold)]

        logger.info(
            f"Found {len(low_quality)}/{len(records)} low-quality responses in last {lookback_days} days"
        )

        return low_quality
