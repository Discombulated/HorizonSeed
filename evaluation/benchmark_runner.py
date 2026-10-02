"""Offline, hash-pinned V4.2.1 report reproduction; never invokes an API."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from evaluation.regression import check_metrics, load_policy, run_tests
from evaluation.reports import class_metrics, recorded_traces, write_json

REPO = Path(__file__).resolve().parents[1]
DEFAULT_ARCHIVE = REPO / "benchmarks" / "v4.2.1"
DEFAULT_POLICY = Path(__file__).with_name("archive_thresholds.json")
REQUIRED_ARTIFACTS = {
    "gold/cases_gold.jsonl", "public/cases_public.jsonl",
    "predictions_llm_v421_final2_merged.jsonl", "evaluation_v421_final2.json",
    "docs/METHODOLOGY_v2.md",
}


def verify_archive(archive: Path) -> dict:
    manifest = json.loads((archive / "manifest.json").read_text(encoding="utf-8"))
    hashes = manifest["sha256"]
    if set(hashes) != REQUIRED_ARTIFACTS:
        raise ValueError("Manifest must pin exactly the required benchmark artifacts")
    for name, expected in hashes.items():
        actual = hashlib.sha256((archive / name).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"SHA256 mismatch: {name}")
    return manifest


def load_records(path: Path) -> dict:
    records = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        cid = row["case_id"]
        if not isinstance(cid, str) or not cid or cid in records:
            raise ValueError(f"Invalid or duplicate case ID: {cid}")
        records[cid] = row
    if not records:
        raise ValueError(f"Empty dataset: {path}")
    return records


def reproduce(archive: Path = DEFAULT_ARCHIVE, policy_path: Path = DEFAULT_POLICY) -> dict:
    manifest = verify_archive(archive)
    gold = load_records(archive / "gold/cases_gold.jsonl")
    public = load_records(archive / "public/cases_public.jsonl")
    predictions = load_records(archive / "predictions_llm_v421_final2_merged.jsonl")
    if not (set(gold) == set(public) == set(predictions)) or len(gold) != 80:
        raise ValueError("Expected 80 identical unique public/gold/prediction IDs")
    valid_classes = {"contradiction", "delivery_risk", "external_critique", "none"}
    for cid, row in predictions.items():
        if (row["status"] != "ok" or row["decision"] not in {"keep", "reject"}
                or row["finding_class"] not in valid_classes
                or not isinstance(row["evidence_quotes"], list)
                or type(row["api_calls"]) is not int or row["api_calls"] < 0):
            raise ValueError(f"Invalid prediction: {cid}")
    # Reuse the historical evaluator unchanged, preserving its legacy semantics.
    with tempfile.TemporaryDirectory(prefix="horizonseed-eval-") as directory:
        output = Path(directory) / "evaluation.json"
        subprocess.run([
            sys.executable, str(REPO / "tools/evaluate_llm_benchmark.py"),
            "--gold", str(archive / "gold/cases_gold.jsonl"),
            "--predictions", str(archive / "predictions_llm_v421_final2_merged.jsonl"),
            "--out", str(output),
        ], cwd=REPO, check=True, capture_output=True, text=True)
        metrics = json.loads(output.read_text(encoding="utf-8"))
    expected = json.loads((archive / "evaluation_v421_final2.json").read_text(encoding="utf-8"))
    if metrics != expected:
        raise ValueError("Recomputed report differs from the archived report")
    policy = load_policy(policy_path)
    gates = check_metrics(metrics, policy)
    regression = run_tests([REPO / "tests/test_v421.py"], REPO)
    regression["required_count_met"] = regression["total_count"] == policy["required_regression_tests"]
    missing_quotes = sorted(cid for cid, row in predictions.items()
                            if row["decision"] == "keep" and not row["evidence_quotes"])
    return {
        "schema_version": 1, "mode": "archived_replay", "fresh_pipeline_run": False,
        "passed": gates["passed"] and regression["passed"] and regression["required_count_met"],
        "archive": manifest, "archived_report_matches": True,
        "metrics": metrics, "classification_one_vs_rest": class_metrics(gold, predictions),
        "release_gates": gates, "regression": regression,
        "evidence": {"definition": "Non-empty evidence_quotes list, not semantic support",
                     "missing_quote_case_ids": missing_quotes, "semantic_grounding": None},
        "stage_traces": recorded_traces(predictions),
        "warnings": [
            "Archived replay does not evaluate future pipeline changes on 80 cases.",
            "Historical implementation commit and provider model revisions are unverified.",
            "Legacy model_usage sums cumulative snapshots; use api.total_calls for recorded calls.",
            "Legacy class table differs from the separate one-vs-rest classification table.",
            "Only recorded trace fields are exported; missing explanations are not inferred.",
        ],
    }



def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--out", type=Path, default=REPO / "reports/v421.json")
    args = parser.parse_args()
    output = args.out.resolve()
    archive = args.archive.resolve()
    if output == archive or archive in output.parents:
        parser.error("Report output must not overwrite the frozen archive")
    try:
        report = reproduce(archive, args.policy)
    except Exception as exc:
        report = {"schema_version": 1, "mode": "archived_replay", "passed": False,
                  "error": f"{type(exc).__name__}: {exc}"}
    write_json(output, report)
    print(f"{'PASS' if report['passed'] else 'FAIL'}: {output}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
