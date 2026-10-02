from pathlib import Path
import os
from claim_graph import Claim, Scope, TemporalScope, claims_are_scope_compatible, numeric_claims_conflict
from contradiction_logic import InsightCard, RecurrenceTracker

def _claim(name, predicate, value, unit='GBP', level=None, modality='asserted'):
    return Claim(id=f'{name}-{predicate}-{value}', subject=name, predicate=predicate, value=value, unit=unit, scope=Scope(level=level), temporal_scope=TemporalScope(start_year=2027, end_year=2030), modality=modality)

def test_programme_total_is_not_per_project_contradiction():
    total = _claim('Fund','funding',80_000_000,level='programme')
    per_project = _claim('Fund','funding',1_580_000,level='per_project')
    assert not claims_are_scope_compatible(total, per_project)
    assert not numeric_claims_conflict(total, per_project)

def test_same_typed_claim_can_conflict():
    a = _claim('Fund','funding',80_000_000)
    b = _claim('Fund','funding',1_580_000)
    assert numeric_claims_conflict(a,b)

def test_different_predicates_are_not_numeric_contradictions():
    capacity = _claim('Programme','target_capacity',600_000,unit='installations')
    installers = _claim('Programme','installer_count',3_000,unit='installers')
    assert not numeric_claims_conflict(capacity, installers)

def test_recurrence_remains_priority_signal():
    card = InsightCard('x','x','','x')
    tracker = RecurrenceTracker({})
    tracker.store[tracker.get_fingerprint(card)] = 10
    card._memory_materialized = True
    assert tracker.get_boost(card) > 0

def test_no_process_global_api_key_in_app_source():
    root = Path(__file__).parents[1]
    app_path = root / 'src' / 'app.py' if (root / 'src' / 'app.py').exists() else root / 'app.py'
    source = open(app_path, encoding='utf-8').read()
    assert '_API_KEY = ""' not in source


def test_insight_card_has_semantic_finding_class():
    c = InsightCard("x", "", "", "")
    assert c.finding_class == "contradiction"

