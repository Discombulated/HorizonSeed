"""Progress 61 v15: context synonyms, slot closure, verifier context."""
from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery, verify_proof_object
DEM="Scotland requires 60 MW of grid capacity in 2030."
CAP="Scotland grid capacity is capped at 40 MW in 2030."
def proven(t): return run_bridge("d",t)["verdict_surface"]["proven_violated"]
def test_context_synonyms_block():
    for ctx in ["This is a worked demonstration.","These numbers were made up for a lesson.",
                "Parliament voided it yesterday.","Scotland is carved out.",
                "The maximum has been increased to 80 MW.","It applies separately in each region.",
                "The cap was announced with a carve-out for Scotland.","These numbers are made up.",
                "This is a toy model.","The cap is not legally binding.","A derogation applies.",
                "This is a white paper.","Storage provides 30 MW."]:
        assert proven(f"{DEM} {CAP} {ctx}")==0,ctx
def test_slot_closure():
    for adj in ["sample","indicative","fictitious","theoretical","placeholder"]:
        assert proven(f"Scotland requires 60 MW of {adj} grid capacity in 2030. "
                      f"Scotland {adj} grid capacity is capped at 40 MW in 2030.")==0
    assert proven(f"Fictitious Council requires 60 MW of grid capacity in Scotland in 2030. {CAP}")==0
def test_multi_pair_and_range_prove():
    r=run_bridge("d",f"{DEM} {CAP} Scotland requires 70 MW of solar capacity in 2030. "
                     "Scotland solar capacity is capped at 50 MW in 2030.")
    # v28: other-resource canonical cap in context is an
    # extra-pool risk; multi-pair proven downgrades to potential.
    assert r["verdict_surface"]["proven_violated"]==0
    # v40: multi-year MW demand may be cumulative additions.
    assert proven("Scotland requires 60 MW of grid capacity from 2030 to 2031. "
                  "Scotland grid capacity is capped at 40 MW from 2030 to 2031.")==0
def test_aggregate_alias_synonyms():
    base=("Alpha requires an additional 30 MW of grid capacity in Scotland in 2030. "
          "Beta requires an additional 25 MW of grid capacity in Scotland in 2030. ")
    for extra in ["Beta is Alpha under another name. ","Beta is a division of Alpha. ",
                  "Alpha and Beta are mutually exclusive. ","Choosing Alpha precludes Beta. "]:
        r=run_discovery([("d",base+extra+CAP)])
        assert not [a for a in r["aggregate_findings"] if a["classification"]=="PROVEN_INFEASIBILITY"],extra
def test_verifier_context():
    r=run_bridge("d",f"{DEM} {CAP} An exception applies.")
    proof=r["proof_objects"][0]
    typed={p["proposition_id"]:p for p in r["typed_propositions"]}
    assert verify_proof_object(proof,typed,context_texts=[DEM,CAP,"An exception applies."], diagnostics={"extraction_coverage_complete": True, "proof_suppressed_count": 0, "quoted_assertion_present": False, "heading_assertion_present": False, "reconstructed_claim_ids": [], "heading_assertion_texts": [], "coverage_note": "", "coverage_notes": []})["valid"]
    stripped=dict(proof); stripped["verdict"]="proven_violated"
    stripped["unresolved_obligations"]=[]; stripped.pop("document_defeaters",None)
    assert not verify_proof_object(stripped,typed,context_texts=[DEM,CAP,"An exception applies."])["valid"]
def test_graph_negated_object():
    def edges(t): return [(e["kind"],e.get("target")) for e in run_bridge("d",t)["edge_audit"] if e.get("edge_id")]
    assert not [e for e in edges("The scheme funds no dredging operations.") if e[0]=="supports"]
    assert not [e for e in edges("The scheme used to fund dredging operations.") if e[0]=="supports"]
