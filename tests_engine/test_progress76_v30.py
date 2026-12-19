"""Progress 76 / v30: generic anaphoric structural subjects."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge

PAIR = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030. ")


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_generic_structural_subjects_block():
    for ctx in ["The programme depends on imports.",
                "The programme depends on diesel generators.",
                "The programme is prohibited in Scotland."]:
        assert verdicts(PAIR + ctx) == ["potential_violation"], ctx
    # v31: structural context no longer clears proof.
    assert verdicts(PAIR + "The ferry programme depends on shore "
                    "power capacity.") == ["potential_violation"]
    assert verdicts("Scenario requires 60 MW of grid capacity in "
                    "Scotland in 2030. Scotland grid capacity is "
                    "capped at 40 MW in 2030.") == \
        ["potential_violation"]
