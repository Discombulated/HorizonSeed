from horizonseed_engine import run_discovery, run_bridge
BASE=("Alpha requires 160 MW of grid capacity in Scotland in 2030. "
      "Grid capacity is capped at 100 MW in Scotland in 2030. ")
AGG=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
     "Beta requires 60 MW of grid capacity in Scotland in 2030. "
     "Grid capacity is capped at 100 MW in Scotland in 2030. ")
def test_v92_benign_no_crash():
    for extra in ["The report includes the figures. ",
                  "Alpha lifted a trophy. ",
                  "Alternative cover is available in Britain. "]:
        r=run_discovery([("d",BASE+extra)])
        assert r["proof_objects"],extra
    r=run_discovery([("d",BASE+"Alternative cover is available "
                      "in Britain. ")])
    assert not any(p["verdict"]=="proven_violated"
                   for p in r["proof_objects"])
def test_v92_aggregate_clause():
    assert not run_discovery([("d",AGG+"Gamma counts toward "
        "Delta, Alpha counts toward Beta.")])["aggregate_findings"]
