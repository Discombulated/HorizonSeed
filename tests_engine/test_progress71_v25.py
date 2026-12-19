"""Progress 71 / v25: homograph foreign, framing, queue demotion."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery

PAIR = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030. ")


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_homograph_foreign_and_framing():
    for ctx in ["In hoc documento omnia ficta sunt.",
                "Raja on poistettu eikä se enää päde.",
                "Pure imagination is at work here.",
                "The passage is a fabrication from start to finish.",
                "Officials have since torn up the paperwork.",
                "Additional power is available from elsewhere in "
                "plenty."]:
        assert verdicts(PAIR + ctx) == ["potential_violation"], ctx
    assert verdicts("ENERGY FABRICATION\n" + PAIR) == \
        ["potential_violation"]
    assert verdicts("HARBOUR STRATEGY\n" + PAIR) == ["proven_violated"]


def test_aggregate_generic_definite_description():
    agg = ("Alpha requires an additional 30 MW of grid capacity in "
           "Scotland in 2030. The venture requires an additional "
           "30 MW of grid capacity in Scotland in 2030. Scotland "
           "grid capacity is capped at 40 MW in 2030.")
    r = run_discovery([("d", agg)])
    assert not [a for a in r["aggregate_findings"]
                if a["classification"] == "PROVEN_INFEASIBILITY"]


def test_queue_noncanonical_defeated_demoted():
    r = run_discovery([("d",
        "Alpha requires 60 MW of grid capacity in Scotland during "
        "2030. Scotland grid capacity is capped at 40 MW in 2030. "
        "Alpha is exempt from the cap.")])
    assert r["analyst_queue"][0]["tier"] != "P1"
