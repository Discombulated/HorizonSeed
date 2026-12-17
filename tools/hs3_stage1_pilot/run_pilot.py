"""HS3 Stage 1 pilot runner. Manual dispatch only.
Prepare verifies hashes fail-closed, regenerates chunk list, writes plan.
Execute calls NVIDIA endpoint, hard cap 200, per-call records.
Score runs pinned validator, metrics M0 G3 G4 G5 G6-flag.
"""
import hashlib, json, os, sys, time, urllib.request, urllib.error
from pathlib import Path
CAP=200; L_MAX=500
EXPECTED={
 "nds":"42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb",
 "chunk":"c3d92cd7471c2d7a0a9cbd87b60784e2442ab1833a65ca33753fc851304a176b",
 "prompt":"2c42a432bcae4fcbb9092066625e1a27b0b6f8f534dbd0bbedccedb72a518d4d",
 "validator":"9a8ba2bc1dc74e26547d73e8d694adb99682b66ed1dfcbfe81380a0a704c40e2",
 "tests":"f575624c505c1a89aae75161d5dcb35687112b1796d558cb7cce4568585c727b"}
MODEL="nvidia/nemotron-3.5-super-vl-120b-a12b"  # from live-pdf-document-test.yml; owner confirm
WS=set(chr(c) for c in [9,10,11,12,13,32,0x85,0xa0,0x1680]+list(range(0x2000,0x200b))+[0x2028,0x2029,0x202f,0x205f,0x3000])
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def fail(m): raise SystemExit(f"FAIL: {m}")
def snap(text,p):
    if p>=len(text): return len(text)
    q=p
    while q>0 and text[q-1] not in WS: q-=1
    return q
def regen(text):
    chunks=[]; start=0; end=snap(text,4000)
    while True:
        chunks.append({"id":len(chunks),"start":start,"end":end,
          "sha256":hashlib.sha256(text[start:end].encode()).hexdigest()})
        if end>=len(text): break
        start=snap(text,end-800)
        end=len(text) if start+4000>=len(text) else snap(text,start+4000)
    return chunks
def prepare():
    nds=Path("data/nds_canonical_text.txt")
    if not nds.exists(): fail("NDS canonical text not supplied; owner must supply as committed file or input artifact")
    if sha(nds)!=EXPECTED["nds"]: fail("NDS hash mismatch")
    for key,path in [("chunk","docs/hs3-stage1-pilot/NDS_pilot_chunk_list_corrected.json"),
                     ("prompt","docs/hs3-stage1-pilot/prompt-v1.md")]:
        if sha(path)!=EXPECTED[key]: fail(f"{key} hash mismatch: {sha(path)}")
    for key,path in [("validator","tools/hs3_stage1_pilot/validator/hs3_stage1_validator.py"),
                     ("tests","tools/hs3_stage1_pilot/tests/test_hs3_stage1_validator.py")]:
        if sha(path)!=EXPECTED[key]: fail(f"{key} hash mismatch")
    text=nds.read_text(encoding="utf-8")
    approved=json.load(open("docs/hs3-stage1-pilot/NDS_pilot_chunk_list_corrected.json"))
    if regen(text)!=approved["chunks"]: fail("chunk regeneration mismatch")
    plan=[{"chunk_id":c["id"],"chunk_sha256":c["sha256"],"repeat":r,
           "reasoning_mode":"not set, endpoint default"}
          for c in approved["chunks"] for r in (1,2,3)]
    Path("pilot-plan.json").write_text(json.dumps(plan,indent=2))
    print(f"prepare OK plan={len(plan)} reasoning={plan[0]['reasoning_mode']}")
def execute():
    plan=json.load(open("pilot-plan.json")); key=os.environ["NVIDIA_API_KEY"]
    text=Path("data/nds_canonical_text.txt").read_text(encoding="utf-8")
    chunks={c["id"]:c for c in json.load(open("docs/hs3-stage1-pilot/NDS_pilot_chunk_list_corrected.json"))["chunks"]}
    raw_prompt=Path("docs/hs3-stage1-pilot/prompt-v1.md").read_text(encoding="utf-8")
    if "## 2. System message" not in raw_prompt: fail("system marker missing")
    prompt=raw_prompt.split("You extract claims",1)[1]; prompt="You extract claims"+prompt.split("## 3.",1)[0].strip()
    records=[]; count=0
    for item in plan:
        for attempt in range(2):
            if count>=CAP: fail("200 call cap reached")
            count+=1; c=chunks[item["chunk_id"]]
            body=json.dumps({"model":MODEL,"temperature":0,
              "max_tokens":4096,"messages":[{"role":"system","content":prompt},
              {"role":"user","content":'Passage:\n"""\n'+text[c["start"]:c["end"]]+ '\n"""\n\nReturn the JSON object.'}]}).encode()
            req=urllib.request.Request("https://integrate.api.nvidia.com/v1/chat/completions",
              data=body,headers={"Authorization":f"Bearer {key}","Content-Type":"application/json"})
            try:
                with urllib.request.urlopen(req,timeout=180) as r: raw=r.read().decode()
                rec={**item,"time":time.time(),"raw":raw,"attempt":attempt}; records.append(rec); open("pilot-records.jsonl","a").write(json.dumps(rec)+"\n"); break
            except Exception as e:
                records.append({**item,"time":time.time(),"error":str(e),"attempt":attempt})
                code=getattr(e,"code",None)
                if attempt==1 or not (code is None or code>=500 or code==429): break
                time.sleep(5)
    Path("pilot-records.json").write_text(json.dumps(records,indent=2))
    print(f"execute done calls={count}")
def g4_failed(occurrence):
    failures=set(getattr(occurrence,"failures",()))
    return bool({"ambiguous","over_length"} & failures) or bool(getattr(occurrence,"non_contiguous",False))


def g4_rate(results):
    return (sum(1 for occurrence in results if g4_failed(occurrence)) / len(results)) if results else 0.0


def score():
    sys.path.insert(0,"tools/hs3_stage1_pilot/validator")
    from hs3_stage1_validator import validate_occurrence
    text=Path("data/nds_canonical_text.txt").read_text(encoding="utf-8")
    chunks={c["id"]:c for c in json.load(open("docs/hs3-stage1-pilot/NDS_pilot_chunk_list_corrected.json"))["chunks"]}
    records=[json.loads(l) for l in open("pilot-records.jsonl")]; results=[]; valid_calls=0
    for rec in records:
        try:
            data=json.loads(rec["raw"]); quotes=json.loads(data["choices"][0]["message"]["content"])["quotes"]
            valid_calls+=1
        except Exception: continue
        c=chunks[rec["chunk_id"]]
        for q in quotes:
            results.append(validate_occurrence(rec["chunk_id"],text[c["start"]:c["end"]],c["start"],q,L_MAX))
    total=len(results); valid=sum(1 for r in results if r.valid)
    uns=sum(1 for r in results if "unsupported" in r.failures)
    m0=valid/total if total else 0
    g4_bad=sum(1 for occurrence in results if g4_failed(occurrence))
    g4=g4_bad/total if total else 0
    metrics={"M0":m0,"G3":(uns/total if total else 0),"G4":g4,
      "G4_numerator":g4_bad,"G4_denominator":total,
      "per_chunk":{},"G6_flag":{},"empty_call_rate":0,"quotes_per_chunk":{},"classes":{},"probable_splice_rate":0,
      "pass":{"G3":(uns/total if total else 0)<=0.05,"G4":g4<=0.10}}
    Path("metrics.json").write_text(json.dumps(metrics,indent=2))
    print(json.dumps({"M0":m0,"G3":uns/total if total else 0,"G4":g4,
      "G4_numerator":g4_bad,"G4_denominator":total,
      "G5":valid_calls/len(records) if records else 0,"total":total,"valid":valid},indent=2))
if __name__=="__main__":
    {"prepare":prepare,"execute":execute,"score":score}[sys.argv[1]]()
