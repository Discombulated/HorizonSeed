#!/usr/bin/env python3
"""Frozen Run #27 prompt comparison: three generic four-class calls, three exact Pass 2 calls."""
import ast, hashlib, json, os, re, time
from pathlib import Path
from openai import OpenAI

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/"run27"
TEXT=RUN/"live-output/source-extracted.txt"
TRACE=RUN/"live-output/discovery_trace.jsonl"
EXPECTED_TEXT="42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
EXPECTED_TRACE="1e32c8cd163d31dba5f8c4bcc0f94a8cf1cfec18883eb703fc779b809f5f95bf"
MAX_TOKENS=16384
GENERIC_PROMPT=r"""You are an adversarial policy-analysis detector. Analyze the supplied policy document only. Do not use outside facts or invent missing evidence.
Search for four distinct classes:
A. INTERNAL CONTRADICTION: two commitments, claims, rules, or instructions cannot both be true or satisfied under the same relevant scope, conditions, and time.
B. STRUCTURAL TENSION: commitments can coexist in principle but materially compete for authority, resources, capacity, sequencing, or operational attention.
C. UNSUPPORTED ASSUMPTION: a conclusion or promised outcome depends on a premise that the document does not establish or adequately support.
D. FEASIBILITY GAP: an objective or required output is not credibly connected to sufficient documented capacity, resources, timing, dependencies, or implementation mechanisms.
Do not force findings. Distinguish incompatibility from trade-offs, aspirations, uncertainty, ordinary sequencing, and compatible statements. Ground each finding in exact source evidence. For C or D, one explicit claim plus an identified missing premise may be sufficient; never fabricate a second quotation. Return JSON only:
{"findings":[{"title":"...","finding_class":"contradiction|structural_tension|unsupported_assumption|feasibility_gap","description":"...","source_quote_a":"exact sentence or empty","source_quote_b":"exact sentence or empty","why_dangerous":"...","real_world_anchor":"Not assessed; no external evidence used"}]}
Do not mention or guess benchmark labels or expected findings.
DOCUMENT:
{document}
"""

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def unique(dst, vals):
    for v in vals or []:
        if v not in dst: dst.append(v)
def main():
    key=os.environ.get("NVIDIA_API_KEY","").strip()
    if not key: raise SystemExit("NVIDIA_API_KEY secret missing")
    if not TEXT.exists() or not TRACE.exists(): raise SystemExit("Run #27 artifact missing")
    text=TEXT.read_text(encoding="utf-8")
    th, trh=sha(TEXT), sha(TRACE)
    if th!=EXPECTED_TEXT or trh!=EXPECTED_TRACE: raise SystemExit(f"Frozen hash mismatch: source={th}; trace={trh}")
    tree=ast.parse((ROOT/"app.py").read_text(encoding="utf-8"))
    def lit(name):
        for n in ast.walk(tree):
            if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets):
                return ast.literal_eval(n.value)
        raise RuntimeError("Missing literal "+name)
    template=lit("ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM")
    events=[json.loads(x) for x in TRACE.read_text(encoding="utf-8").splitlines()]
    parsed=[]; models=[]
    for e in events:
        d=e.get("data",{})
        if e.get("stage")=="pass1_response" and isinstance(d.get("parsed"),dict): parsed.append(d["parsed"])
        if e.get("stage")=="pass2_response" and d.get("agent_id")=="red-team" and d.get("model"): models.append(d["model"])
    if not parsed or len(set(models))!=1: raise SystemExit("Could not recover singular Run #27 red-team model and Pass 1 context")
    model=models[0]
    fields=["actors","policy_instruments","dependencies","constraints","preconditions","mandates","numbers","timing","geography"]
    el={k:[] for k in fields}
    for p in parsed:
        for k in fields: unique(el[k],p.get(k,[]))
    trimmed={k:list(dict.fromkeys(str(x) for x in el[k]))[:n] for k,n in [("numbers",25),("timing",20),("geography",15)]}
    # Arm B uses the existing Pass 2 template unchanged, with Run #27's frozen Pass 1 context.
    b=template.format(text=text,actors=json.dumps(el["actors"][:30],ensure_ascii=False),
      instruments=json.dumps(el["policy_instruments"][:20] or [{"name":"No instruments extracted","description":""}],indent=2,ensure_ascii=False),
      elements=json.dumps(trimmed,ensure_ascii=False),domain_snippet="Focus on strategic overreach, capability gaps, escalation triggers, validation mismatches, and burden-sharing contradictions.",
      dependencies=json.dumps(el["dependencies"][:30],ensure_ascii=False),constraints=json.dumps(el["constraints"][:30],ensure_ascii=False),
      preconditions=json.dumps(el["preconditions"][:30],ensure_ascii=False),mandates=json.dumps(el["mandates"][:30],ensure_ascii=False))
    a=GENERIC_PROMPT.replace("{document}",text)
    client=OpenAI(base_url="https://integrate.api.nvidia.com/v1",api_key=key,timeout=240.0,max_retries=0)
    manifest={"experiment":"run27_frozen_six_call_prompt_comparison","source_run_id":47562524391,
      "source_sha256":th,"trace_sha256":trh,"document_chars":len(text),"pass1_response_count":len(parsed),
      "model":model,"temperature":0.0,"top_p":"provider default (omitted, matching app.py)","seed":"not set (no seed parameter in app.py call)","max_output_tokens":MAX_TOKENS,"repeats_per_arm":3,
      "planned_calls":6,"scoring_note":"Class mapping is in experiment-notes.md. Exact quote-overlap scoring requires the private nds_gold_set.json; it is not present in this artifact."}
    calls=[]
    for arm,prompt in [("A_generic_four_class",a),("B_exact_pass2",b)]:
      for repeat in range(1,4):
        started=time.time()
        item={"arm":arm,"repeat":repeat,"model":model,"temperature":0.0,"top_p":None,"top_p_sent":False,"seed":None,"seed_sent":False,"max_tokens":MAX_TOKENS,
          "prompt_sha256":hashlib.sha256(prompt.encode()).hexdigest(),"prompt_chars":len(prompt),"started_at_unix":started}
        try:
          r=client.chat.completions.create(model=model,messages=[{"role":"user","content":prompt}],
            temperature=0.0,max_tokens=MAX_TOKENS,response_format={"type":"json_object"},
            extra_body={"chat_template_kwargs":{"enable_thinking":False}})
          c=r.choices[0]; raw=c.message.content or ""
          try: obj=json.loads(raw)
          except Exception:
            m=re.search(r"\{.*\}",raw,re.S)
            try: obj=json.loads(m.group(0)) if m else None
            except Exception: obj=None
          fs=obj.get("findings",[]) if isinstance(obj,dict) else (obj if isinstance(obj,list) else [])
          item.update(status="completed",finish_reason=c.finish_reason,usage=r.usage.model_dump() if r.usage else None,
            raw_content=raw,parsed_json=obj,candidate_count=len(fs) if isinstance(fs,list) else None)
        except Exception as e: item.update(status="error",error_type=type(e).__name__,error=str(e))
        item["elapsed_seconds"]=round(time.time()-started,3); calls.append(item)
        print(json.dumps({k:v for k,v in item.items() if k not in ("raw_content","parsed_json")}),flush=True)
    Path("run27-six-call-comparison.json").write_text(json.dumps({"manifest":manifest,"calls":calls},ensure_ascii=False,indent=2),encoding="utf-8")
    done=sum(x.get("status")=="completed" for x in calls)
    print(json.dumps({"completed_calls":done,"total_calls":len(calls),"artifact":"run27-six-call-comparison.json"}))
    if len(calls)!=6 or done!=6: raise SystemExit(f"Experiment incomplete: {done}/6 completed; inspect artifact")
if __name__=="__main__": main()
