"""Progress 90 / v44: verifier context alignment."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.discovery import run_discovery


def test_benign_context_verifies():
    t = ("Alpha requires 80 MW of grid capacity in Scotland "
         "in 2028. Scotland grid capacity is capped at 50 MW "
         "in 2028. Scotland has many islands.")
    r = run_discovery([("d", t)])
    assert [p["verdict"] for p in r["proof_objects"]] == \
        ["proven_violated"]
    assert r["proof_verification"][0]["valid"] is True
