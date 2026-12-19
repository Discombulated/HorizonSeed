"""Progress 60 v14 regressions: context clearance, aggregate identity,
verifier re-derivation, relation/actor gates, numeric/table/coverage."""
import copy
from horizonseed_engine.evidence_bridge import run_bridge, parse_numeric_v2
from horizonseed_engine.discovery import run_discovery, verify_proof_object

DEM = "Scotland requires 60 MW of grid capacity in 2030."
CAP = "Scotland grid capacity is capped at 40 MW in 2030."
def proven(t): return run_bridge("d", t)["verdict_surface"]["proven_violated"]

def test_true_conflict_and_benign_context_still_prove():
    assert proven(f"{DEM} {CAP}") == 1
    assert proven(f"{DEM} {CAP} Scotland has many islands.") == 1
    assert proven(f"{DEM} {CAP} The cap was announced in 2029.") == 1
    assert proven(f"HARBOUR STRATEGY\n{DEM} {CAP}") == 1

def test_context_defeaters_block_proof():
    for ctx in ["SAMPLE DATA", "STRESS TEST", "TEMPLATE", "COUNTERFACTUAL",
                "The cap is indicative.", "An exception applies.",
                "Scotland is exempt from this cap.",
                "The cap does not apply in Scotland.",
                "These figures are fabricated for a drill.",
                "The cap was revoked.", "These rules were rescinded last year.",
                "This is a fantasy.", "Nothing below is binding.",
                "The ceiling is now 80 MW.", "Imports provide a further 30 MW.",
                "The requirement is aspirational.", "Figures are provisional.",
                "This document is a draft.", "The cap applies per region.",
                "The demand is shared with Wales."]:
        assert proven(f"{ctx}\n{DEM} {CAP}") == 0, ctx
        assert proven(f"{DEM} {CAP} {ctx}") == 0, ctx

def test_negated_fictional_subjects_and_resources():
    assert proven(f"Nobody requires 60 MW of grid capacity in Scotland in 2030. {CAP}") == 0
    assert proven("Scotland requires 60 MW of fantasy grid capacity in 2030. "
                  "Scotland fantasy grid capacity is capped at 40 MW in 2030.") == 0

def test_demand_revision_ambiguity():
    assert proven(f"{DEM} {CAP} Scotland requires 30 MW of grid capacity in 2030.") == 0

def test_aggregate_alias_alternative_inclusion_context():
    base = ("Alpha requires an additional 30 MW of grid capacity in Scotland in 2030. "
            "Beta requires an additional 25 MW of grid capacity in Scotland in 2030. ")
    for extra in ["Beta is the same programme as Alpha. ",
                  "Alpha and Beta are alternative options, only one will be built. ",
                  "The Alpha demand includes the Beta demand. ",
                  "An exception applies. ", "The cap is indicative. "]:
        r = run_discovery([("d", base + extra + CAP)])
        assert not [a for a in r["aggregate_findings"]
                    if a["classification"] == "PROVEN_INFEASIBILITY"], extra
    r = run_discovery([("d", base + CAP)])
    assert r["aggregate_findings"][0]["classification"] == "CONDITIONAL_INCOMPATIBILITY"

def test_verifier_rederives_typed_semantics():
    r = run_discovery([("d", f"{DEM} {CAP}")])
    proof = r["proof_objects"][0]
    assert r["proof_verification"][0]["valid"]
    from horizonseed_engine.evidence_bridge import run_bridge as rb
    typed = {p["proposition_id"]: p for p in rb("d", f"{DEM} {CAP}")["typed_propositions"]}
    assert verify_proof_object(proof, typed, context_texts=[p["quote"] for p in typed.values()], diagnostics={"extraction_coverage_complete": True, "proof_suppressed_count": 0, "quoted_assertion_present": False, "heading_assertion_present": False, "reconstructed_claim_ids": [], "heading_assertion_texts": [], "coverage_note": "", "coverage_notes": []})["valid"]
    for mutate in [
        lambda t: t[proof["demand_proposition"]].update(jurisdictions=["wales"]),
        lambda t: t[proof["demand_proposition"]]["interval"].update(lo=9999, hi=None, kind="lower_bound"),
        lambda t: t[proof["capacity_proposition"]].update(resource_key="other|mw"),
    ]:
        t2 = copy.deepcopy(typed); mutate(t2)
        assert not verify_proof_object(proof, t2)["valid"]

def test_relation_and_actor_gates():
    def edges(t):
        return [(e["kind"], e.get("target")) for e in run_bridge("d", t)["edge_audit"] if e.get("edge_id")]
    for t in ["No programme funds dredging in the harbour.",
              "The scheme doesn't fund dredging.",
              "The scheme refuses to fund dredging operations.",
              "When funding arrives, the scheme funds dredging operations.",
              "Critics say the scheme must fund dredging operations.",
              "Does the scheme fund dredging operations?"]:
        assert not [e for e in edges(t) if e[0] == "supports"], t
    assert [e for e in edges("The scheme funds dredging operations.") if e[0] == "supports"]

def test_numeric_and_coverage_honesty():
    assert parse_numeric_v2("Scotland requires 60 MWh of grid capacity in 2030.")[0]["value"] == 60.0
    assert parse_numeric_v2("Scotland requires twenty one MW of grid capacity in 2030.")[0]["value"] == 21.0
    assert parse_numeric_v2("Scotland requires £60m of grid funding in 2030.")[0]["value"] == 60_000_000.0
    r = run_bridge("d", "Region | Demand MW | Capacity MW\nScotland | up to 60 | at least 40")
    recs = r["diagnostics"]["table_records"]
    assert {x["bound"] for x in recs} == {"upper", "lower"}
    assert r["diagnostics"]["extraction_coverage_complete"] is False
    r = run_bridge("d", "Demand | 60 MW\nCapacity | 40 MW")
    assert r["diagnostics"]["table_rows"] == 2
    assert r["diagnostics"]["extraction_coverage_complete"] is False

def test_heading_jurisdiction():
    r = run_bridge("d", "SCOTLAND YARD\nAlpha requires 60 MW of grid capacity in 2030.")
    assert r["claims"][0]["scope"]["jurisdictions"] == []
    r = run_bridge("d", "Wales\nGrid capacity is capped at 40 MW in 2030.")
    assert r["claims"][0]["scope"]["jurisdictions"] == ["wales"]
