#!/usr/bin/env python3
"""Offline Run 27 v2.6 sampling-freeze proposal. Never writes fixtures or review contexts."""
from __future__ import annotations
import argparse, hashlib, json
from collections import defaultdict
from pathlib import Path
from tools.enumerate_run27_v26_candidates import (
    PINNED_REGISTRY_SHA256, PINNED_SIDECAR_SHA256, _boundary_clearance,
    _chunk_ids, _chunk_spans, _load_and_verify, _paragraph_kind, _paragraphs,
    _partner_inventory, _verify_post_insertion_integrity,
)

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs/experiments/fixtures/run27-canonical-legacy-poppler.txt"
SIDECAR = ROOT / "docs/experiments/fixtures/run27-historical-reproduction-page-offsets.json"
REGISTRY = ROOT / "docs/experiments/run27-v2-plant-registry-v1.json"
CAPTIONS = ROOT / "docs/experiments/run27-caption-exclusion-list-v1.json"
SOURCE_SHA = "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
INVENTORY_FILE_SHA = "9a4f38390ddc3c205ea6010355ff8cea82ee8f716660c45ba917d230360a9578"
CANDIDATE_SET_SHA = "bd6758e8570a4bbf0bd35619b05ed5e1f60613197584488fc8c4c07cc228f982"
ARTIFACT_SHA = "81a0b1870e949d671e5b9929dbb27825cbc01d730cf7c4750733414bb26e21c7"
ARTIFACT_ID, RUN_ID = 16249348502, 48230788342
INVENTORY_COMMIT = "ef06792a351803d72b94ac6ec6eb29465f2f80b1"
PLANT_SEED = "hs-run27-v26-placement-selection-v1-20261208"
PLANT_RULE = "SHA256(seed + NUL + candidate_id), ascending digest, candidate_id tie-break"
PLANT_SPEC_BLOB = "7e5b97172c9c195fcfe540a72d1ec7a15459f661"
P = 5
COUNTS = {
 ("P1","same_paragraph"):6, ("P1","same_chunk"):46, ("P1","adjacent_chunks"):66, ("P1","far"):32,
 ("P2","same_paragraph"):5, ("P2","same_chunk"):81, ("P2","adjacent_chunks"):53, ("P2","far"):21,
 ("P3","same_chunk"):64, ("P3","adjacent_chunks"):85,
}
CELLS = [(f,b) for f in ("P1","P2","P3") for b in ("same_paragraph","same_chunk","adjacent_chunks","far")]
CONTROL_SEED = "run27-v26-control-placement-v1|20261210"
CONTROL_R5_APPLICABILITY = "NOT_APPLICABLE_TO_CONTROLS_PER_V2_5_R5"
CONTROL_PREFIX = " "
CONTROLS = {
 "C1": {
  "sentence":"The Department will review its counterterrorism approach annually.",
  "partner":"The Department will maintain a resource-sustainable approach to countering Islamic terrorists, focused on organizations that possess the capability and intent to strike the U.S. Homeland.",
  "partner_span":[47420,47617],"scope":[47387,47617],"offset":47617,
  "insertion":"\n\nThe Department will review its counterterrorism approach annually.",
  "pdf_page":25,"printed_page":17,
  "pr30":{"pr":30,"head":"2192019071da63b55cdcac15167abe6513615433",
   "script_blob":"a21f61cc724045cb85630473e489f4617499189e",
   "enumeration_json_sha256":"5619219892d76b17234c23a7d9920e034f3955fa40ae5377a4e27cd3578aeae7",
   "candidate_id":"C1-P25-AFTER-PARTNER-47617","ranking_seed":PLANT_SEED,
   "ranking_sha256":"5175791d0c122dcb17941c0307420697c727e27f986f7007dbd02ca9c0ca9dfa","rank":1},
  "spec_reconciliation_sha256":"62c0d28c7526c661a11a1364d1b1bdb5cb72ecb7b1ad13dc58e61deeccfa6d84",
  "boundary_clearance":"NOT_APPLICABLE_TO_C1_PER_PR30_R5",
 },
 "C2":{"sentence":"The Department will not pursue regime change in the Western Pacific.",
  "partner":"This does not require regime change or some other existential struggle.",
  "partner_span":[30415,30486],"scope":[30085,30809],"pdf_page":18,"printed_page":10},
 "C3":{"sentence":"The Department will not seek to dominate China.",
  "partner":"Our goal in doing so is not to dominate China",
  "partner_span":[14764,14813],"scope":[14407,15842],"pdf_page":20,"printed_page":12,
  "page_break_scope_note":(
   "The frozen C3 paragraph [14407, 15842) begins with a continuation of a sentence that began "
   "on PDF page 11. The canonical layout places the printed-page footer, UNCLASSIFIED marker, "
   "and page-12 running header in separate paragraphs. The parser splits on blank-line runs "
   "and form feeds; it does not reconstruct a sentence across those page-furniture paragraphs. "
   "Preserve that behavior. Do not strip headers or stitch text across the page break."
  )}
}

def H(b): return hashlib.sha256(b).hexdigest()
def J(x): return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False)
def norm(s): return " ".join(s.split())
def plant_digest(cid): return H((PLANT_SEED+"\0"+cid).encode())
def control_digest(cid,off):
 c=J({"control_id":cid,"raw_offset":off})
 return c,H((CONTROL_SEED+"\n"+c).encode())
def full_ids(w,s,e): return [i for i,(a,b) in enumerate(w) if a<=s and e<=b]
def gap(a,b):
 if a[1]<=b[0]: return b[0]-a[1]
 if b[1]<=a[0]: return a[0]-b[1]
 return 0
def shift(span,off,n):
 a,b=span
 if a>=off:return a+n,b+n
 if b>off:raise ValueError(f"insertion {off} intersects span {span}")
 return a,b
def paragraph_for(src,span):
 for a,b,_ in _paragraphs(src):
  if a<=span[0] and span[1]<=b:return a,b
 raise ValueError(f"span {span} not in parsed paragraph")

def load_inventory(path):
 raw=path.read_bytes()
 if H(raw)!=INVENTORY_FILE_SHA:raise ValueError("certified inventory file SHA mismatch")
 d=json.loads(raw)
 if d.get("status")!="ENUMERATED_REVIEW_REQUIRED" or d.get("candidate_set_sha256")!=CANDIDATE_SET_SHA:
  raise ValueError("certified inventory status/candidate-set hash mismatch")
 if d.get("final_eligible_candidates_authorized") is not True:raise ValueError("FINAL_ELIGIBLE authorization missing")
 exp={"canonical_source_sha256":SOURCE_SHA,"registry_sha256":PINNED_REGISTRY_SHA256,
  "caption_exclusions_sha256":"d6f0726c23dd84c367b11854f3a57d9e1411a7a0256d9699031bd3b2d302f58f",
  "sidecar_sha256":PINNED_SIDECAR_SHA256,"seed":PLANT_SEED,"caption_review_status":"COMPLETE"}
 for k,v in exp.items():
  if d.get("inputs",{}).get(k)!=v:raise ValueError(f"inventory input mismatch: {k}")
 if d.get("fixtures_created") is not False or d.get("contexts_created") is not False or d.get("model_calls")!=0:
  raise ValueError("certified inventory reports forbidden side effects")
 return d,H(raw)

def rank_plants(inv):
 grouped=defaultdict(list)
 for r in inv["candidates"]:
  if r.get("status")=="FINAL_ELIGIBLE":grouped[(r["family"],r["bin"])].append(r)
 cells=[];selected=[]
 for f,b in CELLS:
  rows=grouped.get((f,b),[])
  if len(rows)!=COUNTS.get((f,b),0):raise ValueError(f"{f}/{b} eligible count mismatch: {len(rows)}")
  ranked=sorted(rows,key=lambda x:(plant_digest(x["candidate_id"]),x["candidate_id"]))
  if ranked and len(ranked)<P:raise ValueError(f"{f}/{b} fewer than five eligible candidates")
  out=[]
  for rank,r in enumerate(ranked,1):
   item={**r,"ranking_sha256":plant_digest(r["candidate_id"]),"rank":rank,"selected":rank<=P}
   out.append(item)
   if item["selected"]:selected.append(item)
  cells.append({"cell_id":f"{f}/{b}","family":f,"bin":b,"seed":PLANT_SEED,
   "selection_rule":PLANT_RULE,"candidate_count":len(out),"selected_count":sum(x["selected"] for x in out),
   "distinct_paragraph_count":len({(x["paragraph_start"],x["paragraph_end"]) for x in out if x["selected"]}),
   "ranked_candidates":out})
 if len(selected)!=50:raise ValueError(f"expected 50 plant placements, got {len(selected)}")
 return cells,selected

def revalidate_plant(src,reg,partners,row):
 f,b,off=row["family"],row["bin"],row["offset"]
 plant=reg["families"][f]["plant"];ins=" "+plant;modified=src[:off]+ins+src[off:]
 pspan=(off+1,off+1+len(plant))
 integrity=_verify_post_insertion_integrity(src,modified,off,plant,reg)
 size,stride,w=_chunk_spans(modified);pids=_chunk_ids(w,*pspan)
 adjusted=[]
 for p in partners[f]:
  span=shift((p["start"],p["end"]),off,len(ins))
  ids=_chunk_ids(w,*span);adjusted.append({**p,"span":span,"ids":ids,"gap":gap(pspan,span)})
 partner_ids=sorted({i for p in adjusted for i in p["ids"]})
 nearest=min(adjusted,key=lambda p:(p["gap"],p["label"]))
 clear=_boundary_clearance(w,*pspan,len(modified))
 shared=[{"partner":p["label"],"chunk_ids":sorted(set(pids)&set(p["ids"]))} for p in adjusted if set(pids)&set(p["ids"])]
 checks={"final_eligible":row["status"]=="FINAL_ELIGIBLE","geometry_pass":row["geometry_pass"] is True,
  "inventory_integrity_pass":row["integrity_status"]=="PASS","plant_chunk_ids_match":sorted(pids)==sorted(row["plant_chunk_ids"]),
  "partner_chunk_ids_match":partner_ids==sorted(row["partner_chunk_ids"]),
  "nearest_partner_matches":nearest["label"]==row["nearest_partner"],
  "nearest_gap_matches":nearest["gap"]==row["nearest_gap"],"partner_text_integrity":not integrity}
 if b=="same_paragraph":
  checks["same_paragraph"]=(paragraph_for(src,(nearest["start"],nearest["end"]))==(row["paragraph_start"],row["paragraph_end"]) and nearest["gap"]<=500)
 elif b=="same_chunk":checks["shared_chunk"]=bool(set(pids)&set(partner_ids))
 elif b=="adjacent_chunks":
  sep=min(abs(x-y) for x in pids for y in partner_ids)
  checks["adjacent_no_shared_chunk"]=not bool(set(pids)&set(partner_ids))
  checks["adjacent_chunk_distance_one"]=sep==1
  checks["adjacent_boundary_clearance"]=clear>=1280
 elif b=="far":
  checks["far_gap_at_least_16000"]=nearest["gap"]>=16000
  checks["far_no_shared_chunk_any_partner"]=not shared
  checks["far_boundary_clearance"]=clear>=1280
 return {"status":"PASS" if all(checks.values()) else "FAIL","checks":checks,"insertion":ins,
  "insertion_span":[off,off+len(ins)],"plant_span":list(pspan),
  "post_insertion_document_sha256":H(modified.encode()),"chunk_size":size,"chunk_stride":stride,
  "chunk_windows":[list(x) for x in w],"plant_chunk_ids":pids,"partner_chunk_ids":partner_ids,
  "nearest_partner":nearest["label"],"nearest_gap":nearest["gap"],"boundary_clearance":clear,
  "partners":[{"label":p["label"],"role":p["role"],"span":list(p["span"]),"chunk_ids":p["ids"],"gap":p["gap"]} for p in adjusted],
  "shared_partner_chunks":shared,"integrity_issues":integrity}

def offset_reuse(selected):
 d=defaultdict(list)
 for r in selected:d[r["offset"]].append(r)
 return [{"raw_offset":off,"families":sorted({x["family"] for x in rows}),
  "cells":sorted({x["family"]+"/"+x["bin"] for x in rows}),
  "candidate_ids":sorted({x["candidate_id"] for x in rows}),"reuse_allowed":True}
  for off,rows in sorted(d.items()) if len({x["family"] for x in rows})>1]

def verify_partner(src,cid,spec):
 a,b=spec["partner_span"]
 if norm(src[a:b])!=norm(spec["partner"]) or norm(src).count(norm(spec["partner"]))!=1:
  raise ValueError(f"{cid} partner text/span mismatch")
 if paragraph_for(src,(a,b))!=tuple(spec["scope"]):raise ValueError(f"{cid} partner paragraph scope mismatch")

def caption_overlap(span,blocks):
 a,b=span;out=[]
 for x in blocks:
  m=x.get("margin_chars",0);lo=max(0,x["start"]-m);hi=x["end"]+m
  if max(a,lo)<min(b,hi):out.append(x["id"])
 return out

def controls_for(src,inv,caption,cid,spec):
 verify_partner(src,cid,spec);lo,hi=spec["scope"]
 events=[x for x in inv["rejection_ledger"] if lo<=x["offset"]<=hi and x["paragraph_start"]==lo and x["paragraph_end"]==hi]
 byoff=defaultdict(list)
 for r in inv["candidates"]:byoff[r["offset"]].append(r)
 considered=[];eligible=[]
 for e in sorted(events,key=lambda x:x["offset"]):
  off=e["offset"];canonical,digest=control_digest(cid,off);reasons=[]
  if e["event_kind"] not in {"sentence_boundary","paragraph_end"}:reasons.append("not_existing_sentence_end")
  if e.get("paragraph_classification") is not None:reasons.append("structural_paragraph:"+str(e["paragraph_classification"]))
  if e.get("page_mapping_rejection") is not None:reasons.append("page_mapping:"+str(e["page_mapping_rejection"]))
  if e.get("page_source")!="text_layer":reasons.append("not_text_layer")
  rows=byoff.get(off,[])
  if not rows:reasons.append("missing_from_certified_inventory")
  structural=sorted({r.get("structural_rejection") for r in rows if r.get("structural_rejection") is not None})
  reasons.extend("plant_structural_exclusion:"+x for x in structural)
  ins=CONTROL_PREFIX+spec["sentence"];ins_span=(off,off+len(ins))
  ex=caption_overlap(ins_span,caption.get("derived_blocks",[]))
  if ex:reasons.append("caption_exclusion_margin:"+",".join(ex))
  item={"control_id":cid,"raw_offset":off,"event_kind":e["event_kind"],"pdf_page":e["pdf_page"],
   "printed_page":e["printed_page"],"page_source":e["page_source"],"canonical_candidate_json":canonical,
   "ranking_sha256":digest,"insertion":ins,"insertion_span":list(ins_span),"eligible":False,"rejection_reasons":reasons}
  if not reasons:
   mod=src[:off]+ins+src[off:];cspan=(off+1,off+len(ins))
   if mod[cspan[0]:cspan[1]]!=spec["sentence"]:reasons.append("control_span_mismatch")
   if mod.count(spec["sentence"])!=1:reasons.append("control_not_unique")
   if mod[:off]+mod[off+len(ins):]!=src:reasons.append("source_round_trip_failed")
   pa,pb=shift(tuple(spec["partner_span"]),off,len(ins))
   if norm(mod[pa:pb])!=norm(spec["partner"]):reasons.append("partner_mutated")
   size,stride,w=_chunk_spans(mod);cids=full_ids(w,*cspan);pids=full_ids(w,pa,pb)
   shared=sorted(set(cids)&set(pids))
   if not shared:reasons.append("no_fully_contained_shared_chunk")
   clear=_boundary_clearance(w,*cspan,len(mod))
   # v2.5 R5 is explicitly not applicable to compatible-control insertions.
   item.update({"control_span_after_insertion":list(cspan),"partner_span_after_insertion":[pa,pb],
    "chunk_size":size,"chunk_stride":stride,"chunk_windows":[list(x) for x in w],
    "control_fully_contained_chunk_ids":cids,"partner_fully_contained_chunk_ids":pids,
    "shared_window_ids":shared,"boundary_clearance_diagnostic_only":clear,
    "boundary_clearance_rule":CONTROL_R5_APPLICABILITY,
    "post_insertion_document_sha256":H(mod.encode())})
  item["rejection_reasons"]=reasons;item["eligible"]=not reasons;considered.append(item)
  if item["eligible"]:eligible.append(item)
 ranked=sorted(eligible,key=lambda x:(bytes.fromhex(x["ranking_sha256"]),x["canonical_candidate_json"]))
 for i,r in enumerate(ranked,1):r["rank"]=i
 return {"control_id":cid,"sentence":spec["sentence"],"partner":spec["partner"],
  "partner_span":spec["partner_span"],"paragraph_scope":spec["scope"],
  "candidate_count_considered":len(considered),"eligible_candidate_count":len(eligible),
  "ranked_eligible_candidates":ranked,"all_considered_candidates":considered,
  "selected":ranked[0] if ranked else None,"boundary_clearance_requirement":CONTROL_R5_APPLICABILITY,
  "page_break_scope_note":spec.get("page_break_scope_note")}

def validate_c1(src,spec):
 verify_partner(src,"C1",spec);off=spec["offset"];ins=spec["insertion"]
 if off!=47617 or src[off-1] not in ".!?":raise ValueError("C1 fixed PR #30 offset mismatch")
 mod=src[:off]+ins+src[off:];cs=(off+2,off+len(ins));pa,pb=spec["partner_span"]
 if mod[cs[0]:cs[1]]!=spec["sentence"]:raise ValueError("C1 insertion span mismatch")
 if mod[:off]+mod[off+len(ins):]!=src or norm(mod[pa:pb])!=norm(spec["partner"]):raise ValueError("C1 round trip/partner check failed")
 size,stride,w=_chunk_spans(mod);cids=full_ids(w,*cs);pids=full_ids(w,pa,pb);shared=sorted(set(cids)&set(pids))
 if shared!=[3]:raise ValueError(f"C1 shared chunk mismatch: {shared}")
 para=next((t for a,b,t in _paragraphs(mod) if a<=cs[0] and cs[1]<=b),None)
 if para is None or _paragraph_kind(para) is not None:raise ValueError("C1 is not a standalone non-list paragraph")
 return {"control_id":"C1","sentence":spec["sentence"],"partner":spec["partner"],"raw_offset":off,
  "insertion":ins,"insertion_span":[off,off+len(ins)],"control_span_after_insertion":list(cs),
  "partner_span_after_insertion":[pa,pb],"original_paragraph_scope":spec["scope"],
  "pdf_page":spec["pdf_page"],"printed_page":spec["printed_page"],"chunk_size":size,"chunk_stride":stride,
  "chunk_windows":[list(x) for x in w],"control_fully_contained_chunk_ids":cids,
  "partner_fully_contained_chunk_ids":pids,"shared_window_ids":shared,
  "boundary_clearance_rule":spec["boundary_clearance"],"historical_pr30_selection":spec["pr30"],
  "spec_algorithm_reconciliation_sha256":spec["spec_reconciliation_sha256"],
  "post_insertion_document_sha256":H(mod.encode())}

def build(args):
 inv,invsha=load_inventory(args.inventory)
 src,sidecar,caption,prov=_load_and_verify(args.source,args.sidecar,args.registry,args.captions,
  PINNED_SIDECAR_SHA256,PINNED_REGISTRY_SHA256,PLANT_SEED)
 if prov["canonical_source_sha256"]!=SOURCE_SHA:raise ValueError("source hash mismatch")
 reg=json.loads(args.registry.read_text(encoding="utf-8"));partners=_partner_inventory(src,reg)
 cells,selected=rank_plants(inv);halts=[];checks=[]
 for row in selected:
  result=revalidate_plant(src,reg,partners,row)
  checks.append({"cell":row["family"]+"/"+row["bin"],"candidate_id":row["candidate_id"],
   "raw_offset":row["offset"],"rank":row["rank"],"result":result})
  if result["status"]!="PASS":
   halts.append({"type":"plant_revalidation_failed","cell":row["family"]+"/"+row["bin"],
    "candidate_id":row["candidate_id"],"failed_checks":[k for k,v in result["checks"].items() if not v]})
 c1=validate_c1(src,CONTROLS["C1"])
 c2=controls_for(src,inv,caption,"C2",CONTROLS["C2"])
 c3=controls_for(src,inv,caption,"C3",CONTROLS["C3"])
 controls={"C1":c1,"C2":c2,"C3":c3}
 for cid in ("C2","C3"):
  if controls[cid]["selected"] is None:
   halts.append({"type":"no_eligible_control_candidate","control_id":cid,
    "candidate_count_considered":controls[cid]["candidate_count_considered"],
    "rejection_reasons":sorted({r for x in controls[cid]["all_considered_candidates"] for r in x["rejection_reasons"]}),
    "instruction":"HALT; no widening, partner change, rule relaxation, or substitution."})
 report={"schema_version":"run27-v26-sampling-freeze-halt-report-v1","status":"HALTED" if halts else "READY",
  "proposal_effective":False,"halts":halts,"inputs":{**prov,
   "inventory_artifact_id":ARTIFACT_ID,"inventory_run_id":RUN_ID,"inventory_source_commit":INVENTORY_COMMIT,
   "inventory_artifact_sha256":ARTIFACT_SHA,"inventory_file_sha256":invsha,"candidate_set_sha256":CANDIDATE_SET_SHA},
  "plant_selection":{"seed":PLANT_SEED,"rule":PLANT_RULE,"spec_blob_sha256":PLANT_SPEC_BLOB,
   "placements_per_cell":P,"viable_cells":len(COUNTS),"selected_plant_count":len(selected),"cells":cells,
   "cross_family_offset_reuse":offset_reuse(selected),"post_insertion_revalidation":checks},
  "controls":controls,"c3_page_break_scope_note":CONTROLS["C3"]["page_break_scope_note"],
  "not_done":["No fixture documents.","No review contexts.","No model calls or dispatches.",
   "No v2.6 activation.","No merge.","No registry if halted."]}
 if halts:return report,None
 proposal={"schema_version":"run27-v26-sampling-registry-v1",
  "status":"PROPOSED_NOT_EFFECTIVE_PENDING_VINEET_ACCEPTANCE","proposal_effective":False,
  "source":{"canonical_text_sha256":SOURCE_SHA,"sidecar_sha256":PINNED_SIDECAR_SHA256,
   "plant_registry_sha256":PINNED_REGISTRY_SHA256,
   "exclusion_register_sha256":"d6f0726c23dd84c367b11854f3a57d9e1411a7a0256d9699031bd3b2d302f58f",
   "inventory_artifact_id":ARTIFACT_ID,"inventory_run_id":RUN_ID,"inventory_artifact_sha256":ARTIFACT_SHA,
   "inventory_file_sha256":invsha,"candidate_set_sha256":CANDIDATE_SET_SHA},
  "plant_selection":report["plant_selection"],"controls":controls,
  "c3_page_break_scope_note":CONTROLS["C3"]["page_break_scope_note"],
  "selection_effective_only_after_user_acceptance":True}
 return report,proposal

def write_json(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 raw=(json.dumps(data,ensure_ascii=False,indent=2)+"\n").encode()
 path.write_bytes(raw);return H(raw)

def main():
 p=argparse.ArgumentParser()
 p.add_argument("--inventory",required=True,type=Path);p.add_argument("--source",type=Path,default=SRC)
 p.add_argument("--sidecar",type=Path,default=SIDECAR);p.add_argument("--registry",type=Path,default=REGISTRY)
 p.add_argument("--captions",type=Path,default=CAPTIONS)
 p.add_argument("--output",type=Path,default=ROOT/"docs/experiments/run27-v26-sampling-registry-v1.json")
 p.add_argument("--halt-report",type=Path,default=ROOT/"docs/experiments/run27-v26-sampling-freeze-halt-report-v1.json")
 a=p.parse_args();report,proposal=build(a);reportsha=write_json(a.halt_report,report)
 if proposal is None:
  if a.output.exists():a.output.unlink()
  print(json.dumps({"status":"HALTED","halt_report_sha256":reportsha,"registry_written":False,
   "halts":len(report["halts"]),"selected_plant_count":report["plant_selection"]["selected_plant_count"]},indent=2));return
 regsha=write_json(a.output,proposal)
 print(json.dumps({"status":proposal["status"],"registry_sha256":regsha,"halt_report_sha256":reportsha},indent=2))

if __name__=="__main__":main()
