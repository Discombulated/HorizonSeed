"""Piece B: NDS real-doc defect fixes, precedent, quantitative suite.

NDS is a development corpus (eval_realdoc/PROTOCOL.md); these tests pin
the defect classes, they do not estimate generalisation. No model calls.
"""
import json
import os

import pytest

from horizonseed_engine import analyse
from horizonseed_engine.claims import classify, scope_tension
from horizonseed_engine.extraction import extract_offline
from horizonseed_engine.feasibility import (
    budget_share, convert_rate, critical_path, cumulative_shortfall,
    required_ramp, sensitivity_ceiling, stockpile_endurance,
    workforce_pipeline)
from horizonseed_engine.precedent import (
    CASES, search_precedents, validate_cases)

BASE = os.path.join(os.path.dirname(__file__), "..")


# --- classification defects found on labelled NDS claims ------------------
@pytest.mark.parametrize("quote,expected", [
    # hypothetical conditional + fallback is a commitment, not constraint
    ("But if our partners cannot do their part, then we will be "
     "prepared to act decisively on our own.", "commitment"),
    # 'targets' as a noun (strike targets) is not a goal
    ("Missile forces are capable of striking targets in the region.",
     "context"),
    ("We will bolster cyber defenses for military and civilian targets.",
     "commitment"),
    ("The target is production capacity of 100 units per year.", "target"),
    # stative third-party forecasts are assumptions
    ("Russia will remain a persistent threat to eastern members.",
     "assumption"),
    ("Allied contributions will be vital to deterring the adversary.",
     "assumption"),
    ("This effort will require nothing short of a national mobilisation.",
     "assumption"),
    # action arrangements stay commitments
    ("Allies will take the lead with critical but limited support.",
     "commitment"),
    # 'will' as a noun
    ("South Korea also has the will to do so.", "context"),
    # historical subsidising is context, not an instrument
    ("For too long, allies have been content to let us subsidize "
     "their defense.", "context"),
    ("This is the right thing after decades of the United States "
     "subsidizing their defense.", "context"),
    # 'building on' / 'nation building' are not instruments
    ("No longer will we be distracted by nation building.", "commitment"),
    # domestic industrial dependency is a constraint
    ("Our fighting force depends on the industrial base to produce "
     "critical munitions.", "constraint"),
])
def test_nds_classification_defects(quote, expected):
    assert classify(quote) == expected


def test_scope_tension_requires_limiting_expansive_and_domain():
    limiting = ("Allies elsewhere will take primary responsibility with "
                "critical but more limited support.")
    expansive = ("Together we will field forces in every key region, "
                 "even under simultaneous aggression.")
    assert scope_tension(limiting, expansive)
    assert not scope_tension(limiting, limiting)
    # no alliance/regional domain -> no scope link
    assert not scope_tension(
        "The clinic offers limited support to patients.",
        "The clinic will expand to every region simultaneously.")


def test_heading_tail_cut_from_extraction():
    text = ("We will defend the homeland and our interests abroad.  "
            "\u25ba   Secure Key Terrain in the Hemisphere. "
            "We will deter adversaries through strength and resolve.")
    out = extract_offline(text)
    assert out and all("\u25ba" not in q for q in out)
    assert any(q.startswith("We will defend") for q in out)


def test_nds_no_duplicate_or_contained_claims():
    r = analyse([os.path.join(BASE, "data", "nds_canonical_text.txt")],
                max_findings=50)
    claims = r["claims"]
    for i, a in enumerate(claims):
        for b in claims[i + 1:]:
            overlap = max(0, min(a["end"], b["end"])
                          - max(a["start"], b["start"]))
            smaller = min(a["end"] - a["start"], b["end"] - b["start"])
            assert overlap < 0.7 * smaller, (a["quote"], b["quote"])


def test_nds_findings_carry_labelled_precedents():
    r = analyse([os.path.join(BASE, "data", "nds_canonical_text.txt")],
                max_findings=50)
    for f in r["findings"]:
        for p in f["precedents"]:
            assert p["provenance"] in ("historical_sourced",
                                       "synthetic_illustrative")
            if p["provenance"] == "synthetic_illustrative":
                assert "NOT evidence" in p["use"]


def test_labelled_dataset_integrity():
    path = os.path.join(BASE, "eval_realdoc", "nds_claim_labels.jsonl")
    labels = [json.loads(l) for l in open(path)]
    assert len(labels) == 172
    assert all(l["corpus_role"] == "development" for l in labels)
    pairs = [json.loads(l) for l in
             open(os.path.join(BASE, "eval_realdoc",
                               "nds_pair_labels.jsonl"))]
    assert sum(p["label"] == "tension" for p in pairs) == 4


# --- precedent -------------------------------------------------------------
def test_precedent_cases_validate_and_label_provenance():
    assert validate_cases()
    hist = [c for c in CASES if c["provenance"] == "historical_sourced"]
    synth = [c for c in CASES if c["provenance"] == "synthetic_illustrative"]
    assert len(hist) >= 3 and len(synth) >= 4
    assert all(c["source"]["url"].startswith("https://") for c in hist)
    assert all(c["source"] is None for c in synth)


def test_precedent_validation_rejects_unlabelled_synthetic():
    bad = [dict(CASES[-1], outcome="It failed within two years.")]
    with pytest.raises(ValueError):
        validate_cases(bad)
    bad2 = [dict(CASES[0], source=None)]
    with pytest.raises(ValueError):
        validate_cases(bad2)


def test_precedent_search_ranks_and_labels_use():
    out = search_precedents(["scope_vs_breadth"],
                            "allies regions simultaneous limited support")
    assert out and out[0]["id"] == "S-SIMULTANEITY"
    assert "NOT evidence" in out[0]["use"]
    hist_only = search_precedents(["dependency"], "production munitions",
                                  include_synthetic=False)
    assert hist_only and all(
        p["provenance"] == "historical_sourced" for p in hist_only)


# --- quantitative feasibility ---------------------------------------------
def test_required_ramp_states():
    r = required_ramp(14_000, 100_000, 12, max_growth_rate=0.05)
    assert r["state"] == "impossible" and r["cagr"] > 0.17
    assert required_ramp(100, 110, 2)["state"] == "unsupported"
    assert required_ramp(None, 110, 2)["missing"] == ["current"]
    assert required_ramp(0, 100, 4)["state"] == "unsupported"
    with pytest.raises(ValueError):
        required_ramp(1, 2, 0)


def test_cumulative_shortfall_and_stockpile():
    r = cumulative_shortfall([10, 10, 10], [10, 4, 10])
    assert r["state"] == "impossible" and r["total_shortfall"] == 6
    assert cumulative_shortfall([5], [5])["state"] == \
        "feasible_on_stated_inputs"
    assert stockpile_endurance(100, 10, 0)["periods"] == 10
    assert stockpile_endurance(100, 10, 10)["periods"] is None
    assert stockpile_endurance(None, 10)["state"] == "unsupported"


def test_workforce_pipeline_lag_and_attrition():
    r = workforce_pipeline(100, 200, 3, intake_per_period=50,
                           attrition_rate=0.1, training_lag_periods=2)
    assert r["state"] == "impossible" and r["final"] == pytest.approx(122.9)
    ok = workforce_pipeline(100, 120, 3, intake_per_period=50,
                            attrition_rate=0.0, training_lag_periods=0)
    assert ok["state"] == "feasible_on_stated_inputs"
    with pytest.raises(ValueError):
        workforce_pipeline(1, 2, 3, intake_per_period=1, attrition_rate=2)


def test_budget_share_and_sensitivity():
    assert budget_share({"a": 60, "b": 50}, 100)["state"] == "impossible"
    assert budget_share({"a": 95}, 100)["state"] == "improbable"
    assert budget_share({"a": 10}, 100)["shares"]["a"] == pytest.approx(0.1)
    r = sensitivity_ceiling({"parts": (40, 70), "assembly": (90, 100)},
                            target=100, yield_rate=1.0)
    assert r["state"] == "impossible"
    assert sensitivity_ceiling({"parts": (40, 70)}, 50, yield_rate=1.0)["state"] == \
        "improbable"
    assert sensitivity_ceiling({"parts": (40, 70)}, 40, yield_rate=1.0)["state"] == \
        "feasible_on_stated_inputs"


def test_critical_path_and_cycle():
    tasks = {"design": (6, []), "build": (12, ["design"]),
             "trials": (6, ["build"]), "docs": (2, [])}
    r = critical_path(tasks, deadline=18)
    assert r["state"] == "impossible" and r["slack"] == -6
    assert r["critical_path"] == ["design", "build", "trials"]
    assert critical_path(tasks)["state"] == "unsupported"
    with pytest.raises(ValueError):
        critical_path({"a": (1, ["b"]), "b": (1, ["a"])})


def test_convert_rate_units():
    r = convert_rate(100_000, "per_month", "per_year")
    assert r["converted"] == pytest.approx(1_200_000, rel=1e-9)
    with pytest.raises(ValueError):
        convert_rate(1, "per_fortnight", "per_year")
