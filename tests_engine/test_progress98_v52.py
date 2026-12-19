"""Progress 98 / v52: resource slot closed by construction."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.discovery import run_discovery


def test_rotation_modifier_no_proof():
    t = ("Alpha requires 60 MW of grid capacity in rotation "
         "in Scotland from 2030 to 2030. Grid capacity is "
         "capped at 40 MW in Scotland from 2030 to 2030.")
    r = run_discovery([("d", t)])
    assert "proven_violated" not in \
        [p["verdict"] for p in r["proof_objects"]]


def test_distinct_injection_no_aggregate_proven():
    agg = ("Alpha requires an additional 30 MW of grid "
           "capacity in distinct in Scotland from 2030 to "
           "2030. Beta requires an additional 30 MW of grid "
           "capacity in distinct in Scotland from 2030 to "
           "2030. Grid capacity is capped at 40 MW in "
           "Scotland from 2030 to 2030.")
    r = run_discovery([("d", agg)])
    assert not [a for a in r["aggregate_findings"]
                if a["classification"] == "PROVEN_INFEASIBILITY"]
