"""Progress 74 / v28: positive whitelist slot closure."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge

PAIR = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030. ")


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_whitelist_slots():
    assert verdicts("Bogus Alpha requires 60 MW of grid capacity in "
                    "Scotland in 2030. Scotland grid capacity is "
                    "capped at 40 MW in 2030.") == \
        ["potential_violation"]
    for ctx in ["Offshore grid capacity is capped at 90 MW in "
                "Scotland in 2030.",
                "Alpha depends on the interconnectors.",
                "Exceeding the limit is prohibited in name only.",
                "The bogus ceiling has many chapters."]:
        assert verdicts(PAIR + ctx) == ["potential_violation"], ctx
    assert verdicts(PAIR) == ["proven_violated"]
