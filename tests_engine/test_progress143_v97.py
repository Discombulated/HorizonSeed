from horizonseed_engine import run_discovery
from horizonseed_engine.semantics import relation
PAIR=["Alpha requires 120 MW of grid capacity in Scotland in 2030.",
      "Grid capacity is capped at 100 MW in Scotland in 2030."]
def test_semantics_relation():
    assert relation("Grid capacity is capped at 100 MW in Scotland in 2030.",PAIR)=="identical"
    assert relation("Grid capacity is not capped at 100 MW in Scotland in 2030.",PAIR)=="contradicts"
    assert relation("Grid capacity is capped at 120 MW in Wales in 2030.",PAIR)=="disjoint"
    assert relation("Grid capacity is capped at 70 MW in Scotland in 2031.",PAIR)=="disjoint"
    assert relation("Alpha requires 100 MW of grid capacity in Scotland in 2030.",PAIR)=="revises"
AGG=("Alpha requires 60 MW of grid capacity in Scotland in 2030. "
     "Beta requires 60 MW of grid capacity in Scotland in 2030. "
     "Grid capacity is capped at 100 MW in Scotland in 2030. ")
def agg(t): return run_discovery([("d",AGG+t)])["aggregate_findings"]
def test_aggregate_scope_consistency():
    # disjoint jurisdiction / different year cap must not defeat
    assert agg("Grid capacity is capped at 120 MW in Wales in 2030.")
    assert agg("Grid capacity is capped at 70 MW in Scotland in 2031.")
    # same-scope contradiction/revision defeats
    assert not agg("Grid capacity is not capped at 100 MW in Scotland in 2030.")
    assert not agg("Grid capacity is capped at 120 MW in Scotland in 2030.")
def test_invariant_matrix():
    base=("Alpha requires 120 MW of grid capacity in Scotland in 2030. "
          "Grid capacity is capped at 100 MW in Scotland in 2030. ")
    for jur in ["Scotland","Wales"]:
        for yr in [2030,2031]:
            for val in [100,120,70]:
                for tmpl in ["Grid capacity is capped at {} MW in {} in {}.",
                             "Grid capacity is not capped at {} MW in {} in {}.",
                             "Alpha requires {} MW of grid capacity in {} in {}."]:
                    r=run_discovery([("d",base+tmpl.format(val,jur,yr))])
                    proven=any(p["verdict"]=="proven_violated"
                               for p in r["proof_objects"])
                    qproven=any(i["classification"]=="PROVEN"
                                for i in r["analyst_queue"])
                    assert proven==qproven
                    if proven:
                        assert all(v["valid"] for v in r["proof_verification"]
                                   if v["verdict"]=="proven_violated")
