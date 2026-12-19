"""v61: fixes for the v60 independent adversarial review."""
import copy
import hashlib

from horizonseed_engine.evidence_bridge import parse_numeric_v2, run_bridge
from horizonseed_engine.discovery import (run_discovery,
                                          verify_aggregate_finding,
                                          verify_proof_object)

BASE = ("Alpha requires 60 MW of grid power capacity in Scotland in 2027. "
        "Grid power capacity is capped at 50 MW in Scotland in 2027.")


def typed_of(text):
    br = run_bridge("d", text)
    return br, {t["proposition_id"]: t for t in br["typed_propositions"]}


def test_pair_verifier_rejects_forged_downgrades():
    br, typed = typed_of(BASE)
    ctx = [c["quote"] for c in br["claims"]]
    proof = br["proof_objects"][0]
    assert verify_proof_object(proof, typed, ctx, diagnostics={"extraction_coverage_complete": True, "proof_suppressed_count": 0, "quoted_assertion_present": False, "heading_assertion_present": False, "reconstructed_claim_ids": [], "heading_assertion_texts": [], "coverage_note": "", "coverage_notes": []})["valid"] is True
    forged = dict(proof, verdict="potential_violation",
                  unresolved_obligations=["extraction_coverage_incomplete"])
    assert verify_proof_object(forged, typed, ctx)["valid"] is False
    dup = dict(proof, verdict="potential_violation",
               unresolved_obligations=["heading_assertion_unresolved"] * 3)
    assert verify_proof_object(dup, typed, ctx)["valid"] is False
    prem = copy.deepcopy(proof)
    prem["verdict"] = "potential_violation"
    prem["unresolved_obligations"] = ["cross_document_capacity_ambiguous",
                                      "capacity_ambiguous"]
    prem["premises"] = prem["premises"] + [
        {"predicate": "UnambiguousCapacity", "result": True,
         "reason": "FORGED"}]
    assert verify_proof_object(prem, typed, ctx)["valid"] is False
    fake_def = dict(proof, verdict="potential_violation",
                    unresolved_obligations=[
                        "document_level_defeater_present"],
                    document_defeaters=["totally_fake_defeater"])
    assert verify_proof_object(fake_def, typed, None)["valid"] is False
    restate = dict(proof, restatement_count=2)
    assert verify_proof_object(restate, typed, ctx)["valid"] is False
    # true obligations cannot be replaced
    text = ("Alpha requires 60 MW of grid capacity for schools in "
            "Scotland in 2027. Grid capacity is capped at 50 MW in "
            "Scotland in 2027.")
    br2, typed2 = typed_of(text)
    pot = [p for p in br2["proof_objects"]
           if p["verdict"] == "potential_violation"][0]
    replaced = dict(pot, unresolved_obligations=[
        "extraction_coverage_incomplete"])
    assert verify_proof_object(
        replaced, typed2, [c["quote"] for c in br2["claims"]])["valid"] \
        is False


def test_aggregate_verifier_eligibility_and_tolerance():
    text = ("Alpha requires an additional 25 MW of grid capacity in "
            "Scotland in 2030. Beta requires an additional "
            "25.000000001 MW of grid capacity in Scotland in 2030. "
            "Grid capacity is capped at 50 MW in Scotland in 2030.")
    r = run_discovery([("d", text)])
    agg = r["aggregate_findings"][0]
    _, typed = typed_of(text)
    assert agg["classification"] == "COMPATIBLE_UNDER_ASSUMPTIONS"
    assert agg["smt"]["feasible"] is True
    assert verify_aggregate_finding(agg, typed, [t["quote"] for t in typed.values()])["valid"] is True
    # forged conditional from ineligible premises
    text2 = ("Alpha requires 60 MW of grid capacity in Scotland in 2027. "
             "Beta requires 60 MW of grid capacity in Wales in 2035. "
             "Grid capacity is capped at 50 MW in Scotland in 2027.")
    _, typed2 = typed_of(text2)
    dems = [t for t in typed2.values() if t["predicate"] == "demand"]
    cap = [t for t in typed2.values() if t["predicate"] == "capacity"][0]
    ids = [d["proposition_id"] for d in dems]
    forged = {
        "finding_id": "AGG-" + hashlib.sha256(
            (cap["proposition_id"] + "|" + ",".join(sorted(ids)))
            .encode()).hexdigest()[:16],
        "classification": "CONDITIONAL_INCOMPATIBILITY",
        "rule": "R-AGG-1: asserted, unqualified, jurisdiction-covered, "
                "validity-overlapping demands on one resource_key; "
                "inf(sum) > sup(capacity) => infeasible",
        "resource_key": cap["resource_key"],
        "capacity_proposition": cap["proposition_id"],
        "demand_propositions": ids, "sum_demand_lo": "120",
        "capacity_hi": "50",
        "smt": {"feasible": False, "unsat_core": None,
                "core_minimality": None},
        "countermodel": None,
        "assumptions": [
            "demands are additive and non-overlapping (not established "
            "by text alone)",
            "extracted propositions faithfully represent source "
            "(fidelity NOT EVALUABLE)",
            "resource_key equality implies same resource"],
        "evidence": [d["quote"] for d in dems] + [cap["quote"]]}
    assert verify_aggregate_finding(forged, typed2, [])["valid"] is False
    # smt/evidence/assumptions smuggling on a genuine finding
    bad = copy.deepcopy(agg)
    bad["smt"] = dict(bad["smt"], unsat_core=["forged"])
    assert verify_aggregate_finding(bad, typed, [])["valid"] is False
    bad = copy.deepcopy(agg)
    bad["evidence"] = bad["evidence"] + bad["evidence"][:1]
    assert verify_aggregate_finding(bad, typed, [])["valid"] is False
    bad = copy.deepcopy(agg)
    bad["assumptions"] = ["extraction coverage incomplete"] * 5 + \
        bad["assumptions"]
    assert verify_aggregate_finding(bad, typed, [])["valid"] is False


def test_preserved_synonym_assertions_coverage():
    for pre in ("- Alpha needs 60 MW of grid capacity in Scotland "
                "in 2027\n\n",
                "- Grid capacity must not exceed 50 MW in Scotland "
                "in 2027\n\n",
                "- Grid capacity ceiling is 50 MW in Scotland in 2027\n\n",
                "- Maximum grid capacity 50 MW in Scotland in 2027\n\n",
                "GRID CAP 50 MW\n\n", "Cap: 50 MW.\n\n",
                "# Alpha needs 60 MW of grid capacity\n\n"):
        r = run_discovery([("d", pre + BASE)])
        assert r["candidate_audit"]["coverage_complete"] is False, pre
        assert all(v["valid"] for v in r["proof_verification"]), pre


def test_queue_scope_asymmetry_synonyms():
    cap = "Grid capacity is capped at 50 MW in Scotland in 2027."
    for dem in ("Alpha requires 60 MW of grid capacity for students "
                "in Scotland in 2027.",
                "Alpha requires 60 MW of grid capacity in Q1 in "
                "Scotland in 2027.",
                "Alpha requires 60 MW of grid capacity in coastal towns "
                "in Scotland in 2027.",
                "Alpha requires 60 MW of grid capacity in phase 4 in "
                "Scotland in 2027.",
                "Alpha requires 60 MW of grid capacity over five years "
                "in Scotland in 2027.",
                "Alpha requires 60 MW of grid capacity for export "
                "markets in Scotland in 2027."):
        r = run_discovery([("d", dem + " " + cap)])
        assert r["analyst_queue"][0]["tier"] != "P1", dem
    r = run_discovery([("d", "Alpha requires 60 MW of grid capacity in "
                        "Scotland in 2027. " + cap)])
    assert r["analyst_queue"][0]["tier"] == "P1"


def test_rate_forms_and_land_capacity():
    for q in ("Alpha requires 60 MW annually of grid capacity in "
              "Scotland in 2027.",
              "Alpha requires sixty MW per year of grid capacity in "
              "Scotland in 2027."):
        recs = parse_numeric_v2(q)
        assert any(x["unit_base"] == "mw_per_year"
                   and x["resource_key"] == "grid capacity|mw_per_year"
                   for x in recs), q
    recs = parse_numeric_v2(
        "Alpha requires 60 million pounds per year of grid funding "
        "in Scotland in 2027.")
    assert any(x["unit_base"] == "£_per_year"
               and x["resource_key"] == "grid funding|£_per_year"
               for x in recs)
    verdicts = [p["verdict"] for p in run_bridge(
        "d", "Alpha requires 60 hectares of land capacity in Scotland "
             "in 2027. Land capacity is capped at 50 hectares in "
             "Scotland in 2027.")["proof_objects"]]
    assert "proven_violated" not in verdicts
