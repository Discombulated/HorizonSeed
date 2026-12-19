"""Progress 84 / v38: subject normalisation, heading/quote, xdoc."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery

BASE = ("Alpha requires 60 MW of shore power capacity in "
        "Scotland in 2030. Shore power capacity is capped at "
        "50 MW in Scotland in 2030.")


def verdicts(t):
    return [p["verdict"] for p in run_bridge("d", t)["proof_objects"]]


def test_case_variant_restatement():
    t = ("Alpha requires 60 MW of shore power capacity in "
         "Scotland in 2030. ALPHA requires 40 MW of shore power "
         "capacity in Scotland in 2030. Shore power capacity is "
         "capped at 50 MW in Scotland in 2030.")
    assert "proven_violated" not in verdicts(t)


def test_heading_and_quote():
    assert verdicts("# Shore power capacity is capped at 70 MW "
                    "in Scotland in 2030.\n\n" + BASE) == \
        ["potential_violation"]
    assert verdicts('Energy\n\n"' + BASE + '"') == \
        ["potential_violation"]


def test_cross_doc_demand_revision():
    r = run_discovery([("d1", BASE), ("d2",
        "Alpha requires 40 MW of shore power capacity in "
        "Scotland in 2030.")])
    assert "proven_violated" not in \
        [p["verdict"] for p in r["proof_objects"]]
