"""Progress 99 / v53: after-head modifier blocks canonical."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.discovery import run_discovery


def verdicts(t):
    r = run_discovery([("d", t)])
    return [p["verdict"] for p in r["proof_objects"]]


def test_after_head_storage_cap():
    t = ("Alpha requires 60 MW of grid capacity in Scotland "
         "in 2030. Scotland grid capacity storage is capped "
         "at 40 MW in 2030.")
    assert "proven_violated" not in verdicts(t)


def test_after_head_banana_no_more_than():
    t = ("Alpha requires 60 MW of grid capacity in Scotland "
         "in 2030. Grid capacity banana split is no more "
         "than 40 MW in Scotland in 2030.")
    assert "proven_violated" not in verdicts(t)
