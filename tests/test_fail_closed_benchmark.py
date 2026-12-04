"""Regression tests for fail-closed execution and evidence scoring."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def test_failed_and_partial_predictions_are_not_semantic_negatives(tmp_path):
    gold = tmp_path / "gold.jsonl"
    gold.write_text(
        "\n".join(json.dumps({
            "case_id": case_id, "source_type": "synthetic",
            "family": "fixture", "gold_decision": "keep",
            "expected_finding_class": "contradiction",
        }) for case_id in ("POS-1", "POS-2")) + "\n",
        encoding="utf-8",
    )
    predictions = tmp_path / "predictions.jsonl"
    predictions.write_text(
        "\n".join([
            json.dumps({"case_id": "POS-1", "decision": "error",
                        "finding_class": "none", "status": "failed"}),
            json.dumps({"case_id": "POS-2", "decision": "reject",
                        "finding_class": "none", "status": "partial"}),
        ]) + "\n",
        encoding="utf-8",
    )
    output = tmp_path / "scores.json"
    subprocess.run([
        sys.executable, "-B", str(ROOT / "tools" / "evaluate_llm_benchmark.py"),
        "--gold", str(gold), "--predictions", str(predictions), "--out", str(output),
    ], cwd=tmp_path, check=True, capture_output=True)
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["gold_cases"] == 2
    assert report["prediction_records"] == 2
    assert report["cases"] == 0
    assert report["evaluation_status"] == "no_evaluable_cases"
    assert report["precision"] is None
    assert report["recall"] is None
    assert report["f1"] is None
    assert report["evidence_grounding_rate"] is None
    assert report["finding_class_accuracy"] is None
    assert all(m["precision"] is None for m in report["by_finding_class"].values())
    assert report["unevaluable_cases"] == [
        {"case_id": "POS-1", "status": "failed"},
        {"case_id": "POS-2", "status": "partial"},
    ]
    assert report["status_counts"] == {"failed": 1, "partial": 1}
    assert report["fn"] == 0


def test_generated_description_cannot_stand_in_for_source_evidence(tmp_path):
    doc_text = "The fictional plan requires 40 clinics. Only 20 clinics are available."
    (tmp_path / "DEMO.pipeline_doc.txt").write_text(doc_text, encoding="utf-8")
    gold = tmp_path / "gold.jsonl"
    gold.write_text(json.dumps({
        "case_id": "DEMO", "status": "ADJUDICATED",
        "findings": [{
            "finding_id": "DEMO-F1", "label": "delivery_risk",
            "spans": [
                {"role": "requirement", "start": 0, "end": 38},
                {"role": "availability", "start": 39, "end": len(doc_text)},
            ],
        }],
    }) + "\n", encoding="utf-8")
    predictions = tmp_path / "predictions.jsonl"
    predictions.write_text(json.dumps({
        "case_id": "DEMO", "status": "success",
        "predicted_findings": [{
            "title": "Generated paraphrase",
            "finding_class": "delivery_risk",
            "description": doc_text,
        }],
    }) + "\n", encoding="utf-8")
    output = tmp_path / "scores.json"
    env = os.environ.copy()
    env.update(
        HORIZONSEED_STAGE_GOLD=str(gold),
        HORIZONSEED_STAGE_PREDICTIONS=str(predictions),
        HORIZONSEED_STAGE_DOCS=str(tmp_path),
        HORIZONSEED_STAGE_OUT=str(output),
    )
    subprocess.run([
        sys.executable, "-B", str(ROOT / "phase3" / "score_stage_attributes.py"),
    ], cwd=tmp_path, env=env, check=True, capture_output=True)
    totals = json.loads(output.read_text(encoding="utf-8"))["totals"]
    assert (totals["id_tp"], totals["id_fn"], totals["id_fp"]) == (0, 1, 1)



def test_nonempty_quote_is_not_reported_as_verified_grounding(tmp_path):
    gold = tmp_path / "gold.jsonl"
    gold.write_text(json.dumps({
        "case_id": "POS-1", "source_type": "synthetic",
        "family": "fixture", "gold_decision": "keep",
        "expected_finding_class": "contradiction",
    }) + "\\n", encoding="utf-8")
    predictions = tmp_path / "predictions.jsonl"
    predictions.write_text(json.dumps({
        "case_id": "POS-1", "decision": "keep",
        "finding_class": "contradiction", "status": "success",
        "evidence_quotes": ["A quote that has not been checked against the source."],
    }) + "\\n", encoding="utf-8")
    output = tmp_path / "scores.json"
    subprocess.run([
        sys.executable, "-B", str(ROOT / "tools" / "evaluate_llm_benchmark.py"),
        "--gold", str(gold), "--predictions", str(predictions), "--out", str(output),
    ], cwd=tmp_path, check=True, capture_output=True)
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["evaluation_status"] == "complete"
    assert report["evidence_quote_presence_rate"] == 1.0
    assert report["evidence_grounding_rate"] is None



def test_prediction_without_execution_status_is_unevaluable(tmp_path):
    gold = tmp_path / "gold.jsonl"
    gold.write_text(json.dumps({
        "case_id": "POS-1", "source_type": "synthetic",
        "family": "fixture", "gold_decision": "keep",
        "expected_finding_class": "contradiction",
    }) + "\\n", encoding="utf-8")
    predictions = tmp_path / "predictions.jsonl"
    predictions.write_text(json.dumps({
        "case_id": "POS-1", "decision": "reject",
        "finding_class": "none",
    }) + "\\n", encoding="utf-8")
    output = tmp_path / "scores.json"
    subprocess.run([
        sys.executable, "-B", str(ROOT / "tools" / "evaluate_llm_benchmark.py"),
        "--gold", str(gold), "--predictions", str(predictions), "--out", str(output),
    ], cwd=tmp_path, check=True, capture_output=True)
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["evaluation_status"] == "no_evaluable_cases"
    assert report["status_counts"] == {"unknown": 1}
    assert report["fn"] == 0
