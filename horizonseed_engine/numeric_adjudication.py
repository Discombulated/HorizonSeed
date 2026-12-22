"""Score a numeric review against separately supplied adjudications.

The caller must establish reviewer independence and the frozen evaluation
protocol outside this program. IDs refer to the predeclared comparison set.
"""
from hashlib import sha256
import json
from pathlib import Path

VERSION = "numeric-adjudication/1"
LABELS = {"genuine_discrepancy", "explained_difference", "invalid_comparison", "indeterminate"}
STATUSES = {"CANDIDATE", "REJECTED", "INDETERMINATE"}


def _ratio(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "rate": numerator / denominator if denominator else None}


def _index(rows, field, allowed):
    if not isinstance(rows, list):
        raise ValueError("expected a list of records")
    result = {}
    for row in rows:
        if (not isinstance(row, dict) or not isinstance(row.get("id"), str)
                or not row["id"] or row["id"] in result or row.get(field) not in allowed):
            raise ValueError("invalid or duplicate " + field + " record")
        result[row["id"]] = row[field]
    return result


def score_files(result_path, labels_path):
    result_bytes, labels_bytes = Path(result_path).read_bytes(), Path(labels_path).read_bytes()
    result, labels = json.loads(result_bytes), json.loads(labels_bytes)
    if result.get("version") != "numeric-review/1" or labels.get("version") != VERSION:
        raise ValueError("unsupported result or adjudication version")
    if not isinstance(labels.get("protocol_id"), str) or not labels["protocol_id"].strip():
        raise ValueError("protocol_id required")
    predictions = _index(result.get("findings"), "status", STATUSES)
    gold = _index(labels.get("labels"), "label", LABELS)
    missing = sorted(set(gold) - set(predictions))
    unreviewed = sorted(set(predictions) - set(gold))
    tp = fp = fn = tn = unresolved = abstentions = 0
    for cid, label in gold.items():
        if label == "indeterminate":
            unresolved += 1
            continue
        if cid not in predictions:
            fn += label == "genuine_discrepancy"
            continue
        abstentions += predictions[cid] == "INDETERMINATE"
        predicted = predictions[cid] == "CANDIDATE"
        positive = label == "genuine_discrepancy"
        tp += predicted and positive
        fp += predicted and not positive
        fn += not predicted and positive
        tn += not predicted and not positive
    return {"version": VERSION, "protocol_id": labels["protocol_id"],
            "result_sha256": sha256(result_bytes).hexdigest(),
            "labels_sha256": sha256(labels_bytes).hexdigest(),
            "independent_review_verified": False,
            "counts": {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
                       "resolved_abstentions": abstentions, "unresolved_gold": unresolved,
                       "unreviewed_predictions": len(unreviewed)},
            "precision": _ratio(tp, tp + fp), "recall": _ratio(tp, tp + fn),
            "false_candidate_rate": _ratio(fp, tp + fp),
            "missing_prediction_ids": missing, "unreviewed_prediction_ids": unreviewed,
            "limitations": ["Unreviewed predictions and indeterminate labels are excluded. Missing positive predictions count as false negatives.",
                            "Independence and protocol freezing require external verification."]}
