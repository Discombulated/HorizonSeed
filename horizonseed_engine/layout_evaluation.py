"""Evaluate a pinned development PDF against selected visual references.

These references are not independent ground truth or a held-out evaluation.
"""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from .ingestion import ingest_pdf
from .integrated_pipeline import run_integrated


def evaluate(result, reference):
    table = result["table_discovery"]
    checks = []
    for ref in reference["references"]:
        matches = [c for c in table["comparisons"]
                   if c["evidence"][0]["page"] == ref["page"]
                   and c["metric"] == ref["metric"] and c["year"] == ref["year"]]
        if Fraction(ref["actual"]) == Fraction(ref["planned"]):
            observations = [o for o in table["observations"]
                            if o["row_evidence"]["page"] == ref["page"]
                            and o["metric"] == ref["metric"] and o["year"] == ref["year"]]
            actual = [o for o in observations if o["role"] == "actual"]
            planned = [o for o in observations if o["role"] in ("estimate", "target", "forecast")]
            ok = (len(actual) == len(planned) == 1 and not matches
                  and Fraction(actual[0]["value"]) == Fraction(ref["actual"])
                  and Fraction(planned[0]["value"]) == Fraction(ref["planned"])
                  and actual[0]["unit"] == planned[0]["unit"] == ref["unit"])
        else:
            ok = (len(matches) == 1 and Fraction(matches[0]["actual"]) == Fraction(ref["actual"])
                  and Fraction(matches[0]["planned"]) == Fraction(ref["planned"])
                  and matches[0]["unit"] == ref["unit"])
        checks.append({"page": ref["page"], "metric": ref["metric"], "matched": ok})
    return {"role": "development_only", "review_status": reference["review_status"],
            "matched": sum(c["matched"] for c in checks), "checked": len(checks),
            "checks": checks, "total_candidates": len(table["comparisons"]),
            "other_candidates_unreviewed": len(table["comparisons"]) - sum(
                c["matched"] and Fraction(r["actual"]) != Fraction(r["planned"])
                for c, r in zip(checks, reference["references"]))}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--reference", required=True)
    args = parser.parse_args(argv)
    raw = Path(args.reference).read_bytes()
    reference = json.loads(raw)
    if reference.get("version") != "layout-development/1" or reference.get("role") != "development_only":
        raise ValueError("development reference required")
    digest = sha256(Path(args.pdf).read_bytes()).hexdigest()
    if digest != reference["source_sha256"]:
        raise ValueError("source hash mismatch")
    doc = ingest_pdf(args.pdf, include_geometry=True)
    if doc.source_sha256 != digest or len(doc.page_starts) != reference["pages"]:
        raise ValueError("source identity or page count mismatch")
    report = evaluate(run_integrated([doc]), reference)
    report.update(source_sha256=digest, reference_sha256=sha256(raw).hexdigest())
    print(json.dumps(report, indent=2))
    return 0 if report["matched"] == report["checked"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
