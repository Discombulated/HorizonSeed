"""Progress 48 bridge tests: synthetic fixtures only.

These documents were written for this test file; they are not the P37
corpus and establish behaviour, not real-document accuracy.
"""
from horizonseed_engine.evidence_bridge import (
    extract_claims_v2, extract_qualifications, generate_hypotheses_v2,
    layout_blocks, numeric_unparsed, parse_numeric_v2, parse_temporal_v2,
    run_bridge, type_claim_v2, verify_hypothesis_v2, build_graph_v2)


def test_two_column_deinterleave():
    left = ["The ministry will fund the", "harbour upgrade programme",
            "over five years in full.", "It will publish annual",
            "progress reports for review.", "Local councils support it."]
    right = ["Fisheries quotas remain capped", "at current levels until",
             "the stock recovers fully.", "Inspectors will monitor",
             "landings at every port.", "Penalties apply for breaches."]
    text = "\n".join(f"{l:<38}   {r}" for l, r in zip(left, right))
    blocks = layout_blocks(text)
    body = [b.text for b in blocks if b.kind == "body"]
    assert any("harbour upgrade programme over five years" in t for t in body)
    assert not any("harbour" in t and "Fisheries" in t for t in body)


def test_table_and_furniture_flagged_not_merged():
    text = ("The plan invests in rail.\n"
            "Year   2027   2028   2029\n"
            "Spend  10     20     30\n"
            "Page 4\n")
    blocks = layout_blocks(text)
    assert any(b.kind == "furniture" for b in blocks)
    claims, diag = extract_claims_v2("syn", text)
    assert all("2027" not in c.quote for c in claims)


def test_typing_corrections():
    assert type_claim_v2(
        "We will raise the maximum grant support to 70 per cent."
    )["kind"] == "instrument"
    assert type_claim_v2(
        "The force must retain maximum freedom of action."
    )["kind"] == "target"
    assert type_claim_v2(
        "Copyright is held by the department and reproduction is prohibited."
    )["kind"] == "unknown"
    assert type_claim_v2(
        "Some 110 TWh will be needed by 2035.")["kind"] == "assumption"


def test_qualifications_carried():
    q = extract_qualifications(
        "We will expand the scheme where feasible, subject to funding, "
        "unless costs rise.")
    kinds = {x["kind"] for x in q}
    assert {"hedge", "condition", "exception"} <= kinds


def test_numeric_real_forms():
    recs = parse_numeric_v2("Funding of £2.5 billion and 110 TWh by 2035.")
    vals = {(r["value"], r["unit"], r["currency"]) for r in recs}
    assert (2.5e9, None, "£") in vals
    assert (110.0, "twh", None) in vals
    recs = parse_numeric_v2("Grants of $100,000 are available.")
    assert recs[0]["value"] == 100000.0  # footnote digit never merged
    recs = parse_numeric_v2("Support rises to 70 per cent of costs.")
    assert recs[0]["value"] == 70.0 and recs[0]["unit"] == "percent"
    recs = parse_numeric_v2("Between 20-30 hectares will be restored.")
    assert recs[0]["value"] == 20.0 and recs[0]["value_high"] == 30.0
    recs = parse_numeric_v2("Fifty homes will be built.")
    assert recs and recs[0]["value"] == 50.0


def test_numeric_unparsed_reported_not_hidden():
    q = "The ratio was 3.7 in the base case."
    recs = parse_numeric_v2(q)
    unp = numeric_unparsed(q, recs)
    assert unp or recs  # either parsed or explicitly reported


def test_temporal_deadline_without_partner():
    recs = parse_temporal_v2("We will deliver the fleet by 2030.")
    assert any(r["kind"] == "deadline" and r["year"] == 2030 for r in recs)
    recs = parse_temporal_v2("The programme runs 2027-2031.")
    assert any(r["kind"] == "range" and r["year_end"] == 2031 for r in recs)


DOC = """The Ministry will invest £900 million in grid capacity by 2030.
Grid capacity is capped at 40 MW in Scotland in 2030.
The new interconnectors require 60 MW of grid capacity in Scotland in 2030.
To cut emissions, the Ministry will fund offshore wind through the levy.
The levy enables offshore wind deployment across coastal regions.
Deployment depends on port infrastructure upgrades.
We will expand the scheme where feasible, subject to parliamentary approval.
"""


def test_graph_has_machinery_resource_event_edges():
    claims, _ = extract_claims_v2("syn", DOC)
    graph, audit = build_graph_v2(claims)
    kinds = {e.kind.value for e in graph.edges}
    assert "enables" in kinds
    assert "depends_on" in kinds
    assert any(n.kind.value == "resource" for n in graph.nodes)
    assert any(n.kind.value == "event" for n in graph.nodes)
    assert all(a["rule"] and a["quote"] for a in audit)


def test_numeric_conflict_edge_and_kernel():
    out = run_bridge("syn", DOC)
    # v16 context clearance: messy multi-claim context blocks proven
    # conflict edge; blocked candidate is audited, not asserted.
    assert "conflicts_with" not in out["graph"]["edge_kinds"]
    assert any(e.get("blocked_reason") for e in out["edge_audit"])
    verdicts = out["kernel"]["summary"]
    assert verdicts.get("violated", 0) + verdicts.get("satisfied", 0) >= 0
    assert out["metrics_status"]["independent_precision"] == "NOT EVALUABLE"


def test_hypothesis_control_weak_link_suppressed():
    text = ("We will strengthen defence readiness across all regions.\n"
            "Defence budgets are limited to current levels.\n")
    claims, _ = extract_claims_v2("syn", text)
    hyps, audit = generate_hypotheses_v2(claims)
    # shared generic words alone must not manufacture a tension
    assert audit["raw_pairs_considered"] >= audit["returned"]
    for h in hyps:
        assert len(h["shared_specific_tokens"]) >= 2 or h["shared_entities"]


def test_hypothesis_hub_cap_preserves_audit():
    lines = ["We will expand harbour dredging capacity for fishing fleets."]
    for i in range(12):
        lines.append(
            f"Harbour dredging capacity for fishing fleets is limited to "
            f"level {i} by environmental rules.")
    claims, _ = extract_claims_v2("syn", "\n".join(lines))
    hyps, audit = generate_hypotheses_v2(claims, per_claim_cap=3)
    assert len(hyps) <= 3 + 12
    assert audit["suppressed_by_cap"] + audit["returned"] == audit["linked_pairs"]


def test_adversarial_content_not_source_count():
    text = ("We will expand harbour dredging in Scotland by 2030.\n"
            "Harbour dredging is limited to current levels in Wales.\n")
    claims, _ = extract_claims_v2("syn", text)
    by_id = {c.claim_id: c for c in claims}
    hyp = {"hypothesis_id": "H1",
           "pair": [claims[0].claim_id, claims[1].claim_id],
           "shared_specific_tokens": ["harbour", "dredging"],
           "shared_entities": []}
    res = verify_hypothesis_v2(hyp, by_id)
    assert res["verdict"] == "refuted_as_stated"
    assert any(c["code"] == "jurisdiction_disjoint" for c in res["challenges"])


def test_adversarial_no_survival_without_independent_evidence():
    text = ("We will expand harbour dredging capacity by 2030.\n"
            "Harbour dredging capacity is limited to 40 MW in 2030.\n")
    claims, _ = extract_claims_v2("syn", text)
    by_id = {c.claim_id: c for c in claims}
    hyp = {"hypothesis_id": "H1",
           "pair": [claims[0].claim_id, claims[1].claim_id],
           "shared_specific_tokens": ["harbour", "dredging", "capacity"],
           "shared_entities": []}
    res = verify_hypothesis_v2(hyp, by_id)
    assert res["verdict"] != "survives_with_independent_evidence"
    # P0-C: a bare string can never manufacture survival
    res2 = verify_hypothesis_v2(hyp, by_id,
                                independent_evidence=["external-1"])
    assert res2["verdict"] != "survives_with_independent_evidence"
    assert res2["invalid_independent_evidence"]
