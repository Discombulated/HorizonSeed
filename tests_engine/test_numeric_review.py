"""Numeric-review regression suite, including manifest filesystem boundary cases."""

import hashlib
import json

import pytest

from horizonseed_engine.numeric_review import review_file


def manifest(tmp_path):
    rows = [("total", "100", "MW"), ("a", "40", "MW"), ("b", "55", "MW"),
            ("pct", "40", "%"), ("actual", "40", "MW")]
    text = "\n".join(f"{name} {value} {unit}" for name, value, unit in rows)
    (tmp_path / "source.txt").write_bytes(text.encode())
    claims = []
    for name, value, unit in rows:
        quote = f"{name} {value} {unit}"
        start = text.index(quote)
        claims.append({"id": name, "value": value, "unit": unit, "subject": "plant",
                       "metric": "output", "definition": "net", "scope": "site",
                       "period": "year", "qualifier_review": "reviewed", "qualifiers": [],
                       "evidence": {"source_id": "s", "start": start, "end": start + len(quote),
                                    "quote": quote}})
    for c in claims[1:3]:
        c.update(component=c["id"], partition_id="parts")
    claims[0]["population"] = "all"
    claims[1]["subset_of"] = "all"
    claims[3]["denominator_id"] = "total"
    claims[4]["as_of"] = "2026-01-11"
    spec = {"version": "numeric-review/1", "sources": [{"id": "s", "kind": "original_text",
            "path": "source.txt", "sha256": hashlib.sha256(text.encode()).hexdigest()}],
            "claims": claims, "comparisons": [
                {"id": "tie", "kind": "tie_out", "claim_ids": ["total", "actual"]},
                {"id": "sum", "kind": "sum", "claim_ids": ["total", "a", "b"],
                 "partition_id": "parts", "partition_members": ["a", "b"]},
                {"id": "share", "kind": "share", "claim_ids": ["a", "total", "pct"]},
                {"id": "pace", "kind": "pace", "claim_ids": ["total", "actual"],
                 "start": "2026-01-01", "as_of": "2026-01-11", "deadline": "2026-01-26"}]}
    return spec


def run(tmp_path, spec):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return review_file(path)


def test_exact_arithmetic_and_candidate_only(tmp_path):
    result = run(tmp_path, manifest(tmp_path))
    assert [(f["status"], f["left"], f["right"]) for f in result["findings"]] == [
        ("CANDIDATE", "100", "40"), ("CANDIDATE", "95", "100"),
        ("REJECTED", "40", "40"), ("REJECTED", "100", "100")]
    assert result["manifest_sha256"] and result["source_sha256"]["s"]


@pytest.mark.parametrize("field,value", [("unit", "kW"), ("period", "month"),
    ("definition", "gross"), ("scope", "other"), ("qualifiers", ["excluding losses"]),
    ("qualifier_review", "pending")])
def test_incomparable_or_unreviewed_abstains(tmp_path, field, value):
    spec = manifest(tmp_path)
    spec["claims"][4][field] = value
    assert run(tmp_path, spec)["findings"][0]["status"] == "INDETERMINATE"


def test_evidence_and_partition_errors_abstain(tmp_path):
    spec = manifest(tmp_path)
    spec["claims"][4]["evidence"]["quote"] = "invented"
    spec["comparisons"][1]["partition_members"] = ["a"]
    spec["claims"][3]["denominator_id"] = "wrong"
    result = run(tmp_path, spec)
    assert all(f["status"] == "INDETERMINATE" for f in result["findings"])
    assert result["unresolved_claims"][0]["claim_id"] == "actual"


def test_changed_source_and_ocr_are_not_accepted(tmp_path):
    spec = manifest(tmp_path)
    (tmp_path / "source.txt").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="hash mismatch"):
        run(tmp_path, spec)
    spec["sources"][0]["kind"] = "ocr"
    with pytest.raises(ValueError, match="original text"):
        run(tmp_path, spec)


def test_cli_emits_review(tmp_path, capsys):
    from horizonseed_engine.cli import main

    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest(tmp_path)), encoding="utf-8")
    assert main(["numeric-review", str(path)]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["version"] == "numeric-review/1"
    assert output["source_paths"] == {"s": "source.txt"}


def test_source_paths_cannot_escape_manifest_directory(tmp_path):
    outside = tmp_path.parent / "outside-source.txt"
    outside.write_text("secret 100 MW", encoding="utf-8")
    root = tmp_path / "case"
    root.mkdir()
    spec = manifest(root)
    spec["sources"][0]["path"] = "../outside-source.txt"
    with pytest.raises(ValueError, match="escapes manifest directory"):
        run(root, spec)
    spec["sources"][0]["path"] = str(outside.resolve())
    with pytest.raises(ValueError, match="absolute source paths"):
        run(root, spec)


def test_malformed_comparison_abstains_instead_of_crashing(tmp_path):
    spec = manifest(tmp_path)
    spec["comparisons"].append(["not", "a", "mapping"])
    spec["comparisons"].append({"id": "bad-ids", "kind": "tie_out",
                                "claim_ids": [["unhashable"]]})
    result = run(tmp_path, spec)
    assert result["findings"][-2]["status"] == "INDETERMINATE"
    assert result["findings"][-1]["status"] == "INDETERMINATE"


def test_malformed_manifest_collections_fail_closed(tmp_path):
    spec = manifest(tmp_path)
    spec["comparisons"] = {}
    with pytest.raises(ValueError, match="comparisons must be a list"):
        run(tmp_path, spec)
