"""Progress 69 / v23: pronoun/foreign/framing + queue/table fixes."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery

PAIR = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030. ")


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_pronoun_foreign_framing_defeaters():
    for ctx in ["Officials gave them a pass.",
                "They can go as high as they like.",
                "Officials junked it yesterday.",
                "Ils sont exemptés.", "Sono esenti.",
                "Es wurde aufgehoben."]:
        assert verdicts(PAIR + ctx) == ["potential_violation"], ctx
    for pre in ["Imagine a country where the following holds. ",
                "Officials denied the following claims. ",
                "A leaked early draft said the following. "]:
        assert verdicts(pre + PAIR) == ["potential_violation"], pre


def test_aggregate_pronoun_restatement_and_cross_doc():
    agg = ("Alpha requires an additional 30 MW of grid capacity in "
           "Scotland in 2030. It requires an additional 30 MW of "
           "grid capacity in Scotland in 2030. Scotland grid "
           "capacity is capped at 40 MW in 2030.")
    r = run_discovery([("d", agg)])
    assert not [a for a in r["aggregate_findings"]
                if a["classification"] == "PROVEN_INFEASIBILITY"]
    base = ("Alpha requires an additional 30 MW of grid capacity in "
            "Scotland in 2030. Beta requires an additional 30 MW of "
            "grid capacity in Scotland in 2030. Scotland grid "
            "capacity is capped at 40 MW in 2030.")
    r = run_discovery([("a", base),
                       ("b", "They take turns using the connection.")])
    assert not [a for a in r["aggregate_findings"]
                if a["classification"] == "PROVEN_INFEASIBILITY"]


def test_table_no_cross_row_pairing():
    tbl = ("Region | Demand 2030 (MW) | Capacity 2030 (MW)\n"
           "Scotland | 60 | 90\nWales | 20 | 40\n")
    r = run_discovery([("d", tbl)])
    assert not [i for i in r["analyst_queue"]
                if i["mechanism"] == "table_numeric"]


def test_queue_unknown_jurisdiction_demoted():
    r = run_discovery([("d",
        "Alpha requires 850 MW of grid capacity in Scotland in 2030. "
        "Grid capacity is capped at 600 MW in 2030.")])
    top = r["analyst_queue"][0]
    assert top["tier"] != "P1"
    assert "jurisdiction_unverified" in top["arithmetic"]["demotion_flags"]
