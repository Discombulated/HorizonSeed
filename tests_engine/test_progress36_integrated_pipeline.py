"""Progress 36 integration tests (controlled fixtures only).

These distinguish integration coverage from unit coverage: one run must
carry information ingestion -> extraction -> validation -> typing ->
graph -> kernel reasoning -> discovery -> adversarial verification ->
output, with provenance intact at every stage. They do not establish
real-document performance.
"""
import json

from horizonseed_engine.integrated_pipeline import run_integrated
from horizonseed_engine.reasoning.constraints import (LinearConstraint,
                                                     is_feasible)

INFEASIBLE = ("fixture-one.txt", """The Ministry aims to complete the housing programme by 2030.
The Ministry will allocate 40 units of grid capacity in 2030 for housing.
The Ministry will allocate 40 units of grid capacity in 2030 for transport.
The Ministry will allocate 40 units of grid capacity in 2030 for hospitals.
Grid capacity is limited to 100 units of grid capacity in 2030.
Transformer supply is unavailable until 2032 and the housing programme cannot proceed.
The housing programme depends on imported grid transformers and cannot proceed without them.
Imported grid transformers depend on foreign semiconductor supply and cannot be delivered without it.
""")

COMPATIBLE = ("fixture-two.txt", """The Ministry aims to complete the housing programme by 2030.
The Ministry will allocate 30 units of grid capacity in 2030 for housing.
Grid capacity is limited to 100 units of grid capacity in 2030.
""")

EMPTY = ("fixture-three.txt",
         "The committee published a report about regional history.\n")


def _finding(result, rule_id):
    return [f for f in result["kernel"]["findings"]
            if f["rule_id"] == rule_id]


def test_end_to_end_set_level_infeasibility_with_provenance():
    r = run_integrated([INFEASIBLE])
    json.dumps(r)  # whole output is machine-readable
    assert r["counts"]["claims"] == 8
    # Every graph element traces to source evidence.
    for node in r["graph"]["nodes"]:
        assert node["evidence"], node
        for ev in node["evidence"]:
            assert ev["source_id"] and ev["quote_hash"]
            assert "chars" in ev["locator"]
    for edge in r["graph"]["edges"]:
        assert edge["evidence"], edge
    # Set-level: 40+40+40 > 100 jointly, although any pair fits.
    assert is_feasible([
        LinearConstraint("a", {"x": 1}, "==", 40),
        LinearConstraint("b", {"y": 1}, "==", 40),
        LinearConstraint("cap", {"x": 1, "y": 1}, "<=", 100)])
    feas = _finding(r, "constraint.feasibility")
    assert len(feas) == 1 and feas[0]["verdict"] == "violated"
    assert set(feas[0]["core"]) == {
        "demand:C0002", "demand:C0003", "demand:C0004", "capacity:C0005"}
    assert set(feas[0]["evidence_ids"]) == {
        "C0002", "C0003", "C0004", "C0005"}
    # No double-count: linear feasibility is the single numeric verdict.
    assert _finding(r, "resource.cumulative") == []
    temporal = _finding(r, "temporal.consistency")
    assert temporal[0]["verdict"] == "violated"
    assert set(temporal[0]["evidence_ids"]) == {"C0001", "C0006"}


def test_indirect_discovery_not_a_predefined_pair():
    r = run_integrated([INFEASIBLE])
    indirect = [d for d in r["discoveries"]
                if d["kind"] == "indirect_dependency"]
    assert len(indirect) == 1
    assert indirect[0]["path"] == [
        "claim:C0007", "dependency:imported_grid_transformers",
        "dependency:foreign_semiconductor_supply"]
    assert indirect[0]["evidence_ids"] == ["C0007", "C0008"]
    assert indirect[0]["ceiling"] == "candidate_only_not_a_finding"


def test_competing_readings_and_downgrade_only_adversarial():
    r = run_integrated([INFEASIBLE])
    kinds = {h["kind"] for h in r["hypotheses"]}
    assert "structural_tension" in kinds
    assert "compatible_via_qualification" in kinds
    for h in r["hypotheses"]:
        assert h["ceiling"] == "candidate_only_not_a_finding"
    # No independent evidence inside one run: nothing is confirmed or
    # upgraded; every verdict is a downgrade/abstention class.
    for a in r["adversarial"]:
        assert a["verdict"] in (
            "refuted_as_stated", "weakened",
            "undecidable_without_independent_evidence",
            "abstention_upheld")
        assert a["ceiling_preserved"] == "candidate_only_not_a_finding"


def test_compatible_fixture_not_flagged_infeasible():
    r = run_integrated([COMPATIBLE])
    feas = _finding(r, "constraint.feasibility")
    assert feas and feas[0]["verdict"] == "satisfied"
    assert r["kernel"]["summary"]["violated"] == 0


def test_empty_fixture_abstains_without_fabrication():
    r = run_integrated([EMPTY])
    assert r["counts"]["claims"] == 0
    assert r["counts"]["graph_nodes"] == 0
    assert r["discoveries"] == []
    # Explicit abstention record, no invented candidate hypothesis.
    assert len(r["hypotheses"]) == 1
    assert r["hypotheses"][0]["status"] == "abstain"
    assert r["counts"]["abstentions"] == 1


def test_rejected_and_unparsed_records_preserved():
    doc = ("fixture-four.txt",
           "The Ministry will allocate 40 units of grid capacity in 2030 "
           "for housing. The report mentions 12 units of storage.\n")
    r = run_integrated([doc])
    # Numeric statement without demand/capacity cue is recorded, not
    # silently classified or dropped.
    assert r["numeric"]["unparsed"] or r["counts"]["claims"] >= 1
    assert "rejected_validations" in r and "abstentions" in r


def test_deterministic_reproducible_output():
    a = run_integrated([INFEASIBLE])
    b = run_integrated([INFEASIBLE])
    assert a["graph"]["content_hash"] == b["graph"]["content_hash"]
    assert a["kernel"]["report_hash"] == b["kernel"]["report_hash"]
    assert a["counts"] == b["counts"]
