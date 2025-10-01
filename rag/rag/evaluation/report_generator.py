"""
HTML Report Generator for Evaluation Results.

Generates human-readable HTML reports from evaluation metrics.
"""

from pathlib import Path
from datetime import datetime
from typing import Optional

from .metrics import EvaluationMetrics, RegressionResult, ABComparisonResult


class ReportGenerator:
    """Generate HTML reports from evaluation results."""

    @staticmethod
    def generate_evaluation_report(
        metrics: EvaluationMetrics,
        output_path: Path,
    ) -> None:
        """
        Generate HTML report for evaluation metrics.

        Args:
            metrics: Evaluation metrics
            output_path: Path to save HTML report
        """
        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>RAG Evaluation Report - {metrics.config_name}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
        }}
        .header h1 {{
            margin: 0 0 10px 0;
        }}
        .header .meta {{
            opacity: 0.9;
            font-size: 14px;
        }}
        .section {{
            background: white;
            padding: 25px;
            margin-bottom: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .section h2 {{
            margin-top: 0;
            color: #333;
            border-bottom: 2px solid #667eea;
            padding-bottom: 10px;
        }}
        .metrics-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 15px;
            margin-top: 20px;
        }}
        .metric-card {{
            background: #f8f9fa;
            padding: 20px;
            border-radius: 8px;
            border-left: 4px solid #667eea;
        }}
        .metric-card .label {{
            font-size: 14px;
            color: #666;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        .metric-card .value {{
            font-size: 32px;
            font-weight: bold;
            color: #333;
            margin: 10px 0;
        }}
        .metric-card .description {{
            font-size: 12px;
            color: #888;
        }}
        .score-bar {{
            width: 100%;
            height: 8px;
            background: #e0e0e0;
            border-radius: 4px;
            overflow: hidden;
            margin-top: 10px;
        }}
        .score-bar-fill {{
            height: 100%;
            background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
            transition: width 0.3s ease;
        }}
        .good {{ border-left-color: #10b981; }}
        .warning {{ border-left-color: #f59e0b; }}
        .bad {{ border-left-color: #ef4444; }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #e0e0e0;
        }}
        th {{
            background: #f8f9fa;
            font-weight: 600;
            color: #333;
        }}
        .footer {{
            text-align: center;
            color: #888;
            margin-top: 40px;
            font-size: 14px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>RAG Evaluation Report</h1>
        <div class="meta">
            Configuration: {metrics.config_name} |
            Date: {metrics.timestamp.strftime("%Y-%m-%d %H:%M:%S")} |
            Questions: {metrics.num_questions}
            {f"| Commit: {metrics.git_commit[:8]}" if metrics.git_commit else ""}
        </div>
    </div>

    <div class="section">
        <h2>Quality Metrics (RAGAS)</h2>
        <div class="metrics-grid">
            <div class="metric-card {ReportGenerator._get_score_class(metrics.faithfulness)}">
                <div class="label">Faithfulness</div>
                <div class="value">{metrics.faithfulness:.3f}</div>
                <div class="score-bar">
                    <div class="score-bar-fill" style="width: {metrics.faithfulness * 100}%"></div>
                </div>
                <div class="description">Answer grounded in context</div>
            </div>
            <div class="metric-card {ReportGenerator._get_score_class(metrics.answer_relevancy)}">
                <div class="label">Answer Relevancy</div>
                <div class="value">{metrics.answer_relevancy:.3f}</div>
                <div class="score-bar">
                    <div class="score-bar-fill" style="width: {metrics.answer_relevancy * 100}%"></div>
                </div>
                <div class="description">Answer addresses question</div>
            </div>
            <div class="metric-card {ReportGenerator._get_score_class(metrics.context_precision)}">
                <div class="label">Context Precision</div>
                <div class="value">{metrics.context_precision:.3f}</div>
                <div class="score-bar">
                    <div class="score-bar-fill" style="width: {metrics.context_precision * 100}%"></div>
                </div>
                <div class="description">Quality of retrieved contexts</div>
            </div>
            <div class="metric-card {ReportGenerator._get_score_class(metrics.context_recall)}">
                <div class="label">Context Recall</div>
                <div class="value">{metrics.context_recall:.3f}</div>
                <div class="score-bar">
                    <div class="score-bar-fill" style="width: {metrics.context_recall * 100}%"></div>
                </div>
                <div class="description">Sufficient context retrieved</div>
            </div>
        </div>
    </div>

    <div class="section">
        <h2>Performance Metrics</h2>
        <div class="metrics-grid">
            <div class="metric-card">
                <div class="label">Average Latency</div>
                <div class="value">{metrics.avg_latency_ms:.1f}ms</div>
                <div class="description">Mean query latency</div>
            </div>
            <div class="metric-card">
                <div class="label">P95 Latency</div>
                <div class="value">{metrics.p95_latency_ms:.1f}ms</div>
                <div class="description">95th percentile</div>
            </div>
            <div class="metric-card">
                <div class="label">P99 Latency</div>
                <div class="value">{metrics.p99_latency_ms:.1f}ms</div>
                <div class="description">99th percentile</div>
            </div>
        </div>
    </div>

    <div class="section">
        <h2>Individual Question Results</h2>
        <table>
            <thead>
                <tr>
                    <th>Question ID</th>
                    <th>Faithfulness</th>
                    <th>Relevancy</th>
                    <th>Precision</th>
                    <th>Recall</th>
                    <th>Latency</th>
                </tr>
            </thead>
            <tbody>
"""

        for q in metrics.questions[:50]:  # Limit to first 50 questions
            metric_values = {m.name: m.value for m in q.metrics}
            html += f"""
                <tr>
                    <td>{q.question_id}</td>
                    <td>{metric_values.get('faithfulness', 0):.3f}</td>
                    <td>{metric_values.get('answer_relevancy', 0):.3f}</td>
                    <td>{metric_values.get('context_precision', 0):.3f}</td>
                    <td>{metric_values.get('context_recall', 0):.3f}</td>
                    <td>{q.latency_ms:.1f}ms</td>
                </tr>
"""

        html += """
            </tbody>
        </table>
    </div>

    <div class="footer">
        Generated by RAG Evaluation Framework
    </div>
</body>
</html>
"""

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(html, encoding='utf-8')

    @staticmethod
    def generate_regression_report(
        result: RegressionResult,
        output_path: Path,
    ) -> None:
        """
        Generate HTML report for regression test.

        Args:
            result: Regression test result
            output_path: Path to save HTML report
        """
        status_class = "good" if result.passed else "bad"
        status_text = "PASSED" if result.passed else "FAILED"

        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Regression Test Report</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
        }}
        .header {{
            background: {'#10b981' if result.passed else '#ef4444'};
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
        }}
        .header h1 {{ margin: 0; }}
        .section {{
            background: white;
            padding: 25px;
            margin-bottom: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .comparison-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin-top: 20px;
        }}
        .metric-row {{
            display: flex;
            justify-content: space-between;
            padding: 15px;
            background: #f8f9fa;
            border-radius: 8px;
            margin-bottom: 10px;
        }}
        .delta {{
            font-weight: bold;
            padding: 5px 10px;
            border-radius: 4px;
        }}
        .delta.positive {{ background: #d1fae5; color: #065f46; }}
        .delta.negative {{ background: #fee2e2; color: #991b1b; }}
        .alert {{
            background: #fef3c7;
            border-left: 4px solid #f59e0b;
            padding: 15px;
            margin-bottom: 10px;
            border-radius: 4px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>Regression Test: {status_text}</h1>
        <div>Date: {result.timestamp.strftime("%Y-%m-%d %H:%M:%S")}</div>
    </div>

    <div class="section">
        <h2>Metric Deltas</h2>
"""

        deltas = [
            ("Faithfulness", result.delta_faithfulness),
            ("Answer Relevancy", result.delta_answer_relevancy),
            ("Context Precision", result.delta_context_precision),
            ("Context Recall", result.delta_context_recall),
        ]

        for name, delta in deltas:
            delta_class = "positive" if delta >= 0 else "negative"
            html += f"""
        <div class="metric-row">
            <span>{name}</span>
            <span class="delta {delta_class}">{delta:+.3f}</span>
        </div>
"""

        html += f"""
        <div class="metric-row">
            <span>Latency Change</span>
            <span class="delta {'negative' if result.delta_latency > 20 else 'positive'}">{result.delta_latency:+.1f}%</span>
        </div>
    </div>
"""

        if result.alerts:
            html += """
    <div class="section">
        <h2>Alerts</h2>
"""
            for alert in result.alerts:
                html += f'<div class="alert">{alert}</div>\n'
            html += "</div>"

        html += """
    <div class="footer" style="text-align: center; color: #888; margin-top: 40px;">
        Generated by RAG Evaluation Framework
    </div>
</body>
</html>
"""

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(html, encoding='utf-8')

    @staticmethod
    def _get_score_class(score: float) -> str:
        """Get CSS class based on score."""
        if score >= 0.8:
            return "good"
        elif score >= 0.6:
            return "warning"
        else:
            return "bad"
