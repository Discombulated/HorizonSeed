from horizonseed_engine import run_discovery, run_bridge, verify_proof_object
import copy
PAIR=("Alpha requires 80 MW of grid capacity in Scotland in 2030. "
      "Scotland grid capacity is capped at 50 MW in 2030. ")
AGG=("Alpha requires 30 MW of grid capacity in Scotland in 2030. "
     "Beta requires 30 MW of grid capacity in Scotland in 2030. "
     "Scotland grid capacity is capped at 50 MW in 2030. ")

def test_v84_synonym_demand_ambiguity():
    for res in ["grid supply","power capacity","capacity",
                "grid resource","electricity supply"]:
        r=run_discovery([("d",PAIR+f"Alpha requires 20 MW of "
                          f"{res} in Scotland in 2030.")])
        assert not any(p["verdict"]=="proven_violated"
                       for p in r["proof_objects"]),res

def test_v84_demonym_and_other_subject():
    for extra in ["The Welsh cap was lifted. ",
                                    "Alpha is exempt from the Welsh cap. "]:
        r=run_discovery([("d",PAIR+extra)])
        assert any(p["verdict"]=="proven_violated"
                   for p in r["proof_objects"]),extra

def test_v84_aggregate_binding():
    for extra in ["Alpha and Gamma are alternatives. ",
                  "It is not true that Alpha and Beta are "
                  "alternatives. ",
                  "The report includes Alpha and Beta figures. "]:
        assert run_discovery([("d",AGG+extra)]
                             )["aggregate_findings"],extra
    for extra in ["Alpha and Beta are two names for a single "
                  "scheme. ",
                  "Beta is part of Alpha. ",
                  "Scotland grid supply is capped at 90 MW "
                  "in 2030. "]:
        assert not run_discovery([("d",AGG+extra)]
                                 )["aggregate_findings"],extra

def test_v84_wrapper_separator_and_context():
    text=(PAIR+"\n| Item | Demand |\n|---|---|\n"
          "| Alpha | 80 MW |\n")
    br=run_bridge("d",text)
    typed={t["proposition_id"]:t for t in br["typed_propositions"]}
    ctx=[c["quote"] for c in br["claims"]]+[
        b["text"] for b in
        br["diagnostics"]["preserved_non_claim_blocks"]]
    assert all(verify_proof_object(
        p,typed,ctx,diagnostics=copy.deepcopy(br["diagnostics"])
        )["valid"] for p in br["proof_objects"])
