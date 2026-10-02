"""Offline production-function tests: no app import, API, gold edits or thresholds."""
import ast
import copy
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from unittest.mock import Mock
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from contradiction_logic import InsightCard, chunk_text, CHUNK_OVERLAP
from discovery_trace import DiscoveryTrace, trace_call, trace_card, card_trace_id
from gates import _has_dual_contradiction_grounding
from signal_proposals import SignalProposal, propose_delivery_risk, propose_external_critique

def functions(*names, **extra):
    tree = ast.parse((ROOT / 'app.py').read_text(encoding='utf-8'))
    env = dict(InsightCard=InsightCard, trace_call=trace_call, trace_card=trace_card,
               card_trace_id=card_trace_id, re=re, json=json,
               _has_dual_contradiction_grounding=_has_dual_contradiction_grounding,
               _safe_verify_mechanism=Mock(side_effect=AssertionError('unexpected mechanism fallback')))
    env.update(extra)
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert len(nodes) == len(names)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(ROOT / 'app.py'), 'exec'), env)
    return env

NAMES = ('_signal_proposal_to_card', '_signal_evidence_valid', '_is_signal_card',
         '_signal_contract_filter', '_ground_card')

@pytest.mark.parametrize('kind,text', [
    ('delivery_risk', 'The target requires 40 clinics. Insufficient funding limits the clinic programme to 20 clinics.'),
    ('external_critique', 'Independent analysis finds the policy target unrealistic because the delivery plan lacks staff.'),
])
def test_valid_localized_signal_survives_own_contract(kind, text):
    env = functions(*NAMES)
    p = SignalProposal('positive', kind, kind, text, 'source claim', .8)
    card = env['_signal_proposal_to_card'](p, text)
    assert env['_signal_evidence_valid'](card, text)
    assert env['_signal_contract_filter']([card], text) == [card]
    env['_has_dual_contradiction_grounding'] = Mock(side_effect=AssertionError('signal cannot use generic digits'))
    assert env['_ground_card'](card, {}, text, {}) is True
    env['_safe_verify_mechanism'].assert_not_called()

@pytest.mark.parametrize('kind', ['delivery_risk','external_critique'])
def test_invalid_signal_is_terminal_even_if_generic_predicates_would_pass(kind, tmp_path):
    env = functions(*NAMES)
    doc = 'Annual report 2024. Contents 2 3 4 6. No relevant source assertion here.'
    card = env['_signal_proposal_to_card'](SignalProposal('bad',kind,kind,doc,'hypothesis',.8),doc)
    assert _has_dual_contradiction_grounding(card,doc)
    env['_has_dual_contradiction_grounding'] = Mock(side_effect=AssertionError('must not rescue invalid signal'))
    tr = DiscoveryTrace(tmp_path/'trace.jsonl',case_id='negative',document_text=doc)
    assert env['_ground_card'](card,{},doc,{},discovery_trace=tr) is False
    assert env['_signal_contract_filter']([card],doc,tr) == []
    env['_safe_verify_mechanism'].assert_not_called()
    events=[json.loads(x) for x in tr.path.read_text(encoding='utf-8').splitlines()]
    decision=next(e for e in events if e['stage']=='grounding')
    assert decision['data']['reason']=='invalid_signal_evidence_terminal'
    assert decision['data']['predicates']=={'signal_evidence_valid':False,'dual_contradiction_grounding':None,'safe_verify_mechanism':None}

def test_missing_metadata_unknown_class_mismatch_and_changed_evidence_reject():
    env=functions(*NAMES)
    text='The deployment target requires staff. Insufficient funding constrains the plan.'
    original=env['_signal_proposal_to_card'](SignalProposal('x','delivery_risk','delivery_risk',text,'x'),text)
    assert env['_signal_evidence_valid'](original,text)
    for mutate in (lambda c:setattr(c,'_signal_proposal',None),
                   lambda c:c._signal_proposal.update(finding_class='unknown'),
                   lambda c:setattr(c,'finding_class','contradiction'),
                   lambda c:c._signal_proposal.update(source_span='different evidence')):
        c=copy.deepcopy(original); mutate(c)
        assert not env['_ground_card'](c,{},text,{})

def test_generic_grounding_keeps_short_circuit_and_records_skips(tmp_path):
    env=functions(*NAMES)
    c=InsightCard('budget','10 20','','')
    doc='10 20'
    assert env['_ground_card'](c,{},doc,{})
    env['_safe_verify_mechanism'].assert_not_called()
    env['_has_dual_contradiction_grounding']=lambda *a:False
    env['_safe_verify_mechanism']=Mock(return_value=(True,'heuristic_weak','x'))
    assert env['_ground_card'](c,{},doc,{})
    assert env['_safe_verify_mechanism'].call_count==1

def test_pass1_records_both_fields_chunk_offsets_and_raw_response(tmp_path):
    payload={'policy_instruments':[{'name':'Clinic plan','description':'Insufficient staffing', 'source_quote':'clinic'}]}
    env=functions('run_pass1', chunk_text=chunk_text, CHUNK_OVERLAP=CHUNK_OVERLAP,
        get_grounding_budget=lambda m:1000, PROMPT_SAFETY_MARGIN=0,
        PASS1_PROMPT='{text}', TEMPERATURE_PASS1=.3, MAX_TOKENS_STANDARD=100,
        PASS1_WHOLE_DOC_MAX_TOKENS=100, make_api_call=lambda *a,**k:json.dumps(payload),
        _get_content=lambda x:x, _strip_prose=lambda x:x, extract_json_from_response=json.loads,
        time=SimpleNamespace(sleep=lambda n:None))
    text='clinic abcde '*8
    tr=DiscoveryTrace(tmp_path/'pass1.jsonl',case_id='P1',document_text=text)
    out=list(env['run_pass1'](text,None,'fake',None,None,max_chars=40,discovery_trace=tr))
    assert out and all(row[-1]['policy_instruments']==payload['policy_instruments'] for row in out)
    events=[json.loads(x) for x in tr.path.read_text(encoding='utf-8').splitlines()]
    serialized=json.dumps(events)
    assert 'Insufficient staffing' in serialized and 'Clinic plan' in serialized
    assert 'raw_content' in serialized and 'pass1:2' in serialized
    # Trace never alters the returned parsed data or chunking.
    out2=list(env['run_pass1'](text,None,'fake',None,None,max_chars=40))
    assert out==out2

def test_trace_failure_does_not_change_acceptance():
    class Broken:
        def __getattr__(self,n): raise RuntimeError('broken recorder')
    env=functions(*NAMES)
    doc='The target requires nurses. Insufficient staff prevents deployment.'
    card=env['_signal_proposal_to_card'](SignalProposal('x','delivery_risk','delivery_risk',doc,'x'),doc)
    assert env['_ground_card'](card,{},doc,{},discovery_trace=Broken())


def test_early_dedup_preserves_predicate_short_circuit(tmp_path):
    env=functions('_stem', '_stemmed_tokens', '_jaccard', '_early_dedup_cards',
                  _mechanism_jaccard=Mock(side_effect=AssertionError('must short circuit')))
    a=InsightCard('Same programme', 'Identical programme description', '', '')
    b=copy.deepcopy(a)
    trace=DiscoveryTrace(tmp_path/'early.jsonl',case_id='early')
    assert env['_early_dedup_cards']([a,b],{},discovery_trace=trace)==[a]
    env['_mechanism_jaccard'].assert_not_called()
    rows=[json.loads(x) for x in trace.path.read_text(encoding='utf-8').splitlines()]
    removed=next(e for e in rows if e['status']=='removed')
    assert removed['data']['reason']=='lexical_similarity'
    assert removed['data']['mechanism_similarity'] is None

def test_pipeline_routes_signals_through_terminal_filter_before_dedup():
    source=(ROOT/'app.py').read_text(encoding='utf-8')
    tree=ast.parse(source)
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_pass2_adversarial')
    calls=[n for n in ast.walk(fn) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)]
    signal_line=min(n.lineno for n in calls if n.func.id=='_signal_contract_filter')
    dedup_line=min(n.lineno for n in calls if n.func.id=='_early_dedup_cards')
    assert signal_line<dedup_line
    assert any(n.func.id=='_ground_card' for n in calls)
    assert 'card._evidence_excerpt = card._evidence_excerpt or doc_text[:2000]' not in source
