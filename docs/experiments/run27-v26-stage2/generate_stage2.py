import argparse,hashlib,importlib.util,json,sys
from pathlib import Path
SEED='hs-run27-v26-request-schedule-v1-20261212'; MANIFEST='b3f3b613cc506a5c417cae7eba29b48dc62516fc2443752e5df661036580adf7'
WHOLE='47030c5fe33f7399feeddbce3a550cf3e30425ee87f322b7fe9143a1dfee3ead'; PREFIX=('ca725f4c','8f8198b0','1b107924','1d420577','e6d9fe7b')
HALT={'transport_failure_rate':'Above 10%; evaluate from 20 requests; use all until 50 then rolling 50; connection/timeout/HTTP failure, unparseable separate; at 20, 3 halt and 2 do not.','finish_reason_length_rate':'Above 5% among completed responses after 30.','consecutive_failure_count':'5 consecutive failed scheduled requests.','http_429_5xx_count':'10 cumulative HTTP 429 or 5xx.','response_model_change':'Any change from exact expected response_model.','endpoint_terms_change':'Any change; preserve before/after provider model and terms snapshots with URL, retrieval date, hash; provider announcement also halts.'}
VALID={'chunked':'All five chunk calls in that document-repeat must be valid.','whole_document':'Single whole-document call valid; mode failures are independent.','plant_cell_mode':'15 repeats per mode; >=12 valid (80%) or unanalyzable.','single_items':'C1/C2/C3/BASELINE: 3 repeats per mode; >=2 valid or unanalyzable.','scoring':'Per-placement proportion across valid repeats separately by mode, averaged within cell; report valid repeats and contributing placements.','dependence':'Repeats are dependent, not independent trials; non-detection only for valid repeat.'}
def H(b): return hashlib.sha256(b).hexdigest()
def runner(p):
 s=importlib.util.spec_from_file_location('pilot_runner_unchanged',p);m=importlib.util.module_from_spec(s);sys.modules[s.name]=m;s.loader.exec_module(m);return m
def check_baseline_rows(fr,man,prep,r):
 e=next(x for x in man['documents'] if x['id']=='BASELINE')
 doc=(fr/'documents'/e['filename']).read_bytes().decode()
 values=prep['context']['template_inputs']; template=prep['source']['template']
 whole=template.format(**{**values,'text':doc})
 assert H(whole.encode())==WHOLE
 spans=[(s,min(len(doc),s+r.CHUNK_CAP)) for s in range(0,len(doc),r.CHUNK_STRIDE)]
 assert len(spans)==5
 for i,(start,end) in enumerate(spans):
  prompt=template.format(**{**values,'text':doc[start:end]})
  assert H(prompt.encode()).startswith(PREFIX[i])

def build(repo,src,ctx,out):
 fr=repo/'docs/experiments/run27-v26-fixtures'; raw=(fr/'manifest.json').read_bytes(); assert H(raw)==MANIFEST
 man=json.loads(raw); r=runner(repo/'tools/run27_pilot_runner.py'); cp=ctx/'docs/experiments/pass1-contexts/run27-current-source-one-worker/context.json'; prep=r.build_inputs(src,cp,ctx)
 check_baseline_rows(fr,man,prep,r)
 assert prep['inputs']['whole-document']['prompt_sha256']==WHOLE and prep['inputs']['whole-document']['prompt_chars']==71308
 for i,p in enumerate(PREFIX):
  x=prep['inputs'][f'chunk-{i}']; assert x['prompt_sha256'].startswith(p) and x['prompt_chars']==(24288,24288,24288,24288,12428)[i]
 prompts={}; rows=[]
 for e in man['documents']:
  raw=(fr/'documents'/e['filename']).read_bytes(); assert H(raw)==e['sha256']; doc=raw.decode()
  spans=[(s,min(len(doc),s+r.CHUNK_CAP)) for s in range(0,len(doc),r.CHUNK_STRIDE)]; assert len(spans)==5
  for rep in range(1,4):
   for mode in ('chunked','whole_document'):
    items=[(str(i),z,doc[z[0]:z[1]]) for i,z in enumerate(spans)] if mode=='chunked' else [('whole',(0,len(doc)),doc)]
    for ci,z,t in items:
     prompt=prep['source']['template'].format(**{**prep['context']['template_inputs'],'text':t}); ph=H(prompt.encode()); prompts.setdefault(ph,prompt)
     ident=f'{e["id"]}|rep{rep}|{mode}|{ci}'; rows.append({'identity':ident,'doc_id':e['id'],'doc_sha256':e['sha256'],'repeat':rep,'mode':mode,'chunk_index':ci,'chunk_span':list(z),'prompt_sha256':ph,'prompt_chars':len(prompt)})
 assert len(rows)==972 and len({x['identity'] for x in rows})==972
 rows.sort(key=lambda x:(H((SEED+'\0'+x['identity']).encode()),x['identity']))
 for i,x in enumerate(rows,1): x['schedule_order']=i; x['sort_digest']=H((SEED+'\0'+x['identity']).encode())
 assert sum(x['mode']=='chunked' for x in rows)==810 and sum(x['mode']=='whole_document' for x in rows)==162
 if out.exists(): raise RuntimeError('output directory exists')
 (out/'prompts').mkdir(parents=True)
 for k,v in prompts.items(): (out/'prompts'/(k+'.txt')).write_text(v,encoding='utf-8')
 sch={'seed':SEED,'hard_cap':972,'counts':{'documents':54,'repeats':3,'chunked':810,'whole_document':162,'total':972},'sort':'ascending SHA256(seed + NUL + identity), identity tie-break','identity':'doc_id|repN|mode|chunk_index; whole index=whole','requests':rows,'request_to_repeat_grouping':'chunked repeat valid only if all five chunk calls valid; whole repeat uses its single call','request_header':{'configured_model':r.MODEL,'expected_response_model':'private/nvidia/nemotron-3.5-super-120b-a12b','temperature':r.TEMPERATURE,'max_output_tokens':r.MAX_OUTPUT_TOKENS,'json_mode':True,'extra_body':r.EXTRA_BODY,'top_p':'omitted','seed':'unset','max_retries':0,'base_url':r.API_BASE_URL,'application_rate_limit_rpm':40},'halt_thresholds_source':'PR #25 amendment 2026-12-11','halt_thresholds':HALT,'validity_source':'PR #25 pilot-review amendment 2026-12-11','validity_rules':VALID}
 sb=(json.dumps(sch,ensure_ascii=False,indent=2)+'\n').encode(); (out/'request-schedule.json').write_bytes(sb)
 ix={'unique_prompts':len(prompts),'prompts':[{'prompt_sha256':k,'characters':len(v),'utf8_bytes':len(v.encode()),'path':'prompts/'+k+'.txt'} for k,v in sorted(prompts.items())],'requests':[{k:x[k] for k in ('identity','doc_id','doc_sha256','mode','chunk_index','chunk_span','prompt_sha256','prompt_chars')} for x in rows]}
 ib=(json.dumps(ix,ensure_ascii=False,indent=2)+'\n').encode(); (out/'context-index.json').write_bytes(ib)
 report={'status':'GENERATED_NOT_EXECUTED','schedule_sha256':H(sb),'context_index_sha256':H(ib),'unique_prompt_count':len(prompts),'prompt_storage_bytes':sum(len(v.encode()) for v in prompts.values()),'baseline_cross_check':'PASS','counts':{'chunked':810,'whole_document':162,'total':972}}
 (out/'generation-report.json').write_text(json.dumps(report,indent=2)+'\n'); print(json.dumps(report,sort_keys=True))
def main():
 p=argparse.ArgumentParser()
 for x in ('repo','source-root','context-root','out'): p.add_argument('--'+x,type=Path,required=True)
 a=p.parse_args(); build(a.repo.resolve(),a.source_root.resolve(),a.context_root.resolve(),a.out.resolve())
if __name__=='__main__': main()
