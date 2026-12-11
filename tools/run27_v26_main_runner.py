#!/usr/bin/env python3
import argparse,hashlib,importlib.util,json,os,sys,time
from datetime import datetime,timezone
from pathlib import Path
SCHEDULE_SHA256="1778a65c3fff92a216751afa747f47a52be775baf782e38591cdb458fb420f65"
CONTEXT_SHA256="03ba3ce09300a530c5ff56ca7617a8248fafc0235d83f2ac29cad7568769aeed"
EXPECTED_RESPONSE_MODEL="private/nvidia/nemotron-3.5-super-120b-a12b"
API_BASE_URL="https://integrate.api.nvidia.com/v1"
HARD_CAP=972
MIN_START_INTERVAL=1.5
def sha(b): return hashlib.sha256(b).hexdigest()
def utc(): return datetime.now(timezone.utc).isoformat()
def load_pilot(p):
 s=importlib.util.spec_from_file_location("pilot_unchanged",p); m=importlib.util.module_from_spec(s); sys.modules[s.name]=m; s.loader.exec_module(m); return m
def redact(v,key):
 if isinstance(v,str): return v.replace(key,"[REDACTED]") if key else v
 if isinstance(v,list): return [redact(x,key) for x in v]
 if isinstance(v,dict): return {k:redact(x,key) for k,x in v.items()}
 return v
def reserve_slot(n):
 if n>=HARD_CAP: raise RuntimeError("Fatal: outbound attempt would exceed hard cap 972")
def verify_inputs(root):
 sb=(root/"request-schedule.json").read_bytes(); ib=(root/"context-index.json").read_bytes()
 if sha(sb)!=SCHEDULE_SHA256: raise RuntimeError("Frozen request-schedule.json SHA-256 mismatch")
 if sha(ib)!=CONTEXT_SHA256: raise RuntimeError("Frozen context-index.json SHA-256 mismatch")
 sch,ix=json.loads(sb),json.loads(ib); rows=sch.get("requests",[])
 if len(rows)!=972 or sch.get("hard_cap")!=972: raise RuntimeError("Schedule count or hard cap mismatch")
 if sum(x["mode"]=="chunked" for x in rows)!=810 or sum(x["mode"]=="whole_document" for x in rows)!=162: raise RuntimeError("Mode counts mismatch")
 if [x.get("schedule_order") for x in rows]!=list(range(1,973)) or len({x["identity"] for x in rows})!=972: raise RuntimeError("Schedule order/identity mismatch")
 plist=ix.get("prompts",[])
 if len(plist)!=133: raise RuntimeError("Expected 133 prompt files")
 prompts={}
 for p in plist:
  h=p["prompt_sha256"]; rel=p["path"]
  if rel!="prompts/"+h+".txt": raise RuntimeError("Prompt filename is not its SHA-256")
  b=(root/rel).read_bytes()
  if sha(b)!=h: raise RuntimeError("Prompt hash mismatch: "+rel)
  prompts[h]=b.decode("utf-8")
 ixrows={x["identity"]:x for x in ix.get("requests",[])}
 if len(ixrows)!=972: raise RuntimeError("Context-index row count mismatch")
 for row in rows:
  q=ixrows.get(row["identity"])
  if q is None: raise RuntimeError("Request missing from context index")
  for k in ("doc_id","doc_sha256","mode","chunk_index","chunk_span","prompt_sha256","prompt_chars"):
   if row.get(k)!=q.get(k): raise RuntimeError("Schedule/context index mismatch: "+k)
  if row["prompt_sha256"] not in prompts or len(prompts[row["prompt_sha256"]])!=row["prompt_chars"]: raise RuntimeError("Request prompt absent or length mismatch")
 h=sch["request_header"]
 if h.get("temperature")!=0.0 or h.get("max_output_tokens")!=16384 or h.get("json_mode") is not True or h.get("max_retries")!=0 or h.get("base_url")!=API_BASE_URL: raise RuntimeError("Frozen request settings mismatch")
 return sch,ix,prompts
def halt_check(events):
 done=[x for x in events if x.get("event")=="attempt_finished"]; n=len(done)
 window=done[-50:] if n>=50 else done; tf=sum(x.get("category")=="transport_failure" for x in window)
 if n>=20 and tf/len(window)>.10: return {"rule":"transport_failure_rate","evidence":{"window_requests":len(window),"transport_failures":tf,"rate":tf/len(window)}}
 completed=[x for x in done if isinstance(x.get("http_status"),int) and 200<=x["http_status"]<300 and x.get("response_model") is not None]
 lengths=sum(x.get("finish_reason")=="length" for x in completed)
 if len(completed)>=30 and lengths/len(completed)>.05: return {"rule":"finish_reason_length_rate","evidence":{"completed_responses":len(completed),"length_finish":lengths,"rate":lengths/len(completed)}}
 streak=0
 for x in done: streak=streak+1 if x.get("category") not in ("valid_detection","valid_non_detection") else 0
 if streak>=5: return {"rule":"consecutive_failure_count","evidence":{"trailing_consecutive_failed_requests":streak}}
 count=sum(x.get("http_status")==429 or (isinstance(x.get("http_status"),int) and 500<=x["http_status"]<=599) for x in done)
 if count>=10: return {"rule":"http_429_5xx_count","evidence":{"cumulative_http_429_or_5xx":count}}
 changed=[x.get("response_model") for x in done if x.get("response_model") is not None and x.get("response_model")!=EXPECTED_RESPONSE_MODEL]
 if changed: return {"rule":"response_model_change","evidence":{"expected":EXPECTED_RESPONSE_MODEL,"observed":changed}}
 return None
def read_events(path):
 if not path.exists(): return []
 out=[]
 for n,line in enumerate(path.read_text(encoding="utf-8").splitlines(),1):
  if line.strip():
   x=json.loads(line)
   if x.get("event") not in ("attempt_started","attempt_finished"): raise RuntimeError("Unknown ledger event line "+str(n))
   out.append(x)
 return out
def dry_run(sch,ix,prompts,out):
 out.mkdir(parents=True,exist_ok=True)
 report={"label":"SYNTHETIC MOCK DRY RUN — NOT PROVIDER DATA","status":"SYNTHETIC_PASS","network_calls":0,"schedule_sha256":SCHEDULE_SHA256,"context_index_sha256":CONTEXT_SHA256,"requests_checked":len(sch["requests"]),"prompt_files_hash_checked":len(prompts)}
 (out/"synthetic-dry-run.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
def run(sch,prompts,fixtures,source_root,out,client,key,pilot,resume_approved):
 out.mkdir(parents=True,exist_ok=True); ledger=out/"ledger.jsonl"; events=read_events(ledger)
 starts=[x for x in events if x["event"]=="attempt_started"]; finishes=[x for x in events if x["event"]=="attempt_finished"]; ids=[x["identity"] for x in starts]
 if len(starts)>972 or len(set(ids))!=len(ids): raise RuntimeError("Ledger duplicate identity or hard-cap violation")
 if starts and not resume_approved: raise RuntimeError("Earlier execute attempts exist; explicit restore-and-resume approval required")
 if (out/"halt-report.json").exists(): raise RuntimeError("Prior run halted; halted runs stay halted")
 finished={x["identity"] for x in finishes}
 for st in starts:
  if st["identity"] not in finished:
   ev={"event":"attempt_finished","identity":st["identity"],"schedule_order":st["schedule_order"],"start_utc":st["start_utc"],"end_utc":utc(),"latency_seconds":None,"http_status":None,"error_class":"interrupted_before_completion","finish_reason":None,"usage":None,"response_model":None,"raw_response_text":None,"category":"transport_failure","failure_kind":"interrupted_before_completion","error":"Reserved attempt interrupted; slot consumed and will not be resent."}
   pilot.append_event(ledger,ev); events.append(ev); finished.add(st["identity"])
 started=set(ids); fm=json.loads((fixtures/"manifest.json").read_text()); byid={x["id"]:x for x in fm["documents"]}; docs={}
 for row in sch["requests"]:
  did=row["doc_id"]
  if did not in docs:
   e=byid[did]; b=(fixtures/"documents"/e["filename"]).read_bytes()
   if sha(b)!=row["doc_sha256"] or sha(b)!=e["sha256"]: raise RuntimeError("Fixture hash mismatch: "+did)
   docs[did]=b.decode()
 src=pilot.load_source(source_root); last=None
 for row in sch["requests"]:
  ident=row["identity"]
  if ident in started: continue
  reserve_slot(len(started))
  if last is not None:
   wait=MIN_START_INTERVAL-(time.monotonic()-last)
   if wait>0: time.sleep(wait)
  mono=time.monotonic(); last=mono; start=utc()
  pilot.append_event(ledger,{"event":"attempt_started","identity":ident,"schedule_order":row["schedule_order"],"doc_id":row["doc_id"],"mode":row["mode"],"repeat":row["repeat"],"chunk_index":row["chunk_index"],"prompt_sha256":row["prompt_sha256"],"start_utc":start})
  started.add(ident); status=model=finish=usage=body=content=rid=None; category="transport_failure"; failure=error=None
  try:
   raw=client.chat.completions.with_raw_response.create(model=sch["request_header"]["configured_model"],messages=[{"role":"user","content":prompts[row["prompt_sha256"]]}],temperature=0.0,max_tokens=16384,response_format={"type":"json_object"},extra_body={"chat_template_kwargs":{"enable_thinking":False}})
   status=pilot.field(raw,"status_code"); http=pilot.field(raw,"http_response"); body=pilot.field(http,"text")
   response=raw.parse(); model=pilot.field(response,"model"); rid=pilot.field(response,"id"); usage=pilot.usage_of(response); choices=pilot.field(response,"choices",[]) or []
   if not choices: raise ValueError("Response contains no choices")
   choice=choices[0]; finish=pilot.field(choice,"finish_reason"); content=pilot.field(pilot.field(choice,"message",{}),"content","") or ""
   category,parsed,spans,ungrounded,quotes=pilot.classify_response(content,src["parser"],docs[row["doc_id"]][row["chunk_span"][0]:row["chunk_span"][1]])
  except Exception as exc:
   es=pilot.field(exc,"status_code")
   if status is None and isinstance(es,int): status=es
   if isinstance(status,int) and status>=400: failure="http_error"
   elif isinstance(status,int) and 200<=status<300: category="unparseable"; failure="response_contract_or_parse_error"
   else: failure="connection_timeout_or_http_error"
   error=pilot.redact_error(exc,key)
  end=utc(); latency=round(time.monotonic()-mono,6); body=redact(body,key); content=redact(content,key); error=redact(error,key)
  ev={"event":"attempt_finished","identity":ident,"schedule_order":row["schedule_order"],"start_utc":start,"end_utc":end,"latency_seconds":latency,"http_status":status,"error_class":failure,"finish_reason":finish,"usage":usage,"response_model":model,"response_id":rid,"raw_response_text":body,"raw_content":content,"category":category,"failure_kind":failure,"error":error}
  pilot.append_event(ledger,ev); events.append(ev); rd=out/"raw-responses"; rd.mkdir(exist_ok=True)
  (rd/f"{row['schedule_order']:04d}.json").write_text(json.dumps(redact(ev,key),ensure_ascii=False)+"\n",encoding="utf-8")
  halt=halt_check(events)
  if halt:
   report={"status":"HALTED","halt_rule":halt["rule"],"evidence":halt["evidence"],"last_schedule_order":row["schedule_order"],"attempted_requests":len(started),"timestamp_utc":utc()}
   pilot.write_json(out/"halt-report.json",report); pilot.write_json(out/"manifest.json",report); return report
 result={"status":"EXECUTION_COMPLETE","schedule_sha256":SCHEDULE_SHA256,"context_index_sha256":CONTEXT_SHA256,"attempted_requests":len(started)}
 pilot.write_json(out/"manifest.json",result); return result
def main():
 ap=argparse.ArgumentParser(); ap.add_argument("--verify-inputs",type=Path); ap.add_argument("--dry-run",action="store_true"); ap.add_argument("--execute",action="store_true")
 ap.add_argument("--schedule-dir",type=Path); ap.add_argument("--fixture-root",type=Path); ap.add_argument("--source-root",type=Path); ap.add_argument("--output-dir",type=Path); ap.add_argument("--resume-approved",action="store_true"); a=ap.parse_args()
 try:
  if a.verify_inputs: verify_inputs(a.verify_inputs); print("INPUTS_VERIFIED"); return 0
  if not a.schedule_dir or not a.output_dir: raise RuntimeError("schedule-dir and output-dir required")
  sch,ix,ps=verify_inputs(a.schedule_dir)
  if a.dry_run: dry_run(sch,ix,ps,a.output_dir); print("SYNTHETIC_DRY_RUN_ONLY"); return 0
  if not a.execute or not all((a.fixture_root,a.source_root)): raise RuntimeError("execute requires fixture-root and source-root")
  if os.getenv("GITHUB_ACTIONS","").lower()!="true" or os.getenv("RUN27_MAIN_EXECUTE_ALLOWED")!="1": raise RuntimeError("Execution restricted to designated workflow execute step")
  key=os.getenv("NVIDIA_API_KEY","").strip()
  if not key: raise RuntimeError("NVIDIA_API_KEY unavailable in execute step")
  pilot=load_pilot(Path(__file__).resolve().parents[1]/"tools/run27_pilot_runner.py")
  from openai import OpenAI
  client=OpenAI(base_url=API_BASE_URL,api_key=key,timeout=240.0,max_retries=0)
  result=run(sch,ps,a.fixture_root,a.source_root,a.output_dir,client,key,pilot,a.resume_approved)
  print(json.dumps(redact(result,key),sort_keys=True)); return 0 if result["status"]=="EXECUTION_COMPLETE" else 2
 except Exception as exc:
  key=os.getenv("NVIDIA_API_KEY",""); msg=type(exc).__name__+": "+str(exc)
  if key: msg=msg.replace(key,"[REDACTED]")
  print("[main-runner] "+msg,file=sys.stderr); return 1
if __name__=="__main__": raise SystemExit(main())
