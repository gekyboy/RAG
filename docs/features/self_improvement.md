# Self-Improvement Pipeline

This guide covers the RAG system's self-improvement capabilities, including automatic retraining, drift detection, and performance optimization.

## Overview

The self-improvement system enables:

- **Automatic retraining** based on feedback and performance
- **Drift detection** to identify when quality degrades
- **A/B testing** for configuration optimization
- **Feedback loops** using RAGAS metrics and user ratings
- **Incremental learning** without full retraining

## Quick Start

### Enable Self-Improvement

```python
from rag.improvement.auto_trainer import AutoTrainer
from rag.core.config import load_config

config = load_config("configs/default.yaml")
trainer = AutoTrainer(config)

# Start automatic improvement
await trainer.start(
    check_interval=3600,  # Check every hour
    min_samples=100,      # Need 100 samples before retraining
    quality_threshold=0.7 # Retrain if quality drops below 0.7
)
```

### Monitor Improvements

```python
# Get improvement history
history = trainer.get_improvement_history()

for improvement in history:
    print(f"Timestamp: {improvement['timestamp']}")
    print(f"Trigger: {improvement['trigger']}")
    print(f"Quality before: {improvement['metrics_before']}")
    print(f"Quality after: {improvement['metrics_after']}")
    print(f"Improvement: {improvement['delta_pct']}")
```

## Core Components

### 1. Drift Detector

**Purpose**: Detect when RAG quality degrades over time.

**How it works**:
1. Continuously monitor RAGAS metrics
2. Compare against baseline
3. Alert when metrics drop below threshold

**Usage**:

```python
from rag.improvement.drift_detector import DriftDetector

detector = DriftDetector(
    analytics_db="logs/analytics.db",
    baseline_window_days=7,  # Compare to last 7 days
    alert_threshold=0.05     # Alert if drops > 5%
)

# Check for drift
drift_report = await detector.detect_drift()

if drift_report["drift_detected"]:
    print(f"DRIFT DETECTED!")
    print(f"Metrics affected: {drift_report['metrics']}")
    print(f"Severity: {drift_report['severity']}")
    print(f"Recommended action: {drift_report['recommendation']}")
```

**Drift Report**:

```json
{
  "drift_detected": true,
  "timestamp": "2025-10-01T10:00:00",
  "metrics": {
    "faithfulness": {
      "baseline": 0.87,
      "current": 0.79,
      "delta": -0.08,
      "delta_pct": -9.2,
      "threshold": -0.05,
      "drift": true
    },
    "answer_relevancy": {
      "baseline": 0.84,
      "current": 0.82,
      "delta": -0.02,
      "delta_pct": -2.4,
      "threshold": -0.05,
      "drift": false
    }
  },
  "severity": "high",  # "low", "medium", "high", "critical"
  "recommendation": "immediate_retrain"
}
```

**Drift Severity Levels**:

- **Low**: 5-10% degradation, monitor
- **Medium**: 10-15% degradation, schedule retrain
- **High**: 15-20% degradation, retrain soon
- **Critical**: >20% degradation, immediate action

### 2. Auto Trainer

**Purpose**: Automatically retrain RAG components based on feedback.

**Retraining Triggers**:

1. **Quality drift**: Metrics drop below threshold
2. **Sufficient feedback**: Accumulated enough new data
3. **Scheduled**: Regular retraining (e.g., weekly)
4. **Manual**: Triggered by operator

**Usage**:

```python
from rag.improvement.auto_trainer import AutoTrainer

trainer = AutoTrainer(config)

# Configure retraining
await trainer.configure(
    triggers={
        "drift": {"enabled": True, "threshold": 0.05},
        "feedback": {"enabled": True, "min_samples": 100},
        "scheduled": {"enabled": True, "interval_days": 7}
    },
    components=["retriever", "ranker"],  # What to retrain
    validation_split=0.2
)

# Start automatic training
await trainer.start()
```

**Retraining Process**:

1. Detect trigger (drift, feedback, schedule)
2. Collect training data from analytics DB
3. Split into train/validation
4. Train new model
5. Validate on test set
6. A/B test against current model
7. Deploy if better
8. Log improvements

**Training Data Sources**:

```python
# Positive examples (good answers)
positive_samples = await trainer.collect_samples(
    filters={
        "faithfulness": {"min": 0.8},
        "feedback_type": "thumbs_up"
    },
    limit=1000
)

# Negative examples (bad answers)
negative_samples = await trainer.collect_samples(
    filters={
        "faithfulness": {"max": 0.6},
        "feedback_type": "thumbs_down"
    },
    limit=500
)
```

### 3. Feedback Loop

**Purpose**: Use user feedback and RAGAS metrics to improve.

**Feedback Types**:

1. **Explicit**: Thumbs up/down, ratings, comments
2. **Implicit**: Click-through, dwell time, follow-up questions
3. **Automated**: RAGAS metrics

**Usage**:

```python
from rag.improvement.feedback_loop import FeedbackLoop

loop = FeedbackLoop(config)

# Analyze feedback
analysis = await loop.analyze_feedback(days=7)

print(f"Total feedback: {analysis['total']}")
print(f"Positive rate: {analysis['positive_rate']}")
print(f"Low quality queries: {analysis['low_quality_queries']}")
print(f"Improvement opportunities: {analysis['opportunities']}")
```

**Improvement Opportunities**:

```json
{
  "opportunities": [
    {
      "type": "retrieval",
      "description": "Many queries about 'X' have low context_precision",
      "affected_queries": 23,
      "avg_precision": 0.45,
      "recommendation": "Add more documents about X or improve X-related embeddings"
    },
    {
      "type": "generation",
      "description": "Comparative questions have low faithfulness",
      "affected_queries": 15,
      "avg_faithfulness": 0.52,
      "recommendation": "Improve prompt template for comparative questions"
    }
  ]
}
```

### 4. Configuration Optimizer

**Purpose**: Automatically find optimal configuration through A/B testing.

**Usage**:

```python
from rag.improvement.config_optimizer import ConfigOptimizer

optimizer = ConfigOptimizer(config)

# Define search space
search_space = {
    "retrieval.top_k": [3, 5, 10],
    "retrieval.weights.tfidf": [0.2, 0.3, 0.4],
    "retrieval.weights.embedding": [0.3, 0.4, 0.5],
    "generation.llm.temperature": [0.1, 0.3, 0.5]
}

# Run optimization
best_config = await optimizer.optimize(
    search_space=search_space,
    test_set_path="data/test_set.jsonl",
    metric="faithfulness",
    method="grid_search"  # or "random_search", "bayesian"
)

print(f"Best config: {best_config}")
print(f"Score: {best_config['score']}")
```

**Optimization Methods**:

**Grid Search**: Try all combinations (exhaustive)

```python
best_config = await optimizer.optimize(
    search_space=search_space,
    method="grid_search"
)
```

**Random Search**: Sample random combinations (faster)

```python
best_config = await optimizer.optimize(
    search_space=search_space,
    method="random_search",
    n_trials=20
)
```

**Bayesian Optimization**: Smart sampling (most efficient)

```python
best_config = await optimizer.optimize(
    search_space=search_space,
    method="bayesian",
    n_trials=50
)
```

### 5. Incremental Learning

**Purpose**: Update models incrementally without full retraining.

**Use Cases**:

1. **New documents**: Add to corpus without reindexing all
2. **New feedback**: Update models with recent data
3. **Domain adaptation**: Fine-tune for new topics

**Usage**:

```python
from rag.improvement.incremental_learner import IncrementalLearner

learner = IncrementalLearner(config)

# Add new documents
new_docs = load_documents("new_docs.jsonl")
await learner.add_documents(
    documents=new_docs,
    update_embeddings=True,
    update_index=True
)

# Update from feedback
feedback_data = collect_recent_feedback(days=1)
await learner.update_from_feedback(
    feedback_data=feedback_data,
    components=["ranker"]
)
```

## Improvement Workflows

### Workflow 1: Automatic Quality Maintenance

```python
# Setup
detector = DriftDetector(config)
trainer = AutoTrainer(config)

# Monitor and auto-fix
while True:
    # Check for drift
    drift = await detector.detect_drift()

    if drift["drift_detected"]:
        print(f"Drift detected: {drift['severity']}")

        # Trigger retraining
        improvement = await trainer.retrain(
            trigger="drift",
            affected_metrics=drift["metrics"]
        )

        if improvement["deployed"]:
            print(f"Improved by {improvement['delta_pct']}%")

    await asyncio.sleep(3600)  # Check hourly
```

### Workflow 2: Weekly Optimization

```python
# Every week, optimize configuration
optimizer = ConfigOptimizer(config)

# Define current best
current_config = load_config("configs/production.yaml")

# Try variations
best_config = await optimizer.optimize(
    search_space=get_search_space(),
    test_set_path="data/test_set.jsonl",
    baseline_config=current_config
)

# Deploy if better
if best_config["improvement_pct"] > 2:  # At least 2% better
    save_config(best_config, "configs/production.yaml")
    deploy_config(best_config)
```

### Workflow 3: Feedback-Driven Improvement

```python
# Analyze feedback daily
loop = FeedbackLoop(config)

analysis = await loop.analyze_feedback(days=1)

for opportunity in analysis["opportunities"]:
    if opportunity["type"] == "retrieval":
        # Improve retrieval for these queries
        await improve_retrieval(opportunity)

    elif opportunity["type"] == "generation":
        # Improve generation prompts
        await improve_generation(opportunity)
```

## Monitoring Improvements

### Improvement Dashboard

```python
from rag.improvement.dashboard import ImprovementDashboard

dashboard = ImprovementDashboard(config)

# Get improvement metrics
metrics = await dashboard.get_metrics()

print(f"Total improvements: {metrics['total_improvements']}")
print(f"Avg quality gain: {metrics['avg_quality_gain']}")
print(f"Successful retrains: {metrics['successful_retrains']}")
print(f"Failed retrains: {metrics['failed_retrains']}")
```

### Improvement History

```json
{
  "improvements": [
    {
      "timestamp": "2025-10-01T10:00:00",
      "trigger": "drift",
      "components": ["retriever"],
      "metrics_before": {"faithfulness": 0.79},
      "metrics_after": {"faithfulness": 0.86},
      "delta_pct": +8.9,
      "deployed": true
    },
    {
      "timestamp": "2025-09-28T15:00:00",
      "trigger": "feedback",
      "components": ["ranker"],
      "metrics_before": {"answer_relevancy": 0.82},
      "metrics_after": {"answer_relevancy": 0.87},
      "delta_pct": +6.1,
      "deployed": true
    }
  ]
}
```

## Configuration

```yaml
improvement:
  # Drift detection
  drift:
    enabled: true
    check_interval_hours: 1
    baseline_window_days: 7
    alert_thresholds:
      faithfulness: -0.05
      answer_relevancy: -0.05
      context_precision: -0.05

  # Auto training
  auto_train:
    enabled: true
    triggers:
      drift: true
      feedback: true
      scheduled: true
    min_samples: 100
    validation_split: 0.2
    components:
      - retriever
      - ranker

  # Feedback loop
  feedback:
    collect_implicit: true
    min_feedback_for_improvement: 50

  # Configuration optimization
  optimization:
    enabled: false  # Manual only by default
    method: "bayesian"
    n_trials: 50
```

## Best Practices

1. **Start conservative**: Monitor before enabling auto-retrain
2. **Validate improvements**: Always A/B test before deploying
3. **Keep baselines**: Track all versions for rollback
4. **Monitor drift**: Check daily for quality degradation
5. **Use feedback**: Combine explicit and implicit signals
6. **Incremental updates**: Prefer incremental to full retrain
7. **Test thoroughly**: Validate on test set before production

## Troubleshooting

### False Drift Alerts

**Problem**: Drift detection triggers too often.

**Solutions**:
1. Increase alert threshold (e.g., -0.05 to -0.10)
2. Lengthen baseline window (7 to 14 days)
3. Use median instead of mean for baseline
4. Filter outliers from metrics

### No Improvement After Retrain

**Problem**: Retraining doesn't improve quality.

**Solutions**:
1. Check if training data is sufficient (need > 100 samples)
2. Verify training data quality
3. Increase validation split to avoid overfitting
4. Try different components (retriever vs ranker)
5. Check if configuration is the bottleneck

### Slow Optimization

**Problem**: Configuration optimization takes too long.

**Solutions**:
1. Use random search instead of grid search
2. Reduce search space size
3. Use smaller test set for iteration
4. Enable parallel evaluation
5. Use Bayesian optimization for efficiency

## API Integration

```bash
# Check for drift
GET /api/improvement/drift

# Trigger retraining
POST /api/improvement/retrain
{
  "trigger": "manual",
  "components": ["retriever"]
}

# Get improvement history
GET /api/improvement/history?days=30

# Run optimization
POST /api/improvement/optimize
{
  "search_space": {...},
  "method": "bayesian"
}
```

## See Also

- [Evaluation Guide](evaluation.md) - Measuring quality
- [Analytics Guide](analytics.md) - Collecting feedback
- [Optimization Guide](optimization.md) - Performance tuning
