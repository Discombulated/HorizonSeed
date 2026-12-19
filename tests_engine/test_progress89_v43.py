"""Progress 89 / v43: determinism, identifier digits."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.discovery import run_discovery


def test_identifier_digits_not_quantities():
    t = ("Alpha requires 60 MW of sector9 capacity in Scotland "
         "in 2030. Beta requires 60 MW of sector8 capacity in "
         "Scotland in 2030. Scotland sector7 capacity is capped "
         "at 40 MW in 2030.")
    r = run_discovery([("d", t)])
    assert r["aggregate_findings"] == []
    assert not [q for q in r["analyst_queue"]
                if q["mechanism"] == "numeric_demand_capacity"]
