"""Progress 30: structural policy graph + kernel composition.
Synthetic fixtures only; no historical document is read or tuned against."""
import pytest

from horizonseed_engine.reasoning import (
    Edge, EdgeKind, EvidenceRef, Modality, Node, NodeKind, PolicyGraph,
    ReasoningKernel, Scope, Verdict, conflict_findings, structural_gaps,
)
from horizonseed_engine.reasoning.logical import Assertion
from horizonseed_engine.reasoning.temporal import DifferenceConstraint, TemporalNetwork, at

EV = EvidenceRef("ev1", "doc1", "p.3", "abc123")
FULL = Scope(actor_id="ministry", jurisdiction="IN", population="all",
             valid_from="2027-01-01", valid_to="2030-12-31", tags={"energy"})


def sample_graph():
    nodes = [
        Node("ministry", NodeKind.ACTOR, evidence=(EV,)),
        Node("obj", NodeKind.OBJECTIVE, scope=FULL, evidence=(EV,)),
        Node("inst", NodeKind.INSTRUMENT, evidence=(EV,)),
        Node("mech", NodeKind.MECHANISM, evidence=(EV,)),
        Node("budget", NodeKind.RESOURCE, evidence=(EV,),
             attributes={"capacity": 100}),
        Node("orphan_obj", NodeKind.OBJECTIVE, evidence=(EV,)),
    ]
    edges = [
        Edge("e1", "ministry", "obj", EdgeKind.PURSUES, evidence=(EV,)),
        Edge("e2", "ministry", "inst", EdgeKind.OWNS, evidence=(EV,)),
        Edge("e3", "inst", "mech", EdgeKind.ENABLES, evidence=(EV,)),
        Edge("e4", "mech", "obj", EdgeKind.CAUSES, polarity=1, evidence=(EV,)),
        Edge("e5", "mech", "budget", EdgeKind.CONSUMES, evidence=(EV,),
             attributes={"amount": 60, "start": 0, "end": 10}),
        Edge("e6", "inst", "budget", EdgeKind.CONSUMES, evidence=(EV,),
             attributes={"amount": 60, "start": 5, "end": 15}),
    ]
    return PolicyGraph(nodes, edges)


def test_graph_validation_rejects_duplicates_and_dangling():
    with pytest.raises(ValueError):
        PolicyGraph([Node("a", NodeKind.ACTOR), Node("a", NodeKind.ACTOR)])
    with pytest.raises(ValueError):
        PolicyGraph([Node("a", NodeKind.ACTOR)],
                    [Edge("e", "a", "ghost", EdgeKind.USES)])
    with pytest.raises(ValueError):
        Edge("e", "a", "b", EdgeKind.CAUSES, polarity=2)


def test_graph_immutability_and_hash_stability():
    g = sample_graph()
    h = g.content_hash()
    g2 = g.without_node("mech")
    assert g.content_hash() == h and "mech" in g and "mech" not in g2
    assert PolicyGraph.from_dict(g.to_dict()).content_hash() == h
    # insertion order does not change identity
    shuffled = PolicyGraph(list(reversed(g.nodes)), list(reversed(g.edges)))
    assert shuffled.content_hash() == h


def test_scope_overlap_three_valued():
    assert FULL.overlap(FULL) is Verdict.SATISFIED
    disjoint_time = Scope(actor_id="ministry", jurisdiction="IN",
                          population="all", valid_from="2031-01-01",
                          valid_to="2032-01-01", tags={"energy"})
    assert FULL.overlap(disjoint_time) is Verdict.VIOLATED
    # unstated fields -> undecidable, never assumed to overlap
    assert FULL.overlap(Scope()) is Verdict.UNKNOWN
    assert Scope(jurisdiction="IN").overlap(Scope(jurisdiction="IN")) \
        is Verdict.UNKNOWN  # time/actor unstated
    with pytest.raises(ValueError):
        Scope(valid_from="2030-01-01", valid_to="2029-01-01")


def test_structural_gaps_open_vs_closed_world():
    g = sample_graph()
    open_gaps = structural_gaps(g)
    orphan = [f for f in open_gaps if "orphan_obj" in f.subject_ids]
    assert orphan and all(f.verdict is Verdict.UNKNOWN for f in orphan)
    closed = structural_gaps(g, closed_world=True)
    orphan_closed = [f for f in closed if "orphan_obj" in f.subject_ids
                     and f.rule_id != "gap.node_without_evidence"]
    assert orphan_closed and all(f.verdict is Verdict.VIOLATED
                                 for f in orphan_closed)
    # the fully-wired objective has no machinery/actor gap either way
    assert not [f for f in closed if f.subject_ids == ("obj",)]


def test_node_without_evidence_is_unknown_not_pass():
    g = PolicyGraph([Node("a", NodeKind.ACTOR)])
    findings = structural_gaps(g, closed_world=True)
    ev_gap = [f for f in findings if f.rule_id == "gap.node_without_evidence"]
    assert ev_gap and ev_gap[0].verdict is Verdict.UNKNOWN


def _conflict_graph(scope_a, scope_b, exception_scope=None):
    nodes = [Node("a", NodeKind.OBJECTIVE, scope=scope_a, evidence=(EV,)),
             Node("b", NodeKind.CONSTRAINT, scope=scope_b, evidence=(EV,))]
    edges = [Edge("c1", "a", "b", EdgeKind.CONFLICTS_WITH, evidence=(EV,))]
    if exception_scope is not None:
        nodes.append(Node("exc", NodeKind.EXCEPTION,
                          scope=exception_scope, evidence=(EV,)))
        edges.append(Edge("x1", "exc", "a", EdgeKind.EXEMPTS, evidence=(EV,)))
    return PolicyGraph(nodes, edges)


def test_conflict_adjudication():
    # provably overlapping, no exception -> violated (graph-relative)
    f = conflict_findings(_conflict_graph(FULL, FULL))[0]
    assert f.verdict is Verdict.VIOLATED and f.core == ("c1",)
    # disjoint jurisdiction -> no live conflict
    other = Scope(actor_id="ministry", jurisdiction="FR", population="all",
                  valid_from="2027-01-01", valid_to="2030-12-31", tags={"energy"})
    assert conflict_findings(_conflict_graph(FULL, other))[0].verdict \
        is Verdict.SATISFIED
    # unstated scope -> unknown, not upgraded
    assert conflict_findings(_conflict_graph(FULL, Scope()))[0].verdict \
        is Verdict.UNKNOWN
    # overlapping exception resolves; undecidable exception does not
    assert conflict_findings(_conflict_graph(FULL, FULL, FULL))[0].verdict \
        is Verdict.SATISFIED
    assert conflict_findings(_conflict_graph(FULL, FULL, Scope()))[0].verdict \
        is Verdict.UNKNOWN


def test_kernel_composes_facets_and_derives_resources():
    g = sample_graph()
    report = ReasoningKernel(
        g,
        assertions=[Assertion("a1", "funded -> built"),
                    Assertion("a2", "funded"), Assertion("a3", "!built")],
        temporal=TemporalNetwork(at("start", 0, cid="s") +
                                 [DifferenceConstraint("d", "start", "end", -1),
                                  DifferenceConstraint("e", "end", "start", -5)]),
    ).run()
    by_rule = {}
    for f in report.findings:
        by_rule.setdefault(f.rule_id, []).append(f)
    assert by_rule["logic.consistency"][0].verdict is Verdict.VIOLATED
    assert by_rule["temporal.consistency"][0].verdict is Verdict.VIOLATED
    # 60 + 60 overlapping demand vs capacity 100, derived from graph attrs
    assert by_rule["resource.cumulative"][0].verdict is Verdict.VIOLATED
    assert set(by_rule["resource.cumulative"][0].core) == {"e5", "e6"}
    assert by_rule["kernel.objective_reachable"]
    assert report.graph_hash == g.content_hash()
    assert report.summary["violated"] >= 3
    payload = report.to_dict()
    assert payload["report_hash"] and payload["assumptions"]


def test_kernel_incomplete_consumes_edge_is_unknown_not_defaulted():
    g = sample_graph().with_edge(
        Edge("e7", "mech", "budget", EdgeKind.CONSUMES, evidence=(EV,),
             attributes={"amount": 10}))  # no window stated
    report = ReasoningKernel(g).run()
    incomplete = [f for f in report.findings
                  if f.rule_id == "kernel.resource_demand_incomplete"]
    assert incomplete and incomplete[0].verdict is Verdict.UNKNOWN
    assert "start" in incomplete[0].explanation


def test_kernel_requirement_cycle_modality_gate():
    def cycle_graph(modality):
        nodes = [Node(x, NodeKind.MECHANISM, evidence=(EV,)) for x in "ab"]
        edges = [Edge("r1", "a", "b", EdgeKind.REQUIRES, modality=modality),
                 Edge("r2", "b", "a", EdgeKind.REQUIRES, modality=modality)]
        return PolicyGraph(nodes, edges)

    required = ReasoningKernel(cycle_graph(Modality.REQUIRED)).run()
    f = [x for x in required.findings if x.rule_id == "kernel.requirement_cycle"]
    assert f and f[0].verdict is Verdict.VIOLATED
    unstated = ReasoningKernel(cycle_graph(Modality.UNKNOWN)).run()
    f = [x for x in unstated.findings if x.rule_id == "kernel.requirement_cycle"]
    assert f and f[0].verdict is Verdict.UNKNOWN
