"""Public packaging checks using invented text and authored outputs, not models."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

def test_claim_pair_evaluator_on_authored_synthetic_example(tmp_path):
    output = tmp_path/'scores.json'
    subprocess.run([
        sys.executable, '-B', str(ROOT/'tools/evaluate_llm_benchmark.py'),
        '--gold', str(ROOT/'examples/synthetic_gold.jsonl'),
        '--predictions', str(ROOT/'examples/synthetic_saved_findings.jsonl'),
        '--out', str(output),
    ], cwd=tmp_path, check=True, capture_output=True)
    scores = json.loads(output.read_text(encoding='utf-8'))
    assert (scores['cases'], scores['tp'], scores['fp'], scores['fn'], scores['tn']) == (2, 1, 0, 0, 1)
    assert scores['api']['total_calls'] == 0

def test_stage_scorer_configuration_preserves_matching_and_misses(tmp_path):
    text = 'The fictional plan requires 40 clinics. Only 20 clinics are available.'
    doc = tmp_path/'DEMO.pipeline_doc.txt'
    doc.write_text(text, encoding='utf-8')
    gold = tmp_path/'gold.jsonl'
    gold.write_text(json.dumps({'case_id':'DEMO','status':'ADJUDICATED','findings':[
        {'finding_id':'DEMO-F1','label':'delivery_risk','spans':[
            {'role':'requirement','start':0,'end':38},
            {'role':'availability','start':39,'end':len(text)},
        ]}]}), encoding='utf-8')
    pred = tmp_path/'findings.jsonl'
    output = tmp_path/'scores.json'
    env = os.environ.copy()
    env.update(HORIZONSEED_STAGE_GOLD=str(gold), HORIZONSEED_STAGE_PREDICTIONS=str(pred),
               HORIZONSEED_STAGE_DOCS=str(tmp_path), HORIZONSEED_STAGE_OUT=str(output))
    for evidence, expected in ((text, (1,0,0)), ('Unrelated garden report.', (0,1,1))):
        pred.write_text(json.dumps({'case_id':'DEMO','status':'success','predicted_findings':[
            {'title':'Invented fixture','finding_class':'delivery_risk','evidence_excerpt':evidence}
        ]}), encoding='utf-8')
        subprocess.run([sys.executable, '-B', str(ROOT/'phase3/score_stage_attributes.py')],
                       cwd=tmp_path, env=env, check=True, capture_output=True)
        totals = json.loads(output.read_text(encoding='utf-8'))['totals']
        assert (totals['id_tp'], totals['id_fn'], totals['id_fp']) == expected
