"""Progress 92 / v46: aggregate/queue conversion tolerance."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.discovery import run_discovery


def test_aggregate_equality_compatible():
    agg = ("Alpha requires an additional 502.5 MW of grid "
           "capacity in India in 2030. Beta requires an "
           "additional 502.5 MW of grid capacity in India in "
           "2030. India grid capacity is capped at 1005 MW "  # v162: 1.005 dot-thousands ambiguous, superseded
           "in 2030.")
    r = run_discovery([("d", agg)])
    assert [a["classification"] for a in
            r["aggregate_findings"]] == \
        ["COMPATIBLE_UNDER_ASSUMPTIONS"]


def test_queue_equality_no_numeric_p1():
    r = run_discovery([("d",
        "Alpha requires 1005 MW of grid capacity in India in "
        "2030. India grid capacity is capped at 1.005 GW in "
        "2030.")])
    assert not [q for q in r["analyst_queue"]
                if q["mechanism"] == "numeric_demand_capacity"]
