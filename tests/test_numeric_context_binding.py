from horizonseed_engine.evidence_bridge import parse_numeric_v2


def test_line_of_effort_number_is_identifier():
    rows = parse_numeric_v2('Line of Effort 3: Increase support for the plan.', 'target')
    assert rows[0]['role'] == 'identifier'


def test_slash_without_unit_cannot_become_demand():
    rows = parse_numeric_v2('The plan requires a review of the 9/11 observance.')
    assert [r['role'] for r in rows if r['value'] in (9, 11)] == ['unresolved', 'unresolved']


def test_explicit_resource_demand_is_preserved():
    rows = parse_numeric_v2('The agency requires 12 MW of grid capacity.')
    assert rows[0]['role'] == 'demand'
