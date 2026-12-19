"""Progress 82 / v36: cap-subject closure, aggregate obligations."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery


def test_an_cap_not_total():
    r = run_bridge("d", "Alpha requires 60 MW of energy capacity "
                   "in Scotland in 2030. An energy capacity is "
                   "capped at 40 MW in Scotland in 2030.")
    assert [p["verdict"] for p in r["proof_objects"]] == \
        ["potential_violation"]


def test_aggregate_cumulative_and_cap_jurisdiction():
    agg = ("Alpha requires an additional 30 tonnes of steel "
           "capacity in Scotland from 2030 to 2031. Beta requires "
           "an additional 30 tonnes of steel capacity in Scotland "
           "from 2030 to 2031. Scotland steel capacity is capped "
           "at 40 tonnes from 2030 to 2031.")
    r = run_discovery([("d", agg)])
    assert not [a for a in r["aggregate_findings"]
                if a["classification"] == "PROVEN_INFEASIBILITY"]
