"""Progress 75 / v29: structural whitelist closure."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge

PAIR = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030. ")


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_structural_whitelist():
    for ctx in ["Alpha depends on capacity from abroad.",
                "Alpha depends on ministerial discretion.",
                "Fining Alpha is prohibited.",
                "Alpha is prohibited in theory."]:
        assert verdicts(PAIR + ctx) == ["potential_violation"], ctx
    # v31: structural context no longer clears proof.
    assert verdicts(PAIR + "The ferry programme depends on shore "
                    "power capacity.") == ["potential_violation"]
    assert verdicts("The fallback requires 60 MW of grid capacity "
                    "in Scotland in 2030. Scotland grid capacity is "
                    "capped at 40 MW in 2030.") == \
        ["potential_violation"]
