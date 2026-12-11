#!/usr/bin/env python3
"""Keyless, report-only analysis of a Run 27 baseline pilot artifact."""
import argparse,json,re,statistics
from collections import Counter,defaultdict
from pathlib import Path

def sentence_set(text) -> set[str]:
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
def grounded_spans(parsed,source_text):
 if not isinstance(parsed,dict) or not isinstance(parsed.get("insights"),list): return []
 sentences=sentence_set(source_text); found=set()
 for insight in parsed["insights"]:
  if not isinstance(insight,dict): continue
  a=re.sub(r"\s+"," ",str(insight.get("source_quote_a") or "")).strip()
  b=re.sub(r"\s+"," ",str(insight.get("source_quote_b") or "")).strip()
  if a in sentences and b in sentences and a!=b: found.add(tuple(sorted((a,b))))
 return [list(x) for x in sorted(found)]
def ungrounded_count(parsed,source_text):
 if not isinstance(parsed,dict) or not isinstance(parsed.get("insights"),list): return None
 sentences=sentence_set(source_text); count=0
 for insight in parsed["insights"]:
  if not isinstance(insight,dict):
   count+=1; continue
  a=re.sub(r"\s+"," ",str(insight.get("source_quote_a") or "")).strip()
  b=re.sub(r"\s+"," ",str(insight.get("source_quote_b") or "")).strip()
  if not (a in sentences and b in sentences and a!=b): count+=1
 return count
def distribution(values):
 vals=[float(x) for x in values if x is not None]
 if not vals:return {"n":0,"min":None,"median":None,"mean":None,"max":None}
 return {"n":len(vals),"min":min(vals),"median":statistics.median(vals),"mean":statistics.mean(vals),"max":max(vals)}
def repeat_identity(rows, values, span_sets=False):
 if len(rows)!=3:return None
 if span_sets and any(row.get("category") in {"unparseable","transport_failure"} for row in rows):
  return "not_evaluable"
 if span_sets and any(not isinstance(row.get("parsed"),dict)
                       or not isinstance(row["parsed"].get("insights"),list) for row in rows):
  return "not_evaluable"
 if not span_sets and any(not isinstance(value,str) or not value for value in values):
  return "not_evaluable"
 return len({json.dumps(value,ensure_ascii=False,sort_keys=True) for value in values})==1
def analyze(root: Path):
 schedule=json.loads((root/"schedule.json").read_text(encoding="utf-8"))
 inputs=json.loads((root/"inputs.json").read_text(encoding="utf-8"))
 events=[json.loads(x) for x in (root/"ledger.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
 starts={}; finishes={}
 for event in events:
  if event["event"]=="attempt_started": starts[event["request_id"]]=event
  elif event["event"]=="attempt_finished": finishes[event["request_id"]]=event
 records=list(finishes.values()); by_mode=defaultdict(list)
 for row in records:by_mode[row["mode"]].append(row)
 modes={}
 for mode in ("chunked","whole_document"):
  rows=by_mode.get(mode,[])
  modes[mode]={"latency_seconds":distribution([x.get("latency_seconds") for x in rows]),
   "completion_tokens":distribution([(x.get("usage") or {}).get("completion_tokens") for x in rows]),
   "finish_reason_counts":dict(Counter(x.get("finish_reason") or "missing" for x in rows)),
   "attempt_records":len(rows)}
 categories=Counter(x.get("category","missing") for x in records)
 http_errors=sum(1 for x in records if isinstance(x.get("http_status"),int) and x["http_status"]>=400)
 http_429_5xx=sum(1 for x in records if isinstance(x.get("http_status"),int) and (x["http_status"]==429 or x["http_status"]>=500))
 models=sorted({x["response_model"] for x in records if isinstance(x.get("response_model"),str)})
 by_input=defaultdict(list)
 for row in records:by_input[row["chunk_id"]].append(row)
 repeats={}
 for chunk_id,item in inputs.items():
  rows=sorted(by_input.get(chunk_id,[]),key=lambda x:x["repeat"])
  hashes=[x.get("raw_content_sha256") for x in rows]
  span_sets=[grounded_spans(x.get("parsed"),item["source_text"]) for x in rows]
  ungrounded_counts=[x.get("ungrounded_alert_count",ungrounded_count(x.get("parsed"),item["source_text"])) for x in rows]
  raw_identity=repeat_identity(rows,hashes)
  span_identity=repeat_identity(rows,span_sets,span_sets=True)
  repeats[chunk_id]={"records":len(rows),
   "exact_raw_output_identity_across_three_repeats":raw_identity,
   "quote_grounded_span_set_identity_across_three_repeats":span_identity,
   "raw_content_sha256_by_repeat":hashes,
   "quote_grounded_alert_spans_by_repeat":span_sets,
   "ungrounded_alert_count_by_repeat":ungrounded_counts}
 attempted=len(starts)
 return {"analysis_type":"descriptive_only_no_decision","scheduled_requests":len(schedule["requests"]),
  "attempted_requests":attempted,"finished_records":len(records),"hard_attempt_cap":schedule["hard_attempt_cap"],
  "per_mode":modes,"category_counts":dict(categories),
  "transport_failure_rate":categories.get("transport_failure",0)/attempted if attempted else None,
  "http_failure_count":http_errors,"http_failure_rate":http_errors/attempted if attempted else None,
  "http_429_5xx_count":http_429_5xx,"http_429_5xx_rate":http_429_5xx/attempted if attempted else None,
  "distinct_response_model_strings":models,"per_input_repeat_comparison":repeats,
  "note":"Report only. No revisit-r or other pilot decision is applied."}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--artifact-dir",type=Path,required=True);ap.add_argument("--output",type=Path)
 args=ap.parse_args();report=analyze(args.artifact_dir);raw=json.dumps(report,ensure_ascii=False,indent=2)+"\n"
 if args.output:args.output.write_text(raw,encoding="utf-8")
 print(raw,end="")
if __name__=="__main__":main()
