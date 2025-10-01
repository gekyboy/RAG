"""
CLI for running RAG evaluations.

Provides commands for:
- Running evaluations
- Generating test sets
- Creating baselines
- Running regression tests
- A/B comparisons
"""

import argparse
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from rag.core.config import load_config
from rag.core.logger import get_logger, setup_logging
from rag.evaluation.synthetic_generator import SyntheticTestGenerator
from rag.evaluation.test_pipeline import TestPipeline
from rag.evaluation.ab_testing import ABTester
from rag.pipeline.query_pipeline import QueryPipeline

logger = get_logger(__name__)


def cmd_generate_test_set(args):
    """Generate synthetic test set from corpus."""
    logger.info("Generating synthetic test set...")

    # Load config
    config = load_config(args.config)

    # Initialize generator
    generator = SyntheticTestGenerator(
        ollama_config=config.ollama,
        synthetic_config=config.evaluation.synthetic,
    )

    try:
        # Generate test set
        test_set = generator.generate_from_corpus(
            corpus_path=Path(args.corpus),
            output_path=Path(args.output),
        )

        # Validate
        validation_report = generator.validate_test_set(test_set)

        logger.info(f"\nTest Set Generated:")
        logger.info(f"  Total questions: {validation_report['num_questions']}")
        logger.info(f"  Difficulty distribution: {validation_report['difficulty_distribution']}")
        logger.info(f"  Type distribution: {validation_report['type_distribution']}")
        logger.info(f"  Avg question length: {validation_report['avg_question_length']:.1f} chars")
        logger.info(f"  Avg answer length: {validation_report['avg_answer_length']:.1f} chars")
        logger.info(f"  Valid: {validation_report['valid']}")

        if validation_report['issues']:
            logger.warning(f"  Issues: {len(validation_report['issues'])}")
            for issue in validation_report['issues'][:5]:
                logger.warning(f"    - {issue}")

        logger.info(f"\nSaved to: {args.output}")

    finally:
        generator.close()


def cmd_run_evaluation(args):
    """Run evaluation on test set."""
    logger.info("Running evaluation...")

    # Load config
    config = load_config(args.config)

    # Initialize query pipeline
    query_pipeline = QueryPipeline(config)
    query_pipeline.load_corpus(args.corpus)

    # Initialize test pipeline
    test_pipeline = TestPipeline(config, query_pipeline)

    try:
        # Run evaluation
        metrics = test_pipeline.run_evaluation(
            test_set_path=Path(args.test_set),
            config_name=args.name or Path(args.config).stem,
            output_path=Path(args.output) if args.output else None,
        )

        logger.info("\nEvaluation complete!")
        if args.output:
            logger.info(f"Results saved to: {args.output}")

    finally:
        test_pipeline.close()


def cmd_create_baseline(args):
    """Create baseline from evaluation."""
    logger.info("Creating baseline...")

    # Load config
    config = load_config(args.config)

    # Initialize query pipeline
    query_pipeline = QueryPipeline(config)
    query_pipeline.load_corpus(args.corpus)

    # Initialize test pipeline
    test_pipeline = TestPipeline(config, query_pipeline)

    try:
        # Create baseline
        baseline = test_pipeline.create_baseline(
            test_set_path=Path(args.test_set),
            config_name=args.name or Path(args.config).stem,
            output_path=Path(args.output) if args.output else None,
        )

        logger.info("\nBaseline created!")
        logger.info(f"  Faithfulness: {baseline.faithfulness:.3f}")
        logger.info(f"  Answer Relevancy: {baseline.answer_relevancy:.3f}")
        logger.info(f"  Context Precision: {baseline.context_precision:.3f}")
        logger.info(f"  Context Recall: {baseline.context_recall:.3f}")
        logger.info(f"  Avg Latency: {baseline.avg_latency_ms:.1f}ms")

        if args.output:
            logger.info(f"\nSaved to: {args.output}")

    finally:
        test_pipeline.close()


def cmd_regression_test(args):
    """Run regression test against baseline."""
    logger.info("Running regression test...")

    # Load config
    config = load_config(args.config)

    # Initialize query pipeline
    query_pipeline = QueryPipeline(config)
    query_pipeline.load_corpus(args.corpus)

    # Initialize test pipeline
    test_pipeline = TestPipeline(config, query_pipeline)

    try:
        # Run regression test
        result = test_pipeline.run_regression_test(
            test_set_path=Path(args.test_set),
            baseline_path=Path(args.baseline) if args.baseline else None,
            config_name=args.name or Path(args.config).stem,
        )

        logger.info("\nRegression Test Results:")
        logger.info(f"  Status: {'PASSED' if result.passed else 'FAILED'}")
        logger.info(f"\n  Deltas:")
        logger.info(f"    Faithfulness: {result.delta_faithfulness:+.3f}")
        logger.info(f"    Answer Relevancy: {result.delta_answer_relevancy:+.3f}")
        logger.info(f"    Context Precision: {result.delta_context_precision:+.3f}")
        logger.info(f"    Context Recall: {result.delta_context_recall:+.3f}")
        logger.info(f"    Latency: {result.delta_latency:+.1f}%")

        if result.alerts:
            logger.warning(f"\n  Alerts:")
            for alert in result.alerts:
                logger.warning(f"    - {alert}")

        if args.output:
            result.save(Path(args.output))
            logger.info(f"\nResults saved to: {args.output}")

        # Exit with error code if failed
        if not result.passed:
            sys.exit(1)

    finally:
        test_pipeline.close()


def cmd_ab_compare(args):
    """Run A/B comparison between two configs."""
    logger.info("Running A/B comparison...")

    # Initialize tester
    tester = ABTester()

    # Run comparison
    result = tester.compare_configs(
        config_a_path=Path(args.config_a),
        config_b_path=Path(args.config_b),
        test_set_path=Path(args.test_set),
        corpus_path=Path(args.corpus),
        output_path=Path(args.output) if args.output else None,
    )

    logger.info("\nA/B Comparison complete!")
    logger.info(f"  Winner: {result.winner.upper()}")

    if args.output:
        logger.info(f"\nResults saved to: {args.output}")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="RAG Evaluation CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # Global arguments
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Verbose logging"
    )

    # Subcommands
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Generate test set
    parser_generate = subparsers.add_parser(
        "generate",
        help="Generate synthetic test set from corpus"
    )
    parser_generate.add_argument("--config", required=True, help="Config YAML path")
    parser_generate.add_argument("--corpus", required=True, help="Corpus JSONL path")
    parser_generate.add_argument("--output", required=True, help="Output test set path")

    # Run evaluation
    parser_eval = subparsers.add_parser(
        "evaluate",
        help="Run evaluation on test set"
    )
    parser_eval.add_argument("--config", required=True, help="Config YAML path")
    parser_eval.add_argument("--corpus", required=True, help="Corpus JSONL path")
    parser_eval.add_argument("--test-set", required=True, help="Test set JSONL path")
    parser_eval.add_argument("--output", help="Output results JSON path")
    parser_eval.add_argument("--name", help="Config name for identification")

    # Create baseline
    parser_baseline = subparsers.add_parser(
        "baseline",
        help="Create baseline from evaluation"
    )
    parser_baseline.add_argument("--config", required=True, help="Config YAML path")
    parser_baseline.add_argument("--corpus", required=True, help="Corpus JSONL path")
    parser_baseline.add_argument("--test-set", required=True, help="Test set JSONL path")
    parser_baseline.add_argument("--output", help="Output baseline JSON path")
    parser_baseline.add_argument("--name", help="Config name for identification")

    # Regression test
    parser_regression = subparsers.add_parser(
        "regression",
        help="Run regression test against baseline"
    )
    parser_regression.add_argument("--config", required=True, help="Config YAML path")
    parser_regression.add_argument("--corpus", required=True, help="Corpus JSONL path")
    parser_regression.add_argument("--test-set", required=True, help="Test set JSONL path")
    parser_regression.add_argument("--baseline", help="Baseline JSON path (default from config)")
    parser_regression.add_argument("--output", help="Output regression result JSON path")
    parser_regression.add_argument("--name", help="Config name for identification")

    # A/B comparison
    parser_ab = subparsers.add_parser(
        "ab-compare",
        help="Compare two configurations"
    )
    parser_ab.add_argument("--config-a", required=True, help="Config A YAML path")
    parser_ab.add_argument("--config-b", required=True, help="Config B YAML path")
    parser_ab.add_argument("--corpus", required=True, help="Corpus JSONL path")
    parser_ab.add_argument("--test-set", required=True, help="Test set JSONL path")
    parser_ab.add_argument("--output", help="Output comparison JSON path")

    # Parse arguments
    args = parser.parse_args()

    # Setup logging
    log_level = "DEBUG" if args.verbose else "INFO"
    setup_logging(level=log_level, console=True)

    # Dispatch to command handler
    if args.command == "generate":
        cmd_generate_test_set(args)
    elif args.command == "evaluate":
        cmd_run_evaluation(args)
    elif args.command == "baseline":
        cmd_create_baseline(args)
    elif args.command == "regression":
        cmd_regression_test(args)
    elif args.command == "ab-compare":
        cmd_ab_compare(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
