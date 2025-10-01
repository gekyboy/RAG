"""
RAG Evaluation Framework.

Provides comprehensive evaluation tools for RAG systems:
- RAGAS metrics (faithfulness, relevancy, precision, recall)
- Synthetic test set generation
- Automated testing pipeline
- Regression testing
- A/B configuration comparison
"""

from .ragas_evaluator import RAGASEvaluator
from .synthetic_generator import SyntheticTestGenerator
from .test_pipeline import TestPipeline
from .ab_testing import ABTester
from .metrics import (
    EvaluationMetrics,
    MetricResult,
    BaselineMetrics,
)

__all__ = [
    "RAGASEvaluator",
    "SyntheticTestGenerator",
    "TestPipeline",
    "ABTester",
    "EvaluationMetrics",
    "MetricResult",
    "BaselineMetrics",
]
