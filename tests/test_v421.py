import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / ".." / "src"))
from claim_graph import Claim, Scope, TemporalScope
from relation_first_gate_v421 import relation_first_gate
from signal_proposals import propose_delivery_risk, propose_external_critique
from final_survival import audit_gate_to_final
from candidate_merge import propose_and_filter, proposal_to_typed_claims
from relation_first_gate import proposal_is_contradiction_eligible


def C(subject, predicate, value, unit, level=None, geography=None, population=None, year=2030, modality="asserted"):
    return Claim(
        id=f"{subject}-{predicate}-{value}", subject=subject, predicate=predicate, value=value, unit=unit,
        scope=Scope(level=level, geography=geography, population=population),
        temporal_scope=TemporalScope(as_of_year=year), modality=modality,
        source_quote=f"{subject}: {value}{unit or ''}",
    )


def test_scope_mismatch_never_rescued_by_proposer_agreement():
    a = C("programme", "count", 8000, "count", geography="capital city")
    b = C("programme", "count", 1000, "count", geography="national")
    r = relation_first_gate(a, b, proposer_count=3, proposal_origins=["numeric", "entity", "lexical"])
    assert not r.allowed and r.rule == "hard_scope_guard"


def test_modality_mismatch_not_contradiction():
    a = C("programme", "percent", 80, "percent", modality="projected")
    b = C("programme", "percent", 60, "percent", modality="committed")
    r = relation_first_gate(a, b, proposer_count=3, proposal_origins=["numeric", "entity", "lexical"])
    assert not r.allowed and r.rule == "modality_guard"


def test_multi_proposer_only_recovers_semantic_uncertainty():
    a = C("scheme", "count", 10, "count")
    b = C("scheme", "count", 5, "count")
    # Same typed predicate/unit/scope; relation may be unknown in a conservative graph.
    r = relation_first_gate(a, b, proposer_count=3, proposal_origins=["numeric", "entity", "lexical"])
    assert r.allowed
    assert r.relation in {"contradicts", "candidate_conflict_unresolved"}


def test_delivery_risk_requires_explicit_insufficiency():
    assert propose_delivery_risk("Target 20 Mt by 2030. The Â£1bn fund is insufficient to deliver the required infrastructure.")
    assert not propose_delivery_risk("Target 20 Mt by 2030. The programme has a Â£1bn fund.")


def test_external_critique_signal_requires_external_reference():
    assert propose_external_critique("An independent study finds the 80% target is unlikely to be achievable.")
    assert not propose_external_critique("The 80% target is ambitious.")


def test_gate_kept_without_evidence_does_not_survive():
    d = audit_gate_to_final(gate_kept=True, dual_grounded=False, relation="contradicts", judge_score=.9, evidence_ok=False)
    assert not d.keep


def test_gate_kept_dual_grounded_enters_judge():
    d = audit_gate_to_final(gate_kept=True, dual_grounded=True, relation="contradicts", judge_score=.7, evidence_ok=True)
    assert d.keep and d.requires_judge


def test_synthetic_currency_mutation_survives_relation_gate():
    text = "The fictional programme receives R941.5 billion for its annual budget.\nThe fictional programme receives R900 billion for its annual budget."
    proposals, counts = propose_and_filter(text, "PUBLIC-SYN-CURRENCY")
    assert counts["numeric_structural"] == 1
    assert len(proposals) == 1
    a, b = proposal_to_typed_claims(proposals[0])
    result = proposal_is_contradiction_eligible(a, b)
    assert result.allowed and result.relation == "contradicts"


def test_syn_003_same_requirement_mutation_is_discovered():
    text = "The vaccination programme requires 900 clinics nationwide in 2028.\nThe vaccination programme requires 600 clinics nationwide in 2028."
    proposals, _ = propose_and_filter(text, "SYN-003")
    assert len(proposals) == 1
    a, b = proposal_to_typed_claims(proposals[0])
    result = proposal_is_contradiction_eligible(a, b)
    assert result.allowed and result.relation == "contradicts"


def test_syn_014_explicit_precondition_shortfall_is_discovered():
    text = "The education strategy requires 20,000 teachers for full rollout. The policy states that only 11,000 qualified teachers are available and no recruitment plan exists."
    proposals = propose_delivery_risk(text, "SYN-014")
    assert len(proposals) == 1 and proposals[0].finding_class == "delivery_risk"


def test_syn_015_explicit_funding_insufficiency_is_discovered():
    text = "The carbon-removal strategy targets 5 MtCO2/year by 2035. The strategy states that its only current funding stream is insufficient to finance the required deployment scale."
    proposals = propose_delivery_risk(text, "SYN-015")
    assert len(proposals) == 1 and proposals[0].finding_class == "delivery_risk"


def test_syn_026_external_think_tank_challenge_is_discovered():
    text = "The policy targets deployment of AI in 80% of public agencies. An external think-tank says 50% would be more realistic."
    proposals = propose_external_critique(text, "SYN-026")
    assert len(proposals) == 1 and proposals[0].finding_class == "external_critique"


def test_arithmetic_funding_components_are_not_a_contradiction():
    from contradiction_logic import is_scope_breakdown_pair
    text = "The fictional programme has a total budget of $15.83 billion.\n$9.75 billion are loans and $6.08 billion are grants."
    assert is_scope_breakdown_pair(text, "loans: conflicting currency figures: $15.83 billion vs $9.75 billion")
