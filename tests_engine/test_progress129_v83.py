import copy
from horizonseed_engine import (run_discovery, run_bridge,
    verify_proof_object)
PAIR=("Alpha requires 120 MW of grid capacity in Scotland in 2030. "
      "Scotland grid capacity is capped at 100 MW in 2030. ")

def test_v83_aggregate_not_proven_queue():
    r=run_discovery([("d",PAIR+"Beta requires 60 MW of grid "
                      "capacity in Scotland in 2030.")])
    agg=[i for i in r["analyst_queue"]
         if i["mechanism"]=="aggregate_infeasibility"]
    assert agg and agg[0]["classification"]!="PROVEN"

def test_v83_verifier_demand_ambiguity():
    a=run_bridge("d",PAIR)
    b=run_bridge("d","Alpha requires 80 MW of grid capacity "
                 "in Scotland in 2030.")
    typed={t["proposition_id"]:t
           for t in a["typed_propositions"]+b["typed_propositions"]}
    ctx=[c["quote"] for c in a["claims"]+b["claims"]]
    proof=[p for p in a["proof_objects"]
           if p["verdict"]=="proven_violated"][0]
    assert not verify_proof_object(
        proof,typed,ctx,
        diagnostics=copy.deepcopy(a["diagnostics"]["verification_diagnostics"])
        )["valid"]

def test_v83_queue_demotes_from_proof_state():
    r=run_discovery([("d",PAIR+"The figures are illustrative.")])
    num=[i for i in r["analyst_queue"]
         if i["mechanism"]=="numeric_demand_capacity"]
    assert num and num[0]["tier"]!="P1"

def test_v83_scoping_controls():
    for extra in ["Scotland\n\n","The cap was not lifted. ",
                  "Alpha is exempt from the cap in Wales. "]:
        # v90 superseded: sector-programme fictional demotes
        r=run_discovery([("d",extra+PAIR if "\n" in extra
                          else PAIR+extra)])
        assert any(p["verdict"]=="proven_violated"
                   for p in r["proof_objects"]),extra

def test_v83_table_year_and_decimal():
    br=run_bridge("d","Resource,Cap,Year\nScotland grid "
                  "capacity,200 MW,2030\n")
    vals=[r["value"] for r in br["diagnostics"]["table_records"]]
    assert 2030.0 not in vals
    br=run_bridge("d","Item | Demand\nAlpha | 120,5 MW\n")
    assert br["diagnostics"]["table_records"][0]["value"]==120.5
