"""
FastAPI endpoints for RAG analytics.

Provides REST API for:
- Conversation search
- Volume statistics
- Quality metrics
- Performance metrics
- User feedback submission
- Report generation
"""

from datetime import datetime
from pathlib import Path
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field

from .analytics_engine import AnalyticsEngine
from .feedback_collector import FeedbackCollector
from .report_generator import ReportGenerator
from .conversation_logger import get_conversation_logger
from ..core.logger import get_logger

logger = get_logger(__name__)

# Create router
router = APIRouter(prefix="/api/analytics", tags=["analytics"])

# Initialize analytics components
_analytics_engine: Optional[AnalyticsEngine] = None
_feedback_collector: Optional[FeedbackCollector] = None
_report_generator: Optional[ReportGenerator] = None


def get_analytics_engine() -> AnalyticsEngine:
    """Get or create analytics engine instance."""
    global _analytics_engine
    if _analytics_engine is None:
        _analytics_engine = AnalyticsEngine()
    return _analytics_engine


def get_feedback_collector() -> FeedbackCollector:
    """Get or create feedback collector instance."""
    global _feedback_collector
    if _feedback_collector is None:
        _feedback_collector = FeedbackCollector()
    return _feedback_collector


def get_report_generator() -> ReportGenerator:
    """Get or create report generator instance."""
    global _report_generator
    if _report_generator is None:
        _report_generator = ReportGenerator()
    return _report_generator


# ============================================================================
# Request/Response Models
# ============================================================================


class FeedbackRequest(BaseModel):
    """User feedback submission."""
    conversation_id: int = Field(..., description="Conversation ID")
    feedback_type: str = Field(..., description="Feedback type: thumbs_up, thumbs_down, rating")
    rating: Optional[int] = Field(None, ge=1, le=5, description="Star rating (1-5)")
    comment: Optional[str] = Field(None, max_length=1000, description="Optional comment")


class VolumeStatsResponse(BaseModel):
    """Query volume statistics."""
    total_queries: int
    avg_per_period: float
    peak_period: Optional[dict]
    time_series: List[dict]


class QualityTrendsResponse(BaseModel):
    """Quality trends over time."""
    metric: str
    avg_score: float
    trend: str
    time_series: List[dict]
    period_days: int


class PerformanceResponse(BaseModel):
    """Performance metrics."""
    avg_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    time_series: List[dict]
    period_days: int


class FeedbackStatsResponse(BaseModel):
    """Feedback statistics."""
    total_conversations: int
    total_feedback: int
    thumbs_up: int
    thumbs_down: int
    avg_rating: Optional[float]
    feedback_rate: float
    period_days: int


# ============================================================================
# Analytics Endpoints
# ============================================================================


@router.get(
    "/conversations",
    summary="Get conversations grouped by session",
    description="Get conversations grouped by session_id with messages array",
)
async def get_conversations(
    limit: int = Query(50, ge=1, le=500, description="Maximum sessions to return"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    start_date: Optional[str] = Query(None, alias="startDate", description="Start date filter (ISO format)"),
    end_date: Optional[str] = Query(None, alias="endDate", description="End date filter (ISO format)"),
    has_rating: Optional[bool] = Query(None, alias="hasRating", description="Filter by feedback rating presence"),
    session_id: Optional[str] = Query(None, alias="sessionId", description="Filter by specific session ID"),
):
    """
    Get conversations grouped by session_id.

    Returns conversations in format expected by frontend:
    {
      "conversations": [
        {
          "session_id": "abc123",
          "messages": [
            {"role": "user", "content": "...", "timestamp": "...", "feedback": null},
            {"role": "assistant", "content": "...", "timestamp": "...", "metadata": {...}}
          ],
          "created_at": "2025-01-01T...",
          "updated_at": "2025-01-01T...",
          "metadata": {}
        }
      ],
      "total": 100
    }

    Example:
        GET /api/analytics/conversations?limit=10&hasRating=true
    """
    try:
        conv_logger = get_conversation_logger()

        # Query database
        with conv_logger._get_connection() as conn:
            cursor = conn.cursor()

            # Build query
            query = """
                SELECT
                    session_id,
                    question,
                    answer,
                    timestamp,
                    metadata,
                    contexts,
                    faithfulness,
                    answer_relevancy,
                    context_precision,
                    context_recall,
                    latency_ms,
                    error,
                    feedback_type,
                    feedback_rating,
                    feedback_comment
                FROM conversations
                WHERE 1=1
            """
            params = []

            if session_id:
                query += " AND session_id = ?"
                params.append(session_id)
            if start_date:
                query += " AND datetime(timestamp) >= datetime(?)"
                params.append(start_date)
            if end_date:
                query += " AND datetime(timestamp) <= datetime(?)"
                params.append(end_date)
            if has_rating is not None:
                if has_rating:
                    query += " AND feedback_rating IS NOT NULL"
                else:
                    query += " AND feedback_rating IS NULL"

            # Get total count of unique sessions
            count_query = f"SELECT COUNT(DISTINCT session_id) FROM ({query})"
            cursor.execute(count_query, params)
            total = cursor.fetchone()[0]

            # Order by timestamp descending
            query += " ORDER BY timestamp DESC"

            cursor.execute(query, params)
            rows = cursor.fetchall()

            # Group conversations by session_id
            sessions_dict = {}
            for row in rows:
                row_dict = dict(row)
                sid = row_dict["session_id"]

                if sid not in sessions_dict:
                    sessions_dict[sid] = {
                        "session_id": sid,
                        "messages": [],
                        "created_at": row_dict["timestamp"],
                        "updated_at": row_dict["timestamp"],
                        "metadata": {}
                    }

                # Add user message
                sessions_dict[sid]["messages"].append({
                    "role": "user",
                    "content": row_dict["question"],
                    "timestamp": row_dict["timestamp"],
                    "feedback": None
                })

                # Add assistant message
                feedback = None
                if row_dict.get("feedback_type"):
                    feedback = {
                        "type": row_dict["feedback_type"],
                        "rating": row_dict.get("feedback_rating"),
                        "thumbs": row_dict["feedback_type"] in ["thumbs_up", "thumbs_down"],
                        "comment": row_dict.get("feedback_comment")
                    }

                sessions_dict[sid]["messages"].append({
                    "role": "assistant",
                    "content": row_dict["answer"],
                    "timestamp": row_dict["timestamp"],
                    "feedback": feedback,
                    "metadata": {
                        "faithfulness": row_dict.get("faithfulness"),
                        "answer_relevancy": row_dict.get("answer_relevancy"),
                        "context_precision": row_dict.get("context_precision"),
                        "latency_ms": row_dict.get("latency_ms"),
                        "error": row_dict.get("error")
                    }
                })

                # Update timestamps
                if row_dict["timestamp"] < sessions_dict[sid]["created_at"]:
                    sessions_dict[sid]["created_at"] = row_dict["timestamp"]
                if row_dict["timestamp"] > sessions_dict[sid]["updated_at"]:
                    sessions_dict[sid]["updated_at"] = row_dict["timestamp"]

            # Convert to list and apply pagination
            conversations_list = list(sessions_dict.values())
            # Sort by updated_at descending
            conversations_list.sort(key=lambda x: x["updated_at"], reverse=True)
            paginated = conversations_list[offset:offset+limit]

            return {
                "conversations": paginated,
                "total": total
            }

    except Exception as e:
        logger.error(f"Failed to get conversations: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get(
    "/conversations/{session_id}",
    summary="Get single conversation by session ID",
    description="Get conversation details by session_id",
)
async def get_conversation(
    session_id: str,
):
    """
    Get single conversation by session_id.

    Returns messages array with user/assistant exchanges.

    Example:
        GET /api/analytics/conversations/abc123
    """
    try:
        conv_logger = get_conversation_logger()

        with conv_logger._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM conversations
                WHERE session_id = ?
                ORDER BY timestamp ASC
            """, (session_id,))

            rows = cursor.fetchall()
            if not rows:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Conversation {session_id} not found"
                )

            messages = []
            for row in rows:
                row_dict = dict(row)

                # User message
                messages.append({
                    "role": "user",
                    "content": row_dict["question"],
                    "timestamp": row_dict["timestamp"],
                    "feedback": None
                })

                # Assistant message with feedback
                feedback = None
                if row_dict.get("feedback_type"):
                    feedback = {
                        "type": row_dict["feedback_type"],
                        "rating": row_dict.get("feedback_rating"),
                        "thumbs": row_dict["feedback_type"] in ["thumbs_up", "thumbs_down"],
                        "comment": row_dict.get("feedback_comment")
                    }

                messages.append({
                    "role": "assistant",
                    "content": row_dict["answer"],
                    "timestamp": row_dict["timestamp"],
                    "feedback": feedback,
                    "metadata": {
                        "faithfulness": row_dict.get("faithfulness"),
                        "answer_relevancy": row_dict.get("answer_relevancy"),
                        "context_precision": row_dict.get("context_precision"),
                        "latency_ms": row_dict.get("latency_ms"),
                        "error": row_dict.get("error")
                    }
                })

            first_row = dict(rows[0])
            last_row = dict(rows[-1])

            return {
                "session_id": session_id,
                "messages": messages,
                "created_at": first_row["timestamp"],
                "updated_at": last_row["timestamp"],
                "metadata": {}
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get conversation {session_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get(
    "/volume",
    response_model=VolumeStatsResponse,
    summary="Get query volume statistics",
    description="Get query volume metrics by hour/day/week",
)
async def get_volume_stats(
    period: str = Query("hour", description="Time period: hour, day, week"),
    start_time: Optional[str] = Query(None, description="Start timestamp (ISO format)"),
    end_time: Optional[str] = Query(None, description="End timestamp (ISO format)"),
    limit: int = Query(100, ge=1, le=1000, description="Max data points"),
):
    """
    Get query volume statistics.

    Returns time-series data showing query volume over time.

    Example:
        GET /api/analytics/volume?period=day&limit=30
    """
    try:
        engine = get_analytics_engine()
        volume = engine.get_query_volume(
            period=period,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
        )
        return volume

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Failed to get volume stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve volume statistics: {str(e)}"
        )


@router.get(
    "/quality",
    response_model=QualityTrendsResponse,
    summary="Get quality metrics over time",
    description="Get RAGAS quality metrics trends",
)
async def get_quality_trends(
    metric: str = Query("faithfulness", description="Metric: faithfulness, answer_relevancy, context_precision, context_recall"),
    days: int = Query(7, ge=1, le=90, description="Number of days to analyze"),
):
    """
    Get quality metric trends over time.

    Tracks RAGAS metrics to identify quality improvements or degradations.

    Example:
        GET /api/analytics/quality?metric=faithfulness&days=7
    """
    try:
        engine = get_analytics_engine()
        trends = engine.get_quality_trends(days=days, metric=metric)
        return trends

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Failed to get quality trends: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve quality trends: {str(e)}"
        )


@router.get(
    "/performance",
    response_model=PerformanceResponse,
    summary="Get performance metrics",
    description="Get latency and throughput metrics",
)
async def get_performance_metrics(
    days: int = Query(7, ge=1, le=90, description="Number of days to analyze"),
):
    """
    Get performance metrics over time.

    Returns latency percentiles (P50, P95, P99) and time-series data.

    Example:
        GET /api/analytics/performance?days=7
    """
    try:
        engine = get_analytics_engine()
        performance = engine.get_performance_trends(days=days)
        return performance

    except Exception as e:
        logger.error(f"Failed to get performance metrics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve performance metrics: {str(e)}"
        )


@router.get(
    "/patterns",
    summary="Get query patterns",
    description="Get most common query patterns",
)
async def get_query_patterns(
    limit: int = Query(20, ge=1, le=100, description="Maximum patterns to return"),
    min_count: int = Query(2, ge=1, description="Minimum occurrence count"),
):
    """
    Get most common query patterns.

    Identifies frequently asked questions and their quality metrics.

    Example:
        GET /api/analytics/patterns?limit=10&min_count=2
    """
    try:
        engine = get_analytics_engine()
        patterns = engine.get_query_patterns(limit=limit, min_count=min_count)
        return {"patterns": patterns}

    except Exception as e:
        logger.error(f"Failed to get query patterns: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve query patterns: {str(e)}"
        )


@router.get(
    "/engagement",
    summary="Get user engagement metrics",
    description="Get session and user engagement statistics",
)
async def get_engagement_metrics(
    days: int = Query(7, ge=1, le=90, description="Number of days to analyze"),
):
    """
    Get user engagement metrics.

    Returns session counts, user counts, and engagement rates.

    Example:
        GET /api/analytics/engagement?days=7
    """
    try:
        engine = get_analytics_engine()
        engagement = engine.get_user_engagement(days=days)
        return engagement

    except Exception as e:
        logger.error(f"Failed to get engagement metrics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve engagement metrics: {str(e)}"
        )


@router.get(
    "/failures",
    summary="Get failure analysis",
    description="Analyze low-quality responses",
)
async def get_failure_analysis(
    days: int = Query(7, ge=1, le=90, description="Number of days to analyze"),
    threshold: float = Query(0.5, ge=0.0, le=1.0, description="Low quality threshold"),
):
    """
    Analyze failed or low-quality queries.

    Identifies queries that produced low-quality responses for improvement.

    Example:
        GET /api/analytics/failures?days=7&threshold=0.5
    """
    try:
        engine = get_analytics_engine()
        failures = engine.get_failure_analysis(days=days, low_quality_threshold=threshold)
        return failures

    except Exception as e:
        logger.error(f"Failed to get failure analysis: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve failure analysis: {str(e)}"
        )


# ============================================================================
# Feedback Endpoints
# ============================================================================


@router.post(
    "/feedback",
    status_code=status.HTTP_201_CREATED,
    summary="Submit user feedback",
    description="Submit feedback for a conversation",
)
async def submit_feedback(request: FeedbackRequest):
    """
    Submit user feedback on a conversation.

    Supports:
    - thumbs_up: Positive feedback
    - thumbs_down: Negative feedback
    - rating: 1-5 star rating with optional comment

    Example:
        POST /api/analytics/feedback
        {
            "conversation_id": 123,
            "feedback_type": "thumbs_up"
        }
    """
    try:
        collector = get_feedback_collector()
        success = collector.add_feedback(
            conversation_id=request.conversation_id,
            feedback_type=request.feedback_type,
            rating=request.rating,
            comment=request.comment,
        )

        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Conversation {request.conversation_id} not found"
            )

        return {
            "status": "ok",
            "message": "Feedback submitted successfully",
            "conversation_id": request.conversation_id,
        }

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to submit feedback: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to submit feedback: {str(e)}"
        )


@router.get(
    "/feedback/stats",
    response_model=FeedbackStatsResponse,
    summary="Get feedback statistics",
    description="Get aggregated feedback metrics",
)
async def get_feedback_stats(
    days: int = Query(7, ge=1, le=90, description="Number of days to analyze"),
):
    """
    Get feedback statistics.

    Returns counts of thumbs up/down, average rating, and feedback rate.

    Example:
        GET /api/analytics/feedback/stats?days=7
    """
    try:
        collector = get_feedback_collector()
        stats = collector.get_feedback_stats(days=days)
        return stats

    except Exception as e:
        logger.error(f"Failed to get feedback stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve feedback statistics: {str(e)}"
        )


@router.get(
    "/feedback/low-rated",
    summary="Get low-rated responses",
    description="Get conversations with low ratings",
)
async def get_low_rated_responses(
    days: int = Query(7, ge=1, le=90, description="Number of days"),
    max_rating: int = Query(2, ge=1, le=5, description="Maximum rating to include"),
    limit: int = Query(50, ge=1, le=200, description="Maximum results"),
):
    """
    Get low-rated responses for improvement.

    Returns conversations with ratings at or below the threshold.

    Example:
        GET /api/analytics/feedback/low-rated?max_rating=2&limit=20
    """
    try:
        collector = get_feedback_collector()
        low_rated = collector.get_low_rated_responses(
            days=days,
            max_rating=max_rating,
            limit=limit,
        )
        return {"low_rated_responses": low_rated}

    except Exception as e:
        logger.error(f"Failed to get low-rated responses: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve low-rated responses: {str(e)}"
        )


# ============================================================================
# Report Endpoints
# ============================================================================


@router.get(
    "/reports/daily",
    summary="Generate daily report",
    description="Generate comprehensive daily analytics report",
)
async def generate_daily_report(
    date: Optional[str] = Query(None, description="Date (YYYY-MM-DD, default: today)"),
):
    """
    Generate daily summary report.

    Includes volume, quality, performance, and feedback metrics.

    Example:
        GET /api/analytics/reports/daily
        GET /api/analytics/reports/daily?date=2025-01-15
    """
    try:
        generator = get_report_generator()
        report = generator.generate_daily_report(date=date)
        return report

    except Exception as e:
        logger.error(f"Failed to generate daily report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate daily report: {str(e)}"
        )


@router.get(
    "/reports/weekly",
    summary="Generate weekly report",
    description="Generate comprehensive weekly analytics report",
)
async def generate_weekly_report(
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD, default: today)"),
):
    """
    Generate weekly summary report.

    Includes trends, patterns, and comparative analysis.

    Example:
        GET /api/analytics/reports/weekly
    """
    try:
        generator = get_report_generator()
        report = generator.generate_weekly_report(end_date=end_date)
        return report

    except Exception as e:
        logger.error(f"Failed to generate weekly report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate weekly report: {str(e)}"
        )


@router.get(
    "/reports/monthly",
    summary="Generate monthly report",
    description="Generate comprehensive monthly analytics report",
)
async def generate_monthly_report(
    year: Optional[int] = Query(None, description="Year (default: current)"),
    month: Optional[int] = Query(None, ge=1, le=12, description="Month (default: current)"),
):
    """
    Generate monthly summary report.

    Includes comprehensive monthly statistics and trends.

    Example:
        GET /api/analytics/reports/monthly
        GET /api/analytics/reports/monthly?year=2025&month=1
    """
    try:
        generator = get_report_generator()
        report = generator.generate_monthly_report(year=year, month=month)
        return report

    except Exception as e:
        logger.error(f"Failed to generate monthly report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate monthly report: {str(e)}"
        )


@router.get(
    "/reports/quality",
    summary="Generate quality report",
    description="Generate detailed quality analysis report",
)
async def generate_quality_report(
    days: int = Query(7, ge=1, le=90, description="Number of days to analyze"),
):
    """
    Generate detailed quality report.

    Focus on RAGAS metrics and quality trends.

    Example:
        GET /api/analytics/reports/quality?days=7
    """
    try:
        generator = get_report_generator()
        report = generator.generate_quality_report(days=days)
        return report

    except Exception as e:
        logger.error(f"Failed to generate quality report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate quality report: {str(e)}"
        )


@router.get(
    "/reports/performance",
    summary="Generate performance report",
    description="Generate detailed performance analysis report",
)
async def generate_performance_report(
    days: int = Query(7, ge=1, le=90, description="Number of days to analyze"),
):
    """
    Generate detailed performance report.

    Focus on latency and throughput metrics.

    Example:
        GET /api/analytics/reports/performance?days=7
    """
    try:
        generator = get_report_generator()
        report = generator.generate_performance_report(days=days)
        return report

    except Exception as e:
        logger.error(f"Failed to generate performance report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate performance report: {str(e)}"
        )


@router.get("/top-queries")
async def get_top_queries(
    limit: int = Query(10, ge=1, le=100, description="Number of top queries")
):
    """Get most common queries with statistics."""
    try:
        engine = get_analytics_engine()
        queries = engine.get_top_queries(limit)
        return {"queries": queries, "total": len(queries)}
    except Exception as e:
        logger.error(f"Failed to get top queries: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/failed-queries")
async def get_failed_queries(
    limit: int = Query(20, ge=1, le=100, description="Number of failed queries")
):
    """Get recent failed queries."""
    try:
        engine = get_analytics_engine()
        queries = engine.get_failed_queries(limit)
        return {"queries": queries, "total": len(queries)}
    except Exception as e:
        logger.error(f"Failed to get failed queries: {e}")
        raise HTTPException(status_code=500, detail=str(e))
