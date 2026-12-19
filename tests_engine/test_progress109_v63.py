"""Progress 109 / v63: v62 review fixes."""
import copy, time
from horizonseed_engine.discovery import (
    run_discovery, verify_aggregate_finding, verify_proof_object)
from horizonseed_engine.evidence_bridge import run_bridge

CAP = "England grid capacity is capped at 50 MW in 2030."
PAIR = ("Alpha requires 99 MW of grid capacity in England in 2030. "
        + CAP)

def _agg(text):
    r = run_discovery([("d", text)])
    br = run_bridge("d", text)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    return r, typed

def test_alias_aggregate_not_emitted_invalid():
    text = ("Alpha requires 30 MW of grid capacity in England in 2030. "
            "Alpha Ltd requires 31 MW of grid capacity in England in 2030. "
            + CAP)
    r, typed = _agg(text)
    for a in r["aggregate_findings"]:
        assert verify_aggregate_finding(a, typed, [t["quote"] for t in typed.values()])["valid"]

def test_umbrella_inclusion_season_rate_end_excluded():
    for second in [
        "The joint venture requires 30 MW of grid capacity in England in 2030.",
        "Beta requires 30 MW of grid capacity, within the Alpha total, in England in 2030.",
        "Beta requires 30 MW of grid capacity in England in 2030 in spring.",
        "Beta requires 30 MW of grid capacity in England in 2030 annually."]:
        text = ("Alpha requires 30 MW of grid capacity in England in 2030. "
                + second + " " + CAP)
        r, _ = _agg(text)
        assert r["aggregate_findings"] == [], second

def test_shared_token_subjects_not_dropped():
    # v66 positive closure: two-token subjects are ineligible for
    # aggregate (alias-safe); single-token subjects aggregate.
    text = ("Alpha requires 20 MW of grid capacity in England in 2030. "
            "Beta requires 20 MW of grid capacity in England in 2030. "
            "Gamma requires 20 MW of grid capacity in England in 2030. " + CAP)
    r, typed = _agg(text)
    a = r["aggregate_findings"][0]
    assert a["classification"] == "CONDITIONAL_INCOMPATIBILITY"
    assert a["sum_demand_lo"] == "60"
    assert verify_aggregate_finding(a, typed, [t["quote"] for t in typed.values()])["valid"]
    bad = copy.deepcopy(a)
    bad["demand_propositions"] = bad["demand_propositions"][:2]
    assert not verify_aggregate_finding(bad, typed, [])["valid"]

def test_cross_doc_unrelated_ambiguity_keeps_proven():
    r = run_discovery([("a", PAIR), ("b",
        "Beta requires 30 MW of solar capacity in England in 2030. "
        "Beta requires 40 MW of solar capacity in England in 2030.")])
    assert r["proof_objects"][0]["verdict"] == "proven_violated"
    assert r["proof_verification"][0]["valid"]

def test_cross_doc_quoted_downgrades_and_verifies():
    r = run_discovery([("a", PAIR), ("b",
        "'Beta requires 10 MW of grid capacity in England in 2030.'")])
    assert r["proof_objects"][0]["verdict"] == "potential_violation"
    assert r["proof_verification"][0]["valid"]

def test_restatement_field_rejected():
    r = run_discovery([("a", PAIR)])
    br = run_bridge("a", PAIR)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    bad = copy.deepcopy(r["proof_objects"][0])
    bad["restatement_count"] = 2
    assert not verify_proof_object(bad, typed, [PAIR])["valid"]

def test_queue_cross_doc_scope_markers_demote():
    for frag in ["in quarter 1", "in 1Q", "in phase-4", "in lot 4",
                 "in year 1", "amongst students", "at schools",
                 "in London", "on average", "as a five-year total"]:
        dem = f"Alpha requires 99 MW of grid capacity in England in 2030 {frag}."
        r = run_discovery([("a", dem), ("b", CAP)])
        q = [x for x in r["analyst_queue"]
             if x["mechanism"] == "numeric_demand_capacity"]
        assert q and q[0]["tier"] != "P1", frag

def test_many_numbers_bounded():
    text = " ".join(f"{i} MW" for i in range(20000)) + "."
    t = time.time()
    r = run_bridge("d", text)
    assert time.time() - t < 10
    assert len(r["typed_propositions"]) <= 201
