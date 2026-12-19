"""Exercise the actual app pipeline with local model stubs and isolated state.

These are wiring/acceptance tests, NOT a live corpus evaluation.
"""
import importlib
import importlib.util
import json
import socket
import sys
from collections import OrderedDict
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from discovery_trace import DiscoveryTrace
from state_store import StateStore

@pytest.fixture
def app(monkeypatch, tmp_path):
    def forbidden(*a, **k): raise AssertionError('No network in offline pipeline test')
    monkeypatch.setattr(socket.socket, 'connect', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setitem(sys.modules, 'sentence_transformers', None)
    spec=importlib.util.spec_from_file_location('_phase3_runner_mock', ROOT/'tools/run_horizonseed_llm_benchmark.py')
    runner=importlib.util.module_from_spec(spec); spec.loader.exec_module(runner)
    runner._install_streamlit_mock()
    st=sys.modules['streamlit']
    st.button.return_value=False
    st.file_uploader.return_value=None
    st.text_input.return_value=''
    st.text_area.return_value=''
    monkeypatch.setattr(StateStore,'from_environment',classmethod(lambda cls, **kw: cls.benchmark(tmp_path,'import-only')))
    monkeypatch.delitem(sys.modules,'app',raising=False)
    hz=importlib.import_module('app')
    monkeypatch.setattr(hz, '_record_judge_calibration', lambda *a,**k:None)
    monkeypatch.setattr(hz, 'verify_anchor', lambda *a,**k:'RELEVANT')
    monkeypatch.setattr(hz, 'classify_combined', lambda *a,**k:('INTERNAL','validation_mismatch'))
    monkeypatch.setattr(hz, 'run_pass3_scenario', lambda *a,**k:False)
    def response(*args,**kwargs):
        prompt=args[2]
        if 'FINDING 1:' in prompt:
            dims={k:100 for k in ('internal_grounding','logical_conflict','materiality','specificity','defensibility')}
            data={str(i):dims for i in range(1,6)}
        elif '"rank"' in prompt:
            data={'rank':[1,2,3,4,5]}
        else:
            data={'insights':[]}
        return {'choices':[{'message':{'content':json.dumps(data)}}]}
    monkeypatch.setattr(hz,'make_api_call',response)
    # Isolate signal acceptance while retaining actual grounding, judge gates,
    # dedup, scoring and finalization. Numeric paths have separate regressions.
    import candidate_merge, deterministic_miner
    hz._phase3_real_miner = deterministic_miner.mine_numeric_candidates
    monkeypatch.setattr(candidate_merge,'propose_and_filter',lambda *a,**k:([],{}))
    monkeypatch.setattr(deterministic_miner,'mine_numeric_candidates',lambda *a,**k:[])
    return hz

def run(app, text, tmp_path, label, recorder):
    store=StateStore.benchmark(tmp_path,label)
    app.st.session_state['recurrence_store']={}
    state=app.ThreadSafeAPIState(OrderedDict(),0,0,100000)
    counters={}
    cards=app.run_pass2_adversarial(text,{},None,None,state,
          max_workers=1,swarm_enabled=False,memory_path=str(store.memory_path),
          doc_id='fixture',trace=counters,state_store=store,discovery_trace=recorder)
    return cards,counters

@pytest.mark.parametrize('text,kind',[
    ('The deployment target requires 40 clinics. Insufficient funding limits the clinic programme to 20 clinics.','delivery_risk'),
    ('Independent analysis finds the deployment target unrealistic. The study raises concerns about the 40 planned clinics versus 20 available clinics.','external_critique'),
])
def test_valid_signal_reaches_final_with_traced_untraced_parity(app,tmp_path,text,kind):
    trace=DiscoveryTrace(tmp_path/'trace.jsonl',case_id='fixture',document_text=text)
    cards,counters=run(app,text,tmp_path,'traced',trace)
    plain,plain_counts=run(app,text,tmp_path,'plain',None)
    class Broken:
        def __getattr__(self,name): raise OSError('recorder unavailable')
    broken,broken_counts=run(app,text,tmp_path,'broken',Broken())
    def snapshot(cs): return [(c.title,c.finding_class,c._evidence_excerpt,c._confidence_score) for c in cs]
    assert snapshot(cards)==snapshot(plain)==snapshot(broken)
    assert counters==plain_counts==broken_counts
    # The stub deliberately returns no judge dimensions for these signal
    # prompts. A missing/errored judge is now unscored, never a synthetic 0.60
    # pass-through and never a shipped finding.
    assert cards == []
    assert len(app.st.session_state.get('unscored_findings', [])) == 1
    assert app.st.session_state['unscored_findings'][0]._publication_status == 'unscored'
    assert app.st.session_state['run_degraded'] is True
    events=[json.loads(line) for line in trace.path.read_text(encoding='utf-8').splitlines()]
    assert any(e['stage']=='grounding' and e['data']['branch']=='signal_contract' for e in events)
    assert any(e['stage']=='judge_batch_input' for e in events)
    assert any(e['stage']=='judge_decision' and e['status']=='unscored' for e in events)
    assert not any(e['stage']=='final' and e['status']=='kept' for e in events)

def test_invalid_signal_dies_before_dedup_and_judge(app,tmp_path):
    text=('Annual report 2024. Contents 2 3 4 6. '+'Background material. '*110+
          'The deployment target requires clinics. Insufficient funding constrains the programme.')
    trace=DiscoveryTrace(tmp_path/'invalid.jsonl',case_id='invalid',document_text=text)
    cards,counters=run(app,text,tmp_path,'invalid',trace)
    assert cards==[] and counters['n_after_signal_contract']==0
    events=[json.loads(line) for line in trace.path.read_text(encoding='utf-8').splitlines()]
    rejects=[e for e in events if e['stage']=='signal_contract' and e['status']=='rejected']
    assert len(rejects)==1 and rejects[0]['data']['reason']=='invalid_signal_evidence_terminal'
    assert not any(e['stage']=='judge_batch_input' for e in events)


def test_valid_numeric_candidate_retains_lineage_to_final(app,tmp_path,monkeypatch):
    import deterministic_miner
    monkeypatch.setattr(deterministic_miner,'mine_numeric_candidates',app._phase3_real_miner)
    text='The programme allocates £100 million in 2030.\nThe programme allocates £200 million in 2030.'
    trace=DiscoveryTrace(tmp_path/'numeric.jsonl',case_id='numeric',document_text=text)
    cards,counters=run(app,text,tmp_path,'numeric',trace)
    # The offline judge stub returns no usable score for this miner card.
    # Preserve it as unscored diagnostics, but never ship it on a fallback score.
    assert cards == []
    assert len(app.st.session_state.get('unscored_findings', [])) == 1
    assert app.st.session_state['unscored_findings'][0].candidate_origin == 'miner'
    assert app.st.session_state['unscored_findings'][0]._publication_status == 'unscored'
    events=[json.loads(line) for line in trace.path.read_text(encoding='utf-8').splitlines()]
    proposal=next(e for e in events if e['stage']=='miner_candidates_pre_cap')
    unscored=next(e for e in events if e['stage']=='judge_decision' and e['status']=='unscored')
    assert proposal['item_id'] in unscored['data'].get('proposal_ids', [])
    assert proposal['data']['rank']==1 and proposal['data']['proposer']=='legacy_numeric'
