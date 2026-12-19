"""Progress 93 / v47: GWh/kWh parsing."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge


def test_gwh_equality_abstains():
    t = ("Alpha requires 60000 MWh of grid storage in Scotland "
         "in 2030. Scotland grid storage is capped at 60 GWh "
         "in 2030.")
    r = run_bridge("d", t)
    assert [p["verdict"] for p in r["proof_objects"]] == \
        ["abstained"]
