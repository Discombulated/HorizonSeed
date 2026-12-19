"""Progress 79 / v33: fragment preservation, cumulative, containment."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_bullet_framing_preserved():
    t = ("• Fiction\n• Alpha requires 60 MW of grid capacity in "
         "Scotland in 2030.\n• Scotland grid capacity is capped "
         "at 40 MW in 2030.")
    assert verdicts(t) == ["potential_violation"]
    assert verdicts("Fiction; Alpha requires 60 MW of grid "
                    "capacity in Scotland in 2030. Scotland grid "
                    "capacity is capped at 40 MW in 2030.") == \
        ["potential_violation"]


def test_cumulative_and_containment():
    assert verdicts("Alpha requires £60 million of grid funding "
                    "in Scotland from 2030 to 2031. Grid funding "
                    "is capped at £40 million in Scotland in "
                    "2030.") == ["potential_violation"]
    agg = ("Scotland requires an additional 30 MW of grid "
           "capacity in 2030. Alpha requires an additional 30 MW "
           "of grid capacity in Scotland in 2030. Scotland grid "
           "capacity is capped at 40 MW in 2030.")
    r = run_discovery([("d", agg)])
    assert not [a for a in r["aggregate_findings"]
                if a["classification"] == "PROVEN_INFEASIBILITY"]
