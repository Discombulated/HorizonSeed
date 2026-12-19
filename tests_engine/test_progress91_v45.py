"""Progress 91 / v45: float equality boundary, exact acre factor."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge


def verdicts(t):
    return [p["verdict"] for p in run_bridge("d", t)["proof_objects"]]


def test_float_equality_abstains():
    assert verdicts(
        "Alpha requires 2.007 GW of grid capacity in Scotland "
        "in 2030. Scotland grid capacity is capped at 2007 MW "
        "in 2030.") == ["abstained"]
    assert verdicts(
        "Alpha requires 9 kg of steel capacity in Scotland in "
        "2030. Scotland steel capacity is capped at 0.009 "
        "tonnes in 2030.") == ["abstained"]


def test_acre_exact_factor():
    assert verdicts(
        "Alpha requires 100 acres of land capacity in Scotland "
        "in 2030. Scotland land capacity is capped at 40.46858 "
        "hectares in 2030.") == ["abstained"]
