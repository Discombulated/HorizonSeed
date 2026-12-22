import json

import pytest

from horizonseed_engine.numeric_adjudication import score_files


def write(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")
    return path


def test_scoring_keeps_unresolved_and_unreviewed_separate(tmp_path):
    result = write(tmp_path / "result.json", {"version": "numeric-review/1", "findings": [
        {"id": "a", "status": "CANDIDATE"}, {"id": "b", "status": "CANDIDATE"},
        {"id": "c", "status": "INDETERMINATE"}, {"id": "d", "status": "REJECTED"},
        {"id": "e", "status": "CANDIDATE"}]})
    labels = write(tmp_path / "labels.json", {"version": "numeric-adjudication/1", "protocol_id": "p1",
        "labels": [{"id": "a", "label": "genuine_discrepancy"},
                   {"id": "b", "label": "invalid_comparison"},
                   {"id": "c", "label": "genuine_discrepancy"},
                   {"id": "d", "label": "indeterminate"},
                   {"id": "f", "label": "genuine_discrepancy"}]})
    scored = score_files(result, labels)
    assert scored["counts"] == {"tp": 1, "fp": 1, "fn": 2, "tn": 0,
                                "resolved_abstentions": 1, "unresolved_gold": 1,
                                "unreviewed_predictions": 1}
    assert scored["false_candidate_rate"]["rate"] == 0.5
    assert scored["missing_prediction_ids"] == ["f"]
    assert scored["unreviewed_prediction_ids"] == ["e"]
    assert not scored["independent_review_verified"]


def test_empty_denominators_and_duplicate_labels(tmp_path):
    result = write(tmp_path / "result.json", {"version": "numeric-review/1", "findings": []})
    labels = {"version": "numeric-adjudication/1", "protocol_id": "p1", "labels": []}
    path = write(tmp_path / "labels.json", labels)
    assert score_files(result, path)["precision"]["rate"] is None
    labels["labels"] = [{"id": "a", "label": "indeterminate"}] * 2
    write(path, labels)
    with pytest.raises(ValueError, match="duplicate"):
        score_files(result, path)
