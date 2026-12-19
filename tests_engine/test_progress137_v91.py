from horizonseed_engine import run_discovery
BASE=("Alpha requires 160 MW of grid capacity in Scotland in 2030. "
      "Grid capacity is capped at 100 MW in Scotland in 2030. ")
AGG=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
     "Beta requires 60 MW of grid capacity in Scotland in 2030. "
     "Grid capacity is capped at 100 MW in Scotland in 2030. ")
def test_v91_generic_exempt_no_clearance():
    for extra in ["Builder is exempt. ","Scottish is exempt. ",
                  "Gamma is exempt from the cap. "]:
        r=run_discovery([("d",BASE+extra)])
        assert not any(p["verdict"]=="proven_violated"
                       for p in r["proof_objects"]),extra
def test_v91_aggregate_guard():
    assert not run_discovery(
        [("d",AGG+"Alpha counts toward Beta in the report.")]
        )["aggregate_findings"]
    assert run_discovery(
        [("d",AGG+"Gamma counts toward Delta.")]
        )["aggregate_findings"]
