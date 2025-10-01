"""
Improvement Tracker for tracking configuration changes and rollbacks.

Tracks:
- Configuration changes over time
- Before/after metrics for each change
- Improvement history timeline
- Rollback capability

Provides:
- Change audit trail
- Metric correlation with changes
- Easy rollback to previous versions
- Improvement visualization data
"""

from typing import Dict, List, Any, Optional
from datetime import datetime
from pathlib import Path
from pydantic import BaseModel, Field
import json
import shutil

from ..core.logger import get_logger
from ..core.config import RAGConfig, load_config, save_config

logger = get_logger(__name__)


class ConfigChange(BaseModel):
    """Individual configuration change."""

    param_name: str = Field(description="Parameter name (e.g., retrieval.top_k)")
    old_value: Any = Field(description="Previous value")
    new_value: Any = Field(description="New value")
    change_type: str = Field(description="Type: TUNING/MANUAL/FEEDBACK/DRIFT")


class ImprovementRecord(BaseModel):
    """Record of a single improvement deployment."""

    version: int = Field(description="Configuration version number")
    timestamp: datetime = Field(default_factory=datetime.now)
    description: str = Field(description="Change description")
    change_type: str = Field(
        description="Type: TUNING/MANUAL/FEEDBACK_DRIVEN/DRIFT_CORRECTION"
    )

    # Config snapshot
    config_path: str = Field(description="Path to config snapshot")
    config_hash: str = Field(description="Config content hash")

    # Changes
    changes: List[ConfigChange] = Field(description="List of changes")

    # Metrics before/after
    metrics_before: Optional[Dict[str, float]] = Field(
        default=None, description="Metrics before change"
    )
    metrics_after: Optional[Dict[str, float]] = Field(
        default=None, description="Metrics after change"
    )

    # Impact
    improvement_score: Optional[float] = Field(
        default=None, description="Improvement score (0-1)"
    )
    was_successful: Optional[bool] = Field(
        default=None, description="Was improvement successful?"
    )

    # Metadata
    deployed_by: str = Field(default="auto-tuner", description="Who deployed")
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RollbackRecord(BaseModel):
    """Record of a configuration rollback."""

    timestamp: datetime = Field(default_factory=datetime.now)
    from_version: int = Field(description="Version rolled back from")
    to_version: int = Field(description="Version rolled back to")
    reason: str = Field(description="Rollback reason")
    rolled_back_by: str = Field(default="admin", description="Who rolled back")


class ImprovementTimeline(BaseModel):
    """Timeline of improvements."""

    improvements: List[ImprovementRecord] = Field(
        default_factory=list, description="Improvement records"
    )
    rollbacks: List[RollbackRecord] = Field(
        default_factory=list, description="Rollback records"
    )
    current_version: int = Field(default=0, description="Current config version")

    def save(self, output_path: Path) -> None:
        """Save timeline to JSON."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(self.model_dump(), f, indent=2, default=str)

    @classmethod
    def load(cls, input_path: Path) -> "ImprovementTimeline":
        """Load timeline from JSON."""
        if not input_path.exists():
            return cls()

        with open(input_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls(**data)


class ImprovementTracker:
    """
    Tracker for configuration improvements and rollbacks.

    Maintains:
    - Configuration version history
    - Before/after metrics for changes
    - Rollback capability
    - Improvement timeline
    """

    def __init__(self, storage_path: Path):
        """
        Initialize improvement tracker.

        Args:
            storage_path: Path to store improvement history
        """
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

        self.configs_dir = self.storage_path / "configs"
        self.configs_dir.mkdir(exist_ok=True)

        self.timeline_file = self.storage_path / "timeline.json"
        self.timeline = ImprovementTimeline.load(self.timeline_file)

        logger.info(
            f"ImprovementTracker initialized: "
            f"current_version={self.timeline.current_version}"
        )

    def record_improvement(
        self,
        new_config: RAGConfig,
        description: str,
        change_type: str,
        changes: List[ConfigChange],
        metrics_before: Optional[Dict[str, float]] = None,
        metrics_after: Optional[Dict[str, float]] = None,
        deployed_by: str = "auto-tuner",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ImprovementRecord:
        """
        Record a configuration improvement.

        Args:
            new_config: New configuration
            description: Change description
            change_type: Type of change (TUNING/MANUAL/etc)
            changes: List of parameter changes
            metrics_before: Metrics before change
            metrics_after: Metrics after change
            deployed_by: Who deployed the change
            metadata: Additional metadata

        Returns:
            ImprovementRecord
        """
        # Increment version
        new_version = self.timeline.current_version + 1

        # Save config snapshot
        config_filename = f"config_v{new_version}.yaml"
        config_path = self.configs_dir / config_filename
        save_config(new_config, str(config_path))

        # Calculate config hash
        config_hash = self._hash_config(new_config)

        # Calculate improvement score
        improvement_score = None
        was_successful = None

        if metrics_before and metrics_after:
            improvement_score = self._calculate_improvement_score(
                metrics_before, metrics_after
            )
            was_successful = improvement_score > 0

        # Create record
        record = ImprovementRecord(
            version=new_version,
            description=description,
            change_type=change_type,
            config_path=str(config_path),
            config_hash=config_hash,
            changes=changes,
            metrics_before=metrics_before,
            metrics_after=metrics_after,
            improvement_score=improvement_score,
            was_successful=was_successful,
            deployed_by=deployed_by,
            metadata=metadata or {},
        )

        # Add to timeline
        self.timeline.improvements.append(record)
        self.timeline.current_version = new_version
        self.timeline.save(self.timeline_file)

        logger.info(
            f"Recorded improvement v{new_version}: {description} "
            f"(improvement={improvement_score:.3f if improvement_score else 'N/A'})"
        )

        return record

    def rollback(
        self, target_version: int, reason: str, rolled_back_by: str = "admin"
    ) -> RAGConfig:
        """
        Rollback to a previous configuration version.

        Args:
            target_version: Version to roll back to
            reason: Rollback reason
            rolled_back_by: Who initiated rollback

        Returns:
            RAGConfig for target version

        Raises:
            ValueError: If target version doesn't exist
        """
        logger.info(
            f"Rolling back from v{self.timeline.current_version} to v{target_version}"
        )

        # Find target version
        target_record = None
        for record in self.timeline.improvements:
            if record.version == target_version:
                target_record = record
                break

        if not target_record:
            raise ValueError(f"Version {target_version} not found")

        # Load target config
        target_config = load_config(target_record.config_path)

        # Create rollback record
        rollback = RollbackRecord(
            from_version=self.timeline.current_version,
            to_version=target_version,
            reason=reason,
            rolled_back_by=rolled_back_by,
        )

        self.timeline.rollbacks.append(rollback)
        self.timeline.current_version = target_version
        self.timeline.save(self.timeline_file)

        logger.info(f"Rollback complete: now at v{target_version}")

        return target_config

    def get_current_config(self) -> RAGConfig:
        """
        Get current configuration.

        Returns:
            Current RAGConfig

        Raises:
            ValueError: If no versions exist
        """
        if self.timeline.current_version == 0:
            raise ValueError("No configuration versions exist")

        current_record = None
        for record in self.timeline.improvements:
            if record.version == self.timeline.current_version:
                current_record = record
                break

        if not current_record:
            raise ValueError(
                f"Current version {self.timeline.current_version} not found"
            )

        return load_config(current_record.config_path)

    def get_version(self, version: int) -> RAGConfig:
        """
        Get specific configuration version.

        Args:
            version: Version number

        Returns:
            RAGConfig for that version

        Raises:
            ValueError: If version doesn't exist
        """
        for record in self.timeline.improvements:
            if record.version == version:
                return load_config(record.config_path)

        raise ValueError(f"Version {version} not found")

    def get_improvement_history(
        self, limit: Optional[int] = None
    ) -> List[ImprovementRecord]:
        """
        Get improvement history.

        Args:
            limit: Max number of records (most recent first)

        Returns:
            List of improvement records
        """
        history = sorted(
            self.timeline.improvements, key=lambda r: r.version, reverse=True
        )

        if limit:
            history = history[:limit]

        return history

    def get_rollback_history(
        self, limit: Optional[int] = None
    ) -> List[RollbackRecord]:
        """
        Get rollback history.

        Args:
            limit: Max number of records (most recent first)

        Returns:
            List of rollback records
        """
        history = sorted(
            self.timeline.rollbacks, key=lambda r: r.timestamp, reverse=True
        )

        if limit:
            history = history[:limit]

        return history

    def get_metric_trend(self, metric_name: str) -> List[Dict[str, Any]]:
        """
        Get trend for a specific metric across versions.

        Args:
            metric_name: Metric name (e.g., 'faithfulness')

        Returns:
            List of {version, timestamp, value} dicts
        """
        trend = []

        for record in self.timeline.improvements:
            if record.metrics_after and metric_name in record.metrics_after:
                trend.append(
                    {
                        "version": record.version,
                        "timestamp": record.timestamp,
                        "value": record.metrics_after[metric_name],
                    }
                )

        return sorted(trend, key=lambda x: x["version"])

    def compare_versions(
        self, version_a: int, version_b: int
    ) -> Dict[str, Any]:
        """
        Compare two configuration versions.

        Args:
            version_a: First version
            version_b: Second version

        Returns:
            Comparison dict with differences
        """
        config_a = self.get_version(version_a)
        config_b = self.get_version(version_b)

        # Find differences
        differences = self._diff_configs(config_a, config_b)

        # Get metrics for both
        record_a = next(r for r in self.timeline.improvements if r.version == version_a)
        record_b = next(r for r in self.timeline.improvements if r.version == version_b)

        metrics_a = record_a.metrics_after or {}
        metrics_b = record_b.metrics_after or {}

        return {
            "version_a": version_a,
            "version_b": version_b,
            "config_differences": differences,
            "metrics_a": metrics_a,
            "metrics_b": metrics_b,
            "metric_deltas": {
                k: metrics_b.get(k, 0) - metrics_a.get(k, 0)
                for k in set(metrics_a.keys()) | set(metrics_b.keys())
            },
        }

    def _hash_config(self, config: RAGConfig) -> str:
        """Generate hash of config for change detection."""
        import hashlib

        config_str = json.dumps(config.model_dump(), sort_keys=True, default=str)
        return hashlib.sha256(config_str.encode()).hexdigest()[:16]

    def _calculate_improvement_score(
        self, metrics_before: Dict[str, float], metrics_after: Dict[str, float]
    ) -> float:
        """
        Calculate improvement score.

        Combines quality metrics (higher is better) and latency (lower is better).

        Args:
            metrics_before: Metrics before change
            metrics_after: Metrics after change

        Returns:
            Improvement score (can be negative for degradation)
        """
        quality_metrics = [
            "faithfulness",
            "answer_relevancy",
            "context_precision",
            "context_recall",
        ]

        # Calculate quality delta
        quality_deltas = []
        for metric in quality_metrics:
            if metric in metrics_before and metric in metrics_after:
                delta = metrics_after[metric] - metrics_before[metric]
                quality_deltas.append(delta)

        avg_quality_delta = sum(quality_deltas) / len(quality_deltas) if quality_deltas else 0

        # Calculate latency delta (lower is better, so negate)
        latency_delta = 0
        if "avg_latency_ms" in metrics_before and "avg_latency_ms" in metrics_after:
            latency_before = metrics_before["avg_latency_ms"]
            latency_after = metrics_after["avg_latency_ms"]

            # Normalize to percentage change (negative if increased)
            if latency_before > 0:
                latency_delta = -(latency_after - latency_before) / latency_before

        # Combined score (80% quality, 20% latency)
        improvement_score = 0.8 * avg_quality_delta + 0.2 * latency_delta

        return improvement_score

    def _diff_configs(self, config_a: RAGConfig, config_b: RAGConfig) -> List[Dict[str, Any]]:
        """Find differences between two configs."""
        differences = []

        # Convert to dicts
        dict_a = config_a.model_dump()
        dict_b = config_b.model_dump()

        # Recursively compare
        self._diff_dicts("", dict_a, dict_b, differences)

        return differences

    def _diff_dicts(
        self, prefix: str, dict_a: Dict, dict_b: Dict, differences: List
    ) -> None:
        """Recursively diff nested dicts."""
        all_keys = set(dict_a.keys()) | set(dict_b.keys())

        for key in all_keys:
            full_key = f"{prefix}.{key}" if prefix else key

            value_a = dict_a.get(key)
            value_b = dict_b.get(key)

            # Skip nested dicts (recurse)
            if isinstance(value_a, dict) and isinstance(value_b, dict):
                self._diff_dicts(full_key, value_a, value_b, differences)
                continue

            # Compare values
            if value_a != value_b:
                differences.append(
                    {"param": full_key, "value_a": value_a, "value_b": value_b}
                )

    def export_timeline_summary(self) -> Dict[str, Any]:
        """
        Export timeline summary for visualization.

        Returns:
            Summary dict with timeline data
        """
        return {
            "current_version": self.timeline.current_version,
            "total_improvements": len(self.timeline.improvements),
            "total_rollbacks": len(self.timeline.rollbacks),
            "successful_improvements": sum(
                1 for r in self.timeline.improvements if r.was_successful
            ),
            "failed_improvements": sum(
                1 for r in self.timeline.improvements if r.was_successful is False
            ),
            "improvements": [
                {
                    "version": r.version,
                    "timestamp": r.timestamp.isoformat(),
                    "description": r.description,
                    "change_type": r.change_type,
                    "improvement_score": r.improvement_score,
                    "was_successful": r.was_successful,
                }
                for r in sorted(self.timeline.improvements, key=lambda x: x.version)
            ],
            "rollbacks": [
                {
                    "timestamp": r.timestamp.isoformat(),
                    "from_version": r.from_version,
                    "to_version": r.to_version,
                    "reason": r.reason,
                }
                for r in sorted(self.timeline.rollbacks, key=lambda x: x.timestamp)
            ],
        }
