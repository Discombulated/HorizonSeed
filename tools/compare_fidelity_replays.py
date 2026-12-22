"""Compare two recorded replays without treating either as a fresh holdout."""
import argparse
import json
from pathlib import Path

try:
    from .verify_fidelity_run import digest, read_record
except ImportError:
    from verify_fidelity_run import digest, read_record


def compare(first, second):
    a, b = read_record(first), read_record(second)
    keys = ("selection_sha256", "results_sha256", "python", "pdftotext",
            "tesseract", "english_tessdata_sha256")
    checks = {k: a.get(k) == b.get(k) and a.get(k) is not None for k in keys}
    def cases(record):
        return [(c["index"], c["pdf_sha256"], c["reference_sha256"], c["extracted_text_sha256"])
                for c in record["cases"]]
    checks["case_hashes"] = bool(a["cases"]) and cases(a) == cases(b)
    return {"pass": all(checks.values()), "checks": checks,
            "first_record_sha256": digest(first), "second_record_sha256": digest(second),
            "first_git_head": a["git_head"], "second_git_head": b["git_head"],
            "limitation": "Matching replays do not authenticate the historical original run."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("first", type=Path)
    p.add_argument("second", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    report = compare(a.first, a.second)
    with a.output.open("x", encoding="utf-8", newline="") as out:
        json.dump(report, out, indent=2)
    raise SystemExit(0 if report["pass"] else 1)


if __name__ == "__main__":
    main()
