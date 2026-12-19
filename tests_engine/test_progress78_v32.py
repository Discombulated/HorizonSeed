"""Progress 78 / v32: positive subject closure."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_subject_closure():
    cap = "Scotland grid capacity is capped at 40 MW in 2030."
    for subj in ["Template", "Alternatives", "Examples",
                 "Counterexample", "Operator", "Northport"]:
        v = verdicts(f"{subj} requires 60 MW of grid capacity in "
                     f"Scotland in 2030. {cap}")
        expected = ["proven_violated"] if subj == "Northport" \
            else ["potential_violation"]
        assert v == expected, subj
