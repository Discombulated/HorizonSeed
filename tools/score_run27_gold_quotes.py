#!/usr/bin/env python3
"""Mechanical quote-overlap audit for the frozen Run 27 six-call artifact.

This script verifies gold quotes against the entire extracted document and reports
candidate-level quote overlap. It does not decide semantic equivalence: a human
must confirm that a >=2-quote candidate states the same underlying tension.
"""
import argparse
import json
import re
import unicodedata
from pathlib import Path

QUOTE_TRANSLATION = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201b": "'",
    "\u201c": '"', "\u201d": '"', "\u201f": '"',
    "\u2013": "-", "\u2014": "-", "\u00a0": " ",
})


def norm(value):
    value = unicodedata.normalize("NFKC", str(value)).translate(QUOTE_TRANSLATION)
    return re.sub(r"\s+", " ", value).strip().casefold()


def candidate_text(finding):
    # Include all string-valued fields so quote citations embedded in alternate
    # detector schemas are not silently missed.
    parts = []
    def walk(value):
        if isinstance(value, str):
            parts.append(value)
        elif isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)
    walk(finding)
    return norm(" ".join(parts))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", default="tools/nds_gold_set.json")
    ap.add_argument("--document", default="run27/live-output/source-extracted.txt")
    ap.add_argument("--calls", default="run27-six-call-comparison.json")
    ap.add_argument("--output", default="run27-gold-quote-audit.json")
    args = ap.parse_args()

    gold = json.loads(Path(args.gold).read_text(encoding="utf-8"))
    document = norm(Path(args.document).read_text(encoding="utf-8"))
    experiment = json.loads(Path(args.calls).read_text(encoding="utf-8"))

    source_checks = []
    for group in ("gold", "negative_controls"):
        for item in gold.get(group, []):
            for i, evidence in enumerate(item.get("evidence", []), 1):
                q = norm(evidence["quote"])
                source_checks.append({
                    "item_id": item["id"], "evidence_index": i,
                    "found_in_full_document": bool(q and q in document),
                    "quote": evidence["quote"],
                    "pdf_page": evidence.get("pdf_page"),
                    "page_printed": evidence.get("page_printed"),
                })
    missing_source_quotes = [x for x in source_checks if not x["found_in_full_document"]]
    if missing_source_quotes:
        raise SystemExit("Gold source quotes missing from full normalized document; inspect audit inputs.")

    calls_out = []
    arm_item_hits = {}
    for call in experiment.get("calls", []):
        parsed = call.get("parsed_json")
        if isinstance(parsed, dict):
            findings = parsed.get("findings", [])
        elif isinstance(parsed, list):
            findings = parsed
        else:
            findings = []
        finding_rows = []
        for fi, finding in enumerate(findings, 1):
            haystack = candidate_text(finding)
            row = {"finding_index": fi, "title": finding.get("title") if isinstance(finding, dict) else None,
                   "gold_quote_overlap": {}, "negative_control_quote_overlap": {}}
            for item in gold.get("gold", []):
                matches = [e["quote"] for e in item["evidence"] if norm(e["quote"]) in haystack]
                row["gold_quote_overlap"][item["id"]] = {
                    "matched_evidence_quotes": len(matches), "required_for_candidate_hit": 2,
                    "candidate_hit": len(matches) >= 2,
                    "matched_quotes": matches,
                    "semantic_same_tension_review_required": True,
                }
                if len(matches) >= 2:
                    arm_item_hits.setdefault((call.get("arm"), item["id"]), set()).add(call.get("repeat"))
            for item in gold.get("negative_controls", []):
                matches = [e["quote"] for e in item["evidence"] if norm(e["quote"]) in haystack]
                row["negative_control_quote_overlap"][item["id"]] = {
                    "matched_evidence_quotes": len(matches), "matches_any_control_evidence": bool(matches),
                    "matched_quotes": matches,
                }
            finding_rows.append(row)
        calls_out.append({"arm": call.get("arm"), "repeat": call.get("repeat"),
                          "status": call.get("status"), "findings": finding_rows})

    summary = []
    for arm in sorted({c.get("arm") for c in experiment.get("calls", [])}):
        for item in gold.get("gold", []):
            repeats = sorted(arm_item_hits.get((arm, item["id"]), set()))
            summary.append({"arm": arm, "gold_id": item["id"], "class": item.get("class"),
                            "strict_detector_fit": item.get("strict_detector_fit"),
                            "quote_overlap_repeats_k_of_3": len(repeats),
                            "repeats": repeats,
                            "semantic_same_tension_review_required": True})
    result = {
        "source": gold.get("source"),
        "document_source_quote_verification": {"scope": "full normalized extracted document",
            "verified": len(source_checks), "missing": 0},
        "calls": calls_out,
        "gold_repeat_quote_overlap_summary": summary,
        "interpretation": "Quote overlap is mechanical evidence only. Do not report recall or precision until a reviewer confirms same-tension semantics and adjudicates negative controls.",
    }
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"output": args.output, "verified_source_quotes": len(source_checks),
                      "calls_scored": len(calls_out), "gold_repeat_rows": len(summary)}))


if __name__ == "__main__":
    main()
