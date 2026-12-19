"""Progress 114 / v68: v67 review fixes."""
from horizonseed_engine.discovery import run_discovery

def test_descriptive_programme_aggregate():
    text = ("The hospital programme requires 300 MW of grid capacity in Scotland in 2030. "
            "Beta requires 300 MW of grid capacity in Scotland in 2030. "
            "Scotland grid capacity is capped at 500 MW in 2030.")
    r = run_discovery([("d", text)])
    assert r["aggregate_findings"]
    assert r["aggregate_findings"][0]["sum_demand_lo"] == "600"

def test_aggregate_cumulative_mw():
    text = ("Alpha requires 300 MW of grid capacity in Scotland from 2030 to 2035. "
            "Beta requires 300 MW of grid capacity in Scotland from 2030 to 2035. "
            "Scotland grid capacity is capped at 500 MW in 2030.")
    assert run_discovery([("d", text)])["aggregate_findings"] == []

def test_modifier_programme_dependency_demotes():
    r = run_discovery([
        ("a", "The Optional programme depends on diesel generators in Scotland."),
        ("b", "Diesel generators are prohibited in Scotland.")])
    assert all(x["tier"] != "P1" for x in r["analyst_queue"]
               if x["mechanism"] == "dependency_prohibition")
