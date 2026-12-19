import copy
from horizonseed_engine import run_discovery, run_bridge, verify_proof_object
PAIR=("Alpha requires 120 MW of grid capacity in Wales in 2027. "
      "Grid capacity is capped at 100 MW in Wales in 2027.")

def test_v85_cross_doc_synonym_demand():
    r=run_discovery([("a",PAIR),("b","Alpha requires 80 MW of "
                      "grid supply in Wales in 2027.")])
    assert not any(p["verdict"]=="proven_violated"
                   for p in r["proof_objects"])
    assert not any(i["classification"]=="PROVEN"
                   for i in r["analyst_queue"])

def test_v85_no_more_than_synonym_capacity():
    r=run_discovery([("d",PAIR+" Grid supply is no more than "
                      "150 MW in Wales in 2027.")])
    assert not any(p["verdict"]=="proven_violated"
                   for p in r["proof_objects"])

def test_v85_distinct_resource_preserves():
    r=run_discovery([("d",PAIR+" Alpha requires 80 MW of solar "
                      "capacity in Wales in 2027.")])
    assert any(p["verdict"]=="proven_violated"
               for p in r["proof_objects"])

def test_v85_wrapper_multirow():
    text=(PAIR+"\n| Item | Demand |\n|---|---|\n"
          "| Alpha | 80 MW |\n| Beta | 60 MW |\n")
    br=run_bridge("d",text)
    typed={t["proposition_id"]:t for t in br["typed_propositions"]}
    ctx=[c["quote"] for c in br["claims"]]+[
        b["text"] for b in
        br["diagnostics"]["preserved_non_claim_blocks"]]
    assert all(verify_proof_object(
        p,typed,ctx,diagnostics=copy.deepcopy(br["diagnostics"])
        )["valid"] for p in br["proof_objects"])
