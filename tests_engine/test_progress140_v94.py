from horizonseed_engine import run_discovery
AGG=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
     "Beta requires 60 MW of grid capacity in Scotland in 2030. "
     "Grid capacity is capped at 100 MW in Scotland in 2030. ")
def test_v94_alt_cover_bound():
    assert not run_discovery([("d",AGG+"Alternative cover is "
        "available in Scotland.")])["aggregate_findings"]
    assert run_discovery([("d",AGG+"Alternative cover is "
        "available in Wales.")])["aggregate_findings"]
