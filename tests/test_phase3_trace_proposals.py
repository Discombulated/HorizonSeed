"""Offline Phase 3 adapter/trace contracts: no app import, API, or corpus."""
from dataclasses import asdict
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from candidate_merge import merge_proposals, proposal_to_insight_card, proposal_to_typed_claims, propose_and_filter
from candidate_proposals import CandidateProposal
from candidate_proposals.numeric import numeric_propose
from candidate_proposals.lexical import lexical_propose
from candidate_proposals.entity import entity_propose
from discovery_trace import DiscoveryTrace, SCHEMA_VERSION, card_trace_id, trace_call, trace_card


def proposal(a, b, *, features=None, identity="p", offset=0, score=.7, proposer="numeric_structural"):
    return CandidateProposal(identity, "doc", (offset, offset + len(a)),
                             (offset + len(a) + 1, offset + len(a) + 1 + len(b)),
                             a, b, proposer, score, features)


def events(path, stage=None):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    return rows if stage is None else [row for row in rows if row["stage"] == stage]


class BrokenRecorder:
    def __getattr__(self, name):
        raise RuntimeError("broken attribute access")


class ExplodingRecorder:
    def __getattr__(self, name):
        def explode(*args, **kwargs):
            raise OSError("disk full")
        return explode


@pytest.mark.parametrize("a,b,va,vb", [
    ("Scope 1 emissions apply.", "Scope 2 emissions apply.", 1, 2),
    ("Scope1 emissions apply.", "Scope2 emissions apply.", 1, 2),
    ("Tier 3 applies.", "Tier 4 applies.", 3, 4),
    ("See section 7.", "See section 8.", 7, 8),
    ("See paragraph 4.", "See paragraph 5.", 4, 5),
    ("The standard is ISO 9001.", "The standard is ISO 9002.", 9001, 9002),
    ("The release is version 2.", "The release is version 3.", 2, 3),
    ("The report was issued in 2025.", "The report was issued in 2026.", 2025, 2026),
    ("The report cites [4].", "The report cites [5].", 4, 5),
])
@pytest.mark.parametrize("explicit", [False, True])
def test_nonquantity_never_becomes_numeric_contradiction(a, b, va, vb, explicit):
    prop = proposal(a, b, features={"value_a": va, "value_b": vb} if explicit else {})
    ca, cb = proposal_to_typed_claims(prop)
    assert ca.value is None and cb.value is None
    assert not ca.comparable and not cb.comparable
    assert ca.source_quote == a and cb.source_quote == b
    assert proposal_to_insight_card(prop) is None


@pytest.mark.parametrize("label", ["Scope 1", "Scope1", "Tier 2", "Phase 3"])
def test_amount_after_category_is_preserved(label):
    prop = proposal(f"{label} emissions are 120 tonnes.", f"{label} emissions are 180 tonnes.")
    ca, cb = proposal_to_typed_claims(prop)
    assert (ca.value, cb.value) == (120, 180)
    assert ca.numeric_role == cb.numeric_role == "quantity"
    assert ca.category_scope == cb.category_scope
    assert ca.category_scope
    assert any(n["numeric_role"] == "categorical" for n in ca.numeric_tokens)
    card = proposal_to_insight_card(prop)
    assert card is not None
    assert card._structural_claim_a["value"] == 120
    assert card.normalized_relation["relation"] == "contradicts"


def test_distinct_categories_do_not_share_numeric_predicate_scope():
    prop = proposal("Scope 1 emissions are 120 tonnes.", "Scope 2 emissions are 180 tonnes.",
                    features={"value_a": 120, "value_b": 180})
    ca, cb = proposal_to_typed_claims(prop)
    assert ca.comparable and cb.comparable
    assert ca.scope.programme != cb.scope.programme
    assert proposal_to_insight_card(prop) is None


def test_explicit_category_value_cannot_borrow_real_amount():
    prop = proposal("Scope 1 emissions are 120 tonnes.", "Scope 2 emissions are 180 tonnes.",
                    features={"value_a": 1, "value_b": 2})
    ca, cb = proposal_to_typed_claims(prop)
    assert ca.value is None and cb.value is None
    assert proposal_to_insight_card(prop) is None


def test_unseen_feature_values_are_not_source_grounded():
    prop = proposal("The Agency allocates 120 million.", "The Agency allocates 180 million.",
                    features={"value_a": 19, "value_b": 29})
    assert proposal_to_insight_card(prop) is None


def test_explicit_quantity_and_source_semantics_retained():
    a, b = "Scope 1 emissions are 120 tonnes.", "Scope 1 emissions are 180 tonnes."
    prop = proposal(a, b, features={"value_a": 120, "value_b": 180, "raw_a": "120", "raw_b": "180"})
    ca, cb = proposal_to_typed_claims(prop)
    assert (ca.value, cb.value) == (120, 180)
    assert ca.original_value == 120 and ca.selected_raw == "120"
    assert ca.source_start == 0 and ca.source_end == len(a)
    assert ca.source_quote == a


def test_pass1_full_response_and_exact_source_evidence(tmp_path):
    source = "Prefix. Carbon programme. A literal description."
    start = len("Prefix. ")
    chunk = source[start:]
    parsed = {"actors": [{"name": "Carbon programme", "description": "A literal description",
                          "extra": {"confidence": .3}}], "metadata": {"nested": [1, 2]}, "notes": "kept"}
    path = tmp_path / "trace.jsonl"
    trace = DiscoveryTrace(path, case_id="case", document_text=source)
    assert trace.record_pass1_extraction(parsed, chunk_id="chunk-1", source_start=start,
                                         source_end=len(source), source_text=chunk,
                                         raw_content="raw response", attempt=2) == 1
    response = events(path, "pass1_response")[0]
    assert response["schema_version"] == SCHEMA_VERSION == 2
    assert response["data"]["parsed"] == parsed
    assert response["data"]["raw_content"] == "raw response"
    row = events(path, "pass1_extraction")[0]["data"]
    assert row["name"] == "Carbon programme" and row["description"] == "A literal description"
    assert row["element"] == parsed["actors"][0]
    assert row["exact_source_match"] is True
    for match in row["source_matches"]:
        assert source[match["source_start"]:match["source_end"]] == match["text"]


def test_pass1_old_signature_unparsed_and_no_fabricated_offsets(tmp_path):
    path = tmp_path / "trace.jsonl"
    trace = DiscoveryTrace(path, case_id="case", document_text="Literal text")
    parsed = {"actors": [{"name": "literal text", "description": "paraphrased"}]}
    assert trace.record_pass1_extraction(parsed) == 1
    assert trace.record_pass1_extraction(None, raw_content="not JSON", attempt=3) == 0
    row = events(path, "pass1_extraction")[0]["data"]
    assert row["source_start"] is None and row["source_end"] is None
    assert row["source_matches"] == []
    response = events(path, "pass1_response")[-1]
    assert response["status"] == "unparsed" and response["data"]["parsed"] is None
    assert response["data"]["raw_content"] == "not JSON"


def test_unlocated_chunk_only_has_local_matches(tmp_path):
    path = tmp_path / "trace.jsonl"
    trace = DiscoveryTrace(path, case_id="case", document_text="prefix Literal text")
    trace.record_pass1_extraction({"actors": [{"name": "Literal"}]},
                                  source_text="Literal text", source_start=0, source_end=12)
    row = events(path, "pass1_extraction")[0]["data"]
    assert row["exact_source_match"] is False
    assert row["source_matches"][0]["chunk_start"] == 0
    assert "source_start" not in row["source_matches"][0]


def test_card_identity_survives_mutation_and_is_case_scoped(tmp_path):
    card = SimpleNamespace(title="Initial", description="Description", candidate_origin="numeric", source_chunk="source")
    identity = card_trace_id(card)
    trace = DiscoveryTrace(tmp_path / "a.jsonl", case_id="A")
    first = trace_card(trace, "created", card)
    card.title, card.description = "Rewritten", "Changed"
    assert identity == card_trace_id(card) == card._discovery_trace_id
    assert first == trace_card(trace, "survivor", card)
    other = DiscoveryTrace(tmp_path / "b.jsonl", case_id="B")
    assert first != trace_card(other, "survivor", card)


def test_identical_candidates_still_have_distinct_trace_nodes():
    a = SimpleNamespace(title="Duplicate", description="Same source", candidate_origin="llm")
    b = SimpleNamespace(title="Duplicate", description="Same source", candidate_origin="llm")
    assert card_trace_id(a) != card_trace_id(b)
    assert card_trace_id(a) == a._discovery_trace_id


def test_unit_context_and_yearlike_count_survive_normalization():
    prop = proposal("The grid delivers 10 GW.", "The grid delivers 20 GW.")
    ca, cb = proposal_to_typed_claims(prop)
    assert ca.unit == cb.unit == "capacity"
    prop = proposal("The agency serves 1900 households.", "The agency serves 900 households.")
    ca, cb = proposal_to_typed_claims(prop)
    assert ca.temporal_scope.as_of_year is None
    assert cb.temporal_scope.as_of_year is None
    assert ca.value == 1900


@pytest.mark.parametrize("recorder_type", [type(None), BrokenRecorder, ExplodingRecorder])
def test_public_helpers_fail_soft(recorder_type):
    recorder = recorder_type()
    assert trace_call(recorder, "record", "stage") is None
    assert trace_card(recorder, "created", SimpleNamespace(title="x")) is None


DOCUMENT = "\n".join(f"The Agency funding programme allocates {value} million for rural energy."
                      for value in range(100, 900, 100))


@pytest.mark.parametrize("proposer", [numeric_propose, lexical_propose, entity_propose])
def test_raw_candidates_before_internal_slice_and_passive_parity(tmp_path, proposer):
    path = tmp_path / "trace.jsonl"
    trace = DiscoveryTrace(path, case_id="case", document_text=DOCUMENT)
    plain = [p.to_dict() for p in proposer(DOCUMENT)]
    traced = [p.to_dict() for p in proposer(DOCUMENT, discovery_trace=trace)]
    broken = [p.to_dict() for p in proposer(DOCUMENT, discovery_trace=ExplodingRecorder())]
    assert plain == traced == broken
    assert len(plain) == 20
    raw = events(path, "proposer_raw")
    assert len(raw) > 20
    assert [r["data"]["rank"] for r in raw] == list(range(1, len(raw) + 1))
    assert [r["item_id"] for r in raw[:20]] == [p["proposal_id"] for p in plain]
    assert all("proposal_score" in r["data"] for r in raw)
    dropped = [r for r in events(path, "proposer_internal_cap") if r["status"] == "dropped"]
    assert len(dropped) == len(raw) - 20
    assert all(r["data"]["reason"] == "cap" and r["data"]["dropped_id"] == r["item_id"] for r in dropped)


def test_merge_links_caps_and_parity(tmp_path):
    path = tmp_path / "trace.jsonl"
    trace = DiscoveryTrace(path, case_id="case")
    props = [proposal("Agency value 100.", "Agency value 200.", identity="high", score=.9),
             proposal("Agency value 100.", "Agency value 200.", identity="duplicate", score=.7, proposer="entity_pairing"),
             proposal("Board value 300.", "Board value 400.", identity="low", score=.6, offset=200)]
    plain = merge_proposals(props, max_candidates=1)
    traced = merge_proposals(props, max_candidates=1, discovery_trace=trace)
    broken = merge_proposals(props, max_candidates=1, discovery_trace=BrokenRecorder())
    assert [p.to_dict() for p in plain] == [p.to_dict() for p in traced] == [p.to_dict() for p in broken]
    assert len(events(path, "merge_pre")) == 3
    edge = events(path, "merge")[0]["data"]
    assert edge["merged_to"] == edge["survivor_id"] == "high"
    assert edge["pre_id"] == "duplicate" and edge["reason"] == "sentence_pair_overlap"
    assert events(path, "merge_post")[0]["data"]["pre_ids"] == ["high", "duplicate"]
    dropped = [r for r in events(path, "merge_cap") if r["status"] == "dropped"]
    assert dropped[0]["data"]["dropped_id"] == "low"
    assert dropped[0]["data"]["cap_rank"] == 2


def test_wrapper_caps_guard_flags_and_parity(tmp_path):
    from candidate_proposals.guards import should_reject
    path = tmp_path / "trace.jsonl"
    trace = DiscoveryTrace(path, case_id="case", document_text=DOCUMENT)
    plain, counts = propose_and_filter(DOCUMENT, max_proposals=2)
    traced, traced_counts = propose_and_filter(DOCUMENT, max_proposals=2, discovery_trace=trace)
    broken, broken_counts = propose_and_filter(DOCUMENT, max_proposals=2, discovery_trace=BrokenRecorder())
    assert [p.to_dict() for p in plain] == [p.to_dict() for p in traced] == [p.to_dict() for p in broken]
    assert counts == traced_counts == broken_counts
    assert all(n == 2 for n in counts.values())
    assert any(r["status"] == "dropped" for r in events(path, "proposer_cap"))
    by_id = {p.proposal_id: p for p in traced}
    for row in events(path, "structural_guard"):
        if row["item_id"] in by_id:
            reject, flags = should_reject(by_id[row["item_id"]])
            assert row["data"]["flags"] == flags
            assert row["data"]["reject"] == reject


def test_guard_rejection_reason_is_exact_flags(tmp_path, monkeypatch):
    import candidate_proposals.guards as guards
    flags = {"trajectory": True, "dimension_mismatch": False, "scope_mismatch": True}
    monkeypatch.setattr(guards, "should_reject", lambda p: (True, flags))
    path = tmp_path / "trace.jsonl"
    trace = DiscoveryTrace(path, case_id="case")
    kept, _ = propose_and_filter(DOCUMENT, discovery_trace=trace)
    assert kept == []
    for row in events(path, "structural_guard"):
        assert row["data"]["flags"] == flags
        assert row["data"]["reason"] == "trajectory,scope_mismatch"
        assert row["data"]["dropped_id"] == row["item_id"]


def test_adapter_broken_recorder_and_normalized_relation_retained(tmp_path):
    prop = proposal("The Agency allocates 120 million.", "The Agency allocates 180 million.")
    path = tmp_path / "trace.jsonl"
    trace = DiscoveryTrace(path, case_id="case")
    plain = proposal_to_insight_card(prop)
    traced = proposal_to_insight_card(prop, trace)
    broken = proposal_to_insight_card(prop, ExplodingRecorder())
    assert plain is not None and traced is not None and broken is not None
    assert asdict(plain) == asdict(traced) == asdict(broken)
    assert plain.normalized_relation == traced.normalized_relation == broken.normalized_relation
    assert traced.proposal_ids == [prop.proposal_id]
    typed = events(path, "typed_claim_a")[0]["data"]
    assert typed["numeric_role"] == "quantity" and typed["comparable"] is True
    relation = events(path, "relation_gate")[0]["data"]
    assert relation["normalized_relation"] == json.loads(json.dumps(traced.normalized_relation))
    edge = events(path, "proposal_to_card")[0]
    assert edge["data"]["card_id"] == events(path, "card_created")[0]["item_id"]


def test_noncomparable_gate_trace_explains_rejection(tmp_path):
    path = tmp_path / "trace.jsonl"
    trace = DiscoveryTrace(path, case_id="case")
    prop = proposal("Scope 1 applies.", "Scope 2 applies.", features={"value_a": 1, "value_b": 2})
    assert proposal_to_insight_card(prop, trace) is None
    row = events(path, "relation_gate")[0]
    assert row["status"] == "rejected"
    assert row["data"]["rule"] == "noncomparable_numeric_role"
    assert row["data"]["claim_a"]["value"] is None
    assert row["data"]["claim_a"]["numeric_role"] == "categorical"
    assert not events(path, "card_created")
