import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from contradiction_logic import InsightCard, deterministic_finding_gate, classify_finding_class
from claim_engine import build_claim_graph


def card(title, description, evidence=""):
    c = InsightCard(title=title, description=description, real_world_anchor="", why_dangerous="")
    c._evidence_excerpt = evidence
    return c


def test_monotonic_68_to_78_percent_is_rejected():
    c = card("NDC vs CB6", "A 68% cut by 2030 conflicts with a 78% cut by 2035.")
    decision, reason = deterministic_finding_gate(c, "A 68% cut by 2030. A 78% cut by 2035.")
    assert decision == "reject"
    assert "monotonic" in reason


def test_job_estimate_59k_vs_60k_within_tolerance_is_rejected():
    c = card("Jobs", "The policy says 59,000 jobs and elsewhere 60,000 jobs.")
    decision, reason = deterministic_finding_gate(c, "The policy says 59,000 jobs. Elsewhere 60,000 jobs.")
    assert decision == "reject"
    assert "4% tolerance" in reason


def test_mixed_dimensions_are_rejected():
    c = card("Power sector", "9–11 MtCO2e by 2037 conflicts with 99% low-carbon generation by 2035.")
    decision, reason = deterministic_finding_gate(c, "9 MtCO2e by 2037. 99% low-carbon generation by 2035.")
    assert decision == "reject"
    assert "incompatible dimensions" in reason


def test_target_funding_without_source_evidence_is_rejected():
    c = card("Target vs funding", "A target of 5 MtCO2 by 2030 is paired with £100m funding.")
    c.signal_type = "orphan_artifact"
    decision, reason = deterministic_finding_gate(c, "Target 5 MtCO2 by 2030 with £100m funding.")
    assert decision == "reject"
    assert "unsupported" in reason
    assert c.finding_class == "delivery_risk"
    assert c.claim_relation == "funds"


def test_true_same_dimension_large_difference_keeps():
    c = card("Funding figures", "The same programme states £100m and £500m for the same year.")
    decision, reason = deterministic_finding_gate(c, "The same programme states £100m. It states £500m for the same year.")
    assert decision == "keep"
    assert c.finding_class == "contradiction"


def test_external_type_is_not_contradiction():
    c = card("External", "The document conflicts with outside evidence.")
    c._contradiction_type = "external_critique"
    assert classify_finding_class(c) == "external_critique"


def test_claim_graph_rejects_monotonic_percent_trajectory():
    text = "The target is a 68% cut by 2030. The target is a 78% cut by 2035."
    hits = [
        {"entity":"emissions target", "role":"target", "dimension":"percent", "value":68, "raw":"68%", "year":"2030", "start":16, "end":19, "entity_confidence":.9},
        {"entity":"emissions target", "role":"target", "dimension":"percent", "value":78, "raw":"78%", "year":"2035", "start":59, "end":62, "entity_confidence":.9},
    ]
    result = build_claim_graph(text, hits)
    assert not result.candidates


def test_structural_target_projection_same_value_is_not_a_contradiction():
    c = card(
        "GGR Scale Gap vs. Engineered Removal Target",
        "The document projects engineered removals reaching 5 MtCO2 by 2030, yet the strategy commits to at least 5 MtCO2/year by 2030."
    )
    decision, reason = deterministic_finding_gate(c, c.description)
    assert decision == "reject"
    assert "4% tolerance" in reason


def test_structural_locality_rejects_unrelated_second_number():
    from contradiction_logic import _structural_evidence_valid
    doc = (
        "Local authorities receive £2 billion for local government programmes. "
        "A separate offshore wind manufacturing port is supported by a £500 million hub."
    )
    c = InsightCard(
        title="local authorities: conflicting currency figures",
        description="The document states '£2 billion' and '£500 million' for local authorities, which cannot both be true.",
        real_world_anchor="", why_dangerous=""
    )
    c.source_chunk = doc
    c._structural_entity = "local authorities"
    c._structural_claim_a = {"raw":"£2 billion", "start":31}
    c._structural_claim_b = {"raw":"£500 million", "start":131}
    c._evidence_excerpt = doc
    assert not _structural_evidence_valid(doc, c)


def test_precondition_dependency_is_not_contradiction():
    c = card(
        "Green Jobs Ambition vs. Skills Pipeline Mismatch",
        "The strategy claims up to 440,000 net zero jobs by 2030 while only 3,000 qualified heat pump installers exist and this must rise to 35,000."
    )
    c.signal_type = "precondition_dependency"
    decision, reason = deterministic_finding_gate(c, c.description)
    assert decision == "reject"
    assert "precondition dependency" in reason


def test_domestic_vs_inward_investment_is_not_comparable():
    c = card(
        "Ten Point Plan Funding Gap",
        "The government reports £12 billion of domestic green investment and £5.8 billion of inward investment."
    )
    decision, reason = deterministic_finding_gate(c, c.description)
    assert decision == "reject"
    assert "measurement bases" in reason


def test_target_funding_without_source_insufficiency_is_rejected():
    c = card(
        "CCUS deployment target vs. infrastructure funding gap",
        "The strategy targets 20-30 MtCO2 per year by 2030 and has a £1 billion CCS Infrastructure Fund."
    )
    c.signal_type = "orphan_artifact"
    decision, reason = deterministic_finding_gate(c, c.description)
    assert decision == "reject"
    assert "unsupported" in reason


def test_target_funding_with_source_insufficiency_can_be_delivery_risk():
    c = card(
        "CCUS delivery risk",
        "The strategy targets 20-30 MtCO2 per year by 2030 and the document states the £1 billion fund is insufficient to meet the target.",
        evidence="The £1 billion CCS Infrastructure Fund is insufficient to meet the 20-30 MtCO2 per year target by 2030."
    )
    c.signal_type = "orphan_artifact"
    decision, reason = deterministic_finding_gate(c, c._evidence_excerpt)
    assert decision == "delivery_risk"
    assert "source explicitly" in reason
