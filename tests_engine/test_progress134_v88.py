import copy
from horizonseed_engine import run_discovery, run_bridge, verify_proof_object
BASE=("Alpha requires 500 MW of grid capacity in India in 2027. "
      "Grid capacity is capped at 300 MW in India in 2027. ")

def test_v88_conjunction_matrix():
    for conj in ["yet","however","although","so","therefore",
                 "meanwhile","plus","or","since","because"]:
        r=run_discovery([("d",BASE+f"In France Alpha is exempt "
                          f"{conj} the Indian cap was lifted. ")])
        assert not any(p["verdict"]=="proven_violated"
                       for p in r["proof_objects"]),conj
    for extra in ["Beta is exempt, but the cap was lifted. ",
                  "In France Alpha is exempt: the Indian cap "
                  "was lifted. "]:
        r=run_discovery([("d",BASE+extra)])
        assert not any(p["verdict"]=="proven_violated"
                       for p in r["proof_objects"]),extra
    r=run_discovery([("d",BASE+"The Welsh cap was lifted. ")])
    assert any(p["verdict"]=="proven_violated"
               for p in r["proof_objects"])

def test_v88_distinct_cap_verifies():
    br=run_bridge("d",BASE+"Solar capacity is capped at 900 MW "
                  "in India in 2027.")
    typed={t["proposition_id"]:t for t in br["typed_propositions"]}
    ctx=[c["quote"] for c in br["claims"]]
    assert all(verify_proof_object(
        p,typed,ctx,diagnostics=copy.deepcopy(
            br["diagnostics"]["verification_diagnostics"])
        )["valid"] for p in br["proof_objects"])
