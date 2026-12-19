"""Progress 115 / v69: v68 review fixes."""
from horizonseed_engine.discovery import run_discovery, verify_proof_object
from horizonseed_engine.evidence_bridge import run_bridge

def test_modifier_nonadjacent_dependency():
    r = run_discovery([
        ("a", "The optional offshore wind programme depends on imported turbines in Scotland."),
        ("b", "Imported turbines are prohibited for the offshore wind programme in Scotland.")])
    assert all(x["tier"] != "P1" for x in r["analyst_queue"]
               if x["mechanism"] == "dependency_prohibition")

def test_descriptive_subjects_distinct_queue():
    text = ("The hospital programme requires 600 MW of grid capacity in Scotland in 2030. "
            "The railway programme requires 600 MW of grid capacity in Scotland in 2030. "
            "Scotland grid capacity is capped at 500 MW in 2030.")
    r = run_discovery([("d", text)])
    q = [x for x in r["analyst_queue"]
         if x["mechanism"] == "numeric_demand_capacity"]
    assert len(q) >= 2

def test_proof_verifier_context_bound():
    text = ("Alpha requires 600 MW of grid capacity in Scotland in 2030. "
            "Scotland grid capacity is capped at 500 MW in 2030.")
    r = run_discovery([("d", text)])
    br = run_bridge("d", text)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    proof = r["proof_objects"][0]
    assert not verify_proof_object(
        proof, typed, ["Energy Strategy"], diagnostics={})["valid"]
    ctx = [c["quote"] for c in br["claims"]]
    assert verify_proof_object(proof, typed, ctx, diagnostics={"extraction_coverage_complete": True, "proof_suppressed_count": 0, "quoted_assertion_present": False, "heading_assertion_present": False, "reconstructed_claim_ids": [], "heading_assertion_texts": [], "coverage_note": "", "coverage_notes": []})["valid"]

def test_coverage_quoted_merged():
    r = run_discovery([("d",
        '"Alpha requires 600 MW of grid capacity in Scotland in 2030." '
        "Scotland grid capacity is capped at 500 MW in 2030.")])
    assert r["candidate_audit"]["coverage_complete"] is False
