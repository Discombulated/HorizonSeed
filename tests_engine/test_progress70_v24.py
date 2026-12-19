"""Progress 70 / v24: unparsed-context clearance inversion."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery

PAIR = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030. ")


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_foreign_and_framing_defeaters():
    for ctx in ["Foi revogado.", "Het is afgeschaft.",
                "Został uchylony.", "Det har upphävts.",
                "De grens is door de regering afgeschaft en geldt "
                "niet meer voor dit project.", "Theirs is uncapped."]:
        assert verdicts(PAIR + ctx) == ["potential_violation"], ctx
    for pre in ["A rumour alleged the following. ",
                "Fact-checkers debunked the following. ",
                "The following is a hoax. ",
                "Erratum: the following was printed in error. "]:
        assert verdicts(pre + PAIR) == ["potential_violation"], pre
    assert verdicts(PAIR + "The cap was announced in 2029.") == \
        ["proven_violated"]
    assert verdicts("HARBOUR STRATEGY\n" + PAIR) == ["proven_violated"]


def test_aggregate_definite_description_not_additive():
    agg = ("Alpha requires an additional 30 MW of grid capacity in "
           "Scotland in 2030. The same project requires an "
           "additional 30 MW of grid capacity in Scotland in 2030. "
           "Scotland grid capacity is capped at 40 MW in 2030.")
    r = run_discovery([("d", agg)])
    assert not [a for a in r["aggregate_findings"]
                if a["classification"] == "PROVEN_INFEASIBILITY"]


def test_semicolon_splice_and_defeated_queue():
    semi = ("Alpha requires 60 MW of grid capacity in Scotland in "
            "2030; Scotland grid capacity is capped at 40 MW in 2030.")
    r = run_discovery([("d", semi)])
    assert r["analyst_queue"][0]["mechanism"] == \
        "numeric_demand_capacity"
    r = run_discovery([("d", PAIR + "Alpha is exempt from the cap.")])
    assert r["analyst_queue"][0]["tier"] != "P1"
