# RAG Evaluation with RAGAS

This guide covers the comprehensive evaluation framework for measuring and improving RAG system quality using RAGAS metrics, synthetic test generation, and automated testing.

## Overview

The evaluation system provides:

- **RAGAS metrics**: Faithfulness, Answer Relevancy, Context Precision, Context Recall
- **Synthetic test generation**: Automatically generate test sets from your corpus
- **Automated testing**: Run full test suites and generate reports
- **Regression testing**: Track quality over time with baselines
- **A/B testing**: Compare configurations statistically
- **No external APIs**: All evaluation uses local Ollama LLM

## RAGAS Metrics Explained

### 1. Faithfulness (0-1)

**What it measures**: Whether the answer is grounded in the retrieved contexts (no hallucinations).

**How it works**:
1. Extract statements from the answer
2. For each statement, verify if it's supported by contexts
3. Faithfulness = (supported statements) / (total statements)

**Example**:

```python
Question: "What is the luminosity limit?"
Answer: "The luminosity limit is 300 lux for visual inspection."
Contexts: ["...minimum luminosity must be 300 lux..."]

Statements extracted:
1. "Luminosity limit is 300 lux" ✅ Supported
2. "Used for visual inspection" ✅ Supported

Faithfulness = 2/2 = 1.0 (perfect)
```

**What score means**:
- **> 0.9**: Excellent - answer fully grounded
- **0.7-0.9**: Good - minor unsupported details
- **0.5-0.7**: Fair - some hallucinations
- **< 0.5**: Poor - significant hallucinations

### 2. Answer Relevancy (0-1)

**What it measures**: Whether the answer addresses the question asked.

**How it works**:
1. Generate questions that this answer would address
2. Compare generated questions to actual question
3. Compute semantic similarity

**Example**:

```python
Question: "What is the approval process for PS-001?"
Answer: "PS-001 requires approval from Quality Manager and Production Manager..."

Generated questions:
1. "What is the approval process for PS-001?" (similarity: 1.0)
2. "Who needs to approve PS-001?" (similarity: 0.9)

Answer Relevancy = avg(1.0, 0.9) = 0.95 (very relevant)
```

**What score means**:
- **> 0.9**: Excellent - directly answers question
- **0.7-0.9**: Good - answers with extra details
- **0.5-0.7**: Fair - partially addresses question
- **< 0.5**: Poor - doesn't answer question

### 3. Context Precision (0-1)

**What it measures**: Quality of retrieved contexts - are they relevant to the question?

**How it works**:
1. For each context, check if it's useful for answering
2. Compute precision based on relevance ranking
3. Higher weight to top-ranked contexts

**Example**:

```python
Question: "What is machine learning?"

Contexts (ranked by retriever):
1. "Machine learning is..." ✅ Relevant
2. "ML algorithms include..." ✅ Relevant
3. "Deep learning uses..." ⚠️ Less relevant
4. "Python is popular..." ❌ Not relevant
5. "Data science involves..." ⚠️ Less relevant

Context Precision = 0.72 (top contexts are good)
```

**What score means**:
- **> 0.9**: Excellent - all contexts highly relevant
- **0.7-0.9**: Good - top contexts relevant
- **0.5-0.7**: Fair - mixed relevance
- **< 0.5**: Poor - retrieval not working

### 4. Context Recall (0-1)

**What it measures**: Whether retrieved contexts contain sufficient information to answer fully.

**How it works**:
1. Compare answer statements to retrieved contexts
2. Check if all necessary information was retrieved
3. Recall = (context statements used) / (total context statements needed)

**Example**:

```python
Question: "What are the steps for SpaghettiChart analysis?"

Expected information:
1. Data collection ✅ In contexts
2. Movement tracking ✅ In contexts
3. Chart creation ✅ In contexts
4. Analysis interpretation ❌ Missing from contexts

Context Recall = 3/4 = 0.75 (good but incomplete)
```

**What score means**:
- **> 0.9**: Excellent - all information retrieved
- **0.7-0.9**: Good - most information present
- **0.5-0.7**: Fair - some gaps in retrieval
- **< 0.5**: Poor - insufficient context

## Quick Start

### 1. Basic Evaluation

```python
from rag.evaluation.ragas_evaluator import RAGASEvaluator
from rag.core.config import load_config

config = load_config("configs/evaluation.yaml")
evaluator = RAGASEvaluator(config)

# Evaluate single question
metrics = await evaluator.evaluate(
    question="What is machine learning?",
    answer="Machine learning is a subset of AI...",
    contexts=[
        {"text": "ML is...", "doc_id": "ML-101"},
        {"text": "AI includes...", "doc_id": "AI-001"}
    ]
)

print(metrics)
# {
#     "faithfulness": 0.92,
#     "answer_relevancy": 0.88,
#     "context_precision": 0.85,
#     "context_recall": 0.90
# }
```

### 2. Generate Test Set

```python
from rag.evaluation.synthetic_generator import SyntheticTestGenerator

generator = SyntheticTestGenerator(config)

# Generate 50 test questions
test_set = await generator.generate(
    corpus_path="data/corpus.jsonl",
    num_questions=50,
    difficulty_distribution={"easy": 0.3, "medium": 0.5, "hard": 0.2},
    question_types=["factual", "reasoning", "comparison"]
)

# Save test set
generator.save_test_set(test_set, "data/test_set.jsonl")
```

### 3. Run Full Evaluation

```bash
# Generate test set
python -m rag.scripts.run_evaluation generate \
  --config configs/evaluation.yaml \
  --corpus data/corpus.jsonl \
  --output data/test_set.jsonl \
  --num-questions 100

# Run evaluation
python -m rag.scripts.run_evaluation run \
  --config configs/evaluation.yaml \
  --test-set data/test_set.jsonl \
  --output-dir benchmark/results

# View report
cat benchmark/results/evaluation_report.json
```

## Synthetic Test Generation

### Difficulty Levels

**Easy**: Simple factual questions

```json
{
  "question": "What is the minimum luminosity for inspection?",
  "expected_answer": "300 lux",
  "difficulty": "easy",
  "question_type": "factual"
}
```

**Medium**: Questions requiring reasoning

```json
{
  "question": "Why is SpaghettiChart analysis important for process optimization?",
  "expected_answer": "It identifies inefficient movement patterns...",
  "difficulty": "medium",
  "question_type": "reasoning"
}
```

**Hard**: Complex multi-hop or comparative questions

```json
{
  "question": "Compare PS-001 and PS-002 approval processes and explain when each applies",
  "expected_answer": "PS-001 applies to...",
  "difficulty": "hard",
  "question_type": "comparison"
}
```

### Question Types

- **Factual**: Direct information retrieval
- **Reasoning**: Requires understanding and explanation
- **Comparison**: Compare multiple concepts
- **Analytical**: Process or method analysis
- **Summarization**: Condensing information

### Configuration

```yaml
evaluation:
  synthetic_generation:
    num_questions: 100
    difficulty_distribution:
      easy: 0.3
      medium: 0.5
      hard: 0.2
    question_types:
      - factual
      - reasoning
      - comparison
    validation:
      min_answer_length: 50
      max_answer_length: 500
```

## Automated Testing

### Test Pipeline

```python
from rag.evaluation.test_pipeline import TestPipeline

pipeline = TestPipeline(config)

# Run full test suite
results = await pipeline.run_test_suite(
    test_set_path="data/test_set.jsonl",
    config_path="configs/default.yaml"
)

# Results include:
# - Per-question metrics
# - Aggregated metrics
# - Performance metrics (latency)
# - Failed cases
```

### Test Report

```json
{
  "summary": {
    "total_questions": 100,
    "avg_faithfulness": 0.87,
    "avg_answer_relevancy": 0.84,
    "avg_context_precision": 0.82,
    "avg_context_recall": 0.89,
    "avg_latency_ms": 245,
    "p95_latency_ms": 450,
    "p99_latency_ms": 680
  },
  "by_difficulty": {
    "easy": {"avg_faithfulness": 0.92, "count": 30},
    "medium": {"avg_faithfulness": 0.86, "count": 50},
    "hard": {"avg_faithfulness": 0.79, "count": 20}
  },
  "failed_cases": [
    {
      "question_id": "q_045",
      "question": "...",
      "metrics": {"faithfulness": 0.42},
      "reason": "hallucination"
    }
  ]
}
```

## Regression Testing

### Create Baseline

```bash
# Run evaluation and save as baseline
python -m rag.scripts.run_evaluation run \
  --test-set data/test_set.jsonl \
  --config configs/default.yaml \
  --save-baseline \
  --baseline-name "v1.0"
```

### Compare Against Baseline

```python
from rag.evaluation.test_pipeline import TestPipeline

pipeline = TestPipeline(config)

# Run regression test
comparison = await pipeline.run_regression_test(
    test_set_path="data/test_set.jsonl",
    baseline_path="baselines/v1.0.json",
    alert_thresholds={
        "faithfulness": -0.05,  # Alert if drops > 5%
        "latency_ms": +0.20     # Alert if increases > 20%
    }
)

if not comparison["passed"]:
    print("REGRESSION DETECTED!")
    print(comparison["alerts"])
```

### Baseline Comparison Report

```json
{
  "baseline": {
    "name": "v1.0",
    "commit": "abc123",
    "timestamp": "2025-09-15",
    "metrics": {"faithfulness": 0.87}
  },
  "current": {
    "metrics": {"faithfulness": 0.84}
  },
  "delta": {
    "faithfulness": -0.03,
    "faithfulness_pct": -3.4
  },
  "passed": false,
  "alerts": [
    {
      "metric": "faithfulness",
      "threshold": -0.05,
      "delta": -0.03,
      "severity": "warning"
    }
  ]
}
```

## A/B Testing

### Compare Configurations

```python
from rag.evaluation.ab_testing import ABTester

tester = ABTester()

# Run A/B test
results = await tester.run_ab_test(
    test_set_path="data/test_set.jsonl",
    config_a_path="configs/default.yaml",
    config_b_path="configs/optimized.yaml",
    parallel=True  # Run in parallel
)

# Statistical comparison
print(results["winner"])  # "config_a", "config_b", or "tie"
print(results["confidence"])  # 0.95 (95% confidence)
print(results["reasoning"])
```

### A/B Test Report

```json
{
  "config_a": {
    "name": "default.yaml",
    "metrics": {
      "faithfulness": 0.87,
      "latency_ms": 245
    }
  },
  "config_b": {
    "name": "optimized.yaml",
    "metrics": {
      "faithfulness": 0.89,
      "latency_ms": 180
    }
  },
  "comparison": {
    "faithfulness": {
      "delta": +0.02,
      "p_value": 0.032,
      "significant": true
    },
    "latency_ms": {
      "delta": -65,
      "p_value": 0.001,
      "significant": true
    }
  },
  "winner": "config_b",
  "confidence": 0.96,
  "reasoning": "Config B shows 2.3% improvement in faithfulness and 26.5% faster latency with statistical significance (p<0.05)"
}
```

## Configuration

```yaml
evaluation:
  # RAGAS settings
  ragas:
    enabled: true
    metrics:
      - faithfulness
      - answer_relevancy
      - context_precision
      - context_recall
    llm:
      temperature: 0.3  # Low for consistency
      max_tokens: 500

  # Synthetic generation
  synthetic_generation:
    num_questions: 100
    difficulty_distribution:
      easy: 0.3
      medium: 0.5
      hard: 0.2

  # Regression testing
  regression:
    enabled: true
    alert_thresholds:
      faithfulness: -0.05
      answer_relevancy: -0.05
      latency_ms: +0.20

  # A/B testing
  ab_testing:
    significance_level: 0.05
    parallel_execution: true
```

## Best Practices

1. **Generate diverse test sets**: Mix difficulty levels and question types
2. **Regular evaluation**: Run tests on every major change
3. **Baseline tracking**: Maintain baselines for each version
4. **Statistical rigor**: Use A/B testing for configuration changes
5. **Focus on failures**: Analyze low-scoring cases for improvement
6. **Monitor trends**: Track metrics over time
7. **Validate synthetics**: Review generated test questions for quality

## Troubleshooting

### Low Faithfulness Scores

**Causes**:
- Hallucinations in generation
- Poor context quality
- Over-confident LLM

**Solutions**:
1. Lower generation temperature
2. Improve retrieval quality
3. Add stronger prompts against hallucination
4. Enable self-reflection in generation

### Low Context Precision

**Causes**:
- Retrieval returning irrelevant contexts
- Poor ranking

**Solutions**:
1. Tune retrieval weights
2. Enable reranking
3. Use context compression
4. Improve embedding quality

### Slow Evaluation

**Causes**:
- Many LLM calls per metric
- Large test sets

**Solutions**:
1. Reduce test set size for iteration
2. Use faster LLM for evaluation
3. Enable caching
4. Run in parallel

## CLI Reference

```bash
# Generate test set
python -m rag.scripts.run_evaluation generate \
  --config CONFIG \
  --corpus CORPUS \
  --output OUTPUT \
  --num-questions 100

# Run evaluation
python -m rag.scripts.run_evaluation run \
  --config CONFIG \
  --test-set TEST_SET \
  --output-dir OUTPUT

# Regression test
python -m rag.scripts.run_evaluation regression \
  --test-set TEST_SET \
  --baseline BASELINE \
  --config CONFIG

# A/B test
python -m rag.scripts.run_evaluation ab-test \
  --test-set TEST_SET \
  --config-a CONFIG_A \
  --config-b CONFIG_B
```

## See Also

- [Analytics Guide](analytics.md) - Track metrics in production
- [Optimization Guide](optimization.md) - Improve performance
- [Advanced Retrieval](advanced_retrieval.md) - Improve context quality
