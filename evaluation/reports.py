"""Stable report serialization and honest views of recorded benchmark traces."""
from __future__ import annotations

import json
from pathlib import Path


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def class_metrics(gold: dict, predictions: dict) -> dict:
    """One-vs-rest classification, including cross-class false positives and none.

    Kept under the wrong class is both a false positive for the predicted class
    and a false negative for the true class. This is separate from the preserved
    legacy evaluator's positive-finding-only class table.
    """
    result = {}
    for cls in ("contradiction", "delivery_risk", "external_critique", "none"):
        expected = {cid for cid, row in gold.items() if row["expected_finding_class"] == cls}
        actual = {cid for cid, row in predictions.items() if row["finding_class"] == cls}
        tp, fp, fn = len(expected & actual), len(actual - expected), len(expected - actual)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        result[cls] = {
            "tp": tp, "fp": fp, "fn": fn, "support": len(expected),
            "precision": round(precision, 4), "recall": round(recall, 4),
            "f1": round(2 * precision * recall / (precision + recall), 4) if precision + recall else 0.0,
        }
    return result


def recorded_traces(predictions: dict) -> list:
    """Never infer unrecorded gate decisions, claim fields or evidence spans."""
    return [{
        "case_id": cid,
        "trace_origin": "prediction_record",
        "trace_available": bool(row.get("trace")),
        "trace": row.get("trace"),
        "findings": row.get("predicted_findings", []),
        "decision": row["decision"],
        "finding_class": row["finding_class"],
        "evidence_quotes": row["evidence_quotes"],
    } for cid, row in sorted(predictions.items())]
