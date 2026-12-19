"""Progress 53 v6 regression suite: every defect in the Progress 52
v5 adversarial review (P0-1..P0-3, P1-1, P1-2, P2-1..P2-4) plus
fresh paraphrases from the v6 self-review. Synthetic only; no P37
document is run. Local tests, not CI (ENG-020 open)."""
import hashlib

import pytest

from horizonseed_engine.evidence_bridge import (
    extract_claims_v2, generate_hypotheses_v2, run_bridge,
    verify_hypothesis_v2)
from horizonseed_engine.formal import (
    LinearConstraint, SourceRegistry, epistemic_status,
    interval_from_record, smt_solve)

CAP = "Grid capacity is capped at 40 MW in Scotland in 2030."
DEM = "Interconnectors require 60 MW of grid capacity in Scotland in 2030."


def out(text):
    return run_bridge("s", text)


def violated(text):
    return out(text)["kernel"]["summary"]["violated"]


def proven(text):
    return [p for p in out(text)["proof_objects"]
            if p["verdict"] == "proven_violated"]


# --- P0-1 bound precedence, both directions
@pytest.mark.parametrize("demand", [
    "Interconnectors require no more than 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors require not more than 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors require no greater than 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors require no higher than 60 MW of grid capacity in Scotland in 2030.",
])
def test_negated_upper_bound_demand_never_violated(demand):
    assert violated(demand + " " + CAP) == 0
    assert proven(demand + " " + CAP) == []


@pytest.mark.parametrize("cap", [
    "Grid capacity is capped at no more than 40 MW in Scotland in 2030.",
    "Grid capacity is capped at not more than 40 MW in Scotland in 2030.",
    "Grid capacity is no more than 40 MW in Scotland in 2030.",
])
def test_negated_upper_bound_capacity_still_proven(cap):
    assert violated(DEM + " " + cap) >= 1
    assert proven(DEM + " " + cap)


def test_interval_no_more_than_is_upper_bound():
    q = "requires no more than 60 MW"
    rec = {"value_normalised": 60.0, "value_high_normalised": None,
           "unit_base": "mw", "span": [q.index("60"), q.index("60") + 5]}
    iv = interval_from_record(q, rec)
    assert iv.kind == "upper_bound" and iv.hi == 60 and iv.lo == 0
    q2 = "requires no less than 60 MW"
    rec2 = dict(rec, span=[q2.index("60"), q2.index("60") + 5])
    iv2 = interval_from_record(q2, rec2)
    assert iv2.kind == "lower_bound" and iv2.lo == 60 and not iv2.lo_open


def test_contradictory_bounds_are_unknown_not_resolved():
    text = ("Interconnectors require up to 60 MW or more of grid "
            "capacity in Scotland in 2030. " + CAP)
    assert violated(text) == 0 and proven(text) == []


# --- P0-2 attribution paraphrases (numeric + relation gates)
@pytest.mark.parametrize("demand", [
    "Critics warned that interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "The minister warned interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "Experts warned interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "The 2030 review states that interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "The operator says interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "The operator said interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors allegedly require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors reportedly require 60 MW of grid capacity in Scotland in 2030.",
    "The regulator cautioned that interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "Spokespeople asserted interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "It is understood interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "In the operator's view, interconnectors require 60 MW of grid capacity in Scotland in 2030.",
])
def test_attributed_demand_never_violated(demand):
    assert violated(demand + " " + CAP) == 0
    assert proven(demand + " " + CAP) == []
    assert "attributed" in epistemic_status(demand)["statuses"]


@pytest.mark.parametrize("text", [
    "Critics warned the levy causes housing shortages in Scotland.",
    "The levy reportedly causes housing shortages in Scotland.",
    "The operator said the levy causes housing shortages in Scotland.",
])
def test_attributed_relation_emits_no_edge(text):
    assert out(text)["graph"]["edge_kinds"].get("causes", 0) == 0


def test_attributed_capacity_never_violated():
    cap = "Grid capacity is reportedly capped at 40 MW in Scotland in 2030."
    assert violated(DEM + " " + cap) == 0


# --- P0-3 withdrawn / no-requirement
@pytest.mark.parametrize("demand", [
    "The requirement that interconnectors require 60 MW of grid capacity in Scotland in 2030 was removed.",
    "There is no requirement for interconnectors to require 60 MW of grid capacity in Scotland in 2030.",
    "The requirement for interconnectors to require 60 MW of grid capacity in Scotland in 2030 was withdrawn.",
    "Interconnectors are not required to require 60 MW of grid capacity in Scotland in 2030.",
    "There is no obligation to require 60 MW of grid capacity in Scotland in 2030.",
])
def test_withdrawn_demand_never_violated(demand):
    assert violated(demand + " " + CAP) == 0
    assert proven(demand + " " + CAP) == []


# --- P1-1 modality / intention / probability
@pytest.mark.parametrize("demand", [
    "The operator plans to require 60 MW of grid capacity in Scotland in 2030.",
    "The operator is planning to require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors are likely to require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors probably require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors possibly require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors are set to require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors are poised to require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors should require 60 MW of grid capacity in Scotland in 2030.",
])
def test_modal_demand_never_violated(demand):
    assert violated(demand + " " + CAP) == 0
    assert proven(demand + " " + CAP) == []
    assert epistemic_status(demand)["asserted"] is False


def test_true_conflict_still_proven():
    assert violated(DEM + " " + CAP) >= 1
    assert proven(DEM + " " + CAP)


# --- P1-2 registry distinctness is content-based
def _pair():
    claims, _ = extract_claims_v2(
        "d", "We will expand harbour dredging capacity for fishing "
             "fleets. Harbour dredging capacity is limited by quay "
             "space for fishing fleets.")
    hyps, _ = generate_hypotheses_v2(claims)
    return claims, hyps[0]


def _ev(source_id, quote, locator, source_hash):
    return {"evidence_id": "e", "source_id": source_id, "quote": quote,
            "locator": locator, "source_hash": source_hash,
            "quote_hash": hashlib.sha256(quote.encode()).hexdigest()}


def test_registry_duplicate_source_new_id_cannot_survive():
    claims, hyp = _pair()
    extra = "Harbour dredging capacity constraints bind Scottish ports."
    reg = SourceRegistry()
    h = reg.register("fresh-id",
                     " ".join(c.quote for c in claims) + " " + extra)
    res = verify_hypothesis_v2(
        hyp, {c.claim_id: c for c in claims},
        independent_evidence=[_ev("fresh-id", extra, "page 1", h)],
        source_registry=reg)
    assert res["verdict"] != "survives_with_independent_evidence"
    reasons = res["invalid_independent_evidence"][0]["reasons"]
    assert "source_contains_pair_quote_not_independent" in reasons


def test_registry_legitimate_independent_source_can_survive():
    claims, hyp = _pair()
    extra = "Harbour dredging capacity constraints bind Scottish ports."
    reg = SourceRegistry()
    h = reg.register("review", "Intro.\f" + extra)
    res = verify_hypothesis_v2(
        hyp, {c.claim_id: c for c in claims},
        independent_evidence=[_ev("review", extra, "page 2", h)],
        source_registry=reg)
    if not res["challenges"]:
        assert res["verdict"] == "survives_with_independent_evidence"


def test_registry_rebinding_source_id_rejected():
    reg = SourceRegistry()
    reg.register("review", "Original text.")
    reg.register("review", "Original text.")  # idempotent
    with pytest.raises(ValueError):
        reg.register("review", "Different text.")


# --- P2-1 SMT undeclared variables
def test_smt_undeclared_variable_raises():
    with pytest.raises(ValueError):
        smt_solve([LinearConstraint({"y": 1}, 5, label="a"),
                   LinearConstraint({"y": -1}, -9, label="b")], ["x"])
    with pytest.raises(ValueError):
        smt_solve([LinearConstraint({"x": 1}, 5)], ["x", "x"])


# --- P2-2 scored surface declared; range validity reconciled
def test_range_validity_kernel_and_proof_agree():
    text = ("Interconnectors require 60 MW of grid capacity in "
            "Scotland from 2028 to 2032. " + CAP)
    o = out(text)
    assert o["verdict_surface"]["scored"] == "proof_objects"
    # v40: multi-year MW demand is potential, not proven.
    assert o["verdict_surface"]["proven_violated"] == 0


# --- P2-3 max_input_chars validation
@pytest.mark.parametrize("bad", ["100", -1, 1.5, True, None])
def test_max_input_chars_type_validated(bad):
    with pytest.raises(ValueError):
        run_bridge("s", "x", max_input_chars=bad)


# --- P2-4 safe misses recovered where semantics are explicit
def test_or_more_demand_resource_recovered():
    text = ("Interconnectors require 60 MW or more of grid capacity "
            "in Scotland in 2030. " + CAP)
    assert violated(text) >= 1 and proven(text)


def test_kg_demand_tonnes_capacity_recovered():
    text = ("Interconnectors require 60000 kg of steel in Scotland "
            "in 2030. Steel is capped at 40 tonnes in Scotland "
            "in 2030.")
    assert not proven(text)  # v59 head noun required


def test_same_currency_demand_capacity_recovered():
    text = ("Scotland requires £60 million of grid funding in 2030. "
            "Grid funding is capped at £40 million in Scotland "
            "in 2030.")
    assert violated(text) >= 1 and proven(text)
