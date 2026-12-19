"""Progress 87 / v41: heading/coverage cross-doc, aggregate period."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.discovery import run_discovery

AGG = ("Alpha requires an additional 30 MW of grid capacity in "
       "Scotland in 2030. Beta requires an additional 30 MW of "
       "grid capacity in Scotland in 2030. Grid capacity is "
       "capped at 50 MW in Scotland in 2030.")


def test_heading_cap_blocks_aggregate():
    t = "# Grid capacity is capped at 90 MW in Scotland in 2030.\n\n" + AGG
    r = run_discovery([("d", t)])
    assert not [a for a in r["aggregate_findings"]
                if a["classification"] == "PROVEN_INFEASIBILITY"]


def test_heading_cross_doc_pair():
    r = run_discovery([
        ("d1", "Alpha requires 80 MW of grid capacity in "
               "Scotland in 2030. Grid capacity is capped at "
               "50 MW in Scotland in 2030."),
        ("d2", "# Grid capacity is capped at 90 MW in "
               "Scotland in 2030.")])
    assert "proven_violated" not in \
        [p["verdict"] for p in r["proof_objects"]]


def test_aggregate_mw_range_conditional():
    t = ("Alpha requires an additional 30 MW of grid capacity "
         "in Scotland from 2030 to 2032. Beta requires an "
         "additional 30 MW of grid capacity in Scotland from "
         "2030 to 2032. Grid capacity is capped at 50 MW in "
         "Scotland from 2030 to 2032.")
    r = run_discovery([("d", t)])
    assert not [a for a in r["aggregate_findings"]
                if a["classification"] == "PROVEN_INFEASIBILITY"]
