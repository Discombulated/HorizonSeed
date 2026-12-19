"""Progress 97 / v51: resource phrase never truncated."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.discovery import run_discovery


def test_island_output_cap_no_proof():
    t = ("Alpha requires 100 tonnes of steel production output "
         "in Scotland in 2030. Island steel production output "
         "is capped at 60 tonnes in Scotland in 2030.")
    r = run_discovery([("d", t)])
    assert "proven_violated" not in \
        [p["verdict"] for p in r["proof_objects"]]
