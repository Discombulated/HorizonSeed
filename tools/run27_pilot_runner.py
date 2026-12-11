#!/usr/bin/env python3
"""Source-pinned, baseline-only Run 27 pilot runner. Execute mode is workflow-only."""
from __future__ import annotations
import argparse, ast, hashlib, json, os, re, subprocess, sys, time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, Optional

SOURCE_COMMIT = "58431f346eba8d23f6d990a365ccd4e223bdaf82"
FROZEN_CONTEXT_COMMIT = "52f244357f984220f854b85bccef9565f7d0c753"
FROZEN_CONTEXT_FILE_SHA256 = "5adda5a0cc017c1c41bc397f51be4cf6d05cb4b3f0a080a50ea5067230ea9b53"
FROZEN_RENDERED_PROMPT_SHA256 = "47030c5fe33f7399feeddbce3a550cf3e30425ee87f322b7fe9143a1dfee3ead"
CANONICAL_TEXT_SHA256 = "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
EXPECTED_BLOBS = {
 "app.py":"7851f7aaf1b30899ecbed1bca40a9abf50891752",
 "contradiction_logic.py":"45e0bc9ac5e3e0595f359ad326292c8b37622b0d",
 "tools/run_run27_six_call_comparison.py":"898a48ae24b5b2d263587f00195a93a08263c3a1",
 "gates.py":"5068da23713baad1308d789401fbe81b7660671a",
}
MODEL="nvidia/nemotron-3.5-super-vl-120b-a12b"
TEMPERATURE=0.0
MAX_OUTPUT_TOKENS=16384
EXTRA_BODY={"chat_template_kwargs":{"enable_thinking":False}}
TARGET_CHUNKS=1
CHUNK_CAP=16000
CHUNK_OVERLAP=1280
CHUNK_STRIDE=14720
REPEATS=3
MAX_ATTEMPTS=18
SCHEDULE_SEED="run27-v26-pilot-schedule-v1|20261211"
EXPECTED_PROMPT_CHARS=[24288,24288,24288,24288,12428]
API_BASE_URL="https://integrate.api.nvidia.com/v1"
DOMAIN_SNIPPETS={
 "environment":"Focus on carbon‑accounting gaps, offset integrity, biodiversity trade‑offs, adaptation‑mitigation mismatches, and green‑subsidy paradoxes.",
 "defense":"Focus on strategic overreach, capability gaps, escalation triggers, validation mismatches, and burden‑sharing contradictions.",
 "finance":"Focus on fiscal illusion, hidden liabilities, tax arbitrage loopholes, policy incoherence, and timeline failures.",
 "corporate":"Focus on incentive misalignment, governance loopholes, accounting aggressiveness, merger contradictions, and ESG‑washing.",
 "health":"Focus on capacity‑target mismatches, surveillance gaps, equity contradictions, pharmaceutical incentive failures, and regulatory capture risks.",
 "general":"Look for self‑contradictions, orphan instruments, and unexpected policy interactions.",
}

def sha256(data: bytes) -> str:
 return hashlib.sha256(data).hexdigest()
def git_blob_sha(data: bytes) -> str:
 return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
def canonical_json(value: Any) -> str:
 return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def utc_now() -> str:
 return datetime.now(timezone.utc).isoformat()
def require_hash(actual: str, expected: str, label: str) -> None:
 if actual!=expected: raise RuntimeError(f"{label} SHA-256 mismatch: expected {expected}, observed {actual}")
def literal(tree: ast.Module,name: str) -> Any:
 for node in tree.body:
  if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in node.targets):
   return ast.literal_eval(node.value)
 raise RuntimeError(f"Missing/non-literal pinned source setting: {name}")
def source_function(tree: ast.Module,name: str) -> ast.FunctionDef:
 for node in tree.body:
  if isinstance(node,ast.FunctionDef) and node.name==name: return node
 raise RuntimeError(f"Missing pinned source function: {name}")

def load_source(source_root: Path) -> dict[str,Any]:
 root=source_root.resolve()
 commit=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()
 if commit!=SOURCE_COMMIT: raise RuntimeError(f"Pinned source commit mismatch: {commit}")
 contents={name:(root/name).read_bytes() for name in EXPECTED_BLOBS}
 observed={name:git_blob_sha(data) for name,data in contents.items()}
 if observed!=EXPECTED_BLOBS:
  raise RuntimeError("Pinned source blob mismatch: "+json.dumps({"expected":EXPECTED_BLOBS,"observed":observed},sort_keys=True))
 app_tree=ast.parse(contents["app.py"].decode("utf-8"))
 logic_tree=ast.parse(contents["contradiction_logic.py"].decode("utf-8"))
 template=literal(app_tree,"ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM")
 if literal(app_tree,"NVIDIA_BASE_URL")!=API_BASE_URL: raise RuntimeError("Pinned NVIDIA API base URL changed")
 app_strings={n.value for n in ast.walk(app_tree) if isinstance(n,ast.Constant) and isinstance(n.value,str)}
 for domain,snippet in DOMAIN_SNIPPETS.items():
  if snippet not in app_strings: raise RuntimeError(f"Pinned production domain snippet changed: {domain}")
 branches={ast.unparse(n.test) for n in ast.walk(app_tree) if isinstance(n,ast.If)}
 for domain in ("environment","defense","finance","corporate","health"):
  if f"domain_hints['top_domain'] == '{domain}'" not in branches and f'domain_hints["top_domain"] == "{domain}"' not in branches:
   raise RuntimeError(f"Pinned production domain branch changed: {domain}")
 domain_fn=source_function(logic_tree,"detect_domain_hints")
 domain_ns={"defaultdict":defaultdict,"re":re,"Dict":Dict,"Any":Any,"DOMAIN_KEYWORDS":literal(logic_tree,"DOMAIN_KEYWORDS")}
 exec(compile(ast.Module(body=[domain_fn],type_ignores=[]),"pinned-domain-detector.py","exec"),domain_ns)
 parser_fn=source_function(app_tree,"extract_json_from_response")
 content_fn=source_function(app_tree,"_get_content")
 parser_ns={"json":json,"re":re,"Optional":Optional}
 exec(compile(ast.Module(body=[parser_fn,content_fn],type_ignores=[]),"pinned-production-parser.py","exec"),parser_ns)
 return {"source_commit":commit,"source_blobs":observed,"template":template,
         "template_sha256":sha256(template.encode()),"domain_detector":domain_ns["detect_domain_hints"],
         "parser":parser_ns["extract_json_from_response"],"get_content":parser_ns["_get_content"]}

def build_inputs(source_root: Path,context_path: Path,context_root: Path) -> dict[str,Any]:
 source=load_source(source_root)
 context_commit=subprocess.check_output(["git","-C",str(context_root.resolve()),"rev-parse","HEAD"],text=True).strip()
 if context_commit!=FROZEN_CONTEXT_COMMIT: raise RuntimeError(f"Frozen context commit mismatch: {context_commit}")
 raw=context_path.read_bytes()
 require_hash(sha256(raw),FROZEN_CONTEXT_FILE_SHA256,"Frozen context file")
 context=json.loads(raw.decode("utf-8"))
 if context.get("rendered_prompt_sha256")!=FROZEN_RENDERED_PROMPT_SHA256: raise RuntimeError("Frozen context rendered-prompt pin mismatch")
 if context.get("template_sha256")!=source["template_sha256"]: raise RuntimeError("Frozen context template differs from pinned production template")
 values=context.get("template_inputs")
 required={"text","actors","instruments","elements","domain_snippet","dependencies","constraints","preconditions","mandates"}
 if not isinstance(values,dict) or set(values)!=required: raise RuntimeError("Frozen context template inputs incomplete or unexpected")
 text=values["text"]
 require_hash(sha256(text.encode()),CANONICAL_TEXT_SHA256,"Canonical source text")
 domain_elements={"policy_instruments":json.loads(values["instruments"]),"actors":json.loads(values["actors"]),
                  "dependencies":json.loads(values["dependencies"]),"constraints":json.loads(values["constraints"])}
 if source["domain_detector"](domain_elements)!=context.get("domain_detection"):
  raise RuntimeError("Recomputed production domain detection differs from frozen context")
 domain=context.get("domain_key")
 if domain not in DOMAIN_SNIPPETS or context.get("domain_snippet")!=DOMAIN_SNIPPETS[domain]:
  raise RuntimeError("Frozen context domain key/snippet differs from pinned production mapping")
 whole=source["template"].format(**values)
 whole_hash=sha256(whole.encode())
 require_hash(whole_hash,FROZEN_RENDERED_PROMPT_SHA256,"Whole-document rendered prompt")
 if whole!=context.get("rendered_prompt"): raise RuntimeError("Rebuilt whole-document prompt is not byte-identical to frozen rendered prompt")
 chunks=[]
 for start in range(0,len(text),CHUNK_STRIDE):
  chunk=text[start:start+CHUNK_CAP]
  if chunk: chunks.append({"chunk_id":f"chunk-{len(chunks)}","source_start":start,"source_end":start+len(chunk),"source_text":chunk})
 if len(chunks)!=5 or [len(x["source_text"]) for x in chunks]!=[16000,16000,16000,16000,4140]:
  raise RuntimeError("Canonical chunk geometry differs from 16,000 cap / 1,280 overlap / 14,720 stride")
 inputs={}
 for item in chunks:
  prompt=source["template"].format(**{**values,"text":item["source_text"]})
  inputs[item["chunk_id"]]={**item,"mode":"chunked","prompt":prompt,
    "prompt_sha256":sha256(prompt.encode()),"prompt_chars":len(prompt)}
 inputs["whole-document"]={"chunk_id":"whole-document","mode":"whole_document","source_start":0,
   "source_end":len(text),"source_text":text,"prompt":whole,"prompt_sha256":whole_hash,"prompt_chars":len(whole)}
 report=[{"chunk_id":k,"source_chars":len(v["source_text"]),"prompt_chars":v["prompt_chars"],"prompt_sha256":v["prompt_sha256"]}
         for k,v in inputs.items() if v["mode"]=="chunked"]
 observed=[x["prompt_chars"] for x in report]
 if observed!=EXPECTED_PROMPT_CHARS:
  print(json.dumps({"prompt_hash_acceptance":"FAILED","expected_prompt_chars":EXPECTED_PROMPT_CHARS,
   "observed_chunk_prompts":report,"whole_document_prompt_sha256":whole_hash},ensure_ascii=False,indent=2),file=sys.stderr)
  raise RuntimeError(f"Chunk prompt character-count mismatch; expected worksheet {EXPECTED_PROMPT_CHARS}, observed {observed}; neither side adjusted")
 return {"source":source,"context":context,"canonical_text":text,"inputs":inputs,
         "whole_document_prompt_sha256":whole_hash,"chunk_prompt_report":report}

def make_schedule(inputs: dict[str,dict[str,Any]]) -> dict[str,Any]:
 requests=[]
 for repeat in range(1,REPEATS+1):
  for chunk_id,item in inputs.items():
   identity={"chunk_id":chunk_id,"mode":item["mode"],"repeat":repeat}
   identity_json=canonical_json(identity)
   requests.append({"identity":identity,"identity_json":identity_json,
    "request_id":sha256(identity_json.encode()),"schedule_sha256":sha256((SCHEDULE_SEED+"\n"+identity_json).encode()),
    "chunk_id":chunk_id,"mode":item["mode"],"repeat":repeat,
    "prompt_sha256":item["prompt_sha256"],"prompt_chars":item["prompt_chars"]})
 requests.sort(key=lambda x:(x["schedule_sha256"],x["identity_json"]))
 for i,item in enumerate(requests,1): item["schedule_order"]=i
 if len(requests)!=18 or len({x["request_id"] for x in requests})!=18: raise RuntimeError("Schedule must contain exactly 18 unique request identities")
 return {"schedule_seed":SCHEDULE_SEED,"identity_canonicalization":"UTF-8 JSON, ensure_ascii=false, sorted keys, compact separators",
  "sort":"ascending SHA256(seed + newline + canonical identity JSON), canonical JSON tie-break",
  "hard_attempt_cap":18,"requests":requests}

def write_json(path: Path,value: Any) -> None:
 path.parent.mkdir(parents=True,exist_ok=True)
 tmp=path.with_suffix(path.suffix+".tmp")
 tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 tmp.replace(path)
def append_event(path: Path,event: dict[str,Any]) -> None:
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("a",encoding="utf-8") as f:
  f.write(json.dumps(event,ensure_ascii=False,sort_keys=True)+"\n"); f.flush(); os.fsync(f.fileno())

def read_ledger(path: Path,schedule: dict[str,Any]) -> tuple[dict[str,dict[str,Any]],int]:
 known={x["request_id"] for x in schedule["requests"]}
 started,finished={},{}
 if path.exists():
  for n,line in enumerate(path.read_text(encoding="utf-8").splitlines(),1):
   if not line.strip(): continue
   event=json.loads(line); rid=event.get("request_id")
   if rid not in known: raise RuntimeError(f"Ledger line {n} has unknown request id")
   if event.get("event")=="attempt_started":
    if rid in started: raise RuntimeError(f"Duplicate attempt start for {rid}")
    started[rid]=event
   elif event.get("event")=="attempt_finished":
    if rid not in started or rid in finished: raise RuntimeError(f"Orphan/duplicate attempt finish for {rid}")
    finished[rid]=event
   else: raise RuntimeError(f"Unknown ledger event at line {n}")
 if len(started)>18: raise RuntimeError(f"Hard pilot attempt cap exceeded: {len(started)} > 18")
 for rid,start in started.items():
  if rid not in finished:
   event={"event":"attempt_finished","request_id":rid,"mode":start["mode"],"repeat":start["repeat"],
    "chunk_id":start["chunk_id"],"prompt_sha256":start["prompt_sha256"],"prompt_chars":start["prompt_chars"],
    "start_utc":start["start_utc"],"end_utc":utc_now(),"latency_seconds":None,"http_status":None,
    "finish_reason":None,"usage":None,"configured_model":MODEL,"response_model":None,"response_id":None,
    "raw_content":None,"raw_content_sha256":None,"category":"transport_failure",
    "failure_kind":"interrupted_before_completion","error":"Reserved attempt interrupted; slot consumed and identity will not be retried.",
    "parsed":None,"quote_grounded_alert_spans":[],"ungrounded_alert_count":0,"raw_insight_quotes":[]}
   append_event(path,event); finished[rid]=event
 return finished,len(started)

def sentence_set(text: str) -> set[str]:
 normalized=re.sub(r"\s+"," ",text).strip()
 abbreviations=("U.S.","U.K.","D.C.","e.g.","i.e.","Mr.","Mrs.","Ms.","Dr.","St.","No.")
 replacements={}
 for abbreviation in abbreviations:
  def protect(match):
   token=f"ZZABBREVIATION{len(replacements)}ZZ"
   replacements[token]=match.group(0)
   return token
  normalized=re.sub(re.escape(abbreviation),protect,normalized,flags=re.IGNORECASE)
 parts=re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"‘])",normalized)
 return {re.sub(r"ZZABBREVIATION(\d+)ZZ",lambda match:replacements[f"ZZABBREVIATION{match.group(1)}ZZ"],part).strip()
         for part in parts if part.strip()}
def quote_grounded_spans(parsed: Any,source_text: str) -> list[list[str]]:
 if not isinstance(parsed,dict) or not isinstance(parsed.get("insights"),list): return []
 sentences=sentence_set(source_text); found=set()
 for insight in parsed["insights"]:
  if not isinstance(insight,dict): continue
  a=re.sub(r"\s+"," ",str(insight.get("source_quote_a") or "")).strip()
  b=re.sub(r"\s+"," ",str(insight.get("source_quote_b") or "")).strip()
  if a in sentences and b in sentences and a!=b: found.add(tuple(sorted((a,b))))
 return [list(x) for x in sorted(found)]
def classify_response(raw: str,parser,source_text: str):
 if not isinstance(raw,str) or not raw.strip():
  raise ValueError("Response envelope has no usable content")
 strict=json.loads(raw)
 if not isinstance(strict,dict):
  raise ValueError("Response JSON must be an object")
 if set(strict)!={"insights"}:
  raise ValueError("Response JSON object must contain exactly the insights key")
 if not isinstance(strict["insights"],list):
  raise ValueError("insights must be an array")
 parsed=parser(raw)
 if parsed!=strict:
  raise ValueError("Production parser result differs from strict JSON response")
 spans=quote_grounded_spans(parsed,source_text)
 grounded_pairs={tuple(pair) for pair in spans}
 ungrounded=[]
 raw_quotes=[]
 for index,insight in enumerate(parsed["insights"]):
  quotes={key:value for key,value in insight.items() if "quote" in key.lower()} if isinstance(insight,dict) else {}
  raw_quotes.append({"insight_index":index,"quotes":quotes})
  a=re.sub(r"\s+"," ",str((insight or {}).get("source_quote_a") or "")).strip() if isinstance(insight,dict) else ""
  b=re.sub(r"\s+"," ",str((insight or {}).get("source_quote_b") or "")).strip() if isinstance(insight,dict) else ""
  if not (a and b and a!=b and tuple(sorted((a,b))) in grounded_pairs):
   ungrounded.append(index)
 category="valid_detection" if spans else "valid_non_detection"
 return category,parsed,spans,len(ungrounded),raw_quotes

def field(obj,name,default=None):
 return obj.get(name,default) if isinstance(obj,dict) else getattr(obj,name,default) if obj is not None else default
def usage_of(response):
 u=field(response,"usage")
 if u is None: return None
 return {"prompt_tokens":field(u,"prompt_tokens"),"completion_tokens":field(u,"completion_tokens")}
def redact_error(exc,secret):
 value=f"{type(exc).__name__}: {exc}"
 return value.replace(secret,"[REDACTED]") if secret else value

class MockClient:
 """SDK-shaped, network-free client; all returned content is synthetic."""
 def __init__(self):
  self.calls=0; self.chat=self; self.completions=self; self.with_raw_response=self
 def create(self,**kwargs):
  self.calls+=1; call_no=self.calls
  response=SimpleNamespace(
   id=f"mock-output-{call_no}",model=MODEL,
   choices=[SimpleNamespace(finish_reason="stop",
    message=SimpleNamespace(content='{"insights": []}'))],
   usage=SimpleNamespace(prompt_tokens=1,completion_tokens=1))
  class RawResponse:
   status_code=200
   def parse(self): return response
  return RawResponse()

def response_content(response):
 choices=field(response,"choices",[]) or []
 if not choices: return ""
 message=field(choices[0],"message",{})
 return field(message,"content","") or ""

def execute_schedule(prepared: dict[str,Any],output_dir: Path,client: Any,mode: str,secret: str|None=None):
 if mode not in {"dry-run","execute"}: raise ValueError("invalid mode")
 output_dir.mkdir(parents=True,exist_ok=True)
 inputs=prepared["inputs"]; schedule=make_schedule(inputs)
 schedule_path=output_dir/"schedule.json"; inputs_path=output_dir/"inputs.json"
 ledger_path=output_dir/"ledger.jsonl"; manifest_path=output_dir/"manifest.json"
 schedule_bytes=(json.dumps(schedule,ensure_ascii=False,indent=2)+"\n").encode()
 if schedule_path.exists():
  if schedule_path.read_bytes()!=schedule_bytes: raise RuntimeError("Existing deterministic schedule mismatch; refusing resume")
 else: write_json(schedule_path,schedule)
 input_payload={k:{x:v[x] for x in ("chunk_id","mode","source_start","source_end","source_text","prompt_sha256","prompt_chars","prompt") } for k,v in inputs.items()}
 input_bytes=(json.dumps(input_payload,ensure_ascii=False,indent=2)+"\n").encode()
 if inputs_path.exists():
  if inputs_path.read_bytes()!=input_bytes: raise RuntimeError("Existing input/prompt bundle mismatch; refusing resume")
 else: write_json(inputs_path,input_payload)
 manifest={"experiment":"run27_untouched_baseline_pilot","source_commit":SOURCE_COMMIT,
  "data_provenance":"synthetic_mock_output" if mode=="dry-run" else "provider_response",
  "frozen_context_commit":FROZEN_CONTEXT_COMMIT,"canonical_text_sha256":CANONICAL_TEXT_SHA256,
  "frozen_context_file_sha256":FROZEN_CONTEXT_FILE_SHA256,
  "whole_document_prompt_sha256":prepared["whole_document_prompt_sha256"],
  "chunk_prompt_report":prepared["chunk_prompt_report"],"configured_model":MODEL,
  "temperature":TEMPERATURE,"max_output_tokens":MAX_OUTPUT_TOKENS,"json_mode":True,
  "extra_body":EXTRA_BODY,"top_p":"omitted","seed":"unset","target_chunks":TARGET_CHUNKS,
  "chunk_cap":CHUNK_CAP,"chunk_overlap":CHUNK_OVERLAP,"chunk_stride":CHUNK_STRIDE,
  "repeats":REPEATS,"hard_attempt_cap":MAX_ATTEMPTS,"mode":mode,
  "retry_policy":"zero retries; every outbound attempt consumes one ledger slot"}
 if manifest_path.exists():
  old=json.loads(manifest_path.read_text(encoding="utf-8"))
  for k in ("source_commit","frozen_context_commit","canonical_text_sha256","frozen_context_file_sha256",
            "whole_document_prompt_sha256","configured_model","hard_attempt_cap"):
   if old.get(k)!=manifest.get(k): raise RuntimeError(f"Existing manifest pin mismatch: {k}")
 else: write_json(manifest_path,manifest)
 if mode=="dry-run":
  (output_dir/"README.md").write_text(
   "# Synthetic mock output\n\n"
   "This directory contains network-free synthetic mock output only. "
   "It is not pilot data and contains no provider responses.\n",
   encoding="utf-8")
 finished,attempts=read_ledger(ledger_path,schedule)
 for request in schedule["requests"]:
  rid=request["request_id"]
  if rid in finished: continue
  if attempts>=MAX_ATTEMPTS: raise RuntimeError(f"Hard pilot attempt cap reached ({attempts}/18)")
  item=inputs[request["chunk_id"]]; start=utc_now(); clock=time.perf_counter()
  append_event(ledger_path,{"event":"attempt_started","request_id":rid,
   "schedule_order":request["schedule_order"],"mode":request["mode"],"repeat":request["repeat"],
   "chunk_id":request["chunk_id"],"prompt_sha256":request["prompt_sha256"],
   "prompt_chars":request["prompt_chars"],"start_utc":start,"configured_model":MODEL})
  attempts+=1
  status=response=raw=parsed=finish=response_model=response_id=usage=None
  category="transport_failure"; failure_kind=error=None; spans=[]; ungrounded_count=0; raw_quotes=[]
  try:
   raw_response=client.chat.completions.with_raw_response.create(
    model=MODEL,messages=[{"role":"user","content":item["prompt"]}],
    temperature=TEMPERATURE,max_tokens=MAX_OUTPUT_TOKENS,
    response_format={"type":"json_object"},extra_body=EXTRA_BODY)
   status=field(raw_response,"status_code")
  except Exception as exc:
   status=field(exc,"status_code"); category="transport_failure"
   failure_kind="request_transport_or_http_error"; error=redact_error(exc,secret)
  else:
   try:
    response=raw_response.parse()
    response_model=field(response,"model"); response_id=field(response,"id"); usage=usage_of(response)
    choices=field(response,"choices",[]) or []
    if not choices: raise ValueError("Response contains no choices")
    choice=choices[0]; finish=field(choice,"finish_reason")
    content_fn=prepared["source"].get("get_content",response_content)
    raw=content_fn(response)
    category,parsed,spans,ungrounded_count,raw_quotes=classify_response(raw,prepared["source"]["parser"],item["source_text"])
   except Exception as exc:
    error_status=field(exc,"status_code")
    if (isinstance(status,int) and status>=400) or (isinstance(error_status,int) and error_status>=400):
     category="transport_failure"; failure_kind="response_http_error"
     if status is None: status=error_status
    else:
     category="unparseable"; failure_kind="response_envelope_or_red_team_json_contract"
    error=redact_error(exc,secret)
    if raw is None:
     http_response=field(raw_response,"http_response")
     raw=field(http_response,"text")
  end=utc_now(); latency=round(time.perf_counter()-clock,6)
  raw_hash=sha256(raw.encode("utf-8")) if isinstance(raw,str) else None
  event={"event":"attempt_finished","request_id":rid,"schedule_order":request["schedule_order"],
   "mode":request["mode"],"repeat":request["repeat"],"chunk_id":request["chunk_id"],
   "prompt_sha256":request["prompt_sha256"],"prompt_chars":request["prompt_chars"],
   "start_utc":start,"end_utc":end,"latency_seconds":latency,"http_status":status,
   "finish_reason":finish,"usage":usage,"configured_model":MODEL,"response_model":response_model,
   "response_id":response_id,"raw_content":raw,"raw_content_sha256":raw_hash,
   "category":category,"failure_kind":failure_kind,"error":error,"parsed":parsed,
   "quote_grounded_alert_spans":spans,"ungrounded_alert_count":ungrounded_count,"raw_insight_quotes":raw_quotes}
  append_event(ledger_path,event); finished[rid]=event
 if attempts>MAX_ATTEMPTS: raise RuntimeError("Hard pilot attempt cap exceeded")
 return {"attempt_count":attempts,"scheduled_requests":len(schedule["requests"]),
  "finished_records":len(finished),"output_label":"SYNTHETIC MOCK OUTPUT" if mode=="dry-run" else "PILOT OUTPUT",
  "data_provenance":"synthetic_mock_output" if mode=="dry-run" else "provider_response",
  "ledger_path":str(ledger_path),
  "schedule_path":str(schedule_path),"manifest_path":str(manifest_path),
  "mock_calls":getattr(client,"calls",None)}

def validate_only(prepared: dict[str,Any],output_dir: Path):
 output_dir.mkdir(parents=True,exist_ok=True)
 report={"status":"VALIDATED","source_commit":SOURCE_COMMIT,
  "frozen_context_commit":FROZEN_CONTEXT_COMMIT,"canonical_text_sha256":CANONICAL_TEXT_SHA256,
  "whole_document_prompt_sha256":prepared["whole_document_prompt_sha256"],
  "whole_document_prompt_matches_frozen":True,"chunk_prompt_report":prepared["chunk_prompt_report"],
  "expected_chunk_prompt_chars":EXPECTED_PROMPT_CHARS,
  "observed_chunk_prompt_chars":[x["prompt_chars"] for x in prepared["chunk_prompt_report"]],
  "schedule_request_count":len(make_schedule(prepared["inputs"])["requests"]),
  "hard_attempt_cap":MAX_ATTEMPTS,"network_calls":0,"api_key_read":False}
 write_json(output_dir/"validation-report.json",report); return report

def main(argv=None):
 ap=argparse.ArgumentParser()
 group=ap.add_mutually_exclusive_group(required=True)
 group.add_argument("--validate-only",action="store_true")
 group.add_argument("--dry-run",action="store_true")
 group.add_argument("--execute",action="store_true")
 ap.add_argument("--source-root",type=Path,required=True)
 ap.add_argument("--context-path",type=Path,required=True)
 ap.add_argument("--context-root",type=Path,required=True)
 ap.add_argument("--output-dir",type=Path,required=True)
 args=ap.parse_args(argv)
 try:
  prepared=build_inputs(args.source_root,args.context_path,args.context_root)
  if args.validate_only:
   result=validate_only(prepared,args.output_dir); print(json.dumps(result,ensure_ascii=False,indent=2)); return 0
  if args.dry_run:
   result=execute_schedule(prepared,args.output_dir,MockClient(),"dry-run"); print(json.dumps(result,ensure_ascii=False,indent=2)); return 0
  if os.environ.get("GITHUB_ACTIONS","").lower()!="true" or os.environ.get("RUN27_PILOT_EXECUTE_ALLOWED")!="1":
   raise RuntimeError("--execute is restricted to the designated GitHub Actions execute step")
  key=os.environ.get("NVIDIA_API_KEY","").strip()
  if not key: raise RuntimeError("NVIDIA_API_KEY unavailable in execute step")
  from openai import OpenAI
  client=OpenAI(base_url=API_BASE_URL,api_key=key,timeout=240.0,max_retries=0)
  result=execute_schedule(prepared,args.output_dir,client,"execute",secret=key)
  print(json.dumps(result,ensure_ascii=False,indent=2)); return 0
 except Exception as exc:
  print(f"[pilot-runner] {type(exc).__name__}: {exc}",file=sys.stderr); return 1

if __name__=="__main__": raise SystemExit(main())
