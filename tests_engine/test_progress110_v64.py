"""Progress 110 / v64: v63 review fixes."""
import copy
from horizonseed_engine.discovery import (
    run_discovery, verify_aggregate_finding, verify_proof_object)
from horizonseed_engine.evidence_bridge import run_bridge

CAP = "Scotland grid capacity is capped at 5 MW in 2030."
BASE = ("Alpha requires 10 MW of grid capacity in Scotland in 2030. "
        + CAP)

def test_recon_proof_verifies():
    r = run_discovery([("d1",
        "Alpha requires 10 MW of grid capa-\ncity in Scotland in 2030. "
        + CAP)])
    assert r["proof_objects"]
    assert all(v["valid"] for v in r["proof_verification"])

def test_heading_plus_ambiguity_verifies():
    r = run_discovery([("d1", BASE), ("d2", "# Beta requires 1 MW"),
                       ("d3", "Scotland grid capacity is capped at 20 MW in 2030.")])
    assert all(v["valid"] for v in r["proof_verification"])

def test_aggregate_default_deny_modifiers():
    for second in [
        "Beta requires 4 MW of grid capacity in Scotland in 2030, included in the Alpha total.",
        "The very same large northern scheme requires 4 MW of grid capacity in Scotland in 2030.",
        "Beta requires 4 MW of grid capacity in Scotland in 2030 during the monsoon.",
        "Beta requires 4 MW of grid capacity in Scotland in 2030 p.a.",
        "Alpha needs 4 MW of grid capacity in Scotland in 2030."]:
        text = ("Alpha requires 4 MW of grid capacity in Scotland in 2030. "
                + second + " " + CAP)
        r = run_discovery([("d", text)])
        assert r["aggregate_findings"] == [], second

def test_same_entity_conflict_no_first_wins():
    text = ("Alpha requires 4 MW of grid capacity in Scotland in 2030. "
            "Alpha requires 3 MW of grid capacity in Scotland in 2030. "
            "Beta requires 4 MW of grid capacity in Scotland in 2030. "
            + CAP)
    r = run_discovery([("d", text)])
    assert r["aggregate_findings"] == []

def test_heading_basis_needs_diagnostics():
    r = run_discovery([("a", BASE)])
    br = run_bridge("a", BASE)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    bad = copy.deepcopy(r["proof_objects"][0])
    bad["verdict"] = "potential_violation"
    bad["unresolved_obligations"] = ["heading_assertion_unresolved"]
    bad["downgrade_evidence"] = [{
        "obligation": "heading_assertion_unresolved",
        "basis": "preserved heading/block assertion: Alpha requires 10 MW of grid capacity in Scotland in 2030."}]
    from horizonseed_engine.formal import proof_verdict_id
    bad["verdict_id"] = proof_verdict_id(bad, "potential_violation")
    ctx = [t["quote"] for t in typed.values()]
    assert not verify_proof_object(bad, typed, ctx)["valid"]

def test_queue_default_deny_and_burial_rank():
    dem = "Alpha requires 10 MW of grid capacity in Scotland in 2030 during the monsoon."
    r = run_discovery([("a", dem), ("b", CAP)])
    q = [x for x in r["analyst_queue"]
         if x["mechanism"] == "numeric_demand_capacity"]
    assert q and q[0]["tier"] != "P1"
    text = " ".join(
        [f"Filler{i} requires 100 MW of grid capacity in England in 2030."
         for i in range(250)]
        + ["Alpha requires 10 MW of grid capacity in Scotland in 2030.", CAP])
    r = run_discovery([("d", text)])
    assert "Alpha requires" in r["analyst_queue"][0]["evidence"][0]["quote"]
