"""Focused offline Phase 3A checks; no app import, corpus, or API calls."""
from __future__ import annotations

import builtins
import re
import socket
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from deterministic_miner import (
    _extract_numbers_from_sentence,
    _split_sentences,
    candidate_to_insight_card,
    mine_numeric_candidates,
)
from numeric_roles import classify_numeric_role, is_comparable_numeric_role


@pytest.fixture(autouse=True)
def offline_only(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('No network is permitted in Phase 3A tests')

    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(socket.socket, 'connect', forbidden)
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        assert name != 'app', 'app must not be imported by these tests'
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', guarded_import)


def role_of(text, number):
    start = text.index(number)
    return classify_numeric_role(text, start, start + len(number))


@pytest.mark.parametrize('text,number,expected', [
    ('12. The programme supports regional services.', '12', 'paragraph_index'),
    ('(12) The programme supports regional services.', '12', 'paragraph_index'),
    ('Paragraph 12 describes the programme.', '12', 'paragraph_index'),
    ('Bibliography 12 describes the programme.', '12', 'bibliography_index'),
    ('Reference 12 describes the programme.', '12', 'bibliography_index'),
    ('The programme is supported [12].', '12', 'citation_index'),
    ('The programme is supported [12, 15].', '15', 'citation_index'),
    ('Citation 12 describes the programme.', '12', 'citation_index'),
    ('Footnote 12 describes the programme.', '12', 'footnote_index'),
    ('The programme is supported.^12', '12', 'footnote_index'),
    ('On 2024-09-12 the programme opened.', '09', 'date'),
    ('On 12/09/2024 the programme opened.', '12', 'date'),
    ('On 12 September 2024 the programme opened.', '12', 'date'),
    ('On September 12, 2024 the programme opened.', '2024', 'date'),
    ('In September 2024 the programme opened.', '2024', 'date'),
    ('The programme begins in 2030.', '2030', 'date'),
    ('In 2030, the programme begins.', '2030,', 'date'),
    ('In 2030\nEmissions will decline.', '2030', 'date'),
    ('The programme begins in Q2.', '2', 'date'),
    ('COVID-19 affected the programme.', '19', 'identifier'),
    ('ISO 14001 covers the programme.', '14001', 'identifier'),
    ('Model 3 supports the programme.', '3', 'identifier'),
    ('The A320 supports the programme.', '320', 'identifier'),
    ('Version 2.1 supports the programme.', '2.1', 'version'),
    ('The v2.1.4 programme remains supported.', '4', 'version'),
    ('Release 2 supports the programme.', '2', 'version'),
    ('Section 2.1 describes the programme.', '2.1', 'section_reference'),
    ('See sec. 2 for the programme.', '2', 'section_reference'),
    ('See sections 2 and 3 for the programme.', '3', 'section_reference'),
    ('See § 2 for the programme.', '2', 'section_reference'),
    ('The 21st programme began yesterday.', '21', 'ordinal'),
])
def test_non_quantity_roles(text, number, expected):
    role = role_of(text, number)
    assert role == expected
    assert not is_comparable_numeric_role(role)


@pytest.mark.parametrize('label', [
    'Scope', 'Tier', 'Level', 'Module', 'Priority', 'Phase', 'Stage',
    'Type', 'Class', 'Category', 'Grade', 'Band', 'Group', 'Option', 'Scenario',
])
def test_categorical_labels_and_lists(label):
    assert role_of(f'{label} 2 describes the programme.', '2') == 'categorical'
    assert role_of(f'{label}-2 describes the programme.', '2') in {'identifier', 'categorical'}
    assert not is_comparable_numeric_role(role_of(f'{label} 1 and 2 apply.', '2'))


@pytest.mark.parametrize('text,number', [
    ('The programme serves 1900 households in 2030.', '1900'),
    ('The programme serves 2000 homes in 2030.', '2000'),
    ('The programme serves 1950 people in 2030.', '1950'),
    ('The programme operates in 1900 districts.', '1900'),
    ('The programme serves 1900 widgets.', '1900'),
    ('The programme spans 1900 hectares.', '1900'),
    ('The programme spans 1900 km.', '1900'),
    ('The programme costs $1900.', '1900'),
    ('The programme costs R1900.', '1900'),
    ('The programme costs GBP 1900.', '1900'),
    ('The programme costs usd 1900.', '1900'),
    ('The programme costs 2000 million.', '2000'),
    ('The programme costs 1900 yen.', '1900'),
    ('The programme costs £15.83 billion.', '£15.83 billion'),
    ('The programme costs 900 million.', '900 million'),
    ('The programme costs 500m.', '500m'),
    ('The programme covers 50,000 households.', '50,000'),
    ('The programme delivers 1.5GW.', '1.5'),
    ('The programme targets 7.5%.', '7.5%'),
    ('The programme targets 7.5 percent.', '7.5'),
    ('The programme targets 7.5 per cent.', '7.5'),
    ('The programme serves 12 households.', '12'),
    ('The programme supports 12 modules.', '12'),
    ('The measured level is 2.5.', '2.5'),
])
def test_nearby_valid_quantities(text, number):
    assert role_of(text, number) == 'quantity'
    assert is_comparable_numeric_role(role_of(text, number))


@pytest.mark.parametrize('template,a,b', [
    ('Paragraph {} describes the regional support programme.', '12', '24'),
    ('Bibliography {} describes the regional support programme.', '12', '24'),
    ('The regional support programme is documented [{}].', '12', '24'),
    ('Footnote {} describes the regional support programme.', '12', '24'),
    ('The programme was published on {}.', '12 September 2024', '25 September 2024'),
    ('The programme was published on {}.', '2024-09-12', '2024-10-25'),
    ('In {}, the regional programme begins.', '2024', '2030'),
    ('The programme responds to COVID-{} impacts.', '19', '22'),
    ('The programme supports version {} software.', '2.1', '3.7'),
    ('The programme uses section {} guidance.', '2', '7'),
    ('The programme uses sec. {} guidance.', '2', '7'),
    ('The {} programme supports regional delivery.', '21st', '32nd'),
    ('Scope {} emissions are included in the programme.', '2', '3'),
    ('Tier {} services are included in the programme.', '2', '3'),
    ('Level {} services are included in the programme.', '2', '3'),
    ('Module {} services are included in the programme.', '2', '3'),
    ('Priority {} services are included in the programme.', '2', '3'),
    ('{}. The programme supports regional services.', '12', '24'),
])
def test_miner_rejects_non_quantity_mutations(template, a, b):
    assert mine_numeric_candidates(template.format(a) + '\n' + template.format(b)) == []


@pytest.mark.parametrize('a,b', [
    ('1900 households', '900 households'), ('2000 homes', '1000 homes'),
    ('1950 widgets', '1800 widgets'), ('1900 people', '900 people'),
    ('1900 hectares', '900 hectares'), ('$1900', '$900'),
    ('GBP 1900', 'GBP 900'), ('£15.83 billion', '£9.75 billion'),
    ('R1900', 'R900'), ('50,000 homes', '20,000 homes'),
    ('900 million', '500 million'), ('7.5%', '12.5%'),
    ('7.5 percent', '12.5 percent'), ('7.5 per cent', '12.5 per cent'),
    ('1.5 GW', '2.5 GW'), ('1.5GW', '2.5GW'), ('2.5 units', '5.5 units'),
])
def test_miner_preserves_same_year_quantities(a, b):
    text = f'The programme delivers {a} in 2030.\nThe programme delivers {b} in 2030.'
    candidates = mine_numeric_candidates(text)
    assert len(candidates) == 1
    assert candidates[0]['numeric_role_a'] == candidates[0]['numeric_role_b'] == 'quantity'
    for side in ('a', 'b'):
        candidate = candidates[0]
        assert text[candidate[f'number_start_{side}']:candidate[f'number_end_{side}']] == candidate[f'number_{side}']


def test_extraction_keeps_non_quantities_and_temporal_fields():
    text = 'Scope 2 serves 1900 households with 7.5% coverage by 2030.'
    records = {n['raw']: n for n in _extract_numbers_from_sentence(text)}
    assert set(records) == {'2', '1900', '7.5%', '2030'}
    assert records['2']['numeric_role'] == 'categorical'
    assert records['2']['comparable'] is False
    assert records['1900']['comparable'] is True
    assert records['1900']['is_year'] is False
    assert records['2030']['is_year'] is True
    assert records['2030']['comparable'] is False
    assert all(n['year'] == 2030 for n in records.values())
    assert _extract_numbers_from_sentence('The programme serves 1950 households.')[0]['year'] is None


def test_comma_separated_citations_are_separate_non_quantity_records():
    numbers = _extract_numbers_from_sentence('The programme is documented [12,24].')
    assert [n['value'] for n in numbers] == [12, 24]
    assert all(n['numeric_role'] == 'citation_index' and not n['comparable'] for n in numbers)


def test_scaled_yearlike_quantities_do_not_create_temporal_anchors():
    numbers = _extract_numbers_from_sentence('The programme provides 2000 million in funding.')
    assert len(numbers) == 1
    assert numbers[0]['comparable'] and numbers[0]['year'] is None


def test_roles_do_not_change_when_span_includes_units():
    for sentence in ('The total is £1900.', 'The total is 2000 million.', 'The total is 7.5%.'):
        number = _extract_numbers_from_sentence(sentence)[0]
        digits = re.search(r'\d+(?:,\d{3})*(?:\.\d+)?', number['raw'])
        assert digits is not None
        assert classify_numeric_role(sentence, number['start'] + digits.start(),
                                     number['start'] + digits.end()) == number['numeric_role']


def test_offsets_after_stripping():
    document = ' \tThe programme delivers £15.83 billion.  More detail follows.\n  The programme delivers £9.75 billion.  '
    for sentence, offset in _split_sentences(document):
        assert document[offset:offset + len(sentence)] == sentence
        for number in _extract_numbers_from_sentence(sentence, offset):
            assert document[number['start']:number['end']] == number['raw']
            assert number['pos'] == number['start']


def test_overlapping_line_and_sentence_are_not_a_pair():
    document = 'Intro. The programme delivers 50 units and funds 100 units.'
    assert len(_split_sentences(document)) == 2  # contained fallback really exists
    assert mine_numeric_candidates(document) == []


def test_duplicate_assertions_are_not_a_pair():
    sentence = 'The programme delivers 50 units and funds 100 units.'
    assert mine_numeric_candidates(sentence + '\n' + sentence) == []


def test_duplicate_source_representations_only_emit_once():
    text = ('Intro. The programme delivers 50 units.\n'
            'Intro. The programme delivers 100 units.')
    assert len(mine_numeric_candidates(text)) == 1


class Recorder:
    def __init__(self):
        self.events = []

    def record(self, stage, **event):
        self.events.append((stage, event))


def test_trace_is_passive_and_records_before_cap():
    text = '\n'.join(f'The programme delivers {n} units.' for n in (50, 100, 200))
    trace = Recorder()
    result = mine_numeric_candidates(text, max_pairs=1, discovery_trace=trace)
    assert result == mine_numeric_candidates(text, max_pairs=1)
    assert len([e for stage, e in trace.events if stage == 'miner_candidates_pre_cap']) == 3

    class BrokenRecorder:
        def record(self, *args, **kwargs):
            raise RuntimeError('diagnostic sink failed')

    assert mine_numeric_candidates(text, max_pairs=1, discovery_trace=BrokenRecorder()) == result


def test_trace_records_role_and_pair_rejections():
    trace = Recorder()
    mine_numeric_candidates('Scope 2 emissions are included.\nScope 3 emissions are included.', discovery_trace=trace)
    assert any(stage == 'numeric_role' and e['data']['numeric_role'] == 'categorical'
               for stage, e in trace.events)
    mine_numeric_candidates('Intro. The programme delivers 50 units and funds 100 units.', discovery_trace=trace)
    assert any(e['data'].get('reason') == 'overlapping_source' for _, e in trace.events)


def test_existing_trajectory_guard_is_preserved():
    text = 'The programme delivers 60% by 2023.\nThe programme delivers 95% by 2030.'
    assert mine_numeric_candidates(text) == []


def test_card_defense_rejects_explicit_category_values():
    candidate = dict(sentence_a='Scope 2 emissions are included.', sentence_b='Scope 3 emissions are included.',
                     number_a='2', number_b='3', value_a=2, value_b=3,
                     numeric_role_a='quantity', numeric_role_b='quantity', context_similarity=0.8)
    with pytest.raises(ValueError, match='non-comparable'):
        candidate_to_insight_card(candidate)


def test_card_defense_rejects_overlapping_source():
    candidate = dict(sentence_a='The programme delivers 50 units and funds 100 units.',
                     sentence_b='The programme delivers 50 units and funds 100 units.',
                     position_a=0, position_b=0)
    with pytest.raises(ValueError, match='overlapping_source'):
        candidate_to_insight_card(candidate)


def test_card_defense_uses_exact_span_with_repeated_numbers():
    a, b = 'Scope 2 covers 2 households.', 'Scope 3 covers 3 households.'
    candidate = dict(sentence_a=a, sentence_b=b, number_a='2', number_b='3',
                     value_a=2, value_b=3, position_a=0, position_b=100,
                     number_start_a=a.index('2'), number_start_b=100 + b.index('3'),
                     numeric_role_a='quantity', numeric_role_b='quantity', context_similarity=0.8)
    with pytest.raises(ValueError, match='non-comparable'):
        candidate_to_insight_card(candidate)


def test_valid_card_remains_compatible():
    candidate = mine_numeric_candidates('The programme provides 900 million.\nThe programme provides 500 million.')[0]
    card = candidate_to_insight_card(candidate)
    assert card.candidate_origin == 'miner'
    assert card._structural_claim_a['value'] == 900_000_000
    assert card._structural_claim_b['value'] == 500_000_000


def test_invalid_spans_fail_closed():
    assert classify_numeric_role('abc', 0, 3) == 'unknown'
    assert classify_numeric_role('123', -1, 3) == 'unknown'
    assert classify_numeric_role('123', 0, 4) == 'unknown'
    assert not is_comparable_numeric_role('unknown')


def test_line_of_effort_number_is_not_a_comparable_quantity():
    from numeric_roles import classify_numeric_role, is_comparable_numeric_role
    text = "Line of Effort 4: Supercharge the U.S. Defense Industrial Base"
    start = text.index("4")
    role = classify_numeric_role(text, start, start + 1)
    assert role == "section_reference"
    assert is_comparable_numeric_role(role) is False
