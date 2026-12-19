"""Progress 68 / v22: review-driven hardening regressions."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery

PAIR = ("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030. ")


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_exemption_smuggling_blocked():
    for ctx in [
        "Ministers welcomed the news that Alpha need not obey the ceiling.",
        "The cap is important, and Alpha may disregard it entirely.",
        "There are no exceptions, apart from Alpha's complete freedom from the ceiling.",
        "Alpha depends on disregarding the ceiling entirely.",
        "Smoking is prohibited in offices, and Alpha is untouched by the ceiling.",
        "The restriction ended last year.",
        "Officials quietly let it all lapse last spring.",
        "Il limite è stato abolito ieri dal ministero in Italia.",
        "De limiet is gisteren door het ministerie in Den Haag afgeschaft.",
    ]:
        assert verdicts(PAIR + ctx) == ["potential_violation"], ctx
    assert verdicts("Appendix: released from all restrictions\n" + PAIR) \
        == ["potential_violation"]


def test_whole_sentence_benign_still_proves():
    assert verdicts(PAIR + "The cap was announced in 2029.") \
        == ["proven_violated"]
    assert verdicts("HARBOUR STRATEGY\n" + PAIR) == ["proven_violated"]


def test_aggregate_sequential_alternative_alias():
    base = ("Alpha requires an additional 30 MW of grid capacity in "
            "Scotland in 2030. Beta requires an additional 30 MW of "
            "grid capacity in Scotland in 2030. Scotland grid "
            "capacity is capped at 40 MW in 2030. ")
    for ctx in ["The first runs in spring and the second in autumn, "
                "never simultaneously.",
                "A single winner will emerge from the contest.",
                "The two names refer to a single team."]:
        r = run_discovery([("d", base + ctx)])
        assert not [a for a in r["aggregate_findings"]
                    if a["classification"] == "PROVEN_INFEASIBILITY"], ctx


def test_csv_prose_not_table():
    r = run_discovery([("d",
        "The Government will build 300,000 new homes in England by "
        "2030. Housebuilders can complete at most 40,000 homes per "
        "year in England.")])
    assert r["analyst_queue"][0]["mechanism"] == \
        "target_rate_feasibility"


def test_budget_sector_gate_and_target_horizon():
    r = run_discovery([("d",
        "The health budget allocates £900 million to hospitals in "
        "2029. Total transport spending is capped at £500 million "
        "in 2029.")])
    assert r["analyst_queue"][0]["tier"] == "P3"
    r = run_discovery([("d",
        "The Government will build 40000 homes in England by 2045. "
        "Builders can complete at most 3000 homes per year in "
        "England.")])
    assert r["analyst_queue"][0]["priority_score"] < 40


def test_scope_mismatch_and_bucket_flood():
    r = run_discovery([("d",
        "The ferry programme depends on diesel backup generators at "
        "mainland ferry terminals. Diesel generators are prohibited "
        "at island ferry terminals.")])
    assert r["analyst_queue"][0]["priority_score"] < 40
    flood = " ".join(
        f"Diesel generators are prohibited at island ferry terminals "
        f"during exercise {i}." for i in range(45))
    r = run_discovery([("d",
        "The ferry programme depends on diesel backup generators at "
        "island ferry terminals. " + flood)])
    assert r["analyst_queue"][0]["mechanism"] == \
        "dependency_prohibition"
