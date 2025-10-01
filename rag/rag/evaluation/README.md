# RAG Evaluation Framework

Comprehensive evaluation and testing framework for RAG systems using RAGAS metrics and Ollama LLM.

## Features

- **RAGAS Metrics**: Faithfulness, Answer Relevancy, Context Precision, Context Recall
- **Synthetic Test Generation**: Automatic question-answer pair generation from corpus
- **Automated Testing**: Batch evaluation pipeline with performance metrics
- **Regression Testing**: Track metrics over time and detect degradation
- **A/B Testing**: Compare configurations statistically
- **HTML Reports**: Beautiful visualization of results
- **FastAPI Integration**: REST endpoints for evaluation tasks

## Quick Start

### 1. Generate Test Set

```bash
python -m rag.scripts.run_evaluation generate \
  --config configs/evaluation.yaml \
  --corpus data/corpus/corpus.quality.jsonl \
  --output data/test_sets/test_set.jsonl
```

### 2. Run Evaluation

```bash
python -m rag.scripts.run_evaluation evaluate \
  --config configs/evaluation.yaml \
  --corpus data/corpus/corpus.quality.jsonl \
  --test-set data/test_sets/test_set.jsonl \
  --output data/evaluation/results/evaluation.json \
  --name "default-config"
```

### 3. Create Baseline

```bash
python -m rag.scripts.run_evaluation baseline \
  --config configs/evaluation.yaml \
  --corpus data/corpus/corpus.quality.jsonl \
  --test-set data/test_sets/test_set.jsonl \
  --output data/evaluation/baseline.json
```

### 4. Run Regression Test

```bash
python -m rag.scripts.run_evaluation regression \
  --config configs/evaluation.yaml \
  --corpus data/corpus/corpus.quality.jsonl \
  --test-set data/test_sets/test_set.jsonl \
  --baseline data/evaluation/baseline.json
```

### 5. A/B Comparison

```bash
python -m rag.scripts.run_evaluation ab-compare \
  --config-a configs/default.yaml \
  --config-b configs/fast.yaml \
  --corpus data/corpus/corpus.quality.jsonl \
  --test-set data/test_sets/test_set.jsonl \
  --output data/evaluation/results/ab_comparison.json
```

## API Endpoints

### Generate Test Set
```bash
curl -X POST http://localhost:8000/api/evaluation/generate-test-set \
  -H "Content-Type: application/json" \
  -d '{
    "corpus_path": "data/corpus/corpus.quality.jsonl",
    "output_path": "data/test_sets/test_set.jsonl",
    "num_questions": 50
  }'
```

### Run Evaluation
```bash
curl -X POST http://localhost:8000/api/evaluation/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "test_set_path": "data/test_sets/test_set.jsonl",
    "corpus_path": "data/corpus/corpus.quality.jsonl",
    "config_name": "default",
    "output_path": "data/evaluation/results/evaluation.json"
  }'
```

### Create Baseline
```bash
curl -X POST http://localhost:8000/api/evaluation/baseline \
  -H "Content-Type: application/json" \
  -d '{
    "test_set_path": "data/test_sets/test_set.jsonl",
    "corpus_path": "data/corpus/corpus.quality.jsonl",
    "config_name": "default"
  }'
```

### Run Regression Test
```bash
curl -X POST http://localhost:8000/api/evaluation/regression \
  -H "Content-Type: application/json" \
  -d '{
    "test_set_path": "data/test_sets/test_set.jsonl",
    "corpus_path": "data/corpus/corpus.quality.jsonl"
  }'
```

## RAGAS Metrics

### Faithfulness (0-1)
Measures if the generated answer is grounded in the retrieved contexts.
- **1.0**: All statements in answer can be verified from contexts
- **0.0**: Answer contains statements not supported by contexts

### Answer Relevancy (0-1)
Measures if the answer is relevant to and addresses the question.
- **1.0**: Answer directly and fully addresses the question
- **0.0**: Answer is completely irrelevant to the question

### Context Precision (0-1)
Measures the quality of retrieved contexts.
- **1.0**: All retrieved contexts are relevant to the question
- **0.0**: No retrieved contexts are relevant

### Context Recall (0-1)
Measures if sufficient context was retrieved to answer the question.
- **1.0**: All information needed to answer is present in contexts
- **0.0**: Critical information is missing from contexts

## Configuration

See `configs/evaluation.yaml` for full configuration options:

```yaml
evaluation:
  ragas:
    enabled: true
    metrics: [faithfulness, answer_relevancy, context_precision, context_recall]
    temperature: 0.0
    batch_size: 10

  synthetic:
    num_questions: 50
    difficulty_distribution:
      easy: 0.3
      medium: 0.5
      hard: 0.2
    question_types: [factual, reasoning, comparison]

  regression:
    enabled: true
    alert_threshold:
      faithfulness: -0.05
      answer_relevancy: -0.05
      latency: 0.20

  ab_testing:
    significance_level: 0.05
    parallel_execution: true
```

## Python API

### Programmatic Evaluation

```python
from rag.core.config import load_config
from rag.pipeline.query_pipeline import QueryPipeline
from rag.evaluation import TestPipeline

# Load configuration
config = load_config("configs/evaluation.yaml")

# Initialize pipeline
query_pipeline = QueryPipeline(config)
query_pipeline.load_corpus("data/corpus/corpus.quality.jsonl")

# Run evaluation
test_pipeline = TestPipeline(config, query_pipeline)
metrics = test_pipeline.run_evaluation(
    test_set_path="data/test_sets/test_set.jsonl",
    config_name="default",
)

print(f"Faithfulness: {metrics.faithfulness:.3f}")
print(f"Answer Relevancy: {metrics.answer_relevancy:.3f}")
print(f"Avg Latency: {metrics.avg_latency_ms:.1f}ms")
```

### Generate Synthetic Test Set

```python
from rag.core.config import load_config
from rag.evaluation import SyntheticTestGenerator

config = load_config("configs/evaluation.yaml")

generator = SyntheticTestGenerator(
    ollama_config=config.ollama,
    synthetic_config=config.evaluation.synthetic,
)

test_set = generator.generate_from_corpus(
    corpus_path="data/corpus/corpus.quality.jsonl",
    output_path="data/test_sets/test_set.jsonl",
)

print(f"Generated {len(test_set)} questions")
```

### Regression Testing

```python
from rag.evaluation import TestPipeline

# Create baseline (once)
baseline = test_pipeline.create_baseline(
    test_set_path="data/test_sets/test_set.jsonl",
    config_name="v1.0.0",
)

# Later: check for regression
result = test_pipeline.run_regression_test(
    test_set_path="data/test_sets/test_set.jsonl",
)

if not result.passed:
    print("Regression detected!")
    for alert in result.alerts:
        print(f"  - {alert}")
```

### A/B Testing

```python
from rag.evaluation import ABTester

tester = ABTester()

result = tester.compare_configs(
    config_a_path="configs/default.yaml",
    config_b_path="configs/quality.yaml",
    test_set_path="data/test_sets/test_set.jsonl",
    corpus_path="data/corpus/corpus.quality.jsonl",
)

print(f"Winner: {result.winner}")
print(result.winner_reasoning)
```

## Best Practices

1. **Test Set Quality**: Generate diverse test sets with different difficulty levels
2. **Baseline Tracking**: Create baselines after major releases
3. **Regular Regression**: Run regression tests in CI/CD pipeline
4. **Statistical Significance**: Use A/B testing for configuration tuning
5. **HTML Reports**: Generate reports for stakeholders
6. **Version Control**: Track test sets and baselines in git

## Architecture

```
evaluation/
├── __init__.py              # Public API
├── ragas_evaluator.py       # RAGAS metrics implementation
├── synthetic_generator.py   # Test set generation
├── test_pipeline.py         # Automated testing
├── ab_testing.py            # A/B comparison framework
├── metrics.py               # Data models
├── report_generator.py      # HTML reports
└── README.md                # This file
```

## Requirements

- Python 3.11+
- Ollama running locally (http://localhost:11434)
- scipy>=1.11.0 (for statistical testing)
- All RAG core dependencies

## Troubleshooting

### LLM Timeout Errors
Increase `ollama.timeout` in evaluation config to 60 or higher.

### Out of Memory
Reduce `evaluation.ragas.batch_size` to process fewer questions at once.

### Flaky Metrics
Use `temperature: 0.0` for deterministic evaluation.

### Slow Evaluation
- Disable advanced features (reflection, citation checks)
- Reduce test set size
- Use parallel execution for A/B testing

## Contributing

When adding new metrics:
1. Extend `RAGASEvaluator` with new method
2. Add metric to `metrics.py` models
3. Update configuration schema
4. Add tests to verify metric behavior
5. Document metric interpretation

## License

Part of RAG System project.
