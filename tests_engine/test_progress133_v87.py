import copy
from horizonseed_engine import run_discovery, run_bridge, verify_proof_object
BASE=("Alpha requires 500 MW of grid capacity in India in 2027. "
      "Grid capacity is capped at 300 MW in India in 2027. ")

def test_v87_later_demonym():
    for extra in ["In France Alpha is exempt, but the Indian "
                  "cap was lifted. ",
                  "Beta is exempt, but the Indian cap was "
                  "lifted. "]:
        r=run_discovery([("d",BASE+extra)])
        assert not any(p["verdict"]=="proven_violated"
                       for p in r["proof_objects"]),extra

def test_v87_bridge_synonym_cap_verifies():
    br=run_bridge("d",BASE+"Grid supply is capped at 900 MW "
                  "in India in 2027.")
    typed={t["proposition_id"]:t for t in br["typed_propositions"]}
    ctx=[c["quote"] for c in br["claims"]]
    assert all(verify_proof_object(
        p,typed,ctx,diagnostics=copy.deepcopy(
            br["diagnostics"]["verification_diagnostics"])
        )["valid"] for p in br["proof_objects"])

def test_v87_paren_negative_wrapper():
    br=run_bridge("d",BASE+"\n| Resource | 2027 |\n"
                  "| Grid capacity | (300 MW) |\n")
    typed={t["proposition_id"]:t for t in br["typed_propositions"]}
    ctx=[c["quote"] for c in br["claims"]]+[
        b["text"] for b in
        br["diagnostics"]["preserved_non_claim_blocks"]]
    assert all(verify_proof_object(
        p,typed,ctx,diagnostics=copy.deepcopy(br["diagnostics"])
        )["valid"] for p in br["proof_objects"])
