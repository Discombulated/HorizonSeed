from horizonseed_engine.evidence_bridge import run_bridge
from horizonseed_engine.discovery import run_discovery, verify_aggregate_finding
DEM="Scotland requires 60 MW of grid capacity in 2030."
CAP="Scotland grid capacity is capped at 40 MW in 2030."
def p(t): return run_bridge("d",t)["verdict_surface"]["proven_violated"]
def test_context_synonyms_and_fictional():
    assert p(f"{DEM} {CAP}")==1
    for extra in ["Both statements are false.","Neither statement is true.",
                  "Everyone may ignore both.","Ministers quietly tore it up yesterday."]:
        assert p(f"{DEM} {CAP} {extra}")==0,extra
    assert p(f"FAIRY TALE\n{DEM} {CAP}")==0
    assert p(f"Hogwarts requires 60 MW of grid capacity in Scotland in 2030. {CAP}")==0
    assert p("Scotland requires 30-\n40 MW of grid capacity in 2030. "+CAP)==0
def test_aggregate_context_and_verifier():
    base=("Alpha requires an additional 30 MW of grid capacity in Scotland in 2030. "
          "Beta requires an additional 25 MW of grid capacity in Scotland in 2030. ")
    out=run_discovery([("d",base+CAP)])
    assert out["aggregate_findings"][0]["classification"]=="CONDITIONAL_INCOMPATIBILITY"
    out2=run_discovery([("d","SAMPLE DATA\n"+base+CAP)])
    # v66: defeating context suppresses the aggregate entirely.
    assert out2["aggregate_findings"]==[]
    f=out["aggregate_findings"][0]
    br=run_bridge("d",base+CAP)
    typed={t["proposition_id"]:t for t in br["typed_propositions"]}
    ctx=[c["quote"] for c in br["claims"]]
    assert verify_aggregate_finding(f,typed,ctx)["valid"] is True
    assert verify_aggregate_finding(f,typed,[])["valid"] is False  # v67 context required
    bad=dict(f); bad["demand_propositions"]=[f["demand_propositions"][0]]*2
    bad["sum_demand_lo"]="60"
    assert verify_aggregate_finding(bad,typed,ctx)["valid"] is False
