#!/usr/bin/env python3
"""Blinded semantic adjudication of Run 27 detector outputs against a frozen gold set.

Generation never sees gold labels. This separate judge evaluates each candidate
using only its explicit source_quote fields, verifies those quotations against
the full source document, and classifies matches to gold items/negative controls.
Model judgements are auditable estimates, not ground truth; ambiguous cases stay
visible and precision is reported as a range.
"""
import argparse
import hashlib
import json
import os
import re
import time
import unicodedata
from pathlib import Path
from openai import OpenAI

QUOTE_TRANSLATION = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201b": "'",
    "\u201c": '"', "\u201d": '"', "\u201f": '"',
    "\u2013": "-", "\u2014": "-", "\u00a0": " ",
})
JUDGE_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
ELIGIBLE = {
    "A_generic_four_class": {"G1", "G2", "G3", "G4"},
    "B_exact_pass2": {"G1"},
}
CLASS_MAP = {
    "A": {"contradiction"},
    "B": {"structural_tension"},
    "C": {"unsupported_assumption"},
    "D": {"feasibility_gap"},
}


def norm(value):
    value = unicodedata.normalize("NFKC", str(value)).translate(QUOTE_TRANSLATION)
    value = re.sub(r"\s+", " ", value).strip().casefold()
    # Ignore terminal punctuation only. Internal punctuation and wording stay
    # exact; this is not fuzzy matching.
    return re.sub(r"""[\s.,;:!?…'")\]}]+$""", "", value)


def extract_findings(parsed):
    if isinstance(parsed, list):
        return parsed
    if isinstance(parsed, dict):
        for key in ("findings", "insights", "candidates", "results"):
            value = parsed.get(key)
            if isinstance(value, list):
                return value
    return []


def source_quotes(finding):
    """Only explicit evidence fields count; rationale/title echoes never count."""
    keys = ("source_quote_a", "source_quote_b", "evidence", "evidence_quote",
            "evidence_excerpt", "source_evidence", "quote_a", "quote_b")
    found = []
    for key in keys:
        value = finding.get(key) if isinstance(finding, dict) else None
        if isinstance(value, str) and value.strip():
            found.append(value.strip())
        elif isinstance(value, list):
            found.extend(str(x).strip() for x in value if isinstance(x, str) and x.strip())
        elif isinstance(value, dict):
            found.extend(str(x).strip() for x in value.values()
                         if isinstance(x, str) and x.strip())
    # Some Pass 2 schemas put CLAIM A/B inside a single evidence string.
    expanded = []
    for q in found:
        parts = re.split(r"CLAIM [AB]:\s*", q)
        expanded.extend(p.strip() for p in parts[1:] if p.strip())
        if len(parts) == 1:
            expanded.append(q)
    out = []
    for q in expanded:
        if norm(q) not in {norm(x) for x in out}:
            out.append(q)
    return out


def judge_prompt(finding, quotes, gold, controls):
    compact_gold = [{"id": x["id"], "class": x.get("class"),
                     "label": x.get("label"), "claim": x["claim"],
                     "evidence": [e["quote"] for e in x.get("evidence", [])]}
                    for x in gold]
    compact_controls = [{"id": x["id"], "claim": x["claim"],
                         "evidence": [e["quote"] for e in x.get("evidence", [])]}
                        for x in controls]
    payload = {
        "candidate": finding,
        "candidate_source_quotes": quotes,
        "gold_items": compact_gold,
        "negative_controls": compact_controls,
    }
    return """You are an independent, blinded adjudicator. The candidate was produced by a policy-analysis detector. Decide whether it substantively identifies the SAME underlying issue as any gold item, or incorrectly asserts a negative control as a problem.

Rules:
- Do not reward shared keywords alone. Compare the actual relation, actors, scope, conditions, causal mechanism and direction of the claim.
- Candidate evidence is limited to candidate_source_quotes. Ignore quotations echoed in title, description, rationale or other fields unless repeated in this explicit evidence list.
- A candidate source quote is grounded only if its normalized text is present in the supplied source document evidence list? You do not have the full document; the harness separately verifies exact candidate quote occurrence. Treat the supplied quote list as mechanically source-verified only where the harness says so.
- For a gold match, at least TWO DISTINCT gold evidence quotations must be represented by the candidate's source quotes (allow close paraphrase only when unmistakable, and explain it). Also require same substantive tension, not just the same topic.
- A finding that merely repeats N1's 3.5% + 1.5% decomposition or N2's consistent Europe responsibility is a false positive, not a hit.
- Return one decision for every gold item and every negative control. status must be hit, miss, false_positive, or ambiguous. Use false_positive only for a substantive match to a negative control. For gold items, use hit/miss/ambiguous. confidence is 0..1. Do not force a match. Class compatibility must be considered, but do not reject solely because a label differs if the substantive class clearly maps.
- Include matched_gold_evidence (exact quote strings from the gold set), matched_candidate_quotes (exact candidate quote strings), rationale, and confidence.
Also adjudicate the finding overall, independently of whether it matches this limited gold set. overall_assessment must be valid_finding, unsupported_finding, or ambiguous. A valid_finding may be a genuinely novel issue not represented by G1-G4; do not force it into a gold item. Assess internal logic, source grounding, materiality and whether a reasonable reading reconciles the claims. unsupported_finding includes fabricated/ungrounded evidence, compatible claims presented as contradictions, or unsupported leaps.
Return JSON only:
{"overall_assessment":"valid_finding|unsupported_finding|ambiguous","overall_confidence":0.0,"overall_rationale":"...","decisions":[{"item_id":"G1","kind":"gold","status":"hit|miss|ambiguous","confidence":0.0,"matched_gold_evidence":[],"matched_candidate_quotes":[],"rationale":"..."}]}
For negative controls use kind="negative_control" and status="false_positive|miss|ambiguous".
INPUT:
""" + json.dumps(payload, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", default="tools/nds_gold_set.json")
    ap.add_argument("--document", default="run27/live-output/source-extracted.txt")
    ap.add_argument("--calls", default="run27-six-call-comparison.json")
    ap.add_argument("--output", default="run27-gold-semantic-audit.json")
    ap.add_argument("--judge-model", default=JUDGE_MODEL)
    args = ap.parse_args()
    key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not key:
        raise SystemExit("NVIDIA_API_KEY secret missing; semantic adjudication cannot run.")
    goldset = json.loads(Path(args.gold).read_text(encoding="utf-8"))
    document = norm(Path(args.document).read_text(encoding="utf-8"))
    experiment = json.loads(Path(args.calls).read_text(encoding="utf-8"))
    gold, controls = goldset.get("gold", []), goldset.get("negative_controls", [])
    source_checks = []
    for item in gold + controls:
        for i, ev in enumerate(item.get("evidence", []), 1):
            present = norm(ev["quote"]) in document
            source_checks.append({"item_id": item["id"], "evidence_index": i,
                                  "found_in_full_document": present,
                                  "quote": ev["quote"], "pdf_page": ev.get("pdf_page")})
    missing = [x for x in source_checks if not x["found_in_full_document"]]
    if missing:
        Path(args.output).write_text(json.dumps({"error": "gold source quotes missing",
            "missing": missing}, indent=2), encoding="utf-8")
        raise SystemExit("Gold quotes missing from full extracted text; refusing to score.")

    client = OpenAI(base_url="https://integrate.api.nvidia.com/v1",
                    api_key=key, timeout=180.0, max_retries=0)
    audit_calls, repeat_rows = [], []
    prompt_version = "hs-run27-blinded-semantic-adjudicator-v1"
    for call in experiment.get("calls", []):
        findings = extract_findings(call.get("parsed_json"))
        finding_rows = []
        for fi, finding in enumerate(findings, 1):
            if not isinstance(finding, dict):
                finding_rows.append({"finding_index": fi, "status": "invalid_candidate"})
                continue
            quotes = source_quotes(finding)
            grounded = [q for q in quotes if norm(q) and norm(q) in document]
            ungrounded = [q for q in quotes if q not in grounded]
            eligible = ELIGIBLE.get(call.get("arm"), set())
            prompt = judge_prompt(finding, grounded, gold, controls)
            row = {"finding_index": fi, "title": finding.get("title"),
                   "finding_class": finding.get("finding_class"),
                   "candidate_source_quotes": quotes,
                   "grounded_source_quotes": grounded,
                   "ungrounded_source_quotes": ungrounded,
                   "decisions": [], "judge_status": "not_run"}
            if not grounded:
                row["judge_status"] = "skipped_no_grounded_source_evidence"
                finding_rows.append(row)
                continue
            started = time.time()
            raw, parsed, error = "", None, None
            try:
                response = client.chat.completions.create(
                    model=args.judge_model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.0, max_tokens=4096,
                    response_format={"type": "json_object"},
                    extra_body={"chat_template_kwargs": {"enable_thinking": False}})
                raw = response.choices[0].message.content or ""
                parsed = json.loads(raw)
                if not isinstance(parsed, dict):
                    raise ValueError("Judge response must be a JSON object")
                assessment = parsed.get("overall_assessment")
                if assessment not in {"valid_finding", "unsupported_finding", "ambiguous"}:
                    raise ValueError("Judge overall_assessment missing or invalid")
                decisions = parsed.get("decisions", [])
                expected = {x["id"] for x in gold + controls}
                got = {d.get("item_id") for d in decisions if isinstance(d, dict)}
                if got != expected:
                    raise ValueError("Judge output item IDs incomplete or unexpected")
                row["decisions"] = decisions
                row["overall_assessment"] = assessment
                row["overall_confidence"] = parsed.get("overall_confidence")
                row["overall_rationale"] = parsed.get("overall_rationale", "")
                row["judge_status"] = "completed"
            except Exception as exc:
                error = {"type": type(exc).__name__, "message": str(exc)}
                row["judge_status"] = "error"
            log = {"arm": call.get("arm"), "repeat": call.get("repeat"),
                   "finding_index": fi, "model": args.judge_model,
                   "temperature": 0.0, "prompt_version": prompt_version,
                   "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                   "started_at_unix": started, "elapsed_seconds": round(time.time()-started, 3),
                   "raw_response": raw, "parsed_response": parsed, "error": error}
            audit_calls.append(log)
            for decision in row["decisions"]:
                item_id = decision.get("item_id")
                if item_id in {x["id"] for x in gold} and item_id not in eligible:
                    decision["eligibility"] = "not_eligible_for_strict_detector_arm"
                else:
                    decision["eligibility"] = "eligible"
                if decision.get("kind") == "gold" and decision.get("status") == "hit":
                    matched = decision.get("matched_gold_evidence", [])
                    candidate_matched = decision.get("matched_candidate_quotes", [])
                    # Conservative mechanical floor: two distinct gold quotes and
                    # two distinct source-grounded candidate quotes must be named.
                    if len({norm(x) for x in matched}) < 2 or len({norm(x) for x in candidate_matched}) < 2:
                        decision["status"] = "ambiguous"
                        decision["rationale"] += " Downgraded: fewer than two distinct evidence quotes were identified."
                if decision.get("eligibility") == "not_eligible_for_strict_detector_arm":
                    decision["status_for_scoring"] = "not_eligible"
                else:
                    decision["status_for_scoring"] = decision.get("status")
            finding_rows.append(row)
        audit_calls.append({"arm": call.get("arm"), "repeat": call.get("repeat"),
                            "status": call.get("status"), "findings": finding_rows})
        repeat_rows.append({"arm": call.get("arm"), "repeat": call.get("repeat"),
                            "generation_status": call.get("status"),
                            "candidate_count": len(findings), "findings": finding_rows})

    summary = []
    arms = sorted({c.get("arm") for c in experiment.get("calls", [])})
    for arm in arms:
        eligible = ELIGIBLE.get(arm, set())
        for item in gold:
            if item["id"] not in eligible:
                summary.append({"arm": arm, "item_id": item["id"], "class": item.get("class"),
                                "strict_detector_fit": item.get("strict_detector_fit"),
                                "eligible": False, "hits_k_of_3": None})
                continue
            hits = set()
            ambiguous = set()
            for c in repeat_rows:
                if c["arm"] != arm:
                    continue
                for f in c["findings"]:
                    for d in f.get("decisions", []):
                        if d.get("item_id") == item["id"]:
                            if d.get("status_for_scoring") == "hit": hits.add(c["repeat"])
                            if d.get("status_for_scoring") == "ambiguous": ambiguous.add(c["repeat"])
            summary.append({"arm": arm, "item_id": item["id"], "class": item.get("class"),
                            "strict_detector_fit": item.get("strict_detector_fit"),
                            "eligible": True, "hits_k_of_3": len(hits),
                            "hit_repeats": sorted(hits), "ambiguous_repeats": sorted(ambiguous)})
    precision = []
    for arm in arms:
        rows = [c for c in repeat_rows if c["arm"] == arm]
        tp = fp = amb = unscored = 0
        for c in rows:
            for f in c["findings"]:
                if f.get("judge_status") != "completed":
                    unscored += 1
                elif f.get("overall_assessment") == "valid_finding":
                    tp += 1
                elif f.get("overall_assessment") == "unsupported_finding":
                    fp += 1
                else:
                    amb += 1
        denom = tp + fp + amb
        precision.append({"arm": arm, "judge_valid_findings_including_novel": tp,
                          "unsupported_findings": fp, "ambiguous_findings": amb,
                          "unscored_findings": unscored,
                          "precision_lower_bound": round(tp/denom, 4) if denom else None,
                          "precision_upper_bound": round((tp+amb)/denom, 4) if denom else None,
                          "denominator": denom,
                          "definition": "independent judge overall validity, not gold-set-only precision"})
    result = {
        "source": goldset.get("source"), "experiment": experiment.get("manifest", {}),
        "judge": {"model": args.judge_model, "temperature": 0.0,
                  "prompt_version": prompt_version,
                  "warning": "Model-based semantic adjudication is not ground truth. Review ambiguous cases and inspect raw judge records."},
        "document_source_quote_verification": {"scope": "full normalized extracted document",
            "verified": len(source_checks), "missing": 0},
        "calls": audit_calls, "repeat_results": repeat_rows,
        "gold_repeat_semantic_summary": summary, "precision_by_arm": precision,
        "limitations": [
            "Only explicit candidate source-evidence fields are eligible; title/rationale echoes do not count.",
            "Candidate evidence quotes must occur in the full extracted source text after normalization.",
            "The independent judge can still make semantic errors; raw prompts/responses and rationales are retained. Overall precision bounds use its finding-level valid/unsupported/ambiguous assessment, including genuinely novel findings, rather than treating every non-gold finding as false.",
            "Arm B strict evaluation includes G1 only. G2-G4 are reported not eligible, not as misses.",
            "A candidate matching a negative control is counted as a false positive; ambiguous findings remain in precision bounds.",
            "This is a detector prompt diagnostic, not a full-pipeline stability estimate."
        ]
    }
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"output": args.output, "verified_source_quotes": len(source_checks),
                      "calls_scored": len(repeat_rows), "judge_requests": len(audit_calls),
                      "gold_summary_rows": len(summary), "precision": precision}))


if __name__ == "__main__":
    main()
