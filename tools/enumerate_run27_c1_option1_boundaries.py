#!/usr/bin/env python3
"""C1 Option 1 boundary-only audit. Does not alter the certified plant enumerator."""
import argparse, hashlib, json, re
from pathlib import Path

SOURCE_SHA = "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
SIDECAR_SHA = "53ca480933e3145af351af2f965711c30e85592d1f6176aeb0aada15d36aeefe"
REGISTRY_SHA = "aa248a6b1f57128d089317d1f309a3673337c91490bd1c4d71e84cdf5db9b066"
EXCLUSION_SHA = "d6f0726c23dd84c367b11854f3a57d9e1411a7a0256d9699031bd3b2d302f58f"
SEED = "hs-run27-v26-placement-selection-v1-20261208"
CONTROL = "The Department will review its counterterrorism approach annually."
PARTNER = (47420, 47617)
CAP, OVERLAP, STRIDE, MARGIN = 16000, 1280, 14720, 300

def sha(b): return hashlib.sha256(b).hexdigest()
def norm(s): return re.sub(r"\s+", " ", s).strip()
def paras(s):
    start = 0
    for m in re.finditer(r"\n[ \t]*\n|\f+", s):
        if s[start:m.start()].strip(): yield start, m.start(), s[start:m.start()]
        start = m.end()
    if s[start:].strip(): yield start, len(s), s[start:]
def kind(s):
    lines = [x for x in s.splitlines() if x.strip()]
    if any(re.match(r"^\s*(?:►|•|▪|◦|-|\*|\d+[.)])\s+", x) for x in lines): return "list_item"
    if re.match(r"^\s*\d+\s+UNCLASSIFIED\s*$", s, re.I): return "page_number_footer"
    return "body_or_other"
def phrase_spans(s, phrase):
    parts = re.split(r"(\s+)", phrase)
    pattern = "".join(r"\s+" if p.isspace() else re.escape(p) for p in parts if p)
    return [m.span(1) for m in re.finditer(f"(?=({pattern}))", s)]

def main():
    ap = argparse.ArgumentParser()
    for name in ("source", "sidecar", "registry", "exclusions", "output"): ap.add_argument("--"+name, required=True)
    a = ap.parse_args()
    raw = {k: Path(getattr(a,k)).read_bytes() for k in ("source","sidecar","registry","exclusions")}
    expected = {"source":SOURCE_SHA,"sidecar":SIDECAR_SHA,"registry":REGISTRY_SHA,"exclusions":EXCLUSION_SHA}
    for k,b in raw.items():
        if sha(b) != expected[k]: raise SystemExit(f"{k} SHA-256 mismatch: {sha(b)}")
    s = raw["source"].decode("utf-8")
    if len(s) != 63020: raise SystemExit("canonical character count mismatch")
    side, reg, exc = (json.loads(raw[k]) for k in ("sidecar","registry","exclusions"))
    side_source_sha = side.get("canonical_text_sha256", side.get("cleaned_text_sha256"))
    if side.get("status") != "PDF_SOURCE_VERIFIED_BY_REPRODUCTION" or side_source_sha != SOURCE_SHA:
        raise SystemExit("historical sidecar/source binding mismatch")
    po, pd = side.get("page_offsets",[]), side.get("page_diagnostics_against_recovered_canonical",[])
    if len(po)!=34 or len(pd)!=34: raise SystemExit("incomplete historical page map")
    pages={}
    for p,d in zip(po,pd):
        n=p["pdf_page"]
        if d.get("pdf_page")!=n or d.get("exact_sequential_match") is not True or d.get("canonical_start_char")!=p["start_char"] or d.get("canonical_end_char_exclusive")!=p["end_char_exclusive"]:
            raise SystemExit(f"page {n} is not exactly mapped")
        pages[n]=(p["start_char"],p["end_char_exclusive"])
    c1=next(x for x in reg["controls"] if x["id"]=="C1")
    if c1["text"]!=CONTROL: raise SystemExit("C1 text differs from frozen registry")
    partner=reg["families"]["P3"]["detection_partners"][0]
    if (partner["start"],partner["end"])!=PARTNER: raise SystemExit("partner offsets differ from registry")
    raw_partner=s[PARTNER[0]:PARTNER[1]]
    if norm(raw_partner)!=norm(partner["text"]): raise SystemExit("partner text/source mismatch")
    block=next(x for x in exc["blocks"] if x["id"]=="CALLOUT-P25")
    first=phrase_spans(s,norm(block["fragments"][0]["text"]))
    last=phrase_spans(s,norm(block["fragments"][-1]["text"]))
    if len(first)!=1 or len(last)!=1: raise SystemExit("callout fragments do not map uniquely")
    ex0,ex1=first[0][0],last[0][1]
    lo,hi=ex0-MARGIN,ex1+MARGIN
    allp=list(paras(s))
    def onpage(p,n): return pages[n][0] <= p[0] and p[1] <= pages[n][1]
    p25=[p for p in allp if onpage(p,25)]
    pp=[p for p in allp if p[0]<=PARTNER[0] and PARTNER[1]<=p[1]]
    if len(pp)!=1 or kind(pp[0][2])!="list_item": raise SystemExit("partner paragraph mapping/classification mismatch")
    partner_para=pp[0]
    rows=[]
    for st,en,txt in p25:
        k=kind(txt)
        if lo<=st<=hi: status,rule="FAIL","reviewed callout exclusion margin"
        elif st==partner_para[0]: status,rule="PASS","adjacent paragraph boundary; control remains a separate paragraph, outside the list item"
        elif k=="page_number_footer": status,rule="FAIL","page-number/footer adjacency"
        else: status,rule="FAIL","not adjacent to the fixed partner paragraph"
        rows.append({"raw_offset":st,"pdf_page":25,"printed_page":17,"paragraph_start":st,"paragraph_end":en,"paragraph_kind":k,"status":status,"rule":rule,"preview":norm(txt)[:115]})
    adjacent=[]
    for n in (24,26):
        ps=[p for p in allp if onpage(p,n)]
        opts=[(p[0],p,"paragraph_start") for p in ps]+[(p[1],p,"paragraph_end") for p in ps]
        off,p,edge=min(opts,key=lambda x:(abs(x[0]-PARTNER[0]),x[0]))
        adjacent.append({"raw_offset":off,"pdf_page":n,"printed_page":n-8,"paragraph_start":p[0],"paragraph_end":p[1],"boundary_edge":edge,"status":"FAIL","rule":"page-break/page-number adjacency; not a same-page boundary adjacent to the partner","preview":norm(p[2])[:115]})
    survivors=[]
    for row in rows:
        if row["status"]!="PASS": continue
        off=row["raw_offset"]; ins=CONTROL+"\n\n"; mod=s[:off]+ins+s[off:]
        cs=(off,off+len(CONTROL)); ps=(PARTNER[0]+len(ins),PARTNER[1]+len(ins))
        windows=[(i,start,min(len(mod),start+CAP)) for i,start in enumerate(range(0,len(mod),STRIDE))]
        shared=[i for i,start,end in windows if start<=cs[0] and cs[1]<=end and start<=ps[0] and ps[1]<=end]
        if not shared:
            row["status"]="FAIL"; row["rule"]="chunk-window clearance; no shared window contains both complete spans"; continue
        cid=f"C1-P25-BEFORE-PARTNER-{off}"
        survivors.append({"candidate_id":cid,"raw_offset":off,"control_span_after_insertion":list(cs),"partner_span_after_insertion":list(ps),"post_insertion_character_count":len(mod),"shared_window_indices":shared,"shared_windows":[{"index":i,"start":st,"end":en} for i,st,en in windows if i in shared],"ranking_sha256":sha((SEED+"\0"+cid).encode())})
    survivors.sort(key=lambda x:(x["ranking_sha256"],x["candidate_id"]))
    for i,x in enumerate(survivors,1): x["rank"]=i
    report={"schema_version":"run27-c1-option1-boundary-enumeration-v1","status":"ENUMERATED_WITH_SURVIVOR" if survivors else "HALTED_ZERO_SURVIVORS","inputs":{"canonical_text_sha256":SOURCE_SHA,"historical_page_sidecar_sha256":SIDECAR_SHA,"registry_sha256":REGISTRY_SHA,"exclusion_register_sha256":EXCLUSION_SHA,"seed":SEED,"target_chunks":1,"chunk_cap":CAP,"overlap_chars":OVERLAP,"stride":STRIDE},"fixed_control":CONTROL,"fixed_partner_raw_span":list(PARTNER),"fixed_partner_exact_raw_text":raw_partner,"effective_callout_exclusion":{"raw_span":[ex0,ex1],"margin_chars":MARGIN,"effective_span":[lo,hi]},"step_1_same_page_boundaries":rows,"step_1_adjacent_page_nearest_boundaries":adjacent,"step_2_shared_chunk_window_tests":[{k:v for k,v in x.items() if k not in ("rank","ranking_sha256")} for x in survivors],"step_3_full_ranked_survivors":survivors,"not_performed":["model calls","workflow dispatch","fixtures","review contexts","budget calculation","k selection","sampling freeze","v2.6 activation","registry or exclusion-register changes","certified inventory enumerator changes"]}
    Path(a.output).write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":report["status"],"survivors":len(survivors),"output":a.output},indent=2))
if __name__=="__main__": main()
