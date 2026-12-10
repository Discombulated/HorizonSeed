#!/usr/bin/env python3
"""C1-only Option 1 boundary audit; isolated from the certified plant enumerator."""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, sys, tempfile
from pathlib import Path

SOURCE_SHA256 = "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
SIDECAR_SHA256 = "53ca480933e3145af351af2f965711c30e85592d1f6176aeb0aada15d36aeefe"
REGISTRY_SHA256 = "aa248a6b1f57128d089317d1f309a3673337c91490bd1c4d71e84cdf5db9b066"
EXCLUSION_SHA256 = "d6f0726c23dd84c367b11854f3a57d9e1411a7a0256d9699031bd3b2d302f58f"
SEED = "hs-run27-v26-placement-selection-v1-20261208"
CONTROL = "The Department will review its counterterrorism approach annually."
PARTNER_START, PARTNER_END = 47420, 47617
PARTNER_PARAGRAPH = (47387, 47617)
CAP, OVERLAP, STRIDE, MARGIN = 16000, 1280, 14720, 300
CANDIDATES = {
    47387: ("C1-P25-BEFORE-PARTNER-47387", "BEFORE"),
    47617: ("C1-P25-AFTER-PARTNER-47617", "AFTER"),
}
REVIEWED_BOUNDARIES = (45455, 45589, 46115, 46685, 47134, 47387, 47621, 47860, 47617)

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()

def paragraph_spans(text: str):
    start = 0
    for match in re.finditer(r"\n[ \t]*\n|\f+", text):
        if text[start:match.start()].strip():
            yield start, match.start(), text[start:match.start()]
        start = match.end()
    if text[start:].strip():
        yield start, len(text), text[start:]

def paragraph_kind(text: str) -> str:
    if is_list_item(text):
        return "list_item"
    if re.match(r"^\s*\d+\s+UNCLASSIFIED\s*$", text, re.I):
        return "page_number_footer"
    return "body_or_other"

def is_list_item(text: str) -> bool:
    return any(re.match(r"^\s*(?:►|•|▪|◦|-|\*|\d+[.)])\s+", line)
               for line in text.splitlines() if line.strip())

def phrase_spans(text: str, phrase: str):
    parts = re.split(r"(\s+)", phrase)
    pattern = "".join(r"\s+" if part.isspace() else re.escape(part)
                      for part in parts if part)
    return [m.span(1) for m in re.finditer(f"(?=({pattern}))", text)]

def candidate_id(offset: int):
    item = CANDIDATES.get(offset)
    return item[0] if item else None

def insertion_for(offset: int) -> str:
    if offset == 47387:
        return CONTROL + "\n\n"
    if offset == 47617:
        return "\n\n" + CONTROL
    raise ValueError(f"unsupported C1 paragraph boundary: {offset}")

def control_span(offset: int, insertion: str) -> tuple[int, int]:
    prefix = len(insertion) - len(CONTROL) if offset == 47617 else 0
    start = offset + prefix
    return start, start + len(CONTROL)

def rule_r1(offset: int, insertion: str, exclusion: tuple[int, int]) -> dict:
    start, end = exclusion
    insertion_end = offset + len(insertion)
    passed = insertion_end <= start or offset >= end
    return {"id":"R1","status":"PASS" if passed else "FAIL","basis":"frozen",
            "insertion_span":[offset,insertion_end],"insertion_string":insertion,
            "insertion_string_repr":repr(insertion),"effective_exclusion_span":[start,end],
            "description":"Frozen callout exclusion expanded by 300 characters on either side."}

def rule_r2(offset: int) -> dict:
    passed = offset in CANDIDATES
    return {"id":"R2","status":"PASS" if passed else "FAIL","basis":"new_C1_only",
            "reason":None if passed else "not paragraph-adjacent to the partner paragraph",
            "description":"Only the exact start or end offset of the fixed partner paragraph is a candidate."}

def rule_r3(source: str, offset: int) -> dict:
    insertion = insertion_for(offset)
    modified = source[:offset] + insertion + source[offset:]
    paragraphs = list(paragraph_spans(modified))
    controls = [p for p in paragraphs if p[2] == CONTROL]
    shift = len(insertion) if offset <= PARTNER_START else 0
    ps, pe = PARTNER_START + shift, PARTNER_END + shift
    partner_paras = [p for p in paragraphs if p[0] <= ps and pe <= p[1]]
    partner_is_list = len(partner_paras) == 1 and is_list_item(partner_paras[0][2])
    standalone = len(controls) == 1
    control_is_list = any(is_list_item(p[2]) for p in controls)
    footers = [p for p in paragraphs if re.search(r"\b17\s+UNCLASSIFIED\b", p[2])]
    footer_separate = len(footers) == 1 and CONTROL not in footers[0][2]
    control_in_partner = bool(controls and controls[0] in partner_paras)
    passed = (standalone and not control_is_list and partner_is_list
              and not control_in_partner and footer_separate)
    suffix = source[offset:offset+100]
    cs = control_span(offset, insertion)
    return {
        "id":"R3","status":"PASS" if passed else "FAIL","basis":"new_C1_only",
        "insertion_string":insertion,"insertion_string_repr":repr(insertion),
        "insertion_span":[offset,offset+len(insertion)],
        "control_span_after_insertion":list(cs),"partner_span_after_insertion":[ps,pe],
        "control_is_standalone_paragraph":standalone,"control_is_list_item":control_is_list,
        "partner_remains_list_item":partner_is_list,
        "control_merges_with_partner_list_item":control_in_partner,
        "footer_remains_separate":footer_separate,
        "footer_paragraphs":[{"span":[p[0],p[1]],"text":p[2]} for p in footers],
        "raw_text_following_insertion":suffix,
        "raw_text_following_insertion_repr":repr(suffix),
        "reason":None if passed else (
            "control merges with the partner list-item paragraph" if control_in_partner else
            "control is not a standalone non-list paragraph" if not standalone or control_is_list else
            "partner is no longer a list item" if not partner_is_list else
            "page footer is not separate from the control"
        ),
        "description":"The control must be its own paragraph outside every list item."
    }

def shared_windows(source: str, offset: int) -> dict:
    insertion = insertion_for(offset)
    modified = source[:offset] + insertion + source[offset:]
    cs = control_span(offset, insertion)
    shift = len(insertion) if offset <= PARTNER_START else 0
    ps = (PARTNER_START + shift, PARTNER_END + shift)
    windows = [(i, st, min(len(modified), st + CAP))
               for i, st in enumerate(range(0, len(modified), STRIDE))]
    shared = [(i, st, en) for i, st, en in windows
              if st <= cs[0] and cs[1] <= en and st <= ps[0] and ps[1] <= en]
    return {"id":"R4","status":"PASS" if shared else "FAIL","basis":"frozen_geometry",
            "insertion_string":insertion,"insertion_string_repr":repr(insertion),
            "insertion_span":[offset,offset+len(insertion)],
            "control_span_after_insertion":list(cs),"partner_span_after_insertion":list(ps),
            "post_insertion_character_count":len(modified),
            "shared_window_indices":[x[0] for x in shared],
            "shared_windows":[{"index":i,"start":st,"end":en} for i,st,en in shared],
            "description":"Complete control and partner spans must share an identical post-insertion chunk window."}

def rule_r5() -> dict:
    return {"id":"R5","status":"NOT_APPLICABLE","basis":"not_frozen_for_controls",
            "description":"v2.5 specifies 1,280-character clearance for inserted plant spans in adjacent/far bins, not compatible-control insertions."}

def main():
    ap = argparse.ArgumentParser()
    for name in ("source","sidecar","registry","exclusions","output"):
        ap.add_argument("--"+name, required=True)
    ap.add_argument("--assert-reproducible",action="store_true")
    args = ap.parse_args()
    raw = {n:Path(getattr(args,n)).read_bytes() for n in ("source","sidecar","registry","exclusions")}
    expected = {"source":SOURCE_SHA256,"sidecar":SIDECAR_SHA256,
                "registry":REGISTRY_SHA256,"exclusions":EXCLUSION_SHA256}
    for name,data in raw.items():
        actual=sha256(data)
        if actual != expected[name]:
            raise SystemExit(f"{name} SHA-256 mismatch: {actual} != {expected[name]}")
    source=raw["source"].decode("utf-8")
    if len(source)!=63020: raise SystemExit("canonical source character count mismatch")
    sidecar,registry,exclusions=(json.loads(raw[n]) for n in ("sidecar","registry","exclusions"))
    if sidecar.get("status")!="PDF_SOURCE_VERIFIED_BY_REPRODUCTION" or sidecar.get("cleaned_text_sha256")!=SOURCE_SHA256:
        raise SystemExit("historical page sidecar/source binding mismatch")
    po=sidecar.get("page_offsets",[]); pd=sidecar.get("page_diagnostics_against_recovered_canonical",[])
    if len(po)!=34 or len(pd)!=34: raise SystemExit("historical page map incomplete")
    page_map={}
    for p,d in zip(po,pd):
        n=p["pdf_page"]
        if (d.get("pdf_page")!=n or d.get("exact_sequential_match") is not True
            or d.get("canonical_start_char")!=p["start_char"]
            or d.get("canonical_end_char_exclusive")!=p["end_char_exclusive"]):
            raise SystemExit(f"historical page {n} does not exactly map to canonical text")
        page_map[n]=(p["start_char"],p["end_char_exclusive"])
    c1=next(x for x in registry["controls"] if x["id"]=="C1")
    if c1["text"]!=CONTROL: raise SystemExit("C1 differs from frozen registry")
    partner=registry["families"]["P3"]["detection_partners"][0]
    if (partner["start"],partner["end"])!=(PARTNER_START,PARTNER_END):
        raise SystemExit("fixed partner offsets differ from registry")
    raw_partner=source[PARTNER_START:PARTNER_END]
    if normalize(raw_partner)!=normalize(partner["text"]): raise SystemExit("partner text/source mismatch")
    pp=[p for p in paragraph_spans(source) if p[0]<=PARTNER_START and PARTNER_END<=p[1]]
    if len(pp)!=1 or pp[0][:2]!=PARTNER_PARAGRAPH or not is_list_item(pp[0][2]):
        raise SystemExit("partner paragraph span or list classification mismatch")
    callout=next(b for b in exclusions["blocks"] if b["id"]=="CALLOUT-P25")
    first=phrase_spans(source,normalize(callout["fragments"][0]["text"]))
    last=phrase_spans(source,normalize(callout["fragments"][-1]["text"]))
    if len(first)!=1 or len(last)!=1: raise SystemExit("callout fragments do not resolve uniquely")
    exclusion=(first[0][0]-MARGIN,last[0][1]+MARGIN)
    allp=list(paragraph_spans(source))
    boundaries={}
    for page in (24,25,26):
        a,b=page_map[page]
        for st,en,txt in (p for p in allp if a<=p[0] and p[1]<=b):
            for offset,edge in ((st,"BEFORE_PARAGRAPH"),(en,"AFTER_PARAGRAPH")):
                boundaries.setdefault(offset,{"raw_offset":offset,"pdf_page":page,
                    "printed_page":page-8,"boundary_edge":edge,"paragraph_start":st,
                    "paragraph_end":en,"paragraph_kind":paragraph_kind(txt),
                    "paragraph_preview":normalize(txt)[:120]})
    candidates=[]
    for offset,(cid,side) in CANDIDATES.items():
        insertion=insertion_for(offset)
        rules=[rule_r1(offset,insertion,exclusion),rule_r2(offset),
               rule_r3(source,offset),shared_windows(source,offset),rule_r5()]
        candidates.append({"candidate_id":cid,"side":side,"raw_offset":offset,
            "insertion_string":insertion,"insertion_string_repr":repr(insertion),
            "insertion_span":[offset,offset+len(insertion)],
            "control_span_after_insertion":list(control_span(offset,insertion)),
            "status":"PASS" if all(r["status"]=="PASS" for r in rules[:4]) else "FAIL",
            "rules_applied_in_order":rules})
    boundary_results=[]
    for offset in sorted(boundaries):
        row=boundaries[offset]
        if offset in CANDIDATES:
            c=next(x for x in candidates if x["raw_offset"]==offset)
            boundary_results.append({**row,"candidate_id":c["candidate_id"],
                "status":c["status"],"rule":"candidate evaluated under ordered rules R1-R5"})
        else:
            boundary_results.append({**row,"candidate_id":None,"status":"FAIL",
                "rule_id":"R2","rule":"not paragraph-adjacent to the partner paragraph",
                "basis":"new_C1_only"})
    for x in candidates:
        x["ranking_sha256"]=sha256((SEED+"\0"+x["candidate_id"]).encode("utf-8"))
    ranked_candidates=sorted(candidates,key=lambda x:(x["ranking_sha256"],x["candidate_id"]))
    for rank,x in enumerate(ranked_candidates,1): x["rank"]=rank
    survivors=[x for x in ranked_candidates if x["status"]=="PASS"]
    report={
      "schema_version":"run27-c1-option1-boundary-enumeration-v2",
      "status":"HALTED_ZERO_SURVIVORS" if not survivors else "ENUMERATED_WITH_SURVIVOR",
      "inputs":{"canonical_text_sha256":SOURCE_SHA256,"historical_page_sidecar_sha256":SIDECAR_SHA256,
        "registry_sha256":REGISTRY_SHA256,"exclusion_register_sha256":EXCLUSION_SHA256,
        "seed":SEED,"chunk_geometry":{"target_chunks":1,"cap":CAP,"overlap":OVERLAP,"stride":STRIDE}},
      "fixed_control":CONTROL,
      "fixed_partner":{"raw_span":[PARTNER_START,PARTNER_END],"paragraph_span":list(PARTNER_PARAGRAPH),
        "pdf_page":25,"printed_page":17,"exact_raw_text":raw_partner},
      "candidate_set_definition":{"rule_id":"R2","basis":"new_C1_only",
        "definition":"Exactly the BEFORE start and AFTER end boundaries of partner paragraph [47387,47617). No other boundary is a candidate.",
        "candidate_ids":[CANDIDATES[47387][0],CANDIDATES[47617][0]]},
      "ordered_rule_catalog":[
        {"id":"R1","order":1,"basis":"frozen","name":"Callout exclusion margin","definition":"Insertion span must not intersect the reviewed callout exclusion expanded by 300 characters on either side."},
        {"id":"R2","order":2,"basis":"new_C1_only","name":"Paragraph-adjacent to partner paragraph","definition":"Only offsets 47387 and 47617 are candidates; all other PDF p24-p26 paragraph boundaries fail as not paragraph-adjacent."},
        {"id":"R3","order":3,"basis":"new_C1_only","name":"Separate control paragraph outside list items","definition":"After insertion the control must be a standalone paragraph outside any list item."},
        {"id":"R4","order":4,"basis":"frozen_geometry","name":"Shared chunk window","definition":"The complete control and partner spans must be contained in at least one identical post-insertion chunk window."},
        {"id":"R5","order":5,"basis":"not_frozen_for_controls","name":"1,280-character chunk-boundary clearance","definition":"Not applied: v2.5 states this for inserted plant spans in adjacent/far bins, not compatible-control insertions."}],
      "rules_added_for_c1":[
        {"id":"R2","rule":"Candidate set is exactly the BEFORE and AFTER paragraph boundaries of the fixed partner paragraph; every other paragraph boundary fails as not paragraph-adjacent."},
        {"id":"R3","rule":"The inserted control must remain a standalone paragraph outside any list item."}],
      "r5_protocol_interpretation":{"applies_to_c1_control":False,
        "reason":"v2.5 does not explicitly extend the 1,280-character plant-span clearance rule to compatible controls; no control-specific clearance rule is inferred."},
      "step_1_all_paragraph_boundaries_pdf_24_to_26":boundary_results,
      "step_2_candidate_rule_evaluations":candidates,
      "step_3_exact_insertion_simulations":[
        {
          "candidate_id":x["candidate_id"],"side":x["side"],"raw_offset":x["raw_offset"],
          "insertion_string":x["insertion_string"],"insertion_string_repr":x["insertion_string_repr"],
          "insertion_span":x["insertion_span"],
          "control_span_after_insertion":x["control_span_after_insertion"],
          "partner_span_after_insertion":next(r for r in x["rules_applied_in_order"] if r["id"]=="R3")["partner_span_after_insertion"],
          "R1":next(r for r in x["rules_applied_in_order"] if r["id"]=="R1"),
          "R3":next(r for r in x["rules_applied_in_order"] if r["id"]=="R3"),
          "R4":next(r for r in x["rules_applied_in_order"] if r["id"]=="R4")
        } for x in candidates
      ],
      "step_4_full_ranked_candidates":ranked_candidates,
      "step_5_full_ranked_survivors":survivors,
      "reviewed_boundary_test_cases":[{"raw_offset":o,"expected_R2":"PASS" if o in CANDIDATES else "FAIL"} for o in REVIEWED_BOUNDARIES],
      "not_performed":["model calls","workflow dispatch","merges to main","fixtures","review contexts",
        "budget calculation","k selection","sampling freeze","v2.6 activation","registry changes",
        "exclusion-register changes","certified inventory enumerator changes"]}
    output_bytes=(json.dumps(report,ensure_ascii=False,indent=2)+"\n").encode("utf-8")
    Path(args.output).write_bytes(output_bytes)
    if args.assert_reproducible:
        with tempfile.TemporaryDirectory() as tmp:
            second=Path(tmp)/"rerun.json"
            command=[sys.executable,str(Path(__file__).resolve()),
                "--source",args.source,"--sidecar",args.sidecar,
                "--registry",args.registry,"--exclusions",args.exclusions,
                "--output",str(second)]
            subprocess.run(command,check=True,capture_output=True,text=True)
            assert second.read_bytes()==Path(args.output).read_bytes(), "rerun output differs byte-for-byte"
    print(json.dumps({"status":report["status"],"survivors":len(survivors),
      "candidates":[{"id":x["candidate_id"],"status":x["status"],
                     "ranking_sha256":x["ranking_sha256"],"rank":x["rank"]} for x in ranked_candidates],
      "output":args.output,"byte_for_byte_rerun_assertion":args.assert_reproducible},indent=2))

if __name__=="__main__": main()
