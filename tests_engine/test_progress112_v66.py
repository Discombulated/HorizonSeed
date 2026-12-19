"""Progress 112 / v66: v65 review fixes."""
from horizonseed_engine.discovery import (
    run_discovery, verify_aggregate_finding)
from horizonseed_engine.evidence_bridge import run_bridge

def test_positive_closure_aggregate_queue():
    text = ("Optional Alpha requires 60 MW of electricity in Scotland in 2030. "
            "Beta requires 60 MW of electricity in Scotland in 2030. "
            "Scotland electricity is capped at 100 MW in 2030.")
    assert run_discovery([("d", text)])["aggregate_findings"] == []
    r = run_discovery([("a", "Optional Alpha requires 160 MW of electricity in Scotland in 2030."),
                       ("b", "Scotland electricity is capped at 100 MW in 2030.")])
    q = [x for x in r["analyst_queue"]
         if x["mechanism"] == "numeric_demand_capacity"]
    assert q and q[0]["tier"] != "P1"

def test_aggregate_context_defeater_and_verifier():
    base = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
            "Beta requires 60 MW of grid capacity in Scotland in 2030. "
            "Scotland grid capacity is capped at 100 MW in 2030.")
    r = run_discovery([("d", base + " Alpha and Beta are mutually exclusive.")])
    assert r["aggregate_findings"] == []
    r = run_discovery([("d", base)])
    a = r["aggregate_findings"][0]
    br = run_bridge("d", base)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    ctx = [c["quote"] for c in br["claims"]]
    assert verify_aggregate_finding(a, typed, ctx)["valid"]
    assert not verify_aggregate_finding(
        a, typed, ctx + ["Alpha and Beta are alternatives."])["valid"]

def test_dimension_taxonomy():
    text = ("Alpha requires 160 tonnes of digital storage in Scotland in 2030. "
            "Scotland digital storage is capped at 100 tonnes in 2030.")
    r = run_discovery([("d", text)])
    assert all(p["verdict"] != "proven_violated" for p in r["proof_objects"])

def test_queue_validity_burial():
    filler = " ".join(
        f"Filler{i} requires {1000+i} MW of electricity in Scotland in 2020."
        for i in range(210))
    r = run_discovery([("gen", "Alpha requires 160 MW of electricity in Scotland in 2030."),
                       ("fill", filler),
                       ("cap", "Scotland electricity is capped at 100 MW in 2030.")])
    assert any(x["tier"] == "P1" for x in r["analyst_queue"])
