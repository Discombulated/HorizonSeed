"""Progress 31 facets: causal / resource / graph / counterfactual.
Synthetic fixtures only."""
from fractions import Fraction

import pytest

from horizonseed_engine.reasoning import (
    Edge, EdgeKind, Node, NodeKind, PolicyGraph, Verdict,
)
from horizonseed_engine.reasoning.causal import CausalEdge, CausalGraph
from horizonseed_engine.reasoning.counterfactual import (
    Bin, If, Lit, Ref, StructuralModel, graph_counterfactual,
    minimal_interventions,
)
from horizonseed_engine.reasoning.graph_analysis import (
    articulation_points, betweenness_centrality, cycles, min_cut,
    reachable, shortest_path, single_points_of_failure,
    strongly_connected_components, weighted_shortest_path,
)
from horizonseed_engine.reasoning.resources import (
    Capacity, Demand, StockEvent, allocate_divisible, allocate_indivisible,
    check_cumulative, check_stock, cumulative_profile, earliest_depletion,
)


def dag():
    # x -> z <- y ; z -> w ; x -> w (direct, negative)
    return CausalGraph(
        ["x", "y", "z", "w"],
        [CausalEdge("x", "z", 1), CausalEdge("y", "z", 1),
         CausalEdge("z", "w", 1), CausalEdge("x", "w", -1)])


# --- causal ----------------------------------------------------------------
def test_causal_acyclicity_and_cycle_detection():
    assert dag().check_acyclic().verdict is Verdict.SATISFIED
    cyclic = CausalGraph(["a", "b"],
                         [CausalEdge("a", "b"), CausalEdge("b", "a")])
    f = cyclic.check_acyclic()
    assert f.verdict is Verdict.VIOLATED and set(f.core) == {"a", "b"}
    with pytest.raises(ValueError):
        cyclic.d_separated("a", "b")


def test_d_separation_collider_and_chain():
    g = dag()
    assert g.d_separated("x", "y")                 # collider z blocks
    assert not g.d_separated("x", "y", ["z"])      # conditioning opens it
    assert not g.d_separated("x", "y", ["w"])      # descendant of collider
    chain = CausalGraph(["a", "b", "c"],
                        [CausalEdge("a", "b"), CausalEdge("b", "c")])
    assert not chain.d_separated("a", "c")
    assert chain.d_separated("a", "c", ["b"])
    fork = CausalGraph(["a", "b", "c"],
                       [CausalEdge("b", "a"), CausalEdge("b", "c")])
    assert fork.d_separated("a", "c", ["b"])
    assert fork.confounders("a", "c") == ("b",)


def test_effect_sign_agreement_conflict_and_unstated():
    g = dag()
    # x->z->w is +, x->w is - : ambiguous without magnitudes
    assert g.effect_sign("x", "w").verdict is Verdict.UNKNOWN
    assert g.effect_sign("y", "w").verdict is Verdict.SATISFIED
    assert dict(g.effect_sign("y", "w").detail)["effect_sign"] == 1
    assert g.effect_sign("w", "x").verdict is Verdict.SATISFIED  # no path
    unstated = CausalGraph(["a", "b"], [CausalEdge("a", "b", 0)])
    assert unstated.effect_sign("a", "b").verdict is Verdict.UNKNOWN


def test_intervention_surgery_does_not_mutate_original():
    g = dag()
    intervened = g.intervene("z")
    assert intervened.parents("z") == frozenset()
    assert g.parents("z") == frozenset({"x", "y"})
    # z on x->z<-y, and w on x->w<-z<-y, are both colliders
    assert dag().colliders_on_paths("x", "y") == ("w", "z")


# --- graph analysis ----------------------------------------------------------
def graph_fixture():
    nodes = [Node(n, NodeKind.STATE) for n in "abcde"]
    edges = [
        Edge("e1", "a", "b", EdgeKind.CAUSES, polarity=1,
             attributes={"weight": 2, "capacity": 5}),
        Edge("e2", "b", "c", EdgeKind.CAUSES, polarity=1,
             attributes={"weight": 2, "capacity": 3}),
        Edge("e3", "a", "c", EdgeKind.CAUSES, polarity=-1,
             attributes={"weight": 10, "capacity": 1}),
        Edge("e4", "c", "a", EdgeKind.CAUSES, polarity=1,
             attributes={"weight": 1, "capacity": 2}),
        Edge("e5", "c", "d", EdgeKind.CAUSES, polarity=0),  # no weight/capacity
        Edge("e6", "d", "e", EdgeKind.CAUSES, polarity=1,
             attributes={"weight": 1, "capacity": 4}),
    ]
    return PolicyGraph(nodes, edges)


def test_graph_reachability_scc_cycles():
    g = graph_fixture()
    assert reachable(g, "a") == frozenset({"a", "b", "c", "d", "e"})
    assert shortest_path(g, "a", "e") == ("a", "c", "d", "e")
    assert shortest_path(g, "e", "a") is None
    sccs = strongly_connected_components(g)
    assert frozenset({"a", "b", "c"}) in sccs
    found = dict(cycles(g))
    assert found[("a", "b", "c")] == 1      # reinforcing
    assert found[("a", "c")] == -1          # balancing


def test_graph_weighted_path_and_min_cut_report_skipped_edges():
    g = graph_fixture()
    path, cost, skipped = weighted_shortest_path(g, "a", "c")
    assert path == ("a", "b", "c") and cost == 4
    path, cost, skipped = weighted_shortest_path(g, "a", "e")
    assert path is None and skipped == ("e5",)  # no invented weight
    value, cut, side, skipped = min_cut(g, "a", "c")
    assert value == 4 and set(cut) == {"e2", "e3"}  # 3 + 1 bottleneck


def test_graph_centrality_articulation_spof():
    g = graph_fixture()
    centrality = betweenness_centrality(g)
    assert centrality["c"] > centrality["e"] == 0
    assert "d" in articulation_points(g)
    assert single_points_of_failure(g, ["a"], ["e"]) == ("c", "d")
    assert single_points_of_failure(g, ["e"], ["a"]) is None  # already cut


# --- resources ---------------------------------------------------------------
def test_cumulative_overload_and_unstated_capacity():
    demands = [Demand("d1", "budget", 60, 0, 10),
               Demand("d2", "budget", 60, 5, 15),
               Demand("d3", "staff", 5, 0, 10)]
    findings = check_cumulative(demands, [Capacity("budget", 100)])
    by_subject = {f.subject_ids[0]: f for f in findings}
    assert by_subject["budget"].verdict is Verdict.VIOLATED
    assert set(by_subject["budget"].core) == {"d1", "d2"}
    assert by_subject["staff"].verdict is Verdict.UNKNOWN  # capacity unstated
    profile = cumulative_profile(demands, "budget")
    assert (Fraction(5), Fraction(10), Fraction(120), ("d1", "d2")) in profile


def test_divisible_allocation_exact_flow():
    demands = [Demand("d1", "r", 5, 0, 2), Demand("d2", "r", 5, 1, 3)]
    ok = allocate_divisible(demands, {("r", 0): 3, ("r", 1): 4, ("r", 2): 3})
    assert ok.verdict is Verdict.SATISFIED
    short = allocate_divisible(demands, {("r", 0): 3, ("r", 1): 3, ("r", 2): 3})
    assert short.verdict is Verdict.VIOLATED
    assert dict(short.detail)["shortfall"] == "1"


def test_indivisible_and_stock_and_depletion():
    demands = [Demand("d1", "r", 60, 0, 10), Demand("d2", "r", 60, 5, 15)]
    assert allocate_indivisible(demands, 100).verdict is Verdict.VIOLATED
    assert allocate_indivisible(demands, 120).verdict is Verdict.SATISFIED
    assert allocate_indivisible([], 100).verdict is Verdict.UNKNOWN
    events = [StockEvent("in", 1, 50), StockEvent("out", 2, -80),
              StockEvent("out2", 3, -10)]
    f = check_stock(20, events, resource="grain")
    assert f.verdict is Verdict.VIOLATED and "out" in f.core
    assert check_stock(100, events).verdict is Verdict.SATISFIED
    assert earliest_depletion(100, 3, 5) == Fraction(50)
    assert earliest_depletion(100, 5, 5) is None


# --- counterfactual ------------------------------------------------------------
def model():
    # x exogenous-ish via equation from u; y = 2x + u ; z = y if x>3 else 0
    return StructuralModel(
        {"x": Ref("u"),
         "y": Bin("+", Bin("*", Lit(2), Ref("x")), Ref("u")),
         "z": If(Bin(">", Ref("x"), Lit(3)), Ref("y"), Lit(0))},
        exogenous=["u"])


def test_counterfactual_known_background_and_abduction():
    m = model()
    f = m.counterfactual({"x": 10}, exogenous_values={"u": 1}, query="y")
    assert f.verdict is Verdict.SATISFIED
    assert dict(f.detail)["counterfactual_values"] == ("21",)
    # observed y=7 with x=u => 3u=7 has no solution in domain -> unknown
    f = m.counterfactual({"x": 10}, observed={"y": 7},
                         domains={"u": [0, 1, 2, 3]}, query="y")
    assert f.verdict is Verdict.UNKNOWN
    # observed y=6 => u=2 uniquely; counterfactual y = 20+2
    f = m.counterfactual({"x": 10}, observed={"y": 6},
                         domains={"u": [0, 1, 2, 3]}, query="y")
    assert f.verdict is Verdict.SATISFIED
    assert dict(f.detail)["counterfactual_values"] == ("22",)


def test_counterfactual_ambiguous_abduction_not_picked():
    # y = u^2-ish via u*u: u=2 and u=-2 both give y=4, disagree on x
    m = StructuralModel({"x": Ref("u"), "y": Bin("*", Ref("u"), Ref("u"))},
                        exogenous=["u"])
    f = m.counterfactual({}, observed={"y": 4},
                         domains={"u": [-2, -1, 0, 1, 2]}, query="x")
    assert f.verdict is Verdict.UNKNOWN
    assert set(dict(f.detail)["counterfactual_values"]) == {"-2", "2"}
    with pytest.raises(ValueError):
        StructuralModel({"a": Ref("b"), "b": Ref("a")})


def test_minimal_interventions_exact():
    m = model()
    f = minimal_interventions(m, {"u": 1}, {"x": [5], "y": [100]},
                              lambda env: env["z"] >= 10, max_size=2)
    assert f.verdict is Verdict.SATISFIED
    assert dict(f.detail)["minimal_size"] == 1
    # both single interventions work? x=5 -> y=11,z=11 yes; y=100 but x=1 -> z=0 no
    assert dict(f.detail)["minimal_sets"] == ("x=5",)
    none = minimal_interventions(m, {"u": 1}, {"x": [2]},
                                 lambda env: env["z"] >= 10, max_size=1)
    assert none.verdict is Verdict.UNKNOWN  # not "impossible"


def test_graph_counterfactual_diff_and_original_untouched():
    g = graph_fixture()
    before = g.content_hash()
    f = graph_counterfactual(g, remove_nodes=["c"])
    assert g.content_hash() == before
    detail = dict(f.detail)
    assert detail["original_hash"] == before
    assert detail["counterfactual_hash"] != before
    assert detail["nodes_after"] == 4
