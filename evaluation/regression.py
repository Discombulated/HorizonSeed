"""Explicit release gates and the small offline regression harness.

The release policy lives in ``release_thresholds.json`` so it is reviewable and
machine-enforceable.  The fallback test runner is intentionally tiny: the
current regression file is a collection of plain ``test_*`` functions and the
bundled runtime does not necessarily include pytest.  When pytest is present,
callers may still use it normally; this module makes the frozen suite runnable
in the same environment as the benchmark.
"""
from __future__ import annotations

import importlib.util
import json
import traceback
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


HERE = Path(__file__).resolve().parent
DEFAULT_POLICY = HERE / "release_thresholds.json"


def load_policy(path: Path = DEFAULT_POLICY) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def check_metrics(metrics: Dict[str, Any], policy: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Return explicit pass/fail checks for the release policy."""
    policy = policy or load_policy()
    checks = []

    def check(name: str, actual: Any, operator: str, expected: Any, passed: bool) -> None:
        checks.append({
            "name": name,
            "actual": actual,
            "operator": operator,
            "expected": expected,
            "passed": bool(passed),
        })

    check("cases", metrics.get("cases"), "==", policy["expected_cases"],
          metrics.get("cases") == policy["expected_cases"])
    check("false_positives", metrics.get("fp"), "<=", policy["max_fp"],
          "fp" in metrics and int(metrics["fp"]) <= policy["max_fp"])
    check("recall", metrics.get("recall"), ">=", policy["min_recall"],
          float(metrics.get("recall", 0.0)) >= policy["min_recall"])
    check("evidence_grounding_rate", metrics.get("evidence_grounding_rate"), ">=",
          policy["min_evidence_grounding"],
          float(metrics.get("evidence_grounding_rate", 0.0)) >= policy["min_evidence_grounding"])
    check("finding_class_accuracy", metrics.get("finding_class_accuracy"), ">=",
          policy["min_finding_class_accuracy"],
          float(metrics.get("finding_class_accuracy", 0.0)) >= policy["min_finding_class_accuracy"])

    if policy.get("require_no_missing_predictions"):
        missing = metrics.get("missing_predictions", [])
        check("missing_predictions", missing, "==", [], not missing)
    if policy.get("require_no_extra_predictions"):
        extra = metrics.get("extra_predictions", [])
        check("extra_predictions", extra, "==", [], not extra)

    return {
        "passed": all(c["passed"] for c in checks),
        "policy": policy,
        "checks": checks,
    }


def _load_test_module(path: Path, repo: Path):
    import sys

    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    module_name = f"horizonseed_release_test_{abs(hash(path.resolve()))}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load test module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_tests(test_paths: Iterable[Path], repo: Path) -> Dict[str, Any]:
    """Run plain ``test_*`` functions and return a machine-readable result."""
    results: List[Dict[str, Any]] = []
    for path in test_paths:
        module = _load_test_module(path, repo)
        for name in sorted(n for n in dir(module) if n.startswith("test_")):
            fn = getattr(module, name)
            if not callable(fn):
                continue
            try:
                fn()
                results.append({"file": str(path), "name": name, "passed": True})
            except Exception as exc:  # noqa: BLE001
                results.append({
                    "file": str(path),
                    "name": name,
                    "passed": False,
                    "error": f"{type(exc).__name__}: {exc}",
                    "traceback": traceback.format_exc(limit=8),
                })
    passed = sum(1 for r in results if r["passed"])
    return {
        "passed": passed == len(results) and bool(results),
        "passed_count": passed,
        "total_count": len(results),
        "failed": [r for r in results if not r["passed"]],
        "tests": results,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--test-file", type=Path, action="append", required=True)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    args = parser.parse_args()
    result = run_tests(args.test_file, args.repo)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    raise SystemExit(0 if result["passed"] else 1)
