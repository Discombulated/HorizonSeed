"""Synthetic tests for incompatibility verification gates.

These pin the gate semantics in horizonseed_engine/incompatibility.py as
wired into verification.verify_pair: actor / scope / time /
constraint-prevents / exception-qualification-sequencing, each
pass/fail/unknown.  Shared vocabulary alone never makes a finding,
dependency alone is insufficient, compatible and unrelated pairs are
rejected with reasons, unknown actor/scope reject, and unknown time
caps the label at conditional.  Synthetic quotes only; no model calls,
no precision/recall claim.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from horizonseed_engine.claims import (Claim, NEG, NUM, YEAR, classify,
                                       topics_of)
from horizonseed_engine.incompatibility import (GATE_NAMES,
                                               evaluate_incompatibility)
from horizonseed_engine.verification import verify_pair


def claim(cid, quote, doc="doc"):
    return Claim(cid, doc, 0, quote, 0, len(quote), None, classify(quote),
                 topics_of(quote),
                 [{"value": float(m.group(1).replace(",", "")),
                   "unit": (m.group(2) or "").lower()}
                  for m in NUM.finditer(quote)],
                 [int(y) for y in YEAR.findall(quote)],
                 "negative" if NEG.search(quote) else "positive")


def verify(a, b):
    return verify_pair(a, b, {"score": 0, "shared_topics": []})


def gates(result):
    return result["incompatibility"]["gates"]


def test_gate_schema_every_gate_has_status_and_reason():
    a = claim("C1", "The goal is to produce desalination membranes "
                    "domestically by 2030.")
    b = claim("C2", "Desalination membrane output is limited to "
                    "40 units per year by existing plant.")
    result = evaluate_incompatibility(a, b)
    assert tuple(result["gates"]) == GATE_NAMES
    for gate in result["gates"].values():
        assert gate["status"] in ("pass", "fail", "unknown")
        assert gate["reason"]


def test_genuine_numeric_incompatibility_demonstrated():
    target = claim("C1", "The target is desalination membrane output of "
                         "100 units per year by 2028.")
    limit = claim("C2", "Desalination membrane output is limited to "
                        "40 units per year through 2028.")
    result = verify(target, limit)
    assert result["label"] == "demonstrated"
    assert "quantitative_infeasibility" in result["types"]
    assert all(g["status"] == "pass" for g in gates(result).values())


def test_genuine_explicit_opposite_polarity_demonstrated():
    pos = claim("C1", "We will maintain glacier sensor telemetry "
                      "through 2030.")
    neg = claim("C2", "We will not maintain glacier sensor telemetry "
                      "through 2030.")
    result = verify(pos, neg)
    assert result["label"] == "demonstrated"
    assert all(g["status"] == "pass" for g in gates(result).values())


def test_unknown_time_caps_numeric_at_conditional_and_flags():
    target = claim("C1", "The target is desalination membrane output of "
                         "100 units per year by 2028.")
    limit = claim("C2", "Desalination membrane output is limited to "
                        "40 units per year by existing plant.")
    result = verify(target, limit)
    assert result["label"] == "conditional"
    assert gates(result)["time"]["status"] == "unknown"
    assert any("time gate unknown" in r for r in result["reasons"])
    assert any("time gate unknown" in m
               for m in result["missing_evidence"])


def test_compatible_numeric_pair_rejected_with_reason():
    target = claim("C1", "The target is desalination membrane output of "
                         "30 units per year by 2028.")
    limit = claim("C2", "Desalination membrane output is limited to "
                        "90 units per year through 2028.")
    result = verify(target, limit)
    assert result["label"] == "unsupported"
    assert result["types"] == []
    assert gates(result)["constraint_prevents"]["status"] == "fail"
    assert any("compatible" in r or "at or below" in r
               for r in result["reasons"])


def test_unrelated_subjects_rejected_despite_shared_topic():
    target = claim("C1", "The goal is to expand the hospital nursing "
                         "workforce by 2030.")
    limit = claim("C2", "Welding workforce shortages will persist "
                        "until 2031.")
    result = verify(target, limit)
    assert result["label"] == "unsupported"
    assert gates(result)["scope"]["status"] == "fail"
    assert any("unrelated" in r for r in result["reasons"])


def test_shared_vocabulary_alone_never_a_finding():
    # Only generic policy vocabulary / a generic topic in common.
    target = claim("C1", "The government will expand production "
                         "capacity by 2030.")
    limit = claim("C2", "Production capacity is limited and output "
                        "cannot rise before 2031.")
    result = verify(target, limit)
    assert result["label"] == "unsupported"
    assert gates(result)["scope"]["status"] in ("fail", "unknown")
    # A shared specific topic with disjoint concrete subjects is also
    # vocabulary, not scope.
    target = claim("C3", "The goal is to expand semiconductor "
                         "packaging plants by 2030.")
    limit = claim("C4", "Semiconductor wafer shortages will persist "
                        "until 2031.")
    result = verify(target, limit)
    assert result["label"] == "unsupported"
    assert gates(result)["scope"]["status"] == "fail"


def test_disjoint_scope_qualifiers_rejected():
    target = claim("C1", "The goal is to expand harbour ferry "
                         "crossings in the north by 2030.")
    limit = claim("C2", "Harbour ferry shortages in the south will "
                        "persist until 2031.")
    result = verify(target, limit)
    assert result["label"] == "unsupported"
    assert gates(result)["scope"]["status"] == "fail"


def test_exception_carving_out_subject_rejected():
    aim = claim("C1", "We will maintain glacier sensor telemetry "
                      "through 2030.")
    constraint = claim("C2", "Glacier sensor telemetry cannot be "
                             "maintained through 2030 except glacier "
                             "sensor telemetry stations already funded.")
    result = verify(aim, constraint)
    assert result["label"] == "unsupported"
    gate = gates(result)["exception_qualification_sequencing"]
    assert gate["status"] == "fail"
    assert "exception" in gate["reason"]


def test_qualified_aim_rejected():
    aim = claim("C1", "We will expand the tidal turbine fleet by 2030 "
                      "where feasible.")
    limit = claim("C2", "Tidal turbine shortages will persist "
                        "until 2031.")
    result = verify(aim, limit)
    assert result["label"] == "unsupported"
    gate = gates(result)["exception_qualification_sequencing"]
    assert gate["status"] == "fail"
    assert "qualified" in gate["reason"]


def test_sequencing_constraint_lifts_before_aim_rejected():
    target = claim("C1", "The goal is to produce desalination "
                         "membranes domestically by 2030.")
    limit = claim("C2", "Desalination membrane output is limited "
                        "until 2027 by existing plant capacity.")
    result = verify(target, limit)
    assert result["label"] == "unsupported"
    assert gates(result)["time"]["status"] == "fail"


def test_sequenced_aim_after_expansion_rejected():
    aim = claim("C1", "After membrane plant expansion completes, we "
                      "will produce desalination membranes by 2030.")
    limit = claim("C2", "Desalination membrane shortages will persist "
                        "until 2031.")
    result = verify(aim, limit)
    assert result["label"] == "unsupported"
    gate = gates(result)["exception_qualification_sequencing"]
    assert gate["status"] == "fail"
    assert "sequenced" in gate["reason"]


def test_dependency_alone_insufficient():
    target = claim("C1", "The goal is to expand desalination membrane "
                         "output by 2030.")
    dep = claim("C2", "Desalination membrane production depends on "
                      "imported polymer feedstock.")
    result = verify(target, dep)
    assert result["label"] == "unsupported"
    gate = gates(result)["constraint_prevents"]
    assert gate["status"] == "fail"
    assert "dependency alone is insufficient" in gate["reason"]


def test_independence_aim_negated_by_dependency_is_conditional():
    target = claim("C1", "The goal is complete desalination membrane "
                         "independence by 2030.")
    dep = claim("C2", "Desalination membrane production depends on "
                      "imported polymer feedstock.")
    result = verify(target, dep)
    assert result["label"] == "conditional"
    assert gates(result)["constraint_prevents"]["status"] == "pass"
    # No temporal anchor on the dependency quote: flagged, not hidden.
    assert gates(result)["time"]["status"] == "unknown"


def test_unknown_actor_across_documents_rejected():
    target = claim("C1", "The target is desalination membrane output "
                         "of 100 units per year by 2028.", doc="strategy")
    limit = claim("C2", "Desalination membrane output is limited to "
                        "40 units per year through 2028.", doc="review")
    result = verify(target, limit)
    assert result["label"] == "unsupported"
    assert gates(result)["actor"]["status"] == "unknown"
    assert any("actor gate unknown" in r for r in result["reasons"])


def test_same_named_actor_across_documents_passes():
    target = claim("C1", "The Harbour Board target is harbour ferry "
                         "capacity of 100 crossings per year by 2028.",
                   doc="strategy")
    limit = claim("C2", "The Harbour Board states harbour ferry "
                        "capacity is limited to 40 crossings per year "
                        "through 2028.", doc="review")
    result = verify(target, limit)
    assert gates(result)["actor"]["status"] == "pass"
    assert result["label"] == "demonstrated"


def test_different_named_actors_rejected():
    pos = claim("C1", "The Harbour Board will maintain glacier sensor "
                      "telemetry through 2030.")
    neg = claim("C2", "The Regional Council will not maintain glacier "
                      "sensor telemetry through 2030.")
    result = verify(pos, neg)
    assert result["label"] == "unsupported"
    assert gates(result)["actor"]["status"] == "fail"
