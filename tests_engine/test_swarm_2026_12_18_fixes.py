"""Swarm 2026-12-18 regression tests: verified defects from specialist
audits (docs/engineering/swarm_2026-12-18/). Synthetic only."""
import pytest

from horizonseed_engine.adversarial_verification import verify_hypothesis
from horizonseed_engine.hypothesis_generation import (
    EvidenceItem, generate_hypotheses)
from horizonseed_engine.ingestion import chunk_document, document_from_text
from horizonseed_engine.integrated_pipeline import run_integrated
from horizonseed_engine.pipeline import analyse_documents
from horizonseed_engine.reasoning.causal import CausalEdge, CausalGraph
from horizonseed_engine.reasoning.constraints import (
    LinearConstraint, variable_bounds)
from horizonseed_engine.reasoning.counterfactual import (
    Bin, Lit, Ref, StructuralModel)
from horizonseed_engine.reasoning.graph import Scope
from horizonseed_engine.reasoning.graph_analysis import min_cut
from horizonseed_engine.reasoning.graph import (
    Edge, EdgeKind, Node, NodeKind, PolicyGraph)
from horizonseed_engine.reasoning.resources import (
    Capacity, Demand, allocate_divisible, check_cumulative)
from horizonseed_engine.reasoning.temporal import Task, check_schedule
from horizonseed_engine.reasoning.types import Verdict


def test_cumulative_split_capacity_windows():
    f = check_cumulative([Demand("d", "r", 10, 0, 10)],
                         [Capacity("r", 10, 0, 5), Capacity("r", 10, 5, 10)])
    assert f[0].verdict is Verdict.SATISFIED


def test_cumulative_other_period_capacity_is_unknown_not_zero():
    f = check_cumulative([Demand("d", "r", 30, 2030, 2031)],
                         [Capacity("r", 10, 2020, 2021)])
    assert f[0].verdict is Verdict.UNKNOWN


def test_allocate_divisible_unstated_slot_unknown():
    assert allocate_divisible(
        [Demand("d", "r", 10, 0, 1)], {}).verdict is Verdict.UNKNOWN
    assert allocate_divisible([], {}).verdict is Verdict.UNKNOWN


def test_scope_both_unstated_unknown():
    assert Scope(valid_from=0, valid_to=10).overlap(
        Scope(valid_from=0, valid_to=10)) is Verdict.UNKNOWN


def test_schedule_unstated_release_not_proven_breach():
    assert check_schedule(
        [Task("a", 10, deadline=5)]).verdict is Verdict.UNKNOWN
    assert check_schedule(
        [Task("a", 10, release=0, deadline=5)]).verdict is Verdict.VIOLATED


def test_counterfactual_ambiguous_no_query_unknown():
    m = StructuralModel({"X": Lit(0), "Y": Bin("*", Ref("X"), Ref("U"))},
                        exogenous=["U"])
    f = m.counterfactual({"X": 1}, observed={"Y": 0},
                         domains={"U": [1, 2]})
    assert f.verdict is Verdict.UNKNOWN


def test_causal_effect_sign_guards():
    cyclic = CausalGraph(["A", "B"], [CausalEdge("A", "B", 1),
                                      CausalEdge("B", "A", 1)])
    assert cyclic.effect_sign("A", "B").verdict is Verdict.UNKNOWN
    assert CausalGraph(["A"], []).effect_sign(
        "A", "ZZ").verdict is Verdict.UNKNOWN


def test_variable_bounds_infeasible_raises():
    with pytest.raises(ValueError):
        variable_bounds([LinearConstraint("a", {"x": 1}, ">=", 5),
                         LinearConstraint("b", {"x": 1}, "<=", 3)], "x")
    with pytest.raises(ValueError):
        variable_bounds([LinearConstraint("a", {"x": 1}, ">=", 5),
                         LinearConstraint("a", {"x": 1}, "<=", 3)], "x")


def test_min_cut_source_equals_sink_raises():
    g = PolicyGraph([Node("A", NodeKind.STATE)],
                    [Edge("e", "A", "A", EdgeKind.CAUSES,
                          attributes={"capacity": 1})])
    with pytest.raises(ValueError):
        min_cut(g, "A", "A")


def _ev(eid, kind, quote, source="doc-a", **kw):
    kw.setdefault("topics", ("widget supply",))
    kw.setdefault("verified", True)
    kw.setdefault("actor", "Alpha")
    kw.setdefault("scopes", ("north",))
    kw.setdefault("period", (2030, 2032))
    return EvidenceItem(eid, quote, source, kind=kind, **kw)


def test_junk_verification_evidence_does_not_survive():
    aim = _ev("E1", "target", "Alpha will deliver 100 widgets each year.")
    con = _ev("E2", "constraint", "Widget supply is capped at 40 units.",
              source="doc-b")
    junk = EvidenceItem("J", "The cafeteria menu lists soup.", "doc-a",
                        kind="observation", verified=False, span=(0, 30))
    tension = next(h for h in generate_hypotheses([aim, con])
                   if h.kind == "structural_tension")
    result = verify_hypothesis(tension, [aim, con, junk],
                               verification_evidence_ids=("J",))
    assert result.verdict != "survives_challenges"
    assert "invalid_verification_evidence" in {
        c.code for c in result.challenges}


def test_generic_topic_alone_does_not_link():
    a = EvidenceItem("A", "We will invest in harbour dredging.", "d1",
                     kind="commitment", topics=("funding",), verified=True)
    b = EvidenceItem("B", "Library budgets are limited.", "d2",
                     kind="constraint", topics=("funding",), verified=True)
    assert generate_hypotheses([a, b])[0].status == "abstain"


def test_negated_aim_not_tension_with_constraint():
    a = _ev("E1", "commitment", "Alpha will not guarantee widget supply.",
            polarity=-1)
    b = _ev("E2", "constraint", "Widget supply is limited.", source="doc-b")
    assert all(h.kind != "structural_tension"
               for h in generate_hypotheses([a, b]))


def test_integrated_numeric_comma_and_conflict_and_negation():
    r = run_integrated([("t",
        "The Ministry will allocate 1,000 units of grid capacity in "
        "2030 for housing. Grid capacity is limited to 100 units of "
        "grid capacity in 2030.")])
    assert r["numeric"]["demands"][0]["amount"] == "1000"
    assert r["counts"]["kernel_summary"]["violated"] == 1  # no double
    r = run_integrated([("t",
        "Grid capacity is not limited to 30 units of grid capacity in "
        "2030. The Ministry will allocate 40 units of grid capacity "
        "in 2030 for housing.")])
    assert r["counts"]["kernel_summary"]["violated"] == 0
    assert r["numeric"]["unparsed"]


def test_integrated_temporal_two_unavailable_no_crash():
    r = run_integrated([("t",
        "The Ministry will deliver grid transformers by 2030. "
        "Grid transformers are not available until 2032. "
        "Grid transformers are unavailable until 2033.")])
    assert r["temporal_links"]


def test_integrated_input_validation_and_empty_abstention():
    with pytest.raises(ValueError):
        run_integrated("bare string")
    with pytest.raises(ValueError):
        run_integrated([("t", "x")], l_max=0)
    r = run_integrated([("t", "The committee published a report.")])
    assert r["counts"]["abstentions"] == 1


def test_chunk_whitespace_free_linear_and_validation():
    doc = document_from_text("a.txt", "x" * 200000, set())
    chunks = chunk_document(doc)
    assert chunks and chunks[-1]["end"] == 200000
    with pytest.raises(ValueError):
        chunk_document(doc, size=True)


def test_same_stem_documents_do_not_collide(tmp_path):
    docs = []
    for sub, amount in (("a", 140), ("b", 60)):
        d = tmp_path / sub
        d.mkdir()
        p = d / "report.txt"
        p.write_text(
            f"The Ministry will allocate {amount} units of grid "
            "capacity in 2030 for housing. Grid capacity is limited "
            "to 100 units of grid capacity in 2030.\n")
        docs.append(str(p))
    from horizonseed_engine.pipeline import analyse
    r = analyse(docs)
    assert len({d["doc_id"] for d in r["documents"]}) == 2
    assert len(r["claims"]) == 4


def test_pipeline_max_findings_validation():
    with pytest.raises(ValueError):
        analyse_documents([], max_findings=-1)


def test_ambiguous_capacity_abstains_end_to_end():
    r = run_integrated([("t",
        "The Ministry will allocate 80 units of grid capacity in 2030 "
        "for housing. Grid capacity is limited to 50 units of grid "
        "capacity in 2030. Grid capacity is limited to 100 units of "
        "grid capacity in 2030.")])
    assert r["counts"]["kernel_summary"]["violated"] == 0
    assert r["counts"]["kernel_summary"]["satisfied"] == 0


def test_no_more_than_capacity_and_trailing_conditional():
    r = run_integrated([("t",
        "The Ministry will allocate 80 units of grid capacity in 2030 "
        "for housing. Grid capacity is limited to no more than 50 "
        "units of grid capacity in 2030.")])
    assert r["counts"]["kernel_summary"]["violated"] == 1
    r = run_integrated([("t",
        "The Ministry will allocate 80 units of grid capacity in 2030 "
        "for housing if funding arrives. Grid capacity is limited "
        "to 50 units of grid capacity in 2030.")])
    assert r["counts"]["kernel_summary"]["violated"] == 0


def test_schedule_diamond_memoised_and_own_release_proof():
    tasks = [Task("a", 1), Task("b", 10, release=100, after=("a",),
                  deadline=105)]
    assert check_schedule(tasks).verdict is Verdict.VIOLATED
