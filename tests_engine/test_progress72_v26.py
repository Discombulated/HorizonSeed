"""Progress 72 / v26: strict positive context clearance."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery

PAIR = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030. ")


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_unclassified_context_blocks_proven():
    for ctx in ["The narrative is a charade.",
                "Omnia in documento ficta sunt.",
                "Raja on poistettu.",
                "The operator is off the hook.",
                "Library opening hours will extend on Saturdays "
                "during winter."]:
        assert verdicts(PAIR + ctx) == ["potential_violation"], ctx
    # Context-closed pair still proves; positively benign clears.
    assert verdicts(PAIR) == ["proven_violated"]
    assert verdicts(PAIR + "The cap was announced in 2029.") == \
        ["proven_violated"]
    assert verdicts("HARBOUR STRATEGY\n" + PAIR) == ["proven_violated"]


def test_aggregate_consortium_not_additive():
    agg = ("Alpha requires an additional 30 MW of grid capacity in "
           "Scotland in 2030. The consortium requires an additional "
           "30 MW of grid capacity in Scotland in 2030. Scotland "
           "grid capacity is capped at 40 MW in 2030.")
    r = run_discovery([("d", agg)])
    assert not [a for a in r["aggregate_findings"]
                if a["classification"] == "PROVEN_INFEASIBILITY"]
