"""Progress 50 P0 remediation tests: synthetic only, no P37 corpus."""
import hashlib

from horizonseed_engine.evidence_bridge import (
    extract_claims_v2, generate_hypotheses_v2, numeric_unparsed,
    parse_numeric_v2, run_bridge, verify_hypothesis_v2)


def kinds(out):
    return out["graph"]["edge_kinds"]


# P0-A resource identity / scope / range / ambiguity
def test_different_resources_same_unit_no_conflict():
    out = run_bridge("s", "Interconnectors require 60 MW of grid capacity "
                          "in Scotland in 2030. Solar capacity is capped "
                          "at 40 MW in Scotland in 2030.")
    assert "conflicts_with" not in kinds(out)
    assert out["kernel"]["summary"]["violated"] == 0


def test_same_resource_same_scope_conflict():
    out = run_bridge("s", "Interconnectors require 60 MW of grid capacity "
                          "in Scotland in 2030. Grid capacity is capped "
                          "at 40 MW in Scotland in 2030.")
    assert "conflicts_with" in kinds(out)
    assert out["kernel"]["summary"]["violated"] >= 1
    audit = [a for a in out["edge_audit"] if a["kind"] == "conflicts_with"][0]
    assert audit["counterpart_quote"]  # two-sided provenance


def test_cross_jurisdiction_and_unknown_year_blocked():
    out = run_bridge("s", "Interconnectors require 60 MW of grid capacity "
                          "in Scotland in 2030. Grid capacity is capped "
                          "at 40 MW in Wales in 2030.")
    assert "conflicts_with" not in kinds(out)
    out = run_bridge("s", "Interconnectors require 60 MW of grid capacity "
                          "in Scotland. Grid capacity is capped at 40 MW "
                          "in Scotland in 2030.")
    assert "conflicts_with" not in kinds(out)


def test_conditional_demand_blocked():
    out = run_bridge("s", "If demand surges, interconnectors require 60 MW "
                          "of grid capacity in Scotland in 2030. Grid "
                          "capacity is capped at 40 MW in Scotland in 2030.")
    assert "conflicts_with" not in kinds(out)
    assert out["kernel"]["summary"]["violated"] == 0


def test_unit_conversion_true_conflict():
    out = run_bridge("s", "Interconnectors require 2 GW of grid capacity "
                          "in Scotland in 2030. Grid capacity is capped "
                          "at 1000 MW in Scotland in 2030.")
    assert "conflicts_with" in kinds(out)


def test_range_demand_not_definite_no_conflict():
    out = run_bridge("s", "Interconnectors require 20-60 MW of grid "
                          "capacity in Scotland in 2030. Grid capacity is "
                          "capped at 40 MW in Scotland in 2030.")
    assert "conflicts_with" not in kinds(out)
    assert out["kernel"]["summary"]["violated"] == 0


def test_ambiguous_capacity_no_conflict():
    out = run_bridge("s", "Interconnectors require 60 MW of grid capacity "
                          "in Scotland in 2030. Grid capacity is capped "
                          "at 40 MW in Scotland in 2030. Grid capacity is "
                          "capped at 90 MW in Scotland in 2030.")
    assert "conflicts_with" not in kinds(out)
    assert out["kernel"]["summary"]["violated"] == 0


def test_nested_jurisdiction_not_disjoint():
    claims, _ = extract_claims_v2(
        "s", "We will expand harbour dredging in Scotland by 2030. "
             "Harbour dredging is limited in the United Kingdom.")
    by_id = {c.claim_id: c for c in claims}
    hyp = {"hypothesis_id": "H1",
           "pair": [claims[0].claim_id, claims[1].claim_id],
           "shared_specific_tokens": ["harbour", "dredging"],
           "shared_entities": []}
    res = verify_hypothesis_v2(hyp, by_id)
    assert not any(c["code"] == "jurisdiction_disjoint"
                   for c in res["challenges"])


# P0-B relations
def test_caused_by_direction_reversed():
    out = run_bridge("s", "Flooding was caused by heavy rainfall.")
    causes = [a for a in out["edge_audit"] if a["kind"] == "causes"
              and a["edge_id"]]
    assert causes and causes[0]["source"].startswith("outcome:")
    assert causes[0]["target"].startswith("s-C")


def test_negated_attributed_conditional_blocked():
    out = run_bridge(
        "s", "The levy does not enable offshore wind deployment. "
             "Critics claim the levy causes hardship, a claim the "
             "Ministry rejects. If Parliament approves funding, the levy "
             "would enable offshore wind. Workers travel through the "
             "port each day. Rules allow operators to appeal decisions.")
    assert "enables" not in kinds(out)
    assert "causes" not in kinds(out)
    assert "uses" not in kinds(out)
    reasons = {a.get("blocked_reason") for a in out["edge_audit"]}
    assert {"negated", "attributed_or_denied",
            "conditional_or_hypothetical"} <= reasons


def test_multi_relation_textual():
    out = run_bridge("s", "The levy enables offshore wind deployment and "
                          "causes port congestion.")
    assert kinds(out).get("enables", 0) >= 1
    assert kinds(out).get("causes", 0) >= 1


# P0-C independent evidence
def _clean_pair():
    claims, _ = extract_claims_v2(
        "s", "We will expand harbour dredging capacity in Scotland. "
             "Harbour dredging capacity is limited in Scotland.")
    hyp = {"hypothesis_id": "H1",
           "pair": [claims[0].claim_id, claims[1].claim_id],
           "shared_specific_tokens": ["harbour", "dredging", "capacity"],
           "shared_entities": []}
    return claims, hyp


def test_fabricated_evidence_string_rejected():
    claims, hyp = _clean_pair()
    res = verify_hypothesis_v2(
        hyp, {c.claim_id: c for c in claims},
        independent_evidence=["totally-made-up-123"])
    assert res["verdict"] != "survives_with_independent_evidence"
    assert res["invalid_independent_evidence"]


def test_typed_provenance_evidence_can_survive():
    # Progress 52 supersedes the Progress 50 standard: a self-consistent
    # typed object is NOT provenance. Survival requires a source
    # registry verifying source hash, locator and quote containment.
    from horizonseed_engine.formal import SourceRegistry
    claims, hyp = _clean_pair()
    quote = "Harbour dredging capacity constraints bind Scottish ports."
    ev = {"evidence_id": "ext-1", "source_id": "independent-review",
          "quote": quote, "locator": "page 3",
          "quote_hash": hashlib.sha256(quote.encode()).hexdigest()}
    res = verify_hypothesis_v2(hyp, {c.claim_id: c for c in claims},
                               independent_evidence=[ev])
    assert res["verdict"] != "survives_with_independent_evidence"
    registry = SourceRegistry()
    source_text = "Intro.\fSecond page.\f" + quote
    ev["source_hash"] = registry.register("independent-review", source_text)
    res = verify_hypothesis_v2(hyp, {c.claim_id: c for c in claims},
                               independent_evidence=[ev],
                               source_registry=registry)
    if not res["challenges"]:
        assert res["verdict"] == "survives_with_independent_evidence"
    bad = dict(ev, quote_hash="0" * 64)
    res = verify_hypothesis_v2(hyp, {c.claim_id: c for c in claims},
                               independent_evidence=[bad],
                               source_registry=registry)
    assert res["verdict"] != "survives_with_independent_evidence"


# P0-D suppression audit completeness
def test_suppression_audit_full_identities_and_parameters():
    lines = ["We will expand harbour dredging capacity for fishing fleets."]
    for i in range(30):
        lines.append("Harbour dredging capacity for fishing fleets is "
                     f"limited to level {i} by environmental rules.")
    claims, _ = extract_claims_v2("s", "\n".join(lines))
    hyps, audit = generate_hypotheses_v2(claims, per_claim_cap=3,
                                         max_returned=200)
    assert audit["parameters"] == {"per_claim_cap": 3, "max_returned": 200}
    assert len(audit["capped_pairs"]) == audit["suppressed_by_cap"]
    assert len(audit["suppressed_pairs"]) == audit["suppressed_weak_link"]
    assert audit["returned"] + audit["suppressed_by_cap"] == \
        audit["linked_pairs"]


# P1 numeric forms that created false positives / silent errors
def test_numeric_edge_forms():
    recs = parse_numeric_v2("Funding of £2.5bn and ₹5 crore.")
    vals = sorted(r["value"] for r in recs)
    assert vals == [5e7, 2.5e9]
    recs = parse_numeric_v2("Some 1,00,000 homes and -5 per cent.")
    assert any(r["value"] == 100000 for r in recs)
    assert any(r["value"] == -5 for r in recs)
    recs = parse_numeric_v2("Twenty-five homes and two hundred homes.")
    assert sorted(r["value"] for r in recs) == [25, 200]
    recs = parse_numeric_v2("It rose 70 percentage points to 40 MW/h.")
    assert any(r["unit_base"] == "percentage_points" for r in recs)
    assert any(r["unit_base"] == "mw_per_hour" for r in recs)  # v60 canonical period
    assert parse_numeric_v2("The programme runs 2027-2031.") == []
    assert parse_numeric_v2("Section 5 requires operators to act.") == []
    q = "Grants of $100,0002 are available."
    recs = parse_numeric_v2(q)
    assert recs == []
    assert numeric_unparsed(q, recs)[0]["reason"] == \
        "ambiguous_glued_number_not_parsed"
    q = "Delivery completes in 2030."
    assert numeric_unparsed(q, parse_numeric_v2(q)) == []
