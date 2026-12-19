"""Progress 77 / v31: structural context never clears proof."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge

PAIR = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030. ")


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_structural_context_blocks():
    for ctx in ["The energy programme depends on grid imports.",
                "The ferry programme depends on shore power "
                "capacity.",
                "The energy programme is prohibited in Scotland."]:
        assert verdicts(PAIR + ctx) == ["potential_violation"], ctx
    assert verdicts(PAIR) == ["proven_violated"]
    assert verdicts("Template requires 60 MW of grid capacity in "
                    "Scotland in 2030. Scotland grid capacity is "
                    "capped at 40 MW in 2030.") == \
        ["potential_violation"]
    assert verdicts("Scenarios requires 60 MW of grid capacity in "
                    "Scotland in 2030. Scotland grid capacity is "
                    "capped at 40 MW in 2030.") == \
        ["potential_violation"]
