#!/usr/bin/env python
"""
Comprehensive test runner for RAG system.

Runs all test categories and generates combined reports.
"""

import sys
import subprocess
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any


class TestRunner:
    """Orchestrates all test execution and reporting."""

    def __init__(self, repo_root: Path):
        self.repo_root = repo_root
        self.results = {
            "timestamp": datetime.now().isoformat(),
            "categories": {},
            "summary": {}
        }

    def run_test_category(
        self,
        category: str,
        path: str,
        markers: List[str] = None
    ) -> Dict[str, Any]:
        """Run a specific test category."""
        print(f"\n{'='*60}")
        print(f"Running {category} tests...")
        print(f"{'='*60}\n")

        cmd = [
            "python", "-m", "pytest",
            path,
            "-v",
            "--tb=short",
            "--color=yes"
        ]

        if markers:
            cmd.extend(["-m", " and ".join(markers)])

        result = subprocess.run(
            cmd,
            cwd=self.repo_root,
            capture_output=True,
            text=True
        )

        # Parse output
        output_lines = result.stdout.split("\n")
        passed = sum(1 for line in output_lines if "PASSED" in line)
        failed = sum(1 for line in output_lines if "FAILED" in line)
        skipped = sum(1 for line in output_lines if "SKIPPED" in line)

        category_result = {
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "exit_code": result.returncode,
            "duration_seconds": 0  # Would need to parse from pytest output
        }

        self.results["categories"][category] = category_result

        print(f"\n{category} Results:")
        print(f"  Passed: {passed}")
        print(f"  Failed: {failed}")
        print(f"  Skipped: {skipped}")

        return category_result

    def run_all_tests(self, parallel: bool = False):
        """Run all test categories."""
        categories = [
            ("Unit", "tests/unit", []),
            ("Integration", "tests/integration", ["integration"]),
            ("E2E", "tests/e2e", ["e2e"]),
            ("Performance", "tests/performance", ["performance"]),
            ("Regression", "tests/regression", ["regression"])
        ]

        for name, path, markers in categories:
            test_path = self.repo_root / path

            if test_path.exists():
                self.run_test_category(name, str(test_path), markers)
            else:
                print(f"Skipping {name}: {path} not found")

        # Calculate summary
        total_passed = sum(c.get("passed", 0) for c in self.results["categories"].values())
        total_failed = sum(c.get("failed", 0) for c in self.results["categories"].values())
        total_skipped = sum(c.get("skipped", 0) for c in self.results["categories"].values())

        self.results["summary"] = {
            "total_passed": total_passed,
            "total_failed": total_failed,
            "total_skipped": total_skipped,
            "total_tests": total_passed + total_failed + total_skipped,
            "success_rate": (total_passed / (total_passed + total_failed) * 100)
                           if (total_passed + total_failed) > 0 else 0
        }

    def run_with_coverage(self):
        """Run tests with coverage."""
        print(f"\n{'='*60}")
        print("Running tests with coverage...")
        print(f"{'='*60}\n")

        cmd = [
            "python", "-m", "pytest",
            "tests/",
            "--cov=rag",
            "--cov-report=html",
            "--cov-report=term-missing",
            "--cov-report=json",
            "-v"
        ]

        result = subprocess.run(
            cmd,
            cwd=self.repo_root
        )

        return result.returncode

    def generate_report(self, output_path: Path):
        """Generate JSON report."""
        with open(output_path, "w") as f:
            json.dump(self.results, f, indent=2)

        print(f"\nReport saved to: {output_path}")

    def generate_html_report(self, output_path: Path):
        """Generate HTML report."""
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>RAG Test Report</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        h1 {{ color: #333; }}
        table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
        th {{ background-color: #4CAF50; color: white; }}
        .passed {{ color: green; font-weight: bold; }}
        .failed {{ color: red; font-weight: bold; }}
        .skipped {{ color: orange; }}
        .summary {{ background-color: #f9f9f9; padding: 20px; margin: 20px 0; }}
    </style>
</head>
<body>
    <h1>RAG System Test Report</h1>
    <p>Generated: {self.results['timestamp']}</p>

    <div class="summary">
        <h2>Summary</h2>
        <p><strong>Total Tests:</strong> {self.results['summary']['total_tests']}</p>
        <p class="passed">Passed: {self.results['summary']['total_passed']}</p>
        <p class="failed">Failed: {self.results['summary']['total_failed']}</p>
        <p class="skipped">Skipped: {self.results['summary']['total_skipped']}</p>
        <p><strong>Success Rate:</strong> {self.results['summary']['success_rate']:.1f}%</p>
    </div>

    <h2>Results by Category</h2>
    <table>
        <tr>
            <th>Category</th>
            <th>Passed</th>
            <th>Failed</th>
            <th>Skipped</th>
            <th>Exit Code</th>
        </tr>
"""

        for category, result in self.results["categories"].items():
            html += f"""
        <tr>
            <td>{category}</td>
            <td class="passed">{result.get('passed', 0)}</td>
            <td class="failed">{result.get('failed', 0)}</td>
            <td class="skipped">{result.get('skipped', 0)}</td>
            <td>{result.get('exit_code', 'N/A')}</td>
        </tr>
"""

        html += """
    </table>
</body>
</html>
"""

        with open(output_path, "w") as f:
            f.write(html)

        print(f"HTML report saved to: {output_path}")

    def print_summary(self):
        """Print test summary."""
        print(f"\n{'='*60}")
        print("TEST SUMMARY")
        print(f"{'='*60}\n")

        summary = self.results["summary"]

        print(f"Total Tests: {summary['total_tests']}")
        print(f"Passed: {summary['total_passed']} ✓")
        print(f"Failed: {summary['total_failed']} ✗")
        print(f"Skipped: {summary['total_skipped']} ○")
        print(f"Success Rate: {summary['success_rate']:.1f}%")

        print(f"\n{'='*60}\n")

        # Exit with error if any tests failed
        if summary["total_failed"] > 0:
            sys.exit(1)
        else:
            sys.exit(0)


def main():
    """Main entry point."""
    repo_root = Path(__file__).parent.parent

    runner = TestRunner(repo_root)

    # Parse args
    if "--coverage" in sys.argv:
        exit_code = runner.run_with_coverage()
        sys.exit(exit_code)
    elif "--quick" in sys.argv:
        # Run only unit and integration tests
        runner.run_test_category("Unit", "tests/unit")
        runner.run_test_category("Integration", "tests/integration", ["integration"])
    else:
        # Run all tests
        runner.run_all_tests()

    # Generate reports
    reports_dir = repo_root / "test_reports"
    reports_dir.mkdir(exist_ok=True)

    runner.generate_report(reports_dir / "test_results.json")
    runner.generate_html_report(reports_dir / "test_results.html")

    # Print summary
    runner.print_summary()


if __name__ == "__main__":
    main()
