from horizonseed_engine import run_discovery
BASE=("Alpha requires 500 MW of grid capacity in India in 2027. "
      "Grid capacity is capped at 300 MW in India in 2027. ")
def test_v89_exempt_tail():
    for extra in ["Beta is exempt from the levy, and the Indian "
                  "cap was lifted. ",
                  "Everyone is exempt from the cap. ",
                  "Alternative cover is available in India. "]:
        r=run_discovery([("d",BASE+extra)])
        assert not any(p["verdict"]=="proven_violated"
                       for p in r["proof_objects"]),extra
    # v91 superseded: no exempt clearance at all
    r=run_discovery([("d",BASE+"Beta is exempt from the levy. ")])
    assert not any(p["verdict"]=="proven_violated"
                   for p in r["proof_objects"])
