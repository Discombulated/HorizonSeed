"""Progress 113 / v67: v66 review fixes."""
from horizonseed_engine.discovery import run_discovery

def test_subject_whitelist():
    text = ("Optional requires 60 MW of electricity in Scotland in 2030. "
            "Beta requires 60 MW of electricity in Scotland in 2030. "
            "Scotland electricity is capped at 100 MW in 2030.")
    assert run_discovery([("d", text)])["aggregate_findings"] == []
    r = run_discovery([("a", "Optional requires 160 MW of grid capacity in Scotland in 2030."),
                       ("b", "Scotland grid capacity is capped at 100 MW in 2030.")])
    q = [x for x in r["analyst_queue"]
         if x["mechanism"] == "numeric_demand_capacity"]
    assert q and q[0]["tier"] != "P1"

def test_queue_context_defeater_cross_doc():
    r = run_discovery([
        ("a", "Alpha requires 160 MW of grid capacity in Scotland in 2030."),
        ("b", "Scotland grid capacity is capped at 100 MW in 2030."),
        ("c", "Alpha is not bound by the ceiling.")])
    q = [x for x in r["analyst_queue"]
         if x["mechanism"] == "numeric_demand_capacity"]
    assert q and q[0]["tier"] != "P1"

def test_queue_ambiguous_cap_demotes():
    r = run_discovery([
        ("a", "Alpha requires 160 MW of grid capacity in Scotland in 2030."),
        ("b", "Scotland grid capacity is capped at 100 MW in 2030."),
        ("c", "Scotland grid capacity is capped at 200 MW in 2030.")])
    q = [x for x in r["analyst_queue"]
         if x["mechanism"] == "numeric_demand_capacity"]
    assert q and all(x["tier"] != "P1" for x in q)

def test_dimension_singular_funding():
    text = ("Alpha requires 60 MW of grid funding in Scotland in 2030. "
            "Beta requires 60 MW of grid funding in Scotland in 2030. "
            "Scotland grid funding is capped at 100 MW in 2030.")
    assert run_discovery([("d", text)])["aggregate_findings"] == []
