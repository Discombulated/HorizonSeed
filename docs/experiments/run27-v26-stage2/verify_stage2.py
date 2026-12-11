import argparse,hashlib,importlib.util,json,sys
from pathlib import Path
SEED='hs-run27-v26-request-schedule-v1-20261212'; MANIFEST='b3f3b613cc506a5c417cae7eba29b48dc62516fc2443752e5df661036580adf7'
def H(b): return hashlib.sha256(b).hexdigest()
def load(p):
 s=importlib.util.spec_from_file_location('pilot_runner_verifier',p);m=importlib.util.module_from_spec(s);sys.modules[s.name]=m;s.loader.exec_module(m);return m
WHOLE='47030c5fe33f7399feeddbce3a550cf3e30425ee87f322b7fe9143a1dfee3ead'; PREFIX=('ca725f4c','8f8198b0','1b107924','1d420577','e6d9fe7b')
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
def verify(repo,src,ctx,out):
 fr=repo/'docs/experiments/run27-v26-fixtures'; raw=(fr/'manifest.json').read_bytes(); assert H(raw)==MANIFEST; man=json.loads(raw)
 r=load(repo/'tools/run27_pilot_runner.py'); prep=r.build_inputs(src,ctx/'docs/experiments/pass1-contexts/run27-current-source-one-worker/context.json',ctx)
 check_baseline_rows(fr,man,prep,r)
 assert prep['inputs']['whole-document']['prompt_sha256']=='47030c5fe33f7399feeddbce3a550cf3e30425ee87f322b7fe9143a1dfee3ead'
 sch=json.loads((out/'request-schedule.json').read_text()); ix=json.loads((out/'context-index.json').read_text()); expected=[]; prompts={}
 for e in man['documents']:
  raw=(fr/'documents'/e['filename']).read_bytes(); assert H(raw)==e['sha256']; doc=raw.decode()
  spans=[(s,min(len(doc),s+r.CHUNK_CAP)) for s in range(0,len(doc),r.CHUNK_STRIDE)]; assert len(spans)==5
  for rep in range(1,4):
   for mode in ('chunked','whole_document'):
    items=[(str(i),z,doc[z[0]:z[1]]) for i,z in enumerate(spans)] if mode=='chunked' else [('whole',(0,len(doc)),doc)]
    for ci,z,t in items:
     p=prep['source']['template'].format(**{**prep['context']['template_inputs'],'text':t}); ph=H(p.encode()); prompts[ph]=p; ident=f'{e["id"]}|rep{rep}|{mode}|{ci}'
     expected.append((H((SEED+'\0'+ident).encode()),ident,ph,list(z),e['sha256'],len(p)))
 expected.sort(key=lambda x:(x[0],x[1])); actual=sch['requests']; assert len(actual)==972
 assert [(x['sort_digest'],x['identity']) for x in actual]==[(x[0],x[1]) for x in expected]
 ixrows={x['identity']:x for x in ix['requests']}
 for d,ident,ph,z,dh,n in expected:
  a=next(x for x in actual if x['identity']==ident); q=ixrows[ident]
  assert (a['prompt_sha256'],a['chunk_span'],a['doc_sha256'],a['prompt_chars'])==(ph,z,dh,n); assert q['prompt_sha256']==ph and q['chunk_span']==z
  b=(out/'prompts'/(ph+'.txt')).read_bytes(); assert H(b)==ph and b.decode()==prompts[ph]
 assert len(prompts)==ix['unique_prompts']; assert sum(x['mode']=='chunked' for x in actual)==810; assert sum(x['mode']=='whole_document' for x in actual)==162
 print(json.dumps({'status':'PASS','requests':972,'chunked':810,'whole_document':162,'documents':54,'unique_prompts':len(prompts),'order_and_prompt_hashes_recomputed':True},sort_keys=True))
def main():
 p=argparse.ArgumentParser()
 for x in ('repo','source-root','context-root','out'): p.add_argument('--'+x,type=Path,required=True)
 a=p.parse_args(); verify(a.repo.resolve(),a.source_root.resolve(),a.context_root.resolve(),a.out.resolve())
if __name__=='__main__': main()
