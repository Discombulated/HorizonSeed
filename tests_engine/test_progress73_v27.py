"""Progress 73 / v27: cleared-form slot closure."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery

PAIR = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030. ")


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_cleared_form_slots_closed():
    for ctx in ["Alpha is not prohibited from using all the grid "
                "capacity it needs.",
                "Alpha depends on imports for its supply.",
                "Alpha has many exemptions.",
                "Additional grid capacity is capped at 90 MW in "
                "Scotland in 2030."]:
        assert verdicts(PAIR + ctx) == ["potential_violation"], ctx
    # v31: structural context no longer clears proof.
    assert verdicts(PAIR + "The ferry programme depends on shore "
                    "power capacity.") == ["potential_violation"]
    assert verdicts("Exempt Alpha requires 60 MW of grid capacity "
                    "in Scotland in 2030. Scotland grid capacity is "
                    "capped at 40 MW in 2030.") == \
        ["potential_violation"]


def test_reversed_range_abstains_not_crashes():
    assert verdicts("Alpha requires 60 MW of grid capacity in "
                    "Scotland from 2035 to 2030. Scotland grid "
                    "capacity is capped at 40 MW in 2030.") == \
        ["potential_violation"]


def test_aggregate_expansion_not_additive():
    agg = ("Alpha requires an additional 30 MW of grid capacity in "
           "Scotland in 2030. The expansion requires an additional "
           "30 MW of grid capacity in Scotland in 2030. Scotland "
           "grid capacity is capped at 40 MW in 2030.")
    r = run_discovery([("d", agg)])
    assert not [a for a in r["aggregate_findings"]
                if a["classification"] == "PROVEN_INFEASIBILITY"]
