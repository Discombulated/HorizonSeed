"""Progress 83 / v37: range restatement ambiguity, quoted passage."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge


def verdicts(t):
    return [p["verdict"] for p in run_bridge("d", t)["proof_objects"]]


def test_range_restatement_ambiguous():
    t = ("Alpha requires 150 MW of grid capacity in Scotland in "
         "2030. Alpha requires 10 MW of grid capacity in Scotland "
         "from 2029 to 2031. Grid capacity is capped at 100 MW "
         "in Scotland in 2030.")
    assert "proven_violated" not in verdicts(t)


def test_quoted_passage_not_asserted():
    t = ('"Alpha requires 150 MW of grid capacity in Scotland '
         'in 2030. Grid capacity is capped at 100 MW in Scotland '
         'in 2030."')
    assert verdicts(t) == ["potential_violation"]
