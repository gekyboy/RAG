"""
Report generator for RAG analytics.

Generates:
- Daily/weekly/monthly summary reports
- Quality reports (RAGAS scores, trends)
- Performance reports (latency, throughput)
- Popular queries reports
- Failed queries reports
- Export to JSON/HTML
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional

from .analytics_engine import AnalyticsEngine
from .feedback_collector import FeedbackCollector
from ..core.logger import get_logger

logger = get_logger(__name__)


class ReportGenerator:
    """
    Generate comprehensive analytics reports.

    Supports:
    - Daily/weekly/monthly reports
    - Quality reports (RAGAS metrics)
    - Performance reports (latency)
    - Popular queries analysis
    - Failed queries identification
    - JSON and HTML export

    Example:
        >>> generator = ReportGenerator()
        >>> report = generator.generate_daily_report()
        >>> generator.export_html(report, Path("report.html"))
    """

    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize report generator.

        Args:
            db_path: Path to SQLite database (default: logs/analytics.db)
        """
        self.analytics = AnalyticsEngine(db_path)
        self.feedback = FeedbackCollector(db_path)
        logger.info("Report generator initialized")

    def generate_daily_report(
        self,
        date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generate daily summary report.

        Args:
            date: Date in YYYY-MM-DD format (default: today)

        Returns:
            Dict with comprehensive daily statistics

        Example:
            >>> generator = ReportGenerator()
            >>> report = generator.generate_daily_report()
        """
        if date is None:
            date = datetime.utcnow().date().isoformat()

        # Date range for the day
        start_time = f"{date}T00:00:00Z"
        end_time = f"{date}T23:59:59Z"

        report = {
            "report_type": "daily",
            "date": date,
            "generated_at": datetime.utcnow().isoformat() + "Z",
        }

        # Volume metrics
        volume = self.analytics.get_query_volume(
            period="hour",
            start_time=start_time,
            end_time=end_time,
        )
        report["volume"] = volume

        # Quality metrics
        quality_metrics = {}
        for metric in ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]:
            trends = self.analytics.get_quality_trends(days=1, metric=metric)
            quality_metrics[metric] = trends["avg_score"]

        report["quality"] = quality_metrics

        # Performance metrics
        performance = self.analytics.get_performance_trends(days=1)
        report["performance"] = {
            "avg_latency_ms": performance["avg_latency_ms"],
            "p95_latency_ms": performance["p95_latency_ms"],
            "p99_latency_ms": performance["p99_latency_ms"],
        }

        # Feedback stats
        feedback_stats = self.feedback.get_feedback_stats(days=1)
        report["feedback"] = feedback_stats

        # Top queries
        patterns = self.analytics.get_query_patterns(limit=10)
        report["top_queries"] = patterns[:5]  # Top 5

        # Failures
        failures = self.analytics.get_failure_analysis(days=1)
        report["failures"] = {
            "total_low_quality": failures["total_low_quality"],
            "low_quality_rate": failures["low_quality_rate"],
            "common_categories": failures["common_failure_categories"][:3],
        }

        return report

    def generate_weekly_report(
        self,
        end_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generate weekly summary report.

        Args:
            end_date: End date in YYYY-MM-DD format (default: today)

        Returns:
            Dict with comprehensive weekly statistics

        Example:
            >>> generator = ReportGenerator()
            >>> report = generator.generate_weekly_report()
        """
        if end_date is None:
            end_date_obj = datetime.utcnow().date()
        else:
            end_date_obj = datetime.fromisoformat(end_date).date()

        start_date_obj = end_date_obj - timedelta(days=6)  # 7 days total

        report = {
            "report_type": "weekly",
            "start_date": start_date_obj.isoformat(),
            "end_date": end_date_obj.isoformat(),
            "generated_at": datetime.utcnow().isoformat() + "Z",
        }

        # Volume metrics
        volume = self.analytics.get_query_volume(period="day", limit=7)
        report["volume"] = volume

        # Quality trends
        quality_trends = {}
        for metric in ["faithfulness", "answer_relevancy"]:
            trends = self.analytics.get_quality_trends(days=7, metric=metric)
            quality_trends[metric] = {
                "avg_score": trends["avg_score"],
                "trend": trends["trend"],
                "time_series": trends["time_series"],
            }

        report["quality_trends"] = quality_trends

        # Performance trends
        performance = self.analytics.get_performance_trends(days=7)
        report["performance"] = performance

        # User engagement
        engagement = self.analytics.get_user_engagement(days=7)
        report["engagement"] = engagement

        # Feedback trends
        feedback_trends = self.feedback.get_feedback_trends(days=7)
        report["feedback_trends"] = feedback_trends

        # Popular queries
        patterns = self.analytics.get_query_patterns(limit=20)
        report["popular_queries"] = patterns[:10]

        # Failure analysis
        failures = self.analytics.get_failure_analysis(days=7)
        report["failures"] = failures

        return report

    def generate_monthly_report(
        self,
        year: Optional[int] = None,
        month: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Generate monthly summary report.

        Args:
            year: Year (default: current year)
            month: Month (default: current month)

        Returns:
            Dict with comprehensive monthly statistics

        Example:
            >>> generator = ReportGenerator()
            >>> report = generator.generate_monthly_report()
        """
        if year is None or month is None:
            now = datetime.utcnow()
            year = now.year
            month = now.month

        # Calculate days in month
        if month == 12:
            next_month = datetime(year + 1, 1, 1)
        else:
            next_month = datetime(year, month + 1, 1)

        current_month = datetime(year, month, 1)
        days = (next_month - current_month).days

        report = {
            "report_type": "monthly",
            "year": year,
            "month": month,
            "generated_at": datetime.utcnow().isoformat() + "Z",
        }

        # Volume metrics
        volume = self.analytics.get_query_volume(period="day", limit=days)
        report["volume"] = volume

        # Quality trends
        quality_trends = {}
        for metric in ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]:
            trends = self.analytics.get_quality_trends(days=days, metric=metric)
            quality_trends[metric] = {
                "avg_score": trends["avg_score"],
                "trend": trends["trend"],
            }

        report["quality_trends"] = quality_trends

        # Performance summary
        performance = self.analytics.get_performance_trends(days=days)
        report["performance"] = {
            "avg_latency_ms": performance["avg_latency_ms"],
            "p95_latency_ms": performance["p95_latency_ms"],
            "p99_latency_ms": performance["p99_latency_ms"],
        }

        # User engagement
        engagement = self.analytics.get_user_engagement(days=days)
        report["engagement"] = engagement

        # Feedback summary
        feedback_stats = self.feedback.get_feedback_stats(days=days)
        report["feedback"] = feedback_stats

        # Popular queries
        patterns = self.analytics.get_query_patterns(limit=50)
        report["popular_queries"] = patterns[:20]

        # Failure summary
        failures = self.analytics.get_failure_analysis(days=days)
        report["failures"] = {
            "total_low_quality": failures["total_low_quality"],
            "low_quality_rate": failures["low_quality_rate"],
        }

        return report

    def generate_quality_report(
        self,
        days: int = 7,
    ) -> Dict[str, Any]:
        """
        Generate detailed quality report.

        Args:
            days: Number of days to analyze

        Returns:
            Dict with detailed RAGAS metrics analysis

        Example:
            >>> generator = ReportGenerator()
            >>> report = generator.generate_quality_report(days=7)
        """
        report = {
            "report_type": "quality",
            "period_days": days,
            "generated_at": datetime.utcnow().isoformat() + "Z",
        }

        # All RAGAS metrics
        metrics = {}
        for metric_name in ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]:
            trends = self.analytics.get_quality_trends(days=days, metric=metric_name)
            metrics[metric_name] = trends

        report["metrics"] = metrics

        # Low quality queries
        failures = self.analytics.get_failure_analysis(days=days, low_quality_threshold=0.6)
        report["low_quality_queries"] = failures["failed_queries"][:20]

        # Quality by category
        patterns = self.analytics.get_query_patterns(limit=50)
        report["quality_by_pattern"] = patterns

        return report

    def generate_performance_report(
        self,
        days: int = 7,
    ) -> Dict[str, Any]:
        """
        Generate detailed performance report.

        Args:
            days: Number of days to analyze

        Returns:
            Dict with latency and throughput analysis

        Example:
            >>> generator = ReportGenerator()
            >>> report = generator.generate_performance_report(days=7)
        """
        report = {
            "report_type": "performance",
            "period_days": days,
            "generated_at": datetime.utcnow().isoformat() + "Z",
        }

        # Performance trends
        performance = self.analytics.get_performance_trends(days=days)
        report["latency"] = performance

        # Volume for throughput calculation
        volume = self.analytics.get_query_volume(period="hour", limit=24 * days)
        report["throughput"] = {
            "total_queries": volume["total_queries"],
            "avg_per_hour": volume["avg_per_period"],
            "peak_hour": volume["peak_period"],
        }

        return report

    def export_json(
        self,
        report: Dict[str, Any],
        output_path: Path,
    ) -> None:
        """
        Export report to JSON file.

        Args:
            report: Report dict
            output_path: Path to output JSON file

        Example:
            >>> generator = ReportGenerator()
            >>> report = generator.generate_daily_report()
            >>> generator.export_json(report, Path("report.json"))
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

        logger.info(f"Report exported to JSON: {output_path}")

    def export_html(
        self,
        report: Dict[str, Any],
        output_path: Path,
    ) -> None:
        """
        Export report to HTML file.

        Args:
            report: Report dict
            output_path: Path to output HTML file

        Example:
            >>> generator = ReportGenerator()
            >>> report = generator.generate_weekly_report()
            >>> generator.export_html(report, Path("report.html"))
        """
        html = self._generate_html(report)

        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)

        logger.info(f"Report exported to HTML: {output_path}")

    def _generate_html(self, report: Dict[str, Any]) -> str:
        """
        Generate HTML from report dict.

        Args:
            report: Report dict

        Returns:
            HTML string
        """
        report_type = report.get("report_type", "unknown")
        title = f"{report_type.title()} RAG Analytics Report"

        html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            margin: 0;
            padding: 20px;
            background: #f5f5f5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #333;
            border-bottom: 3px solid #4CAF50;
            padding-bottom: 10px;
        }}
        h2 {{
            color: #555;
            margin-top: 30px;
            border-bottom: 1px solid #ddd;
            padding-bottom: 5px;
        }}
        .metric {{
            display: inline-block;
            margin: 10px;
            padding: 15px 25px;
            background: #f9f9f9;
            border-radius: 5px;
            border-left: 4px solid #4CAF50;
        }}
        .metric-label {{
            font-size: 12px;
            color: #777;
            text-transform: uppercase;
        }}
        .metric-value {{
            font-size: 24px;
            font-weight: bold;
            color: #333;
        }}
        .trend-improving {{ color: #4CAF50; }}
        .trend-declining {{ color: #f44336; }}
        .trend-stable {{ color: #FF9800; }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        th {{
            background: #f5f5f5;
            font-weight: 600;
        }}
        .footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #ddd;
            color: #777;
            font-size: 12px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>{title}</h1>
        <p>Generated: {report.get('generated_at', 'N/A')}</p>
"""

        # Volume section
        if "volume" in report:
            volume = report["volume"]
            html += f"""
        <h2>Query Volume</h2>
        <div class="metric">
            <div class="metric-label">Total Queries</div>
            <div class="metric-value">{volume.get('total_queries', 0)}</div>
        </div>
        <div class="metric">
            <div class="metric-label">Avg per Period</div>
            <div class="metric-value">{volume.get('avg_per_period', 0)}</div>
        </div>
"""

        # Quality section
        if "quality" in report:
            quality = report["quality"]
            html += "<h2>Quality Metrics (RAGAS)</h2>"
            for metric, score in quality.items():
                html += f"""
        <div class="metric">
            <div class="metric-label">{metric.replace('_', ' ').title()}</div>
            <div class="metric-value">{score:.3f}</div>
        </div>
"""

        # Performance section
        if "performance" in report:
            perf = report["performance"]
            html += f"""
        <h2>Performance</h2>
        <div class="metric">
            <div class="metric-label">Avg Latency</div>
            <div class="metric-value">{perf.get('avg_latency_ms', 0):.0f}ms</div>
        </div>
        <div class="metric">
            <div class="metric-label">P95 Latency</div>
            <div class="metric-value">{perf.get('p95_latency_ms', 0):.0f}ms</div>
        </div>
        <div class="metric">
            <div class="metric-label">P99 Latency</div>
            <div class="metric-value">{perf.get('p99_latency_ms', 0):.0f}ms</div>
        </div>
"""

        # Feedback section
        if "feedback" in report:
            feedback = report["feedback"]
            html += f"""
        <h2>User Feedback</h2>
        <div class="metric">
            <div class="metric-label">Thumbs Up</div>
            <div class="metric-value">{feedback.get('thumbs_up', 0)}</div>
        </div>
        <div class="metric">
            <div class="metric-label">Thumbs Down</div>
            <div class="metric-value">{feedback.get('thumbs_down', 0)}</div>
        </div>
        <div class="metric">
            <div class="metric-label">Feedback Rate</div>
            <div class="metric-value">{feedback.get('feedback_rate', 0):.1f}%</div>
        </div>
"""

        # Popular queries
        if "top_queries" in report or "popular_queries" in report:
            queries = report.get("top_queries") or report.get("popular_queries", [])
            if queries:
                html += """
        <h2>Popular Queries</h2>
        <table>
            <tr>
                <th>Question</th>
                <th>Count</th>
                <th>Avg Faithfulness</th>
            </tr>
"""
                for query in queries[:10]:
                    html += f"""
            <tr>
                <td>{query.get('question', 'N/A')[:80]}...</td>
                <td>{query.get('count', 0)}</td>
                <td>{query.get('avg_faithfulness', 0):.3f if query.get('avg_faithfulness') else 'N/A'}</td>
            </tr>
"""
                html += "</table>"

        html += """
        <div class="footer">
            RAG Analytics Report - Generated by RAG Backend Agent
        </div>
    </div>
</body>
</html>
"""

        return html
