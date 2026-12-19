"""Progress 111 / v65: v64 review fixes."""
from horizonseed_engine.discovery import run_discovery

CAP = "Grid capacity is capped at 50 MW in India in 2026."

def test_queue_slot_modifiers_demote():
    for dem in ["Proposed Alpha requires 100 MW of grid capacity in India in 2026.",
                "It requires 100 MW of grid capacity in India in 2026.",
                "Alpha requires 100 MW of proposed grid capacity in India in 2026."]:
        c = ("Proposed grid capacity is capped at 50 MW in India in 2026."
             if "proposed grid" in dem else CAP)
        r = run_discovery([("a", dem), ("b", c)])
        q = [x for x in r["analyst_queue"]
             if x["mechanism"] == "numeric_demand_capacity"]
        assert q and q[0]["tier"] != "P1", dem

def test_aggregate_slot_and_context_defeat():
    base = ("Alpha requires 60 MW of grid capacity in India in 2026. "
            "Beta requires 60 MW of grid capacity in India in 2026. "
            "Grid capacity is capped at 100 MW in India in 2026.")
    r = run_discovery([("d", base + " Alpha and Beta are alternatives.")])
    assert r["aggregate_findings"] == []
    text = ("Fictional Alpha requires 60 MW of grid capacity in India in 2026. "
            "Gamma requires 60 MW of grid capacity in India in 2026. "
            "Grid capacity is capped at 100 MW in India in 2026.")
    assert run_discovery([("d", text)])["aggregate_findings"] == []

def test_abstained_ambiguity_verifies():
    r = run_discovery([
        ("d1", "Alpha requires 100 MW of grid capacity in India in 2026. "
               "Grid capacity is capped at 50 MW in India in 2026."),
        ("d2", "Beta requires 60 MW of grid capacity in India in 2026. "
               "Grid capacity is capped at 80 MW in India in 2026.")])
    assert all(v["valid"] for v in r["proof_verification"])

def test_defeater_refresh_cross_doc():
    pair = ("Alpha requires 100 MW of grid capacity in India in 2026. "
            + CAP + " Alpha is fictional.")
    r = run_discovery([("d1", pair), ("d2", "Beta is fictional.")])
    assert all(v["valid"] for v in r["proof_verification"])

def test_dimension_resource_noun():
    text = ("Alpha requires 100 tonnes of electricity supply in India in 2026. "
            "Electricity supply is capped at 50 tonnes in India in 2026.")
    r = run_discovery([("d", text)])
    assert all(p["verdict"] != "proven_violated"
               for p in r["proof_objects"])
