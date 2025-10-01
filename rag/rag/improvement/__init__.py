"""
Self-improvement pipeline for RAG system.

This module provides:
- Feedback collection and analysis
- Drift detection for quality metrics
- Automatic hyperparameter tuning
- Improvement tracking and rollback
"""

from .feedback_loop import FeedbackLoop
from .drift_detector import DriftDetector
from .auto_tuner import AutoTuner
from .improvement_tracker import ImprovementTracker

__all__ = [
    "FeedbackLoop",
    "DriftDetector",
    "AutoTuner",
    "ImprovementTracker",
]
