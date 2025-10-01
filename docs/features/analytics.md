# Analytics Dashboard

This guide covers the RAG system's comprehensive analytics capabilities for monitoring conversation quality, performance, and user engagement.

## Overview

The analytics system provides real-time insights into RAG performance through:

- **Conversation logging** with batch processing
- **RAGAS metrics tracking** (faithfulness, relevancy, precision, recall)
- **Performance monitoring** (latency, tokens, throughput)
- **User feedback collection** (thumbs up/down, ratings, comments)
- **Automated reporting** (daily, weekly, monthly)
- **REST API** for custom dashboards

## Quick Start

### Enable Analytics

```python
from rag.analytics.conversation_logger import ConversationLogger
from rag.pipeline import QueryPipeline

# Create logger
logger = ConversationLogger(
    db_path="logs/analytics.db",
    batch_size=10,
    flush_interval=5.0
)

# Log conversations during RAG pipeline
result = await pipeline.run(query)

logger.log_conversation(
    question=query,
    answer=result["answer"],
    contexts=result["contexts"],
    faithfulness=result.get("faithfulness", 0.0),
    answer_relevancy=result.get("answer_relevancy", 0.0),
    latency_ms=result.get("latency_ms", 0),
    tokens_used=result.get("tokens_used", 0)
)
```

### View Analytics

```bash
# Start analytics API
python -m rag.server.api

# Access analytics endpoints
curl http://localhost:8000/api/analytics/volume
curl http://localhost:8000/api/analytics/quality
curl http://localhost:8000/api/analytics/performance
```

## Core Components

### 1. Conversation Logger

**Purpose**: Efficiently log all RAG conversations with batch processing.

**Features**:
- Batch insertion for performance
- Background flushing thread
- RAGAS metrics tracking
- User feedback integration
- Automatic session management

**Usage**:

```python
from rag.analytics.conversation_logger import ConversationLogger

logger = ConversationLogger(
    db_path="logs/analytics.db",
    batch_size=10,       # Batch 10 logs before flush
    flush_interval=5.0   # Flush every 5 seconds
)

# Log conversation
logger.log_conversation(
    question="What is machine learning?",
    answer="Machine learning is...",
    contexts=[{"doc_id": "ML-101", "text": "..."}],
    session_id="session_123",
    user_id="user_456",
    faithfulness=0.95,
    answer_relevancy=0.88,
    context_precision=0.82,
    context_recall=0.90,
    latency_ms=250,
    tokens_used=120,
    category="technical",
    difficulty="medium"
)

# Flush pending logs
logger.flush()

# Close logger
logger.close()
```

**Database Schema**:

```sql
CREATE TABLE conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    session_id TEXT,
    user_id TEXT,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    num_contexts INTEGER,
    faithfulness REAL,
    answer_relevancy REAL,
    context_precision REAL,
    context_recall REAL,
    latency_ms INTEGER,
    tokens_used INTEGER,
    category TEXT,
    difficulty TEXT
);

CREATE TABLE feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER,
    feedback_type TEXT,
    rating INTEGER,
    comment TEXT,
    timestamp TEXT,
    FOREIGN KEY(conversation_id) REFERENCES conversations(id)
);
```

### 2. Analytics Engine

**Purpose**: Analyze logged conversations and extract insights.

**Capabilities**:

#### Query Volume Analysis

```python
from rag.analytics.analytics_engine import AnalyticsEngine

engine = AnalyticsEngine(db_path="logs/analytics.db")

# Get query volume
volume = engine.get_query_volume(
    period="hour",  # "hour", "day", "week"
    start_time="2025-10-01 00:00:00",
    end_time="2025-10-01 23:59:59",
    limit=100
)

# Result:
# {
#     "total_queries": 1250,
#     "unique_sessions": 87,
#     "unique_users": 45,
#     "avg_queries_per_session": 14.4,
#     "time_series": [
#         {"period": "2025-10-01 00:00", "count": 52},
#         {"period": "2025-10-01 01:00", "count": 48},
#         ...
#     ]
# }
```

#### Quality Trends

```python
# Track RAGAS metrics over time
quality = engine.get_quality_trends(
    days=7,
    metric="faithfulness"  # or "answer_relevancy", etc.
)

# Result:
# {
#     "metric": "faithfulness",
#     "avg_score": 0.87,
#     "trend": "improving",  # "improving", "declining", "stable"
#     "change_pct": +3.2,
#     "time_series": [
#         {"date": "2025-09-25", "avg": 0.84, "count": 125},
#         {"date": "2025-09-26", "avg": 0.86, "count": 132},
#         ...
#     ]
# }
```

#### Performance Trends

```python
# Track latency percentiles
performance = engine.get_performance_trends(days=7)

# Result:
# {
#     "avg_latency_ms": 245,
#     "p50_latency_ms": 220,
#     "p95_latency_ms": 450,
#     "p99_latency_ms": 680,
#     "avg_tokens": 125,
#     "trend": "stable",
#     "time_series": [...]
# }
```

#### Query Patterns

```python
# Identify common questions
patterns = engine.get_query_patterns(
    limit=20,
    min_count=5  # At least 5 occurrences
)

# Result:
# [
#     {
#         "question": "What is X?",
#         "count": 42,
#         "avg_faithfulness": 0.91,
#         "avg_relevancy": 0.88,
#         "avg_latency_ms": 230
#     },
#     ...
# ]
```

#### User Engagement

```python
# Analyze user behavior
engagement = engine.get_user_engagement(days=7)

# Result:
# {
#     "total_sessions": 245,
#     "total_users": 89,
#     "avg_session_duration_min": 12.5,
#     "avg_queries_per_session": 8.3,
#     "active_users_7d": 67,
#     "returning_users_pct": 45.2
# }
```

#### Failure Analysis

```python
# Identify low-quality responses
failures = engine.get_failure_analysis(
    days=7,
    low_quality_threshold=0.6
)

# Result:
# {
#     "low_quality_count": 23,
#     "low_quality_pct": 4.5,
#     "common_categories": [
#         {"category": "comparison", "count": 8},
#         {"category": "analytical", "count": 6},
#         ...
#     ],
#     "avg_metrics": {
#         "faithfulness": 0.52,
#         "answer_relevancy": 0.48
#     }
# }
```

### 3. Feedback Collector

**Purpose**: Collect and analyze user feedback.

**Usage**:

```python
from rag.analytics.feedback_collector import FeedbackCollector

collector = FeedbackCollector(db_path="logs/analytics.db")

# Add thumbs up/down
collector.add_feedback(
    conversation_id=123,
    feedback_type="thumbs_up"
)

# Add rating with comment
collector.add_feedback(
    conversation_id=124,
    feedback_type="rating",
    rating=4,
    comment="Very helpful, but could be more concise"
)

# Get statistics
stats = collector.get_feedback_stats(days=7)

# Result:
# {
#     "total_feedback": 156,
#     "thumbs_up": 98,
#     "thumbs_down": 22,
#     "ratings_count": 36,
#     "avg_rating": 4.2,
#     "thumbs_up_rate": 81.7,
#     "response_rate": 62.4  # % of conversations with feedback
# }
```

### 4. Report Generator

**Purpose**: Generate automated reports in JSON and HTML.

**Report Types**:

```python
from rag.analytics.report_generator import ReportGenerator

generator = ReportGenerator(db_path="logs/analytics.db")

# Daily report
daily = generator.generate_daily_report()

# Weekly report
weekly = generator.generate_weekly_report()

# Monthly report
monthly = generator.generate_monthly_report()

# Quality-focused report
quality = generator.generate_quality_report(days=30)

# Performance-focused report
performance = generator.generate_performance_report(days=30)

# Export to HTML
generator.export_html(weekly, Path("reports/weekly.html"))
```

**Report Contents**:
- Query volume and trends
- Quality metrics (RAGAS)
- Performance metrics (latency, throughput)
- User engagement
- Top queries
- Failure analysis
- Recommendations

## REST API

The analytics system provides a comprehensive REST API:

### Volume Endpoints

```bash
# Query volume
GET /api/analytics/volume?period=hour&days=7

# Response:
{
  "total_queries": 1250,
  "unique_sessions": 87,
  "time_series": [...]
}
```

### Quality Endpoints

```bash
# Quality trends
GET /api/analytics/quality?metric=faithfulness&days=7

# Response:
{
  "metric": "faithfulness",
  "avg_score": 0.87,
  "trend": "improving",
  "time_series": [...]
}
```

### Performance Endpoints

```bash
# Performance metrics
GET /api/analytics/performance?days=7

# Response:
{
  "avg_latency_ms": 245,
  "p95_latency_ms": 450,
  "time_series": [...]
}
```

### Pattern Endpoints

```bash
# Common queries
GET /api/analytics/patterns?limit=20&min_count=5

# Response:
[
  {
    "question": "What is X?",
    "count": 42,
    "avg_quality": 0.89
  },
  ...
]
```

### Feedback Endpoints

```bash
# Submit feedback
POST /api/analytics/feedback
{
  "conversation_id": 123,
  "feedback_type": "thumbs_up"
}

# Get feedback stats
GET /api/analytics/feedback/stats?days=7
```

### Report Endpoints

```bash
# Generate daily report
GET /api/analytics/reports/daily

# Generate weekly report
GET /api/analytics/reports/weekly

# Download HTML report
GET /api/analytics/reports/weekly?format=html
```

## Configuration

```yaml
analytics:
  enabled: true
  db_path: "logs/analytics.db"
  batch_size: 10
  flush_interval: 5.0

  # RAGAS metrics
  ragas:
    enabled: true
    metrics:
      - faithfulness
      - answer_relevancy
      - context_precision
      - context_recall

  # Reporting
  reports:
    auto_generate: true
    schedule: "daily"  # "daily", "weekly", "monthly"
    output_dir: "reports"
    formats: ["json", "html"]
```

## Best Practices

1. **Enable batch logging**: Use batch_size=10-50 for better performance
2. **Background flushing**: Let the background thread handle flushes
3. **Session tracking**: Use session_id for user journey analysis
4. **Category tagging**: Tag queries by category for better insights
5. **Regular reports**: Schedule daily/weekly reports for monitoring
6. **Feedback loop**: Use low-quality responses to improve system
7. **Privacy**: Anonymize user_id if needed for compliance

## Troubleshooting

### Missing Metrics

**Problem**: RAGAS metrics are 0 or missing.

**Solutions**:
1. Enable RAGAS evaluation in pipeline
2. Check if evaluator is properly initialized
3. Verify Ollama is running
4. Check evaluation configuration

### Slow Logging

**Problem**: Logging is slowing down queries.

**Solutions**:
1. Increase batch_size (50-100)
2. Increase flush_interval (10-30 seconds)
3. Use background flushing thread
4. Check database performance

### Large Database

**Problem**: analytics.db is growing too large.

**Solutions**:
1. Archive old data periodically
2. Use retention policy (delete > 90 days)
3. Aggregate historical data
4. Use separate database for archives

## See Also

- [Evaluation Guide](evaluation.md) - RAGAS metrics explained
- [Monitoring Guide](../rag/rag/monitoring/README.md) - System-level monitoring
- [API Documentation](../rag/rag/server/README.md) - Full API reference
