from horizonseed_engine import run_discovery
BASE=("Alpha requires 60 MW of power capacity in Scotland in 2027. "
      "Scotland power capacity is capped at 50 MW in 2027. ")
def test_v90_generic_exempt():
    for extra in ["Programme is exempt from the cap. ",
                  "Someone is exempt from the cap. ",
                  "The railway programme is fictional. ",
                  "Alternative cover is available. "]:
        r=run_discovery([("d",BASE+extra)])
        assert not any(p["verdict"]=="proven_violated"
                       for p in r["proof_objects"]),extra
    # v91 superseded: no exempt clearance at all
    r=run_discovery([("d",BASE+"Gamma is exempt from the cap. ")])
    assert not any(p["verdict"]=="proven_violated"
                   for p in r["proof_objects"])
