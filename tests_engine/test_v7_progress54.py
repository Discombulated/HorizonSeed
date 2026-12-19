"""Progress 54 v7 regressions: fresh-paraphrase defects found by the
v6 adversarial self-review (229 probes). Synthetic only, no P37.
Local tests, not CI (ENG-020 open)."""
import hashlib

import pytest

from horizonseed_engine.evidence_bridge import (
    extract_claims_v2, generate_hypotheses_v2, run_bridge,
    verify_hypothesis_v2)
from horizonseed_engine.formal import (
    LinearConstraint, SourceRegistry, smt_solve)

CAP = "Grid capacity is capped at 40 MW in Scotland in 2030."
DEM = "Interconnectors require 60 MW of grid capacity in Scotland in 2030."


def out(text):
    return run_bridge("s", text)


def assert_blocked(demand):
    o = out(demand + " " + CAP)
    assert o["kernel"]["summary"]["violated"] == 0
    assert not [p for p in o["proof_objects"]
                if p["verdict"] == "proven_violated"]


@pytest.mark.parametrize("phrase", [
    "less than", "fewer than", "under", "below", "beneath",
    "at or below", "within", "south of", "not above",
    "never more than", "no more than a total of", "up to a total of",
    "at most some", "a maximum total of", "some", "in the region of",
])
def test_upper_or_approximate_bound_demand_blocked(phrase):
    assert_blocked(f"Interconnectors require {phrase} 60 MW of grid "
                   "capacity in Scotland in 2030.")


@pytest.mark.parametrize("demand", [
    "Interconnectors require between 30 and 70 MW of grid capacity in Scotland in 2030.",
    "Interconnectors require 70-60 MW of grid capacity in Scotland in 2030.",
    "Officials indicate interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "Data show interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "Ministers insist interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "The operator told reporters interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors apparently require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors are thought to require 60 MW of grid capacity in Scotland in 2030.",
    "Per the operator, interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "Do interconnectors require 60 MW of grid capacity in Scotland in 2030?",
    "Suppose interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "In a high-demand scenario, interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "The requirement that interconnectors require 60 MW of grid capacity in Scotland in 2030 was axed.",
    "The mandate that interconnectors require 60 MW of grid capacity in Scotland in 2030 has expired.",
    "There is no need for interconnectors to require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors need not require 60 MW of grid capacity in Scotland in 2030.",
    "No interconnectors require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors do not, under any circumstances whatsoever in the current plan, require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors ought to require 60 MW of grid capacity in Scotland in 2030.",
    "The operator wants to require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors are going to require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors perhaps require 60 MW of grid capacity in Scotland in 2030.",
    "Interconnectors in all likelihood require 60 MW of grid capacity in Scotland in 2030.",
])
def test_fresh_paraphrase_demand_blocked(demand):
    assert_blocked(demand)


def test_lower_bound_capacity_blocked_and_true_conflict_proven():
    cap = "Grid capacity is capped at in excess of 40 MW in Scotland in 2030."
    o = out(DEM + " " + cap)
    assert o["kernel"]["summary"]["violated"] == 0
    o = out(DEM + " " + CAP)
    assert o["kernel"]["summary"]["violated"] >= 1
    assert o["verdict_surface"]["scored"] == "proof_objects"


@pytest.mark.parametrize("text", [
    "The levy may cause housing shortages in Scotland.",
    "Officials indicate the levy causes housing shortages in Scotland.",
    "The levy apparently causes housing shortages in Scotland.",
    "Does the levy cause housing shortages in Scotland?",
    "It is false that the levy causes housing shortages in Scotland.",
    "Suppose the levy causes housing shortages in Scotland.",
])
def test_relation_gates_fresh_paraphrases(text):
    assert out(text)["graph"]["edge_kinds"].get("causes", 0) == 0


def _pair():
    claims, _ = extract_claims_v2(
        "d", "We will expand harbour dredging capacity for fishing "
             "fleets. Harbour dredging capacity is limited by quay "
             "space for fishing fleets.")
    hyps, _ = generate_hypotheses_v2(claims)
    return claims, hyps[0]


EXTRA = "Harbour dredging capacity constraints bind Scottish ports."


def _verdict(claims, hyp, source_text, quote=EXTRA, locator="page 1"):
    reg = SourceRegistry()
    h = reg.register("s1", source_text)
    ev = {"evidence_id": "e", "source_id": "s1", "quote": quote,
          "locator": locator, "source_hash": h,
          "quote_hash": hashlib.sha256(quote.encode()).hexdigest()}
    return verify_hypothesis_v2(
        hyp, {c.claim_id: c for c in claims},
        independent_evidence=[ev], source_registry=reg)


@pytest.mark.parametrize("source", [
    "We will extend harbour dredging capability for fishing fleets. "
    "Harbour dredging capability is constrained by quay space for "
    "fishing fleets. " + EXTRA,
    "We will expand harbour dredging. Harbour dredging capacity is "
    "limited. " + EXTRA,
    "We will expand harb\u200bour dredg\u200bing capa\u200bcity for "
    "fish\u200bing fleets. Harbour dredging capacity is limited by "
    "quay space for fishing fleets. " + EXTRA,
    "We will expand hàrbour drèdging càpacity for fishing fleets. "
    "Harbour dredging capacity is limited by quay space for fishing "
    "fleets. " + EXTRA,
])
def test_registry_disguised_duplicate_cannot_survive(source):
    claims, hyp = _pair()
    res = _verdict(claims, hyp, source)
    assert res["verdict"] != "survives_with_independent_evidence"


def test_registry_bare_pair_phrase_cannot_survive():
    claims, hyp = _pair()
    q = "Harbour dredging capacity"
    res = _verdict(claims, hyp, q, quote=q)
    assert res["verdict"] != "survives_with_independent_evidence"


def test_registry_legitimate_source_still_survives():
    claims, hyp = _pair()
    res = _verdict(claims, hyp, "Intro.\f" + EXTRA, locator="page 2")
    if not res["challenges"]:
        assert res["verdict"] == "survives_with_independent_evidence"


def test_smt_input_contract():
    with pytest.raises(ValueError):
        smt_solve([LinearConstraint({"x": 1}, 5)], "xy")
    with pytest.raises(ValueError):
        smt_solve([LinearConstraint({"x": "1/0"}, 5)], ["x"])
    with pytest.raises(ValueError):
        smt_solve([LinearConstraint({"x": 1}, 5, label="dup"),
                   LinearConstraint({"x": 1}, 6, label="dup")], ["x"])
