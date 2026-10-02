"""Offline passive-trace contracts; deliberately never import the app."""
from copy import deepcopy
import inspect

import pytest

import gates
import contradiction_logic as logic
from discovery_trace import DiscoveryTrace, card_trace_id


class MemoryTrace(DiscoveryTrace):
    """Exercise the real card serializer without writing a trace file."""

    def __init__(self):
        self.case_id = "phase3-offline"
        self.events = []

    def record(self, stage, *, status="observed", item_id="", data=None):
        self.events.append(deepcopy(dict(stage=stage, status=status,
                                         item_id=item_id, data=data or {})))


class BrokenTrace:
    def record_card(self, *args, **kwargs):
        raise OSError("recorder unavailable")

    def record(self, *args, **kwargs):
        raise OSError("recorder unavailable")


class BrokenLookupTrace:
    def __getattr__(self, name):
        raise RuntimeError("recorder method lookup failed")


def card(label="cedar", score=85, **overrides):
    values = dict(title="Cedar output", description="Cedar output is 20 units versus 40 units.",
                  real_world_anchor="", why_dangerous="", source_chunk=label,
                  _confidence_score=score, confidence="high",
                  _contradiction_strength="verified_strong",
                  _evidence_excerpt="Cedar output is 20 units. Cedar output is 40 units.")
    values.update(overrides)
    return logic.InsightCard(**values)


def state(cards):
    # The sole permitted diagnostic mutation is the stable trace identity.
    return [{key: value for key, value in vars(c).items() if key != "_discovery_trace_id"}
            for c in cards]


def events(trace, stage, status=None):
    return [e for e in trace.events if e["stage"] == stage
            and (status is None or e["status"] == status)]


def gate_cards():
    kept = card("kept")
    judged = card("judged")
    judged._judge_score = 0.1
    structural = card("structural", _contradiction_type="internal_structural")
    structural._structural_reject_reason = "claim_b_not_verbatim"
    family = card("family", description="Cedar output is 20 units versus 20 units.",
                  _structural_claim_a={"value": 20}, _structural_claim_b={"value": 20})
    orphan = card("orphan", signal_type="orphan_artifact")
    exempt = card("exempt", signal_type="orphan_artifact",
                  _evidence_excerpt="The funding is insufficient for Cedar output.")
    signal = card("signal", description="A signal without numeric claims.")
    signal._signal_proposal = "validated-signal"
    return [kept, judged, structural, family, orphan, exempt, signal,
            card("empty", _evidence_excerpt=" ")]


@pytest.mark.parametrize("trace_factory", [MemoryTrace, BrokenTrace, BrokenLookupTrace])
@pytest.mark.parametrize("weight", [0.0, 0.4, 1.0])
def test_final_gates_traced_untraced_parity(trace_factory, weight):
    plain, traced = gate_cards(), gate_cards()
    expected = gates.apply_final_gates(plain, judge_weight=weight)
    actual = gates.apply_final_gates(traced, judge_weight=weight,
                                     discovery_trace=trace_factory())
    assert [c.source_chunk for c in actual] == [c.source_chunk for c in expected]
    assert state(traced) == state(plain)
    assert all(any(c is original for original in traced) for c in actual)
    assert all(not hasattr(c, "_discovery_trace_id") for c in plain)


def test_final_gates_rejected_cards_and_exact_mutations():
    cards, trace = gate_cards(), MemoryTrace()
    result = gates.apply_final_gates(cards, discovery_trace=trace)
    assert [c.source_chunk for c in result] == ["kept", "judged", "orphan", "exempt", "signal"]
    entered = events(trace, "final_gates.input")
    output = events(trace, "final_gates.output")
    assert len(entered) == len(output) == len(cards)
    assert {e["data"]["card_trace_id"] for e in entered} == {card_trace_id(c) for c in cards}
    dropped = events(trace, "final_gates.output", "dropped")
    assert {e["data"]["dropped_id"] for e in dropped} == {
        card_trace_id(c) for c in cards if c.source_chunk in {"structural", "family", "empty"}}
    assert all(e["data"]["reason"] == "contradiction_without_evidence" for e in dropped)
    assert all(e["data"]["survivor_id"] is None for e in dropped)
    changes = events(trace, "final_gates")
    by_reason = {e["data"]["reason"]: e["data"] for e in changes}
    structural = by_reason["structural_doc_only_verification_failed"]
    assert structural["structural_reject_reason"] == "claim_b_not_verbatim"
    assert structural["after"]["confidence_score"] == 30
    assert structural["after"]["contradiction_strength"] == "heuristic_weak"
    assert structural["before"]["evidence_excerpt"] and not structural["after"]["evidence_excerpt"]
    family = by_reason["non_contradiction_family:same_value"]
    assert family["family"] == "same_value"
    assert family["after"]["confidence_score"] == 10
    assert family["after"]["contradiction_strength"] == "unverified"
    assert by_reason["judge_weighting"]["after"]["confidence_score"] == 55
    assert by_reason["delivery_risk_without_source_insufficiency"]["after"]["confidence_score"] == 45
    assert "empty_evidence_soft_cap" in by_reason
    assert all(e["data"]["before"] != e["data"]["after"] for e in changes)


def test_second_gate_pass_has_distinct_stage_and_stable_ids():
    cards, trace = gate_cards(), MemoryTrace()
    first = gates.apply_final_gates(cards, discovery_trace=trace)
    first_ids = [card_trace_id(c) for c in first]
    second = gates.apply_final_gates(first, discovery_trace=trace, trace_stage="final_gates_second")
    assert [card_trace_id(c) for c in second] == first_ids
    assert len(events(trace, "final_gates_second.input")) == len(first)
    assert len(events(trace, "final_gates_second.output")) == len(second)


def test_unchanged_low_card_does_not_claim_another_demotion():
    c = card("low", score=10, confidence="low", _contradiction_strength="unverified",
             _evidence_excerpt="", signal_type="orphan_artifact",
             finding_class="delivery_risk", claim_relation="funds")
    c._signal_proposal = "validated-signal"
    trace = MemoryTrace()
    assert gates.apply_final_gates([c], discovery_trace=trace) == [c]
    assert not events(trace, "final_gates", "demoted")


def deterministic_cards():
    cards = [card("weak", 40), card("better", 80), card("judge-winner", 80),
             card("tie", 80), card("unrelated", 50, title="Birch output")]
    cards[1]._judge_score = 0.4
    cards[2]._judge_score = cards[3]._judge_score = 0.9
    return cards


def swarm_cards():
    cards = [card("single", 10), card("cluster-weak", 40), card("cluster-short", 80),
             card("cluster-chosen", 80, _evidence_excerpt="long source evidence " * 10),
             card("other-cluster", 60)]
    for c in cards[1:4]:
        c._swarm_cluster_id = 7
    cards[4]._swarm_cluster_id = 8
    return cards


@pytest.mark.parametrize("trace_factory", [MemoryTrace, BrokenTrace, BrokenLookupTrace])
@pytest.mark.parametrize("fn,factory", [(logic.deterministic_deduplicate, deterministic_cards),
                                        (logic.reconcile_multi_agent_post_score, swarm_cards)])
def test_deterministic_and_swarm_parity(fn, factory, trace_factory):
    plain, traced = factory(), factory()
    expected = fn(plain)
    actual = fn(traced, discovery_trace=trace_factory())
    assert [c.source_chunk for c in actual] == [c.source_chunk for c in expected]
    assert state(traced) == state(plain)
    assert all(not hasattr(c, "_discovery_trace_id") for c in plain)


def test_deterministic_replacements_and_final_survivor_links():
    cards, trace = deterministic_cards(), MemoryTrace()
    assert logic.deterministic_deduplicate(cards, discovery_trace=trace) == [cards[2], cards[4]]
    replacements = events(trace, "deterministic_deduplicate", "replaced")
    assert [(e["data"]["dropped_id"], e["data"]["survivor_id"]) for e in replacements] == [
        (card_trace_id(cards[0]), card_trace_id(cards[1])),
        (card_trace_id(cards[1]), card_trace_id(cards[2]))]
    drops = events(trace, "deterministic_deduplicate.output", "dropped")
    assert {e["data"]["dropped_id"] for e in drops} == {card_trace_id(cards[i]) for i in (0, 1, 3)}
    assert all(e["data"]["survivor_id"] == card_trace_id(cards[2]) for e in drops)
    assert all(e["data"]["semantic_key"] == logic._deterministic_finding_key(cards[2]) for e in drops)
    assert {e["data"]["survivor_id"] for e in events(trace, "deterministic_deduplicate.output", "kept")} == {
        card_trace_id(cards[2]), card_trace_id(cards[4])}


def test_swarm_mapping_respects_cluster_and_evidence_tiebreak():
    cards, trace = swarm_cards(), MemoryTrace()
    result = logic.reconcile_multi_agent_post_score(cards, discovery_trace=trace)
    assert result == [cards[0], cards[3], cards[4]]
    drops = events(trace, "reconcile_multi_agent_post_score.output", "dropped")
    assert {e["data"]["dropped_id"] for e in drops} == {card_trace_id(cards[1]), card_trace_id(cards[2])}
    assert all(e["data"]["survivor_id"] == card_trace_id(cards[3]) for e in drops)
    assert all(e["data"]["cluster_id"] == 7 for e in drops)
    assert all(e["data"]["survivor_evidence_length"] == len(cards[3]._evidence_excerpt.strip()) for e in drops)
    assert len(events(trace, "reconcile_multi_agent_post_score.output", "kept")) == 3


def similarity_cards():
    return [card("seed", 40), card("representative", 90), card("sibling", 60)]


def semantic_kwargs():
    # Both members match the seed, but NOT one another.
    return dict(embed_fn=lambda texts: texts,
                cos_sim_fn=lambda a, b: [[1, 1, 1], [1, 1, 0], [1, 0, 1]])


@pytest.mark.parametrize("trace_factory", [MemoryTrace, BrokenTrace, BrokenLookupTrace])
@pytest.mark.parametrize("semantic", [False, True])
def test_similarity_parity_and_probe_calls(trace_factory, semantic):
    plain, traced = similarity_cards(), similarity_cards()
    kwargs = semantic_kwargs() if semantic else {}
    probes_plain, probes_traced = [], []
    expected = logic.deduplicate_insights(plain, {}, sim_probe=lambda *v: probes_plain.append(v), **kwargs)
    actual = logic.deduplicate_insights(traced, {}, sim_probe=lambda *v: probes_traced.append(v),
                                        discovery_trace=trace_factory(), **kwargs)
    assert [c.source_chunk for c in actual[0]] == [c.source_chunk for c in expected[0]]
    assert actual[1:] == expected[1:]
    assert state(traced) == state(plain)
    assert probes_traced == probes_plain


@pytest.mark.parametrize("mechanism", [False, True])
def test_cluster_links_do_not_invent_representative_pair_similarity(mechanism):
    cards, trace = similarity_cards(), MemoryTrace()
    kwargs = semantic_kwargs()
    if mechanism:
        for c in cards:
            c._mechanism_roles = {("cedar", "capacity", "20")}
        kwargs["cos_sim_fn"] = lambda a, b: [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    result, clusters, path = logic.deduplicate_insights(cards, {}, discovery_trace=trace, **kwargs)
    assert result == [cards[1]] and clusters == [[0, 1, 2]] and path == "semantic+mechanism"
    drops = events(trace, "deduplicate_insights.output", "dropped")
    assert {e["data"]["dropped_id"] for e in drops} == {card_trace_id(cards[0]), card_trace_id(cards[2])}
    assert all(e["data"]["survivor_id"] == card_trace_id(cards[1]) for e in drops)
    cluster = events(trace, "deduplicate_insights.cluster")[0]["data"]
    edges = cluster["cluster_edges"]
    assert all(e["seed_id"] == card_trace_id(cards[0]) for e in edges)
    assert {e["member_id"] for e in edges} == {card_trace_id(cards[1]), card_trace_id(cards[2])}
    assert all(e["reason"] == ("mechanism_jaccard" if mechanism else "semantic_similarity") for e in edges)
    assert all(e["reason"] != "semantic_similarity" or e["similarity"] >= e["threshold"] for e in edges)
    if mechanism:
        assert all(e["mechanism_similarity"] == 1 and e["similarity"] == 0 for e in edges)


def test_ngram_reason_and_first_on_tie():
    cards, trace = [card("first"), card("second")], MemoryTrace()
    result, clusters, path = logic.deduplicate_insights(cards, {}, discovery_trace=trace)
    assert result == [cards[0]] and clusters == [[0, 1]] and path == "ngram+mechanism"
    edge = events(trace, "deduplicate_insights.cluster")[0]["data"]["cluster_edges"][0]
    assert edge["reason"] == "ngram_similarity" and edge["similarity"] == 1


def test_empty_inputs_and_optional_signatures():
    trace = MemoryTrace()
    for fn in (gates.apply_final_gates, logic.deterministic_deduplicate,
               logic.reconcile_multi_agent_post_score):
        assert fn([], discovery_trace=trace) == []
    assert logic.deduplicate_insights([], {}, discovery_trace=trace) == ([], [], "none")
    for fn in (gates.apply_final_gates, logic.deterministic_deduplicate,
               logic.deduplicate_insights, logic.reconcile_multi_agent_post_score):
        assert inspect.signature(fn).parameters["discovery_trace"].default is None
    assert inspect.signature(gates.apply_final_gates).parameters["trace_stage"].default == "final_gates"
