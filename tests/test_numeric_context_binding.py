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


def test_calendar_date_near_demand_cue_is_not_a_demand():
    rows = parse_numeric_v2('The plan requires review on September 11, 2025.')
    assert [(r['value'], r['role']) for r in rows] == [(11.0, 'date')]


def test_date_and_resource_quantity_keep_separate_roles():
    rows = parse_numeric_v2('On 11 September 2025, the agency requires 12 MW of grid capacity.')
    assert [(r['value'], r['role']) for r in rows] == [(11.0, 'date'), (12.0, 'demand')]


def test_c0134_interleaved_caption_date_is_not_resource_demand():
    # Exact claim text from the bound page 13 extraction, including its splice.
    quote = ("President Donald J. Trump salutes during the The core logic of this Strategy, "
             "consistent with President Pentagon’s 9/11 Observance Ceremony on Trump’s historic "
             "and needed shift, is to put Americans’ September 11, 2025. interests first in a "
             "concrete and practical way.")
    rows = parse_numeric_v2(quote)
    assert [(r['value'], r['role'], r['unit'], r['resource']) for r in rows] == [
        (9.0, 'unresolved', None, None), (11.0, 'unresolved', None, None),
        (11.0, 'date', None, None)]


def test_calendar_formats_and_ambiguous_slash():
    assert parse_numeric_v2('Review is required on 11 September 2025.')[0]['role'] == 'date'
    assert parse_numeric_v2('Review is required on Sept 11, 2025.')[0]['role'] == 'date'
    assert parse_numeric_v2('Review is required on May 11.')[0]['role'] != 'date'
    assert all(r['role'] == 'unresolved' for r in parse_numeric_v2(
        'The plan requires review of 9/11.'))
