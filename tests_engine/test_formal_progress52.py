"""Progress 52 formal-methods regression suite.

Every Progress 51 reproduced defect is a permanent test. Synthetic
only; no P37 document is run. Local tests, not CI (ENG-020 open).
"""
import hashlib
import itertools

import pytest

from horizonseed_engine.evidence_bridge import (
    extract_claims_v2, generate_hypotheses_v2, parse_numeric_v2,
    run_bridge, verify_hypothesis_v2)
from horizonseed_engine.formal import (
    DefeasibleConclusion, Interval, LinearConstraint, SourceRegistry,
    Validity, allen_relation, compound_relation_polarity,
    epistemic_status, interval_from_record, prove_numeric_verdict,
    smt_solve, typed_propositions, validity_from_quote)

CAP = "Grid capacity is capped at 40 MW in Scotland in 2030."
DEM = "Interconnectors require 60 MW of grid capacity in Scotland in 2030."


def violated(text):
    return run_bridge("s", text)["kernel"]["summary"]["violated"]


# --- P51 numeric P0-A1: epistemic/bound gates on numeric eligibility
@pytest.mark.parametrize("demand", [
    "Interconnectors do not require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors require up to 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors require at most 60 MW of grid capacity in Scotland in 2030.",
    "Critics claim Scotland requires 60 MW of grid capacity in 2030.",
    "The report concludes Scotland requires 60 MW of grid capacity in 2030.",
    "Ministers believe Scotland requires 60 MW of grid capacity in 2030.",
    "Forecast demand requires 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors may require 60 MW of grid capacity in Scotland in 2030.",
    "We aim to require 60 MW of grid capacity in Scotland in 2030.",
    "If demand surges, interconnectors require 60 MW of grid capacity in Scotland in 2030.",
])
def test_non_asserted_demand_never_violated(demand):
    assert violated(demand + " " + CAP) == 0


@pytest.mark.parametrize("cap", [
    "Grid capacity is not capped at 40 MW in Scotland in 2030.",
    "Grid capacity is no longer capped at 40 MW in Scotland in 2030.",
    "Grid capacity is capped at at least 40 MW in Scotland in 2030.",
    "Grid capacity is capped at more than 40 MW in Scotland in 2030.",
])
def test_non_asserted_or_lower_bound_capacity_never_violated(cap):
    assert violated(DEM + " " + cap) == 0


def test_true_conflict_still_proven_with_proof_object():
    out = run_bridge("s", DEM + " " + CAP)
    assert out["kernel"]["summary"]["violated"] >= 1
    proofs = [p for p in out["proof_objects"]
              if p["verdict"] == "proven_violated"]
    assert proofs and proofs[0]["unresolved_obligations"] == []
    assert all(p["result"] is True for p in proofs[0]["premises"])
    assert len(proofs[0]["evidence_refs"]) == 2


def test_subject_first_capacity_resource_identity():
    # P51 P1: jurisdiction absorbed into resource phrase silently missed
    assert violated(DEM + " Scotland grid capacity is capped at 40 MW "
                    "in Scotland in 2030.") >= 1


# --- P51 temporal P0-A2
def test_review_year_is_not_validity():
    text = ("Scotland, reviewed in 2030, requires 60 MW of grid "
            "capacity. " + CAP)
    assert violated(text) == 0
    assert validity_from_quote(
        "Scotland, reviewed in 2030, requires capacity.").known() is False


def test_deadline_is_not_validity():
    assert validity_from_quote("Deliver capacity by 2030.").known() is False
    assert validity_from_quote(
        "Capacity applies in 2030.").overlaps(Validity(2030, 2030)) is True
    assert validity_from_quote(
        "Capacity applies from 2028 to 2032.").overlaps(
            Validity(2030, 2030)) is True


def test_allen_relations():
    assert allen_relation(Validity(2020, 2022), Validity(2023, 2025)) == "before"
    assert allen_relation(Validity(2020, 2030), Validity(2023, 2025)) == "contains"
    assert allen_relation(Validity(2023, 2025), Validity(2020, 2030)) == "during"
    assert allen_relation(Validity(), Validity(2020, 2030)) == "unknown"
    assert Validity().overlaps(Validity(2020, 2030)) is None


# --- interval semantics
def test_interval_bounds():
    rec = {"value_normalised": 60.0, "value_high_normalised": None,
           "unit_base": "mw", "span": [12, 17]}
    q = "requires up to 60 MW"
    rec["span"] = [q.index("60"), q.index("60") + 5]
    iv = interval_from_record(q, rec)
    assert iv.kind == "upper_bound" and iv.hi == 60 and iv.lo == 0
    assert not iv.definitely_above(Interval(40, 40, unit_base="mw"))
    q2 = "capped at at least 40 MW"
    rec2 = dict(rec, value_normalised=40.0,
                span=[q2.index("40"), q2.index("40") + 5])
    iv2 = interval_from_record(q2, rec2)
    assert iv2.kind == "lower_bound" and iv2.hi == float("inf")
    q3 = "approximately 50 MW"
    rec3 = dict(rec, value_normalised=50.0,
                span=[q3.index("50"), q3.index("50") + 5])
    assert interval_from_record(q3, rec3).known is False


def test_interval_property_monotonicity():
    # raising demand lower bound never turns a proven conflict unproven
    cap = Interval(40, 40, unit_base="mw")
    for lo in range(0, 100, 7):
        iv = Interval(float(lo), float(lo) + 10, unit_base="mw")
        if iv.definitely_above(cap):
            assert Interval(float(lo) + 1, float(lo) + 11,
                            unit_base="mw").definitely_above(cap)


# --- epistemic / defeasible
def test_epistemic_status_distinctions():
    assert epistemic_status("Critics claim X.")["statuses"] == ["attributed"]
    assert "evidential_negation" in epistemic_status(
        "No evidence shows the programme causes rent increases.")["statuses"]
    assert epistemic_status("The cap is 40 MW.")["asserted"] is True


def test_compound_polarity():
    out = compound_relation_polarity(
        "The programme causes not rent increases but housing shortages.")
    assert out[0]["polarity"] == "negated"
    assert out[1]["polarity"] == "positive"
    ev = compound_relation_polarity(
        "No evidence shows the programme causes rent increases.")
    assert ev[0]["polarity"] == "evidential_negation"


def test_defeasible_defeat_preserves_support():
    c = DefeasibleConclusion("C1", "cap binds", support=[{"claim": "x"}])
    c.defeat("exception", "unless emergency", {"claim": "y"})
    assert c.status == "defeated" and c.support and c.defeaters


# --- P51 relation P0-B1
@pytest.mark.parametrize("text", [
    "No evidence shows the programme causes rent increases in Scotland.",
    "The programme causes not rent increases but housing shortages.",
    "The report concludes the levy enables offshore wind deployment.",
    "Ministers believe the levy enables offshore wind deployment.",
    "Homes are provided by the programme to households.",
])
def test_relation_gates(text):
    out = run_bridge("s", text)
    kinds = out["graph"]["edge_kinds"]
    assert kinds.get("causes", 0) == 0
    assert kinds.get("enables", 0) == 0
    assert kinds.get("supports", 0) == 0


def test_compound_polarity_keeps_true_relation():
    out = run_bridge(
        "s", "The levy does not enable offshore wind deployment but "
             "causes housing shortages.")
    assert out["graph"]["edge_kinds"].get("causes") == 1
    assert out["graph"]["edge_kinds"].get("enables", 0) == 0


def test_past_tense_caused():
    out = run_bridge("s", "The levy caused housing shortages in Scotland.")
    assert out["graph"]["edge_kinds"].get("causes") == 1


# --- P51 evidence P0-C
def _pair():
    claims, _ = extract_claims_v2(
        "d", "We will expand harbour dredging capacity for fishing "
             "fleets. Harbour dredging capacity is limited by quay "
             "space for fishing fleets.")
    hyps, _ = generate_hypotheses_v2(claims)
    return claims, hyps[0]


def test_fabricated_typed_evidence_cannot_survive():
    claims, hyp = _pair()
    quote = "Harbour dredging capacity constraints bind Scottish ports."
    ev = {"evidence_id": "x", "source_id": "totally-made-up-source",
          "quote": quote, "locator": "page 1",
          "quote_hash": hashlib.sha256(quote.encode()).hexdigest(),
          "source_hash": "0" * 64}
    # no registry: verification disabled
    res = verify_hypothesis_v2(hyp, {c.claim_id: c for c in claims},
                               independent_evidence=[ev])
    assert res["verdict"] != "survives_with_independent_evidence"
    # registry present but source unregistered / hash wrong / bad locator
    reg = SourceRegistry()
    reg.register("real-source", "Some other text entirely.")
    for bad in (ev, dict(ev, source_id="real-source"),
                dict(ev, source_id="real-source", locator="banana"),
                dict(ev, source_id=123), dict(ev, quote=123)):
        res = verify_hypothesis_v2(hyp, {c.claim_id: c for c in claims},
                                   independent_evidence=[bad],
                                   source_registry=reg)
        assert res["verdict"] != "survives_with_independent_evidence"


def test_registry_verified_evidence_and_near_duplicate():
    claims, hyp = _pair()
    reg = SourceRegistry()
    quote = "Harbour dredging capacity constraints bind Scottish ports."
    h = reg.register("review", "Intro.\f" + quote)
    ev = {"evidence_id": "e1", "source_id": "review", "quote": quote,
          "locator": "page 2", "source_hash": h,
          "quote_hash": hashlib.sha256(quote.encode()).hexdigest()}
    res = verify_hypothesis_v2(hyp, {c.claim_id: c for c in claims},
                               independent_evidence=[ev],
                               source_registry=reg)
    if not res["challenges"]:
        assert res["verdict"] == "survives_with_independent_evidence"
    # quote copied from a pair claim under a new source id: not independent
    pair_quote = claims[0].quote
    h2 = reg.register("copy", pair_quote)
    ev2 = {"evidence_id": "e2", "source_id": "copy", "quote": pair_quote,
           "locator": "page 1", "source_hash": h2,
           "quote_hash": hashlib.sha256(pair_quote.encode()).hexdigest()}
    res = verify_hypothesis_v2(hyp, {c.claim_id: c for c in claims},
                               independent_evidence=[ev2],
                               source_registry=reg)
    assert res["verdict"] != "survives_with_independent_evidence"


# --- P51 suppression P0-D / bounded contract
def test_cap_validation_and_audit_contract():
    claims, _ = extract_claims_v2(
        "d", "We will expand harbour dredging capacity for fleets. "
             "Harbour dredging capacity is limited by quay space.")
    with pytest.raises(ValueError):
        generate_hypotheses_v2(claims, per_claim_cap=-1)
    with pytest.raises(ValueError):
        run_bridge("s", DEM + " " + CAP, max_returned=-5)
    with pytest.raises(ValueError):
        generate_hypotheses_v2(claims, max_suppression_audit=0)


def test_run_bridge_parameters_recorded_and_deterministic():
    a = run_bridge("s", DEM + " " + CAP, per_claim_cap=3)
    b = run_bridge("s", DEM + " " + CAP, per_claim_cap=3)
    assert a["parameters"]["per_claim_cap"] == 3
    assert a["hypotheses"] == b["hypotheses"]
    assert a["proof_objects"] == b["proof_objects"]
    assert a["reproducibility"]["input_sha256"] == \
        hashlib.sha256((DEM + " " + CAP).encode()).hexdigest()


# --- P51 P1 parsing
def test_numeric_parsing_fixes():
    r = parse_numeric_v2("Capacity is two hundred and fifty MW of "
                         "grid capacity.")
    assert r[0]["value"] == 250.0
    r = parse_numeric_v2("Demand is 60 MW per hour of grid capacity.")
    assert r[0]["unit_base"] == "mw_per_hour"
    assert parse_numeric_v2("Demand is 60 MWgrid capacity.") == []
    assert parse_numeric_v2("We will build 1.000.000 homes.") == []


# --- metamorphic: unit conversion preserves verdict
def test_metamorphic_unit_conversion():
    assert violated(DEM + " " + CAP) >= 1
    assert violated(
        "Interconnectors require 0.06 GW of grid capacity in Scotland "
        "in 2030. " + CAP) >= 1
    assert violated(
        "Interconnectors require 30 MW of grid capacity in Scotland "
        "in 2030. " + CAP) == 0


def test_typed_propositions_traceable():
    claims, _ = extract_claims_v2("d", DEM)
    props = typed_propositions(claims[0])
    assert props and props[0].quote_hash == claims[0].quote_hash
    assert props[0].validity.known()
    assert props[0].epistemic["asserted"] is True


# --- SMT synthetic prototype
def test_smt_infeasible_with_minimal_core():
    cons = [
        LinearConstraint({"units": 1}, 100, label="commitment",
                         provenance="synthetic: deliver 100 units"),
        LinearConstraint({"resource": 1}, 50, label="cap",
                         provenance="synthetic: resource capped at 50"),
        LinearConstraint({"resource": -1, "units": "0.75"}, 0,
                         label="per_unit",
                         provenance="synthetic: 0.75 resource per unit"),
        LinearConstraint({"units": -1}, 0, label="nonneg_units"),
        LinearConstraint({"resource": -1}, 0, label="nonneg_resource"),
        LinearConstraint({"units": 1}, 1000, label="loose"),
    ]
    # commitment is equality in the scenario: units>=100 too
    cons.append(LinearConstraint({"units": -1}, -100, label="deliver_100"))
    res = smt_solve(cons, ["units", "resource"])
    assert res["feasible"] is False
    assert res["core_minimal_verified"] is True
    assert "loose" not in res["unsat_core"]
    # weakening the cap restores feasibility
    cons2 = [LinearConstraint(c.coefficients,
                              80 if c.label == "cap" else c.bound,
                              label=c.label) for c in cons]
    assert smt_solve(cons2, ["units", "resource"])["feasible"] is True


def test_smt_feasible_scenario():
    cons = [LinearConstraint({"x": 1}, 10, label="a"),
            LinearConstraint({"x": -1}, -3, label="b")]
    res = smt_solve(cons, ["x"])
    assert res["feasible"] is True and res["unsat_core"] is None
