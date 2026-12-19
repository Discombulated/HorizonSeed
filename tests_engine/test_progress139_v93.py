from horizonseed_engine import run_discovery
AGG=("Gamma requires 40 MW of grid capacity in Scotland in 2030. "
     "Delta requires 40 MW of grid capacity in Scotland in 2030. "
     "Grid capacity is capped at 50 MW in Scotland in 2030. ")
def test_v93_includes_renamed():
    assert not run_discovery([("d",AGG+"Gamma includes Delta.")]
                             )["aggregate_findings"]
    assert not run_discovery([("d",AGG.replace("Gamma","Alpha")
        .replace("Delta","Beta")+"The report contains figures "
        "and imports cover the shortfall.")])["aggregate_findings"]
