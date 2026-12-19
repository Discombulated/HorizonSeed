"""v62: fixes for the v61 independent adversarial review."""
import copy

from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import (run_discovery,
                                          verify_aggregate_finding,
                                          verify_proof_object)

BASE = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
        "Grid capacity is capped at 50 MW in Scotland in 2030.")


def test_disjoint_capacity_emitted_proofs_verify():
    for extra in (" Grid capacity is capped at 70 MW in Wales in 2030.",
                  " Grid capacity is capped at 70 MW in Scotland "
                  "in 2031."):
        r = run_discovery([("d", BASE + extra)])
        assert all(v["valid"] for v in r["proof_verification"]), extra
    r = run_discovery([("d1", BASE),
                       ("d2", "Grid capacity is capped at 70 MW in "
                              "Wales in 2030.")])
    assert all(v["valid"] for v in r["proof_verification"])


def test_forged_downgrade_evidence_rejected_without_diagnostics():
    br = run_bridge("d", BASE)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    ctx = [c["quote"] for c in br["claims"]]
    proof = copy.deepcopy(br["proof_objects"][0])
    proof["verdict"] = "potential_violation"
    proof["unresolved_obligations"] = ["extraction_coverage_incomplete"]
    proof["downgrade_evidence"] = [{
        "obligation": "extraction_coverage_incomplete", "basis": "x"}]
    from horizonseed_engine.formal import proof_verdict_id
    proof["verdict_id"] = proof_verdict_id(proof, "potential_violation")
    assert verify_proof_object(proof, typed, ctx)["valid"] is False
    assert verify_proof_object(
        proof, typed, ctx,
        diagnostics={"extraction_coverage_complete": True})["valid"] \
        is False


def test_aggregate_short_subjects_not_dropped():
    greek = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta",
             "Eta", "Theta", "Iota", "Kappa", "Lambda", "Mu", "Nu",
             "Xi", "Omicron", "Pi", "Rho", "Sigma", "Tau", "Upsilon",
             "Phi"]
    text = " ".join(
        f"{g} requires 2.4 MW of grid capacity in Scotland in 2030."
        for g in greek) + \
        " Grid capacity is capped at 50 MW in Scotland in 2030."
    r = run_discovery([("d", text)])
    agg = r["aggregate_findings"][0]
    assert agg["classification"] == "CONDITIONAL_INCOMPATIBILITY"
    assert len(agg["demand_propositions"]) == 21
    assert agg["demand_dedup_audit"]["dropped_demand_propositions"] == []


def test_aggregate_verifier_alias_and_ambiguous_cap():
    text = ("Alpha requires an additional 30 MW of grid capacity in "
            "Scotland in 2030. Beta requires an additional 25 MW of "
            "grid capacity in Scotland in 2030. Grid capacity is "
            "capped at 50 MW in Scotland in 2030.")
    r = run_discovery([("d", text)])
    agg = r["aggregate_findings"][0]
    br = run_bridge("d", text + " Grid capacity is capped at 70 MW "
                                "in Scotland in 2030.")
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    # ambiguous capacity elsewhere in typed set
    assert verify_aggregate_finding(agg, typed, [])["valid"] is False
    assert verify_aggregate_finding(agg, typed, "notalist")["valid"] \
        is False
    bad = copy.deepcopy(agg)
    del bad["countermodel"]
    br2 = run_bridge("d", text)
    typed2 = {t["proposition_id"]: t for t in br2["typed_propositions"]}
    assert verify_aggregate_finding(bad, typed2, [])["valid"] is False
    assert verify_aggregate_finding(agg, typed2, [t["quote"] for t in typed2.values()])["valid"] is True


def test_preserved_bare_quantity_coverage():
    for pre in ("99 megawatts\n\n", "At most fifty\n\n", "Up to 50\n\n",
                "Threshold: 50\n\n", "MW 99\n\n", "Grid 50\n\n"):
        r = run_discovery([("d", pre + BASE)])
        assert r["candidate_audit"]["coverage_complete"] is False, pre


def test_queue_scope_and_generation_audit():
    cap = "Grid capacity is capped at 50 MW in Scotland in 2027."
    for dem in ("Alpha requires 60 MW of grid capacity for the "
                "students in Scotland in 2027.",
                "Alpha requires 60 MW of grid capacity in quarter one "
                "in Scotland in 2027.",
                "Alpha requires 60 MW of grid capacity in phase IV "
                "in Scotland in 2027.",
                "Alpha requires 60 MW of grid capacity across five "
                "years in Scotland in 2027."):
        r = run_discovery([("d", dem + " " + cap)])
        assert r["analyst_queue"][0]["tier"] != "P1", dem
    r = run_discovery([("d", BASE)])
    assert "numeric_generation_truncated" in r["analyst_queue_audit"]
    assert "budget_generation_truncated" in r["analyst_queue_audit"]


def test_many_numbers_bounded():
    text = " ".join(f"{i} MW" for i in range(5000)) + "."
    r = run_bridge("d", text)
    assert len(r["typed_propositions"]) <= 200
    assert r["diagnostics"]["extraction_coverage_complete"] is False


def test_rate_position_identity():
    r = run_discovery([("d",
                        "Alpha requires 60 MW of grid capacity each "
                        "year in Scotland in 2027. Grid capacity is "
                        "capped at 50 MW in Scotland in 2027.")])
    assert not [i for i in r["analyst_queue"] if i["tier"] == "P1"]
