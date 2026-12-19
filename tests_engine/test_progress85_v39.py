"""Progress 85 / v39: single-quote framing, defence normalisation."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery


def test_single_quoted_passage():
    t = ("'Alpha requires 60 MW of grid capacity in Scotland "
         "in 2030. Grid capacity is capped at 40 MW in Scotland "
         "in 2030.'")
    assert [p["verdict"] for p in
            run_bridge("d", t)["proof_objects"]] == \
        ["potential_violation"]


def test_cross_doc_defence_defense():
    r = run_discovery([
        ("d1", "The defence programme requires 60 MW of grid "
               "capacity in Scotland in 2030. Grid capacity is "
               "capped at 40 MW in Scotland in 2030."),
        ("d2", "The defense programme requires 30 MW of grid "
               "capacity in Scotland in 2030.")])
    assert "proven_violated" not in \
        [p["verdict"] for p in r["proof_objects"]]
