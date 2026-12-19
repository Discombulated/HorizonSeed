"""Progress 55 v9 regressions from three independent v8 attacks."""
import time
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery, verify_proof_object

CAP = "Scotland grid capacity is capped at 40 MW in 2030."
def proven(text):
    return run_bridge("d", text)["verdict_surface"]["proven_violated"]

def test_true_conflict_still_proves():
    assert proven(f"Scotland requires 60 MW of grid capacity in 2030. {CAP}") == 1

def test_scope_traps_abstain():
    for demand in [
        "Scotland requires 60 MW of grid capacity in 2030. Scotland grid capacity for households is capped at 40 MW in 2030.",
        f"Scotland requires either 60 MW of grid capacity in 2030 or an equivalent demand reduction. {CAP}",
        f"In the absence of imports, Scotland requires 60 MW of grid capacity in 2030. {CAP}",
        f"Scotland requires up to and including 60 MW of grid capacity in 2030. {CAP}",
        f"Scotland requires 1/100 GW of grid capacity in 2030. {CAP}",
        f"In this worked example, Scotland requires 60 MW of grid capacity in 2030. {CAP}",
        f"Scotland requires 60 MW of grid capacity in 2030. {CAP} That requirement was later withdrawn.",
        "Northern Scotland requires 60 MW of grid capacity in 2030. Scotland grid capacity is capped at 40 MW in southern Scotland in 2030.",
        "Alpha requires 60 MW of computing capacity in Scotland in 2030. Computing capacity for Beta is capped at 40 MW in Scotland in 2030.",
    ]:
        assert proven(demand) == 0, demand

def test_heading_obligations_and_neither_nor():
    r = run_bridge("d", "1. Operators must report fuel use monthly\n2. Operators must maintain spare vessels")
    assert len(r["claims"]) >= 2
    r = run_bridge("d", "The scheme neither funds dredging nor supports charging infrastructure.")
    assert not [e for e in r["edge_audit"] if e["edge_id"] and e["kind"] == "supports"]

def test_table_candidate_only_and_coverage_honest():
    d = run_discovery([("d", "Region | Demand MW | Capacity MW\nScotland | 60 | 40")])
    assert d["candidate_audit"]["coverage_complete"] is False
    r = run_bridge("d", "Region | Demand MW | Capacity MW\nScotland | 60 | 40")
    assert r["diagnostics"]["table_records"]
    assert all(not x["proof_eligible"] for x in r["diagnostics"]["table_records"])

def test_justified_prose_not_table():
    assert proven(f"Scotland   requires   60 MW   of grid capacity in 2030. {CAP}") == 1

def test_proof_verifier_tamper_and_role():
    r = run_bridge("d", f"Scotland requires 60 MW of grid capacity in 2030. {CAP}")
    typed = {p["proposition_id"]: p for p in r["typed_propositions"]}
    proof = [p for p in r["proof_objects"] if p["verdict"] == "proven_violated"][0]
    assert verify_proof_object(proof, typed, context_texts=[p["quote"] for p in typed.values()], diagnostics={"extraction_coverage_complete": True, "proof_suppressed_count": 0, "quoted_assertion_present": False, "heading_assertion_present": False, "reconstructed_claim_ids": [], "heading_assertion_texts": [], "coverage_note": "", "coverage_notes": []})["valid"]
    for mutate in [
        lambda p: p["reproducibility"].update(demand_interval={"lo": 9999}),
        lambda p: p.update(assumptions=["unconditional"]),
        lambda p: p.update(proven_by="auditor"),
        lambda p: p["premises"][0].update(reason="OPPOSITE"),
    ]:
        import copy; q = copy.deepcopy(proof); mutate(q)
        assert not verify_proof_object(q, typed)["valid"]

def test_bucket_overflow_degrades_not_cliffs():
    docs = [("a", " ".join(f"Programme {i} requires {60+i} MW of grid capacity in Scotland in 2030." for i in range(80))),
            ("b", CAP)]
    d = run_discovery(docs)
    assert d["candidate_audit"]["generated"] > 0
    assert d["candidate_audit"]["coverage_complete"] is False

def test_aggregate_alternative_not_summed():
    d = run_discovery([("x",
        "Alpha requires an additional 30 MW of grid capacity in Scotland in 2030. "
        "Alternatively, Beta requires an additional 25 MW of grid capacity in Scotland in 2030. " + CAP)])
    assert not [a for a in d["aggregate_findings"] if a["classification"] == "PROVEN_INFEASIBILITY"]

def test_unseen_style_harbour_doc():
    text = ("HARBOUR STRATEGY\n"
            "Northport requires 60 MW of shore power capacity in Scotland in 2030. "
            "Scotland shore power capacity is capped at 40 MW in 2030. "
            "The ferry programme depends on shore power capacity. "
            "Diesel generation is prohibited at Northport.")
    d = run_discovery([("h", text)])
    assert d["proof_objects"]
    # v31: structural context blocks proven; potential remains.
    assert any(p["verdict"] == "potential_violation" for p in d["proof_objects"])

def test_perf_grid_bounded():
    claims = " ".join(f"Programme row{i%8} col{i//8} requires 10 MW of grid capacity in Scotland in 2030." for i in range(64))
    t = time.time(); run_discovery([("g", claims)]); assert time.time() - t < 20

def test_v10_framing_and_cross_doc():
    for x in [f"After the new factory opens, Scotland requires 60 MW of grid capacity in 2030. {CAP}",
              f"The institute reckons Scotland requires 60 MW of grid capacity in 2030. {CAP}",
              "Scotland requires 60 MW of grid capacity in 2030. Scotland grid capacity for pensioners is capped at 40 MW in 2030."]:
        assert proven(x) == 0
    d = run_discovery([("a", f"Scotland requires 60 MW of grid capacity in 2030. {CAP}"),
                       ("b", "The requirement was later withdrawn.")])
    assert d["proof_objects"][0]["verdict"] != "proven_violated"
