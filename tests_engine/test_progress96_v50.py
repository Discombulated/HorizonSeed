"""Progress 96 / v50: resource-slot scope injection closed."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.discovery import run_discovery


def test_outside_cap_injection():
    t = ("Alpha requires 100 MW of electricity in outside-cap "
         "capacity in Scotland in 2030. Scotland electricity "
         "is capped at 50 MW in 2030.")
    r = run_discovery([("d", t)])
    assert "proven_violated" not in \
        [p["verdict"] for p in r["proof_objects"]]


def test_non_distinct_aggregate():
    agg = ("Alpha requires an additional 60 MW of electricity "
           "in non-distinct capacity in Scotland in 2030. Beta "
           "requires an additional 60 MW of electricity in "
           "non-distinct capacity in Scotland in 2030. Scotland "
           "electricity is capped at 100 MW in 2030.")
    r = run_discovery([("d", agg)])
    assert not [a for a in r["aggregate_findings"]
                if a["classification"] == "PROVEN_INFEASIBILITY"]
