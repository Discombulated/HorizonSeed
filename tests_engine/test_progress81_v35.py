"""Progress 81 / v35: umbrella, coverage, symbol fragments."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery

PAIR = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030.")


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_symbol_fragment_and_cumulative_range():
    assert verdicts("📚 - " + PAIR) == ["potential_violation"]
    assert verdicts(
        "Alpha requires £60 million of grid funding in Scotland "
        "from 2030 to 2031. Grid funding is capped at £40 million "
        "in Scotland from 2029 to 2031.") == ["potential_violation"]


def test_umbrella_hospital_aggregate():
    agg = ("The hospital programme requires an additional 30 MW "
           "of grid capacity in Scotland in 2030. Alpha requires "
           "an additional 30 MW of grid capacity in Scotland in "
           "2030. Scotland grid capacity is capped at 40 MW in "
           "2030.")
    r = run_discovery([("d", agg)])
    assert not [a for a in r["aggregate_findings"]
                if a["classification"] == "PROVEN_INFEASIBILITY"]
