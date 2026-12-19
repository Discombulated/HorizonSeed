import copy
from horizonseed_engine import run_discovery, run_bridge, verify_proof_object
AGG=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
     "Beta requires 60 MW of grid capacity in Scotland in 2030. "
     "Grid capacity is capped at 100 MW in Scotland in 2030. ")
def agg(t): return run_discovery([("d",AGG+t)])["aggregate_findings"]
def test_v96_alt_cover_forms():
    for t in ["Alternative cover is now available.",
              "Alternative cover remains available.",
              "Alternative cover exists.",
              "Alternative cover is available for both.",
              "Alternative cover is available for the shortfall.",
              "It sits wholly within the other.",
              "Imported power will cover the shortfall.",
              "Backup supply covers the shortfall.",
              "Alpha sits within Beta, as the chart shows.",
              "No, alternative cover is available."]:
        assert not agg(t), t
    for t in ["The report contains Alpha and Beta figures.",
              "The school uses a teaching exercise in class.",
              "Alternative cover is available not in Scotland but in Wales."]:
        assert agg(t), t
def test_v96_role_bound_restatement():
    base=("Alpha requires 120 MW of grid capacity in Scotland in 2030. "
          "Grid capacity is capped at 100 MW in Scotland in 2030.")
    a=run_bridge("d",base)
    typed={t["proposition_id"]:t for t in a["typed_propositions"]}
    proof=[p for p in a["proof_objects"]
           if p["verdict"]=="proven_violated"][0]
    diag=a["diagnostics"]["verification_diagnostics"]
    ctx=[c["quote"] for c in a["claims"]]
    def valid(extra):
        return verify_proof_object(proof,typed,ctx+[extra],
            diagnostics=copy.deepcopy(diag))["valid"]
    for extra in ["Grid capacity is not capped at 100 MW in Scotland in 2030.",
                  "Alpha does not require 120 MW of grid capacity in Scotland in 2030.",
                  "Grid capacity is capped at 120 MW in Scotland in 2030.",
                  "Alpha requires 100 MW of grid capacity in Scotland in 2030."]:
        assert not valid(extra), extra
    for extra in [
                                    "Grid capacity is not capped at 70 MW in Scotland in 2030."]:
        assert valid(extra), extra
def test_v96_wrapper_decimal_comma():
    txt=("Alpha requires 120 MW of grid capacity in Scotland in 2030.\n"
         "Scotland grid capacity is capped at 100 MW in 2030.\n\n"
         "| Item | Value |\n|---|---|\n| Alpha | ((100,5)) |\n")
    r=run_discovery([("d",txt)])
    assert all(v["valid"] for v in r["proof_verification"])
