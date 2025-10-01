"""
Improvement API endpoints for self-improvement pipeline.

Provides REST endpoints for:
- Feedback collection and analysis
- Drift detection and alerts
- Auto-tuning triggers
- Improvement history and rollback
"""

from typing import Dict, List, Any, Optional
from pathlib import Path
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from datetime import datetime

from ..core.logger import get_logger
from ..improvement.feedback_loop import FeedbackLoop, FeedbackAnalysis
from ..improvement.drift_detector import DriftDetector, DriftReport
from ..improvement.auto_tuner import AutoTuner, TuningReport, HyperparameterSpace
from ..improvement.improvement_tracker import (
    ImprovementTracker,
    ImprovementRecord,
    RollbackRecord,
)
from ..evaluation.metrics import MetricResult

logger = get_logger(__name__)

# ============================================================================
# Request/Response Models
# ============================================================================


class FeedbackRequest(BaseModel):
    """Request to record user feedback."""

    feedback_id: str = Field(description="Unique feedback ID")
    session_id: str = Field(description="Session ID")
    question: str = Field(description="User question")
    answer: str = Field(description="Generated answer")
    contexts: List[str] = Field(description="Retrieved contexts")
    latency_ms: float = Field(description="Query latency")
    config_snapshot: Dict[str, Any] = Field(description="Config snapshot")

    # Explicit feedback (optional)
    rating: Optional[int] = Field(default=None, description="Rating 1-5")
    thumbs: Optional[str] = Field(default=None, description="up/down")
    comment: Optional[str] = Field(default=None, description="User comment")

    # Implicit signals
    query_abandoned: bool = Field(default=False)
    query_reformulated: bool = Field(default=False)
    time_to_feedback_sec: Optional[float] = Field(default=None)

    # RAGAS metrics (optional)
    ragas_metrics: Optional[List[MetricResult]] = Field(default=None)


class FeedbackAnalysisResponse(BaseModel):
    """Response with feedback analysis."""

    period_start: datetime
    period_end: datetime
    total_feedback: int
    low_quality_count: int
    low_quality_rate: float
    avg_faithfulness: float
    avg_answer_relevancy: float
    avg_context_precision: float
    avg_context_recall: float
    avg_latency_ms: float
    avg_rating: Optional[float]
    thumbs_up_rate: Optional[float]
    failure_patterns_count: int
    improvement_suggestions_count: int


class DriftStatusResponse(BaseModel):
    """Response with drift detection status."""

    status: str = Field(description="HEALTHY/DEGRADED/CRITICAL")
    alerts_count: int
    critical_alerts: int
    warning_alerts: int
    metric_deltas: Dict[str, float]


class TuneRequest(BaseModel):
    """Request to trigger auto-tuning."""

    method: str = Field(
        default="BAYESIAN", description="Optimization method: BAYESIAN/GRID/RANDOM"
    )
    max_trials: int = Field(default=20, description="Maximum trials")
    custom_search_space: Optional[List[HyperparameterSpace]] = Field(
        default=None, description="Custom search space"
    )
    auto_deploy: bool = Field(default=False, description="Auto-deploy if improved")


class TuningStatusResponse(BaseModel):
    """Response with tuning status."""

    status: str = Field(description="RUNNING/COMPLETED/FAILED")
    method: str
    trials_completed: int
    best_score: Optional[float] = Field(default=None)
    improvement: Optional[float] = Field(default=None)
    should_deploy: bool


class RollbackRequest(BaseModel):
    """Request to rollback configuration."""

    target_version: int = Field(description="Version to rollback to")
    reason: str = Field(description="Rollback reason")
    rolled_back_by: str = Field(default="admin")


class ImprovementHistoryResponse(BaseModel):
    """Response with improvement history."""

    current_version: int
    total_improvements: int
    total_rollbacks: int
    successful_improvements: int
    recent_improvements: List[Dict[str, Any]]


# ============================================================================
# Router Setup
# ============================================================================

router = APIRouter(prefix="/api/improvement", tags=["Self-Improvement"])

# Global state (initialized by main app)
_feedback_loop: Optional[FeedbackLoop] = None
_drift_detector: Optional[DriftDetector] = None
_auto_tuner: Optional[AutoTuner] = None
_improvement_tracker: Optional[ImprovementTracker] = None


def initialize_improvement_system(
    storage_path: Path,
    config_path: Path,
    test_set_path: Path,
    corpus_path: Path,
) -> None:
    """
    Initialize improvement system components.

    Args:
        storage_path: Base storage path for improvement data
        config_path: Current config path
        test_set_path: Test set for evaluation
        corpus_path: Corpus path
    """
    global _feedback_loop, _drift_detector, _auto_tuner, _improvement_tracker

    storage_path = Path(storage_path)

    _feedback_loop = FeedbackLoop(storage_path=storage_path / "feedback")
    _drift_detector = DriftDetector(storage_path=storage_path / "drift")
    _auto_tuner = AutoTuner(
        base_config_path=config_path,
        test_set_path=test_set_path,
        corpus_path=corpus_path,
    )
    _improvement_tracker = ImprovementTracker(storage_path=storage_path / "tracker")

    logger.info("Improvement system initialized")


# ============================================================================
# Feedback Endpoints
# ============================================================================


@router.post("/feedback", status_code=status.HTTP_201_CREATED)
async def record_feedback(request: FeedbackRequest) -> Dict[str, str]:
    """
    Record user feedback.

    Records both explicit feedback (ratings, thumbs) and implicit signals
    (abandonment, reformulation) along with RAGAS metrics.
    """
    if not _feedback_loop:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Feedback system not initialized",
        )

    try:
        record = _feedback_loop.record_feedback(
            feedback_id=request.feedback_id,
            session_id=request.session_id,
            question=request.question,
            answer=request.answer,
            contexts=request.contexts,
            latency_ms=request.latency_ms,
            config_snapshot=request.config_snapshot,
            rating=request.rating,
            thumbs=request.thumbs,
            comment=request.comment,
            query_abandoned=request.query_abandoned,
            query_reformulated=request.query_reformulated,
            time_to_feedback_sec=request.time_to_feedback_sec,
            ragas_metrics=request.ragas_metrics,
        )

        return {
            "status": "recorded",
            "feedback_id": record.feedback_id,
            "timestamp": record.timestamp.isoformat(),
        }

    except Exception as e:
        logger.error(f"Failed to record feedback: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to record feedback: {str(e)}",
        )


@router.get("/feedback-summary", response_model=FeedbackAnalysisResponse)
async def get_feedback_summary(lookback_days: int = 7) -> FeedbackAnalysisResponse:
    """
    Get feedback analysis summary.

    Analyzes feedback from the last N days and returns:
    - Quality metrics statistics
    - Low-quality response rate
    - User satisfaction metrics
    - Failure patterns count
    - Improvement suggestions count
    """
    if not _feedback_loop:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Feedback system not initialized",
        )

    try:
        analysis = _feedback_loop.analyze_feedback(lookback_days=lookback_days)

        return FeedbackAnalysisResponse(
            period_start=analysis.period_start,
            period_end=analysis.period_end,
            total_feedback=analysis.total_feedback,
            low_quality_count=analysis.low_quality_count,
            low_quality_rate=analysis.low_quality_rate,
            avg_faithfulness=analysis.avg_faithfulness,
            avg_answer_relevancy=analysis.avg_answer_relevancy,
            avg_context_precision=analysis.avg_context_precision,
            avg_context_recall=analysis.avg_context_recall,
            avg_latency_ms=analysis.avg_latency_ms,
            avg_rating=analysis.avg_rating,
            thumbs_up_rate=analysis.thumbs_up_rate,
            failure_patterns_count=len(analysis.failure_patterns),
            improvement_suggestions_count=len(analysis.improvement_suggestions),
        )

    except Exception as e:
        logger.error(f"Failed to analyze feedback: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to analyze feedback: {str(e)}",
        )


@router.get("/feedback-analysis")
async def get_detailed_feedback_analysis(lookback_days: int = 7) -> FeedbackAnalysis:
    """
    Get detailed feedback analysis including patterns and suggestions.

    Returns full FeedbackAnalysis with:
    - Failure patterns
    - Improvement suggestions with evidence
    - Detailed metrics
    """
    if not _feedback_loop:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Feedback system not initialized",
        )

    try:
        analysis = _feedback_loop.analyze_feedback(lookback_days=lookback_days)
        return analysis

    except Exception as e:
        logger.error(f"Failed to analyze feedback: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to analyze feedback: {str(e)}",
        )


# ============================================================================
# Drift Detection Endpoints
# ============================================================================


@router.get("/drift-status", response_model=DriftStatusResponse)
async def get_drift_status(
    baseline_days: int = 14, current_days: int = 1
) -> DriftStatusResponse:
    """
    Get drift detection status.

    Compares current metrics (last N days) to baseline (previous M days)
    and detects statistical drift.

    Args:
        baseline_days: Number of days for baseline window
        current_days: Number of days for current window
    """
    if not _drift_detector:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Drift detector not initialized",
        )

    try:
        report = _drift_detector.detect_drift(
            baseline_days=baseline_days, current_days=current_days
        )

        critical_alerts = sum(1 for a in report.alerts if a.severity == "CRITICAL")
        warning_alerts = sum(1 for a in report.alerts if a.severity == "WARNING")

        return DriftStatusResponse(
            status=report.status,
            alerts_count=len(report.alerts),
            critical_alerts=critical_alerts,
            warning_alerts=warning_alerts,
            metric_deltas=report.metric_deltas,
        )

    except Exception as e:
        logger.error(f"Failed to detect drift: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to detect drift: {str(e)}",
        )


@router.get("/drift-report")
async def get_drift_report(
    baseline_days: int = 14, current_days: int = 1
) -> DriftReport:
    """
    Get detailed drift detection report.

    Returns full DriftReport with:
    - Baseline and current windows
    - All alerts with root causes and recommendations
    - Metric deltas
    """
    if not _drift_detector:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Drift detector not initialized",
        )

    try:
        report = _drift_detector.detect_drift(
            baseline_days=baseline_days, current_days=current_days
        )
        return report

    except Exception as e:
        logger.error(f"Failed to detect drift: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to detect drift: {str(e)}",
        )


# ============================================================================
# Auto-Tuning Endpoints
# ============================================================================


@router.post("/tune", response_model=TuningStatusResponse)
async def trigger_tuning(request: TuneRequest) -> TuningStatusResponse:
    """
    Trigger auto-tuning of hyperparameters.

    Runs optimization (Bayesian or Grid Search) to find best configuration.
    Optionally auto-deploys if improvement exceeds threshold.

    Args:
        request: Tuning configuration
    """
    if not _auto_tuner:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Auto-tuner not initialized",
        )

    try:
        logger.info(
            f"Starting auto-tuning: method={request.method}, "
            f"max_trials={request.max_trials}"
        )

        # Run tuning based on method
        if request.method == "BAYESIAN":
            report = _auto_tuner.bayesian_optimization(
                search_space=request.custom_search_space,
                max_trials=request.max_trials,
            )
        elif request.method == "GRID":
            report = _auto_tuner.grid_search(
                search_space=request.custom_search_space,
                max_trials=request.max_trials,
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown method: {request.method}",
            )

        # Check if should deploy
        should_deploy = _auto_tuner.should_deploy(report)

        # Auto-deploy if requested and approved
        if request.auto_deploy and should_deploy:
            logger.info("Auto-deploying improved configuration...")
            # TODO: Implement deployment logic with ImprovementTracker
            # This would involve recording the improvement and updating config

        return TuningStatusResponse(
            status="COMPLETED",
            method=report.method,
            trials_completed=report.num_trials,
            best_score=report.best_trial.combined_score,
            improvement=report.improvement,
            should_deploy=should_deploy,
        )

    except Exception as e:
        logger.error(f"Auto-tuning failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Auto-tuning failed: {str(e)}",
        )


# ============================================================================
# Improvement History Endpoints
# ============================================================================


@router.get("/history", response_model=ImprovementHistoryResponse)
async def get_improvement_history(limit: int = 10) -> ImprovementHistoryResponse:
    """
    Get improvement history.

    Returns recent configuration improvements with metrics.

    Args:
        limit: Number of recent improvements to return
    """
    if not _improvement_tracker:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Improvement tracker not initialized",
        )

    try:
        timeline_summary = _improvement_tracker.export_timeline_summary()

        recent = timeline_summary["improvements"][-limit:] if limit else timeline_summary["improvements"]

        return ImprovementHistoryResponse(
            current_version=timeline_summary["current_version"],
            total_improvements=timeline_summary["total_improvements"],
            total_rollbacks=timeline_summary["total_rollbacks"],
            successful_improvements=timeline_summary["successful_improvements"],
            recent_improvements=recent,
        )

    except Exception as e:
        logger.error(f"Failed to get improvement history: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get improvement history: {str(e)}",
        )


@router.get("/timeline")
async def get_timeline() -> Dict[str, Any]:
    """
    Get full improvement timeline.

    Returns complete timeline with all improvements and rollbacks.
    """
    if not _improvement_tracker:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Improvement tracker not initialized",
        )

    try:
        return _improvement_tracker.export_timeline_summary()

    except Exception as e:
        logger.error(f"Failed to get timeline: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get timeline: {str(e)}",
        )


@router.post("/rollback")
async def rollback_config(request: RollbackRequest) -> Dict[str, Any]:
    """
    Rollback to a previous configuration version.

    Args:
        request: Rollback configuration
    """
    if not _improvement_tracker:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Improvement tracker not initialized",
        )

    try:
        logger.info(
            f"Rolling back to version {request.target_version}: {request.reason}"
        )

        config = _improvement_tracker.rollback(
            target_version=request.target_version,
            reason=request.reason,
            rolled_back_by=request.rolled_back_by,
        )

        return {
            "status": "rolled_back",
            "target_version": request.target_version,
            "current_version": _improvement_tracker.timeline.current_version,
            "timestamp": datetime.now().isoformat(),
        }

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(e)
        )
    except Exception as e:
        logger.error(f"Rollback failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Rollback failed: {str(e)}",
        )


@router.get("/metric-trend/{metric_name}")
async def get_metric_trend(metric_name: str, lookback_days: int = 30) -> List[Dict[str, Any]]:
    """
    Get trend for a specific metric across versions.

    Args:
        metric_name: Metric name (e.g., 'faithfulness')
        lookback_days: Number of days to look back
    """
    if not _improvement_tracker:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Improvement tracker not initialized",
        )

    try:
        trend = _improvement_tracker.get_metric_trend(metric_name)
        return trend

    except Exception as e:
        logger.error(f"Failed to get metric trend: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get metric trend: {str(e)}",
        )
