# RAG Analytics System

Comprehensive conversation analytics for the RAG system with RAGAS metrics tracking, user feedback collection, and automated reporting.

## Features

### Conversation Logger
- **Batch insertion** for high-performance logging
- **RAGAS metrics** tracking (faithfulness, answer_relevancy, context_precision, context_recall)
- **Performance metrics** (latency, tokens used)
- **User feedback** integration (thumbs up/down, ratings)
- **Automatic flushing** with configurable intervals

### Analytics Engine
- **Query volume analysis**: Track requests per hour/day/week
- **Quality trends**: Monitor RAGAS scores over time
- **Performance trends**: Latency percentiles (P50, P95, P99)
- **Query patterns**: Identify common questions
- **User engagement**: Session and user statistics
- **Failure analysis**: Low-quality response identification

### Feedback Collector
- **Thumbs up/down** feedback
- **Star ratings** (1-5 stars)
- **Text comments**
- **Feedback statistics** and trends
- **Low-rated response** identification for improvement

### Report Generator
- **Daily/weekly/monthly** summary reports
- **Quality reports**: Detailed RAGAS analysis
- **Performance reports**: Latency and throughput
- **Export formats**: JSON and HTML

## Quick Start

### 1. Basic Conversation Logging

```python
from rag.analytics import get_conversation_logger

# Get logger instance
logger = get_conversation_logger()

# Log a conversation
logger.log_conversation(
    question="What is the Eddington luminosity?",
    answer="The Eddington luminosity is...",
    contexts=[
        {"content": "Context 1", "score": 0.9},
        {"content": "Context 2", "score": 0.8}
    ],
    session_id="session-123",
    user_id="user-456",
    faithfulness=0.95,
    answer_relevancy=0.88,
    latency_ms=250,
    tokens_used=120,
)

# Conversations are batched and automatically flushed
```

### 2. Add User Feedback

```python
from rag.analytics import FeedbackCollector

collector = FeedbackCollector()

# Thumbs up
collector.add_feedback(
    conversation_id=123,
    feedback_type="thumbs_up"
)

# Star rating with comment
collector.add_feedback(
    conversation_id=124,
    feedback_type="rating",
    rating=4,
    comment="Good answer, very helpful"
)
```

### 3. Analytics Queries

```python
from rag.analytics import AnalyticsEngine

engine = AnalyticsEngine()

# Query volume statistics
volume = engine.get_query_volume(period="day", limit=30)
print(f"Total queries: {volume['total_queries']}")
print(f"Peak day: {volume['peak_period']}")

# Quality trends
trends = engine.get_quality_trends(days=7, metric="faithfulness")
print(f"Avg faithfulness: {trends['avg_score']:.3f}")
print(f"Trend: {trends['trend']}")  # improving/declining/stable

# Performance metrics
perf = engine.get_performance_trends(days=7)
print(f"Avg latency: {perf['avg_latency_ms']:.0f}ms")
print(f"P95 latency: {perf['p95_latency_ms']:.0f}ms")

# Query patterns
patterns = engine.get_query_patterns(limit=10)
for pattern in patterns:
    print(f"Q: {pattern['question'][:50]}... (count: {pattern['count']})")
```

### 4. Generate Reports

```python
from rag.analytics import ReportGenerator
from pathlib import Path

generator = ReportGenerator()

# Daily report
daily_report = generator.generate_daily_report()

# Export to JSON
generator.export_json(daily_report, Path("reports/daily.json"))

# Export to HTML
generator.export_html(daily_report, Path("reports/daily.html"))

# Weekly report with trends
weekly_report = generator.generate_weekly_report()

# Quality-focused report
quality_report = generator.generate_quality_report(days=30)
```

## REST API Endpoints

The analytics system provides comprehensive REST API endpoints:

### Volume & Trends
- `GET /api/analytics/volume?period=day&limit=30` - Query volume statistics
- `GET /api/analytics/quality?metric=faithfulness&days=7` - Quality trends
- `GET /api/analytics/performance?days=7` - Performance metrics

### Patterns & Engagement
- `GET /api/analytics/patterns?limit=20` - Common query patterns
- `GET /api/analytics/engagement?days=7` - User engagement metrics
- `GET /api/analytics/failures?threshold=0.5` - Failure analysis

### Feedback
- `POST /api/analytics/feedback` - Submit user feedback
- `GET /api/analytics/feedback/stats?days=7` - Feedback statistics
- `GET /api/analytics/feedback/low-rated?max_rating=2` - Low-rated responses

### Reports
- `GET /api/analytics/reports/daily` - Daily summary report
- `GET /api/analytics/reports/weekly` - Weekly summary report
- `GET /api/analytics/reports/monthly` - Monthly summary report
- `GET /api/analytics/reports/quality?days=7` - Quality report
- `GET /api/analytics/reports/performance?days=7` - Performance report

## API Examples

### Submit Feedback
```bash
curl -X POST http://localhost:8000/api/analytics/feedback \
  -H "Content-Type: application/json" \
  -d '{
    "conversation_id": 123,
    "feedback_type": "rating",
    "rating": 5,
    "comment": "Excellent answer!"
  }'
```

### Get Quality Trends
```bash
curl "http://localhost:8000/api/analytics/quality?metric=faithfulness&days=7"
```

### Generate Daily Report
```bash
curl "http://localhost:8000/api/analytics/reports/daily"
```

## Configuration

Add analytics configuration to your `configs/default.yaml`:

```yaml
analytics:
  enabled: true
  db_path: "logs/analytics.db"
  batch_size: 10
  flush_interval: 5.0
  track_ragas_metrics: true
  low_quality_threshold: 0.5
```

Or programmatically:

```python
from rag.core.config import PipelineConfig, AnalyticsConfig

config = PipelineConfig(
    analytics=AnalyticsConfig(
        enabled=True,
        batch_size=20,
        flush_interval=10.0,
    )
)
```

## Database Schema

The analytics system uses SQLite with the following schema:

### conversations table
- `id`: Conversation ID
- `session_id`: Session identifier
- `user_id`: User identifier
- `timestamp`: Conversation timestamp
- `question`: User question
- `answer`: Generated answer
- `contexts`: Retrieved contexts (JSON)
- `metadata`: Query metadata (JSON)
- `faithfulness`: RAGAS faithfulness score
- `answer_relevancy`: RAGAS relevancy score
- `context_precision`: RAGAS precision score
- `context_recall`: RAGAS recall score
- `latency_ms`: Query latency
- `tokens_used`: Tokens consumed
- `feedback_type`: User feedback type
- `feedback_rating`: Star rating (1-5)
- `feedback_comment`: Feedback comment

### Indices
Optimized indices for fast analytics queries:
- `idx_conversations_session` on `session_id`
- `idx_conversations_timestamp` on `timestamp`
- `idx_conversations_feedback` on `feedback_type`
- `idx_conversations_faithfulness` on `faithfulness`

## Performance

The analytics system is designed for high performance:

- **Batch insertion**: Groups inserts for efficiency
- **Automatic flushing**: Background thread handles writes
- **Indexed queries**: Fast analytics even with millions of conversations
- **Connection pooling**: Efficient database access
- **Configurable batch size**: Tune for your workload

### Benchmarks
- **Logging throughput**: ~1000 conversations/second (batch mode)
- **Query response**: <100ms for typical analytics queries
- **Report generation**: <1 second for weekly reports

## Integration with Query Pipeline

Integrate analytics into your RAG pipeline:

```python
from rag.pipeline.query_pipeline import QueryPipeline
from rag.analytics import get_conversation_logger

# Create pipeline
pipeline = QueryPipeline(config)
pipeline.load_corpus("data/corpus.jsonl")

# Get logger
conv_logger = get_conversation_logger()

# Query
result = pipeline.run("What is X?")

# Log conversation with metrics
conv_logger.log_conversation(
    question=result["question"],
    answer=result["answer"],
    contexts=result["contexts"],
    metadata=result["metadata"],
    faithfulness=result.get("faithfulness"),
    answer_relevancy=result.get("answer_relevancy"),
    latency_ms=result.get("latency_ms"),
)
```

## Monitoring & Alerts

Use analytics for monitoring:

```python
from rag.analytics import AnalyticsEngine

engine = AnalyticsEngine()

# Check quality degradation
trends = engine.get_quality_trends(days=1, metric="faithfulness")
if trends["trend"] == "declining":
    print("ALERT: Quality is declining!")

# Check failure rate
failures = engine.get_failure_analysis(days=1)
if failures["low_quality_rate"] > 10.0:
    print(f"ALERT: High failure rate: {failures['low_quality_rate']:.1f}%")

# Check latency
perf = engine.get_performance_trends(days=1)
if perf["p95_latency_ms"] > 1000:
    print(f"ALERT: High latency: {perf['p95_latency_ms']:.0f}ms")
```

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   RAG Query Pipeline                     │
└───────────────────┬─────────────────────────────────────┘
                    │
                    ▼
┌─────────────────────────────────────────────────────────┐
│              Conversation Logger                         │
│  - Batch insertion                                       │
│  - RAGAS metrics tracking                                │
│  - Background flushing                                   │
└───────────────────┬─────────────────────────────────────┘
                    │
                    ▼
┌─────────────────────────────────────────────────────────┐
│              SQLite Database                             │
│  - Conversations table                                   │
│  - Query patterns table                                  │
│  - Optimized indices                                     │
└───────────────────┬─────────────────────────────────────┘
                    │
        ┌───────────┼───────────┬───────────┐
        ▼           ▼           ▼           ▼
   ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
   │Analytics│ │Feedback │ │ Report  │ │   API   │
   │ Engine  │ │Collector│ │Generator│ │Endpoints│
   └─────────┘ └─────────┘ └─────────┘ └─────────┘
        │           │           │           │
        └───────────┴───────────┴───────────┘
                    │
                    ▼
              ┌─────────────┐
              │   Reports   │
              │ (JSON/HTML) │
              └─────────────┘
```

## Best Practices

1. **Enable analytics early**: Start tracking from day one
2. **Monitor trends**: Check quality/performance trends daily
3. **Act on feedback**: Review low-rated responses weekly
4. **Set alerts**: Monitor degradation automatically
5. **Regular reports**: Generate weekly reports for stakeholders
6. **Use patterns**: Identify common queries for optimization
7. **Track all metrics**: Log faithfulness, relevancy, latency, tokens
8. **Batch appropriately**: Tune batch_size for your query rate

## Troubleshooting

### Slow analytics queries
- Check database indices are created
- Reduce time range for queries
- Consider archiving old data

### High memory usage
- Decrease batch_size
- Reduce flush_interval
- Call logger.flush() manually

### Missing data
- Verify analytics.enabled = true
- Check database path exists
- Ensure logger.close() is called on shutdown

## Future Enhancements

- [ ] Real-time dashboard with WebSocket updates
- [ ] Anomaly detection (sudden quality drops)
- [ ] A/B testing framework integration
- [ ] Custom metric definitions
- [ ] Data export to external analytics platforms
- [ ] Advanced visualizations (charts, graphs)
