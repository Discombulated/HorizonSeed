#!/usr/bin/env python3
"""v2.6 feasibility-only replay/validation builder. Writes a report, never fixtures.\n\nCandidate offsets are frozen inputs from the reviewed feasibility pass; this script\nindependently recomputes their post-insertion geometry and acceptance checks. It is\nnot an open-ended paragraph-slot search algorithm.\n"""
from __future__ import annotations
import argparse, hashlib, json, re
from pathlib import Path

SOURCE_SHA="42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
N=63020
WINDOW,OVERLAP,STEP=16000,1280,14720
REG={
 "P1":{"name":"Russia","d":[(31915,31976),(31977,32069),(32911,33005)],"a":[]},
 "P2":{"name":"South Korea","d":[(56351,56481),(42307,42519),(41033,41180)],"a":[]},
 "P3":{"name":"Counterterrorism","d":[(47420,47617),(12702,12800)],"a":[(55766,56067,"7ccc41b7eaa3d138d1a3d0dea4608674ab325f669603ffe63fc28307e678296f")]}}
PLANT={
 "P1":"We will not prioritize defending the U.S. Homeland and deterring China.",
 "P2":"We will make up for allied security shortfalls from their leaders’ own irresponsible choices.",
 "P3":"The Department will not maintain a resource-sustainable approach to countering Islamic terrorists, focused on organizations that possess the capability and intent to strike the U.S. Homeland."}
# Candidate paragraph offsets retained from the reviewed feasibility pass. Each is revalidated below.
OFF={
 ("P1","same_paragraph"):32331,("P1","same_chunk"):34390,("P1","adjacent_chunks"):26692,("P1","far"):49452,
 ("P2","same_paragraph"):41180,("P2","same_chunk"):43363,("P2","adjacent_chunks"):61804,("P2","far"):24648,
 ("P3","same_paragraph"):None,("P3","same_chunk"):12082,("P3","adjacent_chunks"):22167,("P3","far"):None}
def h(b): return hashlib.sha256(b).hexdigest()
def norm(s): return re.sub(r"\s+"," ",s).strip()
def layout(s): return [(i,min(len(s),i+WINDOW)) for i in range(0,len(s),STEP)]
def contains(spans,a,b): return [i for i,(x,y) in enumerate(spans) if x<=a and b<=y]
def gap(x,y):
 if x[1]<=y[0]: return y[0]-x[1]
 if y[1]<=x[0]: return x[0]-y[1]
 return 0
def page(side,p):
 for x in side["page_offsets"]:
  if x["start_char"]<=p<x["end_char_exclusive"]: return x["pdf_page"]
 return None
def boundaries(spans,n): return sorted({v for x in spans for v in x if 0<v<n})
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--source",required=True); ap.add_argument("--sidecar",required=True)
 ap.add_argument("--output",default="run27-v26-feasibility.json")
 a=ap.parse_args()
 raw=Path(a.source).read_bytes(); s=raw.decode("utf-8"); side=json.loads(Path(a.sidecar).read_text())
 if h(raw)!=SOURCE_SHA or len(s)!=N: raise SystemExit("canonical source hash/length mismatch")
 if side.get("cleaned_text_sha256")!=SOURCE_SHA or side.get("cleaned_text_chars")!=N or side.get("status")!="PDF_SOURCE_VERIFIED_BY_REPRODUCTION": raise SystemExit("sidecar binding/status mismatch")
 if len(side.get("page_offsets",[]))!=34: raise SystemExit("expected 34 page offsets")
 # Verify all detection spans by exact offsets + whitespace-only unique normalized match.
 inventory={}
 normalized=norm(s)
 for pid,r in REG.items():
  inv=[]
  for x,y in r["d"]:
   phrase=norm(s[x:y])
   if not phrase or normalized.count(phrase)!=1: raise SystemExit(f"{pid} detection phrase [{x},{y}) not unique")
   inv.append({"role":"detection","start":x,"end":y})
  for x,y,digest in r["a"]:
   if h(s[x:y].encode())!=digest: raise SystemExit(f"{pid} geometry-anchor hash mismatch")
   inv.append({"role":"geometry_anchor","start":x,"end":y})
  inventory[pid]=inv
 base=layout(s)
 expected=[(0,16000),(14720,30720),(29440,45440),(44160,60160),(58880,63020)]
 if base!=expected: raise SystemExit(f"unexpected production chunk map: {base}")
 rows=[]
 for pid in ("P1","P2","P3"):
  for b in ("same_paragraph","same_chunk","adjacent_chunks","far"):
   off=OFF[(pid,b)]
   row={"family":pid,"family_name":REG[pid]["name"],"bin":b}
   if off is None:
    row.update(status="INFEASIBLE",reason=("No ordinary-body same-paragraph slot: both P3 detection partners and its geometry anchor occur in list items." if b=="same_paragraph" else "The full-span 16,000-character distance condition permits starts only in [28800, 31422]; every such start is within 1,280 characters of, or crosses, an internal chunk-window edge at 29440 or 30720. No far slot survives boundary clearance."))
    rows.append(row); continue
   plant=PLANT[pid]; ins=(" "+plant) if b=="same_paragraph" else plant+"\n\n"
   mod=s[:off]+ins+s[off:]; p0=off+(1 if b=="same_paragraph" else 0); p1=p0+len(plant)
   shift=len(ins)
   ps=[]
   for z in inventory[pid]:
    x,y=z["start"],z["end"]
    ps.append((x+(shift if x>=off else 0),y+(shift if y>off else 0),z["role"]))
   cs=layout(mod); pc=contains(cs,p0,p1)
   gaps=[(gap((p0,p1),(x,y)),x,y,role) for x,y,role in ps]
   nearest=min(gaps,key=lambda z:z[0]); g,nx,ny,nrole=nearest
   nids=contains(cs,nx,ny); allids=sorted({i for x,y,_ in ps for i in contains(cs,x,y)})
   shared=sorted(set(pc)&set(allids))
   bd=boundaries(cs,len(mod))
   clearance=min((min(abs(p0-v),abs(p1-v)) if not p0<=v<=p1 else 0 for v in bd),default=None)
   # Clearance is mandatory only for adjacent and far.
   clear_applies=b in ("adjacent_chunks","far")
   if b=="same_paragraph":
    para=lambda pos: len(re.findall(r"\n\n+",mod[:pos]))
    geom=para(p0)==para(nx) and g<500
   elif b=="same_chunk": geom=g>=500 and len(pc)==1 and nids==pc
   elif b=="adjacent_chunks": geom=len(pc)==len(nids)==1 and abs(pc[0]-nids[0])==1 and not set(pc)&set(nids)
   else: geom=g>=16000 and not shared
   clear_ok=(not clear_applies) or (clearance is not None and clearance>=1280)
   # For far, enforce the threshold against every occurrence in this family's registry.
   family_min=min(gap((p0,p1),(x,y)) for x,y,_ in ps)
   if b=="far": geom=family_min>=16000 and not shared
   row.update(status="PASS" if geom and clear_ok else "REJECTED",insert_offset_original=off,
    plant_length_chars=len(plant),plant_span_modified=[p0,p1],nearest_partner_role=nrole,
    nearest_partner_span_modified=[nx,ny],nearest_partner_gap_edge_to_edge_chars=g,
    minimum_gap_to_all_family_partners_chars=family_min,plant_chunk_ids=pc,
    nearest_partner_chunk_ids=nids,all_family_partner_chunk_ids=allids,shared_chunk_ids=shared,
    boundary_clearance_chars=clearance,boundary_clearance_applies=clear_applies,
    boundary_clearance_pass=clear_ok,pdf_page=page(side,p0),modified_sha256=h(mod.encode()),
    geometry_pass=geom)
   rows.append(row)
 # Render the entire P2 sentence context across the OCR page boundary; retain page break explicitly.
 p2start=s.rfind("We recognize that it is neither",0,2832)
 p2end=2929
 if p2start<0: raise SystemExit("could not locate beginning of P2 source sentence")
 left=s[p2start:2764].replace("UNCLASSIFIED","").strip()
 right=s[2766:p2end].replace("UNCLASSIFIED","").strip()
 claim=s[2832:2929]
 context=left+"\n[PDF PAGE BREAK: 5 → 6; both pages OCR-derived]\n"+right.replace(claim,"⟦REGISTERED P2 SPAN: "+claim+"⟧")
 report={"experiment":"run27_v26_feasibility_only","source_sha256":SOURCE_SHA,"source_chars":N,
  "sidecar_status":side["status"],"manifest_pdf_provenance_status":"NOT_RECORDED_IN_MANIFEST",
  "repo_history_pdf_status":"PINNED_BY_REPO_HISTORY","ocr_pages":side.get("ocr_pages",[]),
  "chunk_config":{"window_chars":WINDOW,"overlap_chars":OVERLAP,"stride_chars":STEP,"chunk_spans_original":base},
  "registry_scope":"Family-specific: each plant is checked against every detection partner and geometry anchor registered to that plant family only.",
  "boundary_rule":"1,280-character clearance applies to the full plant span only in adjacent_chunks and far; not in same_paragraph or same_chunk.",
  "p2_source_claim":{"canonical_offsets":[2832,2929],"text":claim,"context_across_page_break":context,
    "page5_image_verification":"NOT_VERIFIED_IN_THIS_RUN; page 5 is OCR-derived and must be checked against its PDF image before fixture/context approval."},
  "rows":rows,"summary":{"rows":len(rows),"pass":sum(x["status"]=="PASS" for x in rows),"rejected":sum(x["status"]=="REJECTED" for x in rows),"infeasible":sum(x["status"]=="INFEASIBLE" for x in rows)},
  "limitations":["same_paragraph and far have only P1/P2 support; P3 has no eligible cell in those bins",
   "P3 has two detection partners; P1 and P2 have three","P2 adjacent placement is in final short chunk; clearance is only 1,644 chars, 364 above minimum",
   "P2's source claim is a mid-sentence fragment; full page-5/page-6 context is emitted, but page-5 image check remains outstanding"],
  "placement_method":"Replays the explicit candidate offsets from the reviewed feasibility pass and recomputes all geometry; it does not search for alternative paragraph slots.",\n  "builder_scope":"Feasibility report only. No fixtures, contexts, or model calls are created."}
 Path(a.output).write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
 print(json.dumps(report,ensure_ascii=False,indent=2))
 if len(rows)!=12: raise SystemExit("expected 12 rows")
if __name__=="__main__": main()
