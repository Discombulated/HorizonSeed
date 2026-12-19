"""Progress 53 semantic discovery / structural / adversarial tests.
Synthetic only; no P37 documents, no model calls."""
import copy
import pytest
from horizonseed_engine.discovery import (
    run_discovery, verify_proof_object, evaluate_synthetic)
from horizonseed_engine.evidence_bridge import run_bridge

RAIL = ("rail", "The national railway programme depends on steel imports. "
        "The railway requires an additional 30 MW of grid capacity in Scotland in 2030.")
IND = ("ind", "Imports of steel are prohibited. "
       "Scotland grid capacity is capped at 40 MW in 2030. "
       "The hospital programme requires an additional 25 MW of grid capacity in "
       "Scotland in 2030.")


def pairs(r):
    return {tuple(sorted((c["claim_a"], c["claim_b"])))
            for c in r["candidates"]}


def test_cross_subject_dependency_prohibition_discovered():
    r = run_discovery([RAIL, IND])
    assert ("ind-C0001", "rail-C0001") in pairs(r)
    cand = next(c for c in r["candidates"]
                if "dependency_prohibition_link" in c["reasons"])
    assert cand["classification"] == "STRUCTURAL_TENSION"  # never proven


def test_aggregate_jointly_infeasible_pairwise_feasible():
    r = run_discovery([RAIL, IND])
    agg = r["aggregate_findings"]
    # v35: umbrella programme subjects excluded from additivity.
    assert agg == []
    assert all(p["verdict"] != "proven_violated"
               for p in r["proof_objects"])


def test_three_commitments_jointly_infeasible():
    r = run_discovery([("x",
        "Alpha requires an additional 20 MW of grid capacity in Scotland in 2030. "
        "Beta requires an additional 20 MW of grid capacity in Scotland in 2030. "
        "Gamma requires an additional 20 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 50 MW in 2030.")])
    assert r["aggregate_findings"][0]["classification"] == \
        "CONDITIONAL_INCOMPATIBILITY"  # v42 additivity


def test_aggregate_countermodel_when_compatible():
    r = run_discovery([("x",
        "Alpha requires 10 MW of grid capacity in Scotland in 2030. "
        "Beta requires 10 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 50 MW in 2030.")])
    agg = r["aggregate_findings"][0]
    assert agg["classification"] == "COMPATIBLE_UNDER_ASSUMPTIONS"
    assert agg["countermodel"]["allocation_at_demand_lo"]


@pytest.mark.parametrize("demand", [
    "Critics warned that Scotland requires 30 MW of grid capacity in 2030.",
    "Scotland will probably require 30 MW of grid capacity in 2030.",
    "Scotland requires up to 30 MW of grid capacity in 2030.",
    "The requirement for 30 MW of grid capacity in Scotland in 2030 was removed.",
    "Scotland does not require 30 MW of grid capacity in 2030.",
])
def test_non_asserted_demand_never_aggregate_proven(demand):
    r = run_discovery([("x", demand +
        " The hospital requires 25 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030.")])
    assert all(a["classification"] != "PROVEN_INFEASIBILITY"
               for a in r["aggregate_findings"])


def test_different_jurisdiction_no_aggregate():
    r = run_discovery([("x",
        "Alpha requires 30 MW of grid capacity in Wales in 2030. "
        "Beta requires 25 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030.")])
    assert all(a["classification"] != "PROVEN_INFEASIBILITY"
               for a in r["aggregate_findings"])


def test_unrelated_claims_no_candidates():
    r = run_discovery([("a", "The museum opens on Tuesdays in spring."),
                       ("b", "Fishing quotas were discussed by the council.")])
    assert r["candidates"] == []


def test_multihop_path_incomplete_for_token_edges():
    r = run_discovery([RAIL, IND])
    assert r["multihop_paths"]
    assert all(p["complete"] is False for p in r["multihop_paths"]
               if any("shares_token" in s["edge_kinds"]
                      for s in p["steps"]))


def test_determinism_and_reordering():
    r1, r2 = run_discovery([RAIL, IND]), run_discovery([RAIL, IND])
    assert r1 == r2
    r3 = run_discovery([IND, RAIL])
    assert pairs(r1) == pairs(r3)


def test_suppression_audit_full_identities():
    r = run_discovery([RAIL, IND], max_candidates=2)
    audit = r["candidate_audit"]
    assert audit["returned"] == 2
    assert audit["generated"] == audit["returned"] + audit["suppressed"]
    assert len(audit["suppressed_records"]) == audit["suppressed"]


def test_bucket_overflow_is_incomplete_coverage():
    text = " ".join(f"Programme {i} requires grid capacity upgrades."
                    for i in range(20))
    r = run_discovery([("x", text)], bucket_cap=4)
    assert r["candidate_audit"]["coverage_complete"] is False
    assert r["candidate_audit"]["bucket_overflow"]


def test_caps_validated():
    for bad in (0, -1, 1.5, True, "5"):
        with pytest.raises(ValueError):
            run_discovery([RAIL], max_candidates=bad)
    with pytest.raises(ValueError):
        run_discovery([RAIL, RAIL])


def test_model_proposal_forged_quote_rejected():
    r = run_discovery([RAIL, IND], model_proposals=[
        {"claim_a": "rail-C0001", "claim_b": "ind-C0001",
         "quote_a": "forged quote", "confidence": 0.99}])
    assert r["model_proposal_audit"]["accepted_as_candidates"] == 0
    assert r["model_proposal_audit"]["rejected"][0]["reason"] == \
        "model_quote_not_in_source"


def test_model_proposal_gated_not_proven():
    r = run_discovery([RAIL, IND], model_proposals=[
        {"claim_a": "rail-C0001", "claim_b": "ind-C0001",
         "confidence": 0.99}])
    assert r["model_proposal_audit"]["accepted_as_candidates"] == 1
    cand = next(c for c in r["candidates"]
                if "model_generated" in c["epistemic_status"])
    assert cand["classification"] in ("STRUCTURAL_TENSION",
                                      "REFUTED_CANDIDATE")


def _proof_and_typed():
    docs = [("x", "Scotland requires 60 MW of grid capacity in 2030. "
                  "Scotland grid capacity is capped at 40 MW in 2030.")]
    r = run_discovery(docs)
    bridge = run_bridge(*docs[0])
    typed = {p["proposition_id"]: p
             for p in bridge["typed_propositions"]}
    return r["proof_objects"][0], typed


def test_proof_verifier_accepts_genuine():
    proof, typed = _proof_and_typed()
    assert proof["verdict"] == "proven_violated"
    assert verify_proof_object(proof, typed, context_texts=[p["quote"] for p in typed.values()], diagnostics={"extraction_coverage_complete": True, "proof_suppressed_count": 0, "quoted_assertion_present": False, "heading_assertion_present": False, "reconstructed_claim_ids": [], "heading_assertion_texts": [], "coverage_note": "", "coverage_notes": []})["valid"] is True


@pytest.mark.parametrize("tamper", [
    lambda p: p.update(verdict="abstained"),
    lambda p: p.update(rule="R-FAKE"),
    lambda p: p.update(verdict_id="V-0000000000000000"),
    lambda p: p["evidence_refs"][0].update(quote_hash="0" * 64),
    lambda p: p["premises"][0].update(result=False),
    lambda p: p.update(unresolved_obligations=["something"]),
    lambda p: p.update(demand_proposition="nope"),
])
def test_proof_tampering_rejected(tamper):
    proof, typed = _proof_and_typed()
    bad = copy.deepcopy(proof)
    tamper(bad)
    assert verify_proof_object(bad, typed)["valid"] is False


def test_synthetic_metrics_separate_and_honest():
    m = evaluate_synthetic([
        {"documents": [RAIL, IND],
         "expected_pairs": [("rail-C0001", "ind-C0001")],
         "expected_aggregate": None},
        {"documents": [("a", "The museum opens on Tuesdays.")],
         "expected_pairs": [], "expected_aggregate": None}])
    assert m["discovery"]["candidate_recall"] == 1.0
    assert m["discovery"]["candidate_precision"] is not None
    assert m["verification"]["aggregate_correct"] == 0  # v35 umbrella exclusion
    assert "NOT EVALUABLE" in m["note"]


def test_zero_candidates_precision_is_none_not_perfect():
    m = evaluate_synthetic([{"documents": [("a", "Rain fell in April.")],
                             "expected_pairs": [("a-C0001", "a-C0002")]}])
    assert m["discovery"]["candidate_precision"] is None
    assert m["discovery"]["candidate_recall"] == 0.0


def test_restated_demand_not_double_counted():
    r = run_discovery([("x",
        "Alpha requires 30 MW of grid capacity in Scotland in 2030. "
        "Alpha requires 30 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030.")])
    assert all(a["classification"] != "PROVEN_INFEASIBILITY"
               for a in r["aggregate_findings"])


def test_aggregate_without_additive_language_is_conditional():
    r = run_discovery([("x",
        "Alpha requires 30 MW of grid capacity in Scotland in 2030. "
        "Beta requires 25 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030.")])
    assert r["aggregate_findings"][0]["classification"] == \
        "CONDITIONAL_INCOMPATIBILITY"


@pytest.mark.parametrize("text", [
    # sequential demands never coexist
    "Alpha requires an additional 30 MW of grid capacity in Scotland in 2030. "
    "Beta requires an additional 25 MW of grid capacity in Scotland in 2032. "
    "Scotland grid capacity is capped at 40 MW from 2030 to 2032.",
    # ambiguous capacity
    "Alpha requires an additional 30 MW of grid capacity in Scotland in 2030. "
    "Beta requires an additional 25 MW of grid capacity in Scotland in 2030. "
    "Scotland grid capacity is capped at 40 MW in 2030. "
    "Scotland grid capacity is capped at 100 MW in 2030.",
    # total + component
    "The Scotland programme requires an additional 30 MW of grid capacity "
    "in Scotland in 2030 in total. Its hospital component requires an "
    "additional 25 MW of grid capacity in Scotland in 2030. "
    "Scotland grid capacity is capped at 40 MW in 2030.",
    # worst-case / conditional / lapsed / attributed paraphrases
    "In a worst case, Alpha requires an additional 30 MW of grid capacity "
    "in Scotland in 2030. Beta requires an additional 25 MW of grid "
    "capacity in Scotland in 2030. Scotland grid capacity is capped at "
    "40 MW in 2030.",
    "Alpha requires an additional 30 MW of grid capacity in Scotland in "
    "2030, funding permitting. Beta requires an additional 25 MW of grid "
    "capacity in Scotland in 2030. Scotland grid capacity is capped at "
    "40 MW in 2030.",
    "Alpha requires an additional 30 MW of grid capacity in Scotland in "
    "2030; that requirement lapsed. Beta requires an additional 25 MW of "
    "grid capacity in Scotland in 2030. Scotland grid capacity is capped "
    "at 40 MW in 2030.",
    "Per critics, Alpha requires an additional 30 MW of grid capacity in "
    "Scotland in 2030. Beta requires an additional 25 MW of grid "
    "capacity in Scotland in 2030. Scotland grid capacity is capped at "
    "40 MW in 2030.",
    # paraphrase restatement, same subject and amount
    "Alpha requires an additional 30 MW of grid capacity in Scotland in "
    "2030. The Alpha programme needs an additional 30 MW of grid "
    "capacity in Scotland in 2030. Scotland grid capacity is capped at "
    "40 MW in 2030.",
])
def test_reviewer_false_proven_cases_blocked(text):
    r = run_discovery([("x", text)])
    assert all(a["classification"] != "PROVEN_INFEASIBILITY"
               for a in r["aggregate_findings"])


def test_lower_bound_demand_does_not_crash():
    r = run_discovery([("x",
        "Alpha requires more than 20 MW of grid capacity in Scotland in "
        "2030. Beta requires 20 MW of grid capacity in Scotland in 2030. "
        "Scotland grid capacity is capped at 40 MW in 2030.")])
    assert r["proof_verification"]


def test_negated_prohibition_candidate_refuted():
    r = run_discovery([("a", "The railway programme depends on steel "
                             "imports."),
                       ("b", "Imports of steel are not prohibited.")])
    assert all(c["classification"] == "REFUTED_CANDIDATE"
               for c in r["candidates"])


def test_model_self_pair_and_malformed_rejected():
    r = run_discovery([RAIL, IND], model_proposals=[
        {"claim_a": "rail-C0001", "claim_b": "rail-C0001"}, "junk"])
    assert r["model_proposal_audit"]["accepted_as_candidates"] == 0
    assert len(r["model_proposal_audit"]["rejected"]) == 2
