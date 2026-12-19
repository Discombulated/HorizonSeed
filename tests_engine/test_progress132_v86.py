import copy
from horizonseed_engine import run_discovery, run_bridge, verify_proof_object
PAIR=("Alpha requires 120 MW of grid capacity in Scotland in 2027. "
      "Grid capacity is capped at 100 MW in Scotland in 2027. ")

def test_v86_heads():
    r=run_discovery([("a","Alpha requires 100 MW of production "
                      "in Scotland in 2027. Production is capped "
                      "at 80 MW in Scotland in 2027."),
                     ("b","Alpha requires 60 MW of output in "
                      "Scotland in 2027.")])
    assert not any(p["verdict"]=="proven_violated"
                   for p in r["proof_objects"])
    r=run_discovery([("d",PAIR+"Alpha requires 60 MW of "
                      "resources in Scotland in 2027.")])
    assert not any(p["verdict"]=="proven_violated"
                   for p in r["proof_objects"])

def test_v86_scoping_later_clause():
    for extra in ["In Wales, Scotland's ceiling was lifted. ",
                  "Beta is exempt, and Alpha is exempt too. "]:
        r=run_discovery([("b",extra),("a",PAIR)])
        assert not any(p["verdict"]=="proven_violated"
                       for p in r["proof_objects"]),extra

def test_v86_wrapper_year_header():
    text=(PAIR+"\nItem | Demand 2030 (MW) | Capacity 2030 (MW)\n"
          "Alpha | 100 | 80\nBeta | 60 | 50\n")
    br=run_bridge("d",text)
    typed={t["proposition_id"]:t for t in br["typed_propositions"]}
    ctx=[c["quote"] for c in br["claims"]]+[
        b["text"] for b in
        br["diagnostics"]["preserved_non_claim_blocks"]]
    assert all(verify_proof_object(
        p,typed,ctx,diagnostics=copy.deepcopy(br["diagnostics"])
        )["valid"] for p in br["proof_objects"])
