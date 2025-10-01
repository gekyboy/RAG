"""
Demo script showcasing the analytics system capabilities.

This script demonstrates:
1. Conversation logging with RAGAS metrics
2. User feedback collection
3. Analytics queries
4. Report generation
"""

import tempfile
from pathlib import Path
from datetime import datetime, timedelta

from rag.analytics import (
    ConversationLogger,
    AnalyticsEngine,
    FeedbackCollector,
    ReportGenerator,
)


def main():
    """Run analytics demo."""
    print("=" * 70)
    print("RAG Analytics System - Demo")
    print("=" * 70)
    print()

    # Use temporary database for demo
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name

    print(f"Using temporary database: {db_path}")
    print()

    # 1. Create sample conversations
    print("1. Logging sample conversations...")
    logger = ConversationLogger(db_path=db_path, batch_size=5, flush_interval=1.0)

    sample_conversations = [
        {
            "question": "What is the Eddington luminosity limit?",
            "answer": "The Eddington luminosity is the maximum luminosity a body can achieve...",
            "contexts": [{"content": "Eddington limit context", "score": 0.9}],
            "faithfulness": 0.95,
            "answer_relevancy": 0.88,
            "latency_ms": 250,
            "tokens_used": 120,
            "query_category": "factual",
        },
        {
            "question": "How do black holes form?",
            "answer": "Black holes form from the gravitational collapse of massive stars...",
            "contexts": [{"content": "Black hole formation", "score": 0.85}],
            "faithfulness": 0.92,
            "answer_relevancy": 0.90,
            "latency_ms": 280,
            "tokens_used": 150,
            "query_category": "factual",
        },
        {
            "question": "Compare neutron stars and white dwarfs",
            "answer": "Neutron stars are denser and more massive than white dwarfs...",
            "contexts": [{"content": "Stellar remnants", "score": 0.88}],
            "faithfulness": 0.88,
            "answer_relevancy": 0.85,
            "latency_ms": 320,
            "tokens_used": 180,
            "query_category": "comparison",
        },
        {
            "question": "What causes supernovae?",
            "answer": "Supernovae are caused by either core collapse or thermonuclear runaway...",
            "contexts": [{"content": "Supernova mechanisms", "score": 0.92}],
            "faithfulness": 0.94,
            "answer_relevancy": 0.91,
            "latency_ms": 270,
            "tokens_used": 140,
            "query_category": "factual",
        },
        {
            "question": "Explain gravitational waves",
            "answer": "Gravitational waves are ripples in spacetime caused by massive accelerating objects...",
            "contexts": [{"content": "General relativity", "score": 0.87}],
            "faithfulness": 0.89,
            "answer_relevancy": 0.86,
            "latency_ms": 300,
            "tokens_used": 160,
            "query_category": "conceptual",
        },
    ]

    for i, conv in enumerate(sample_conversations, 1):
        logger.log_conversation(
            question=conv["question"],
            answer=conv["answer"],
            contexts=conv["contexts"],
            session_id="demo-session",
            user_id="demo-user",
            faithfulness=conv["faithfulness"],
            answer_relevancy=conv["answer_relevancy"],
            latency_ms=conv["latency_ms"],
            tokens_used=conv["tokens_used"],
            query_category=conv.get("query_category"),
        )
        print(f"   Logged conversation {i}: {conv['question'][:50]}...")

    logger.flush()
    print(f"   Flushed {len(sample_conversations)} conversations to database")
    print()

    # 2. Add user feedback
    print("2. Adding user feedback...")
    collector = FeedbackCollector(db_path=db_path)

    feedback_data = [
        (1, "thumbs_up", None, None),
        (2, "rating", 5, "Excellent explanation!"),
        (3, "thumbs_up", None, None),
        (4, "rating", 4, "Very informative"),
        (5, "thumbs_down", None, None),
    ]

    for conv_id, ftype, rating, comment in feedback_data:
        collector.add_feedback(conv_id, ftype, rating, comment)
        print(f"   Added feedback for conversation {conv_id}: {ftype}")

    print()

    # 3. Query analytics
    print("3. Analyzing conversation data...")
    engine = AnalyticsEngine(db_path=db_path)

    # Volume stats
    volume = engine.get_query_volume(period="hour", limit=24)
    print(f"   Total queries: {volume['total_queries']}")
    print(f"   Avg per period: {volume['avg_per_period']:.1f}")

    # Quality trends
    quality = engine.get_quality_trends(days=1, metric="faithfulness")
    print(f"   Avg faithfulness: {quality['avg_score']:.3f}")
    print(f"   Quality trend: {quality['trend']}")

    # Performance
    perf = engine.get_performance_trends(days=1)
    print(f"   Avg latency: {perf['avg_latency_ms']:.0f}ms")
    print(f"   P95 latency: {perf['p95_latency_ms']:.0f}ms")

    # Query patterns
    patterns = engine.get_query_patterns(limit=5)
    print(f"   Top query patterns: {len(patterns)} identified")

    # Engagement
    engagement = engine.get_user_engagement(days=1)
    print(f"   Sessions: {engagement['total_sessions']}")
    print(f"   Users: {engagement['total_users']}")

    print()

    # 4. Feedback statistics
    print("4. Feedback statistics...")
    stats = collector.get_feedback_stats(days=1)
    print(f"   Total feedback: {stats['total_feedback']}")
    print(f"   Thumbs up: {stats['thumbs_up']}")
    print(f"   Thumbs down: {stats['thumbs_down']}")
    print(f"   Feedback rate: {stats['feedback_rate']:.1f}%")

    print()

    # 5. Generate reports
    print("5. Generating reports...")
    generator = ReportGenerator(db_path=db_path)

    # Daily report
    daily_report = generator.generate_daily_report()
    print(f"   Daily report generated: {daily_report['report_type']}")
    print(f"   Volume: {daily_report['volume']['total_queries']} queries")

    # Quality report
    quality_report = generator.generate_quality_report(days=1)
    print(f"   Quality report generated")
    print(f"   Metrics analyzed: {len(quality_report['metrics'])} RAGAS metrics")

    # Export to JSON
    output_dir = Path("reports")
    output_dir.mkdir(exist_ok=True)

    json_path = output_dir / "demo_daily_report.json"
    generator.export_json(daily_report, json_path)
    print(f"   Exported JSON: {json_path}")

    # Export to HTML
    html_path = output_dir / "demo_daily_report.html"
    generator.export_html(daily_report, html_path)
    print(f"   Exported HTML: {html_path}")

    print()

    # 6. Show sample report data
    print("6. Sample report summary:")
    print(f"   Report Date: {daily_report.get('date', 'N/A')}")
    print(f"   Total Queries: {daily_report['volume']['total_queries']}")

    if 'quality' in daily_report:
        print(f"   Quality Metrics:")
        for metric, score in daily_report['quality'].items():
            print(f"      {metric}: {score:.3f}")

    if 'performance' in daily_report:
        print(f"   Performance:")
        print(f"      Avg latency: {daily_report['performance']['avg_latency_ms']:.0f}ms")
        print(f"      P95 latency: {daily_report['performance']['p95_latency_ms']:.0f}ms")

    print()

    # Cleanup
    logger.close()
    Path(db_path).unlink(missing_ok=True)

    print("=" * 70)
    print("Demo completed successfully!")
    print("=" * 70)
    print()
    print("Check the 'reports/' directory for generated HTML reports.")
    print()


if __name__ == "__main__":
    main()
