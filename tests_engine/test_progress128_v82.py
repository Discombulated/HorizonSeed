from horizonseed_engine import run_discovery, run_bridge

TL=("The hospital programme must open by 2027. "
    "The hospital programme cannot open before 2030. ")
NUM=("Alpha requires 300 MW of grid capacity in Scotland in 2027. "
     "Scotland grid capacity is capped at 200 MW in 2027. ")
AGG=("Alpha requires 150 MW of grid capacity in Scotland in 2027. "
     "Beta requires 150 MW of grid capacity in Scotland in 2027. "
     "Scotland grid capacity is capped at 200 MW in 2027. ")

def _tier(text, mech):
    r=run_discovery([("d",text)])
    return [i["tier"] for i in r["analyst_queue"]
            if i["mechanism"]==mech][0]

def test_v82_pronoun_synonyms_and_controls():
    for ctx in ["She shelved it.","It was put on ice.",
                "She has lifted it.","It became voluntary.",
                "The minister confirmed the deadline is optional.",
                "The health programme is fictional."]:
        assert _tier(TL+ctx,"timeline_deadline_availability")=="P2",ctx
    for ctx in ["The deadline is not optional.",
                "The minister announced the deadline.",
                "The ferry timetable was deferred."]:
        assert _tier(TL+ctx,"timeline_deadline_availability")=="P1",ctx

def test_v82_numeric_jurisdiction_and_weather():
    assert _tier(NUM+"England cap was lifted.",
                 "numeric_demand_capacity")=="P1"
    assert _tier(NUM+"The weather is fine today.",
                 "numeric_demand_capacity")=="P1"
    assert _tier(NUM+"The cap was lifted.",
                 "numeric_demand_capacity")=="P2"

def test_v82_aggregate_bound():
    r=run_discovery([("d",AGG+"The annual report includes the figures.")])
    assert r["aggregate_findings"]
    for ctx in ["Alpha and Beta share a facility.",
                "It is not fictional, Alpha and Beta are exempt.",
                "Alpha finishes before Beta starts."]:
        r=run_discovery([("d",AGG+ctx)])
        assert not r["aggregate_findings"],ctx

def test_v82_csv_grouped_and_coverage():
    br=run_bridge("d","Alpha, 300,000, 200,000\n")
    vals=sorted(r["value"] for r in br["diagnostics"]["table_records"])
    assert vals==[200000.0,300000.0]
    br=run_bridge("d","Alpha, £300,000, £200,000\n")
    assert br["diagnostics"]["table_rows"]==1
    br=run_bridge("d","# Scenarios\n"+NUM)
    assert br["diagnostics"]["extraction_coverage_complete"] is False
