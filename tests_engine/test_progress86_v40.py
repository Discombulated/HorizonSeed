"""Progress 86 / v40: programme/project identity, MW range."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge


def verdicts(t):
    return [p["verdict"] for p in run_bridge("d", t)["proof_objects"]]


def test_programme_project_restatement():
    t = ("The hospital programme requires 60 MW of grid "
         "capacity in Scotland in 2030. The hospital project "
         "requires 30 MW of grid capacity in Scotland in 2030. "
         "Scotland grid capacity is capped at 40 MW in 2030.")
    assert "proven_violated" not in verdicts(t)


def test_mw_range_demand_potential():
    t = ("Alpha requires 60 MW of grid capacity in Scotland "
         "from 2030 to 2032. Scotland grid capacity is capped "
         "at 40 MW in 2031.")
    assert verdicts(t) == ["potential_violation"]
