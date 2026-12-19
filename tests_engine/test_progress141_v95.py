import copy
from horizonseed_engine import run_discovery, run_bridge, verify_proof_object
AGG=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
     "Beta requires 60 MW of grid capacity in Scotland in 2030. "
     "Grid capacity is capped at 100 MW in Scotland in 2030. ")
def agg(t): return run_discovery([("d",AGG+t)])["aggregate_findings"]
def test_v95_subjectless_generics_defeat():
    for t in ["Imported power covers the shortfall.",
              "Only a single scheme will proceed.",
              "Just one will go ahead.","This is a teaching exercise.",
              "It sits within the other.","One subsumes the other.",
              "The programme includes the other programme.",
              "Alternative cover is available in northern Scotland.",
              "Alternative cover is available within Scotland.",
              "Alternative cover is available to Alpha.",
              "Alternative cover is available in Wales and Scotland.",
              "Alternative cover is available, officials said."]:
        assert not agg(t), t
def test_v95_negated_chart_disjoint_retain():
    for t in ["No alternative cover is available in Scotland.",
              "It is false that alternative cover is available in Scotland.",
              "Alpha never sits within Beta.",
              "They do not draw from a single pool.",
              "Beta sits within Alpha in Wales.",
              "Alpha sits within the chart.",
              "Alpha subsumes the Beta report.",
              "Alternative cover is available for Gamma.",
              "Alternative cover is available in Scotland for Gamma.",
              "Alpha and Beta share one pool of office space.",
              "Imported power covers the Alpha office bill."]:
        assert agg(t), t
def test_v95_restatement_verifies():
    base=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
          "Grid capacity is capped at 50 MW in Scotland in 2030.")
    a=run_bridge("d",base)
    typed={t["proposition_id"]:t for t in a["typed_propositions"]}
    proof=[p for p in a["proof_objects"]
           if p["verdict"]=="proven_violated"][0]
    diag=a["diagnostics"]["verification_diagnostics"]
    ctx=[c["quote"] for c in a["claims"]]
    for extra in [
                  "Grid capacity is not capped at 70 MW in Scotland in 2030.",
                  "Solar grid capacity is capped at 40 MW in Scotland in 2030."]:  # v103 lattice: sub-cap <= super-cap
        assert verify_proof_object(proof,typed,ctx+[extra],
            diagnostics=copy.deepcopy(diag))["valid"], extra
    assert not verify_proof_object(proof,typed,ctx+[
        "Grid capacity is capped at 70 megawatts in Scotland in 2030."],
        diagnostics=copy.deepcopy(diag))["valid"]
def test_v95_wrapper_paren_genuine():
    for cell in ["(60 MW","60 MW)","((60 MW)","(60 MW))","((60 MW))"]:
        txt=("Alpha requires 120 MW of grid capacity in Scotland in 2030.\n"
             "Scotland grid capacity is capped at 100 MW in 2030.\n\n"
             "| Item | Value |\n|---|---|\n| Alpha | "+cell+" |\n")
        r=run_discovery([("d",txt)])
        assert all(v["valid"] for v in r["proof_verification"]), cell
