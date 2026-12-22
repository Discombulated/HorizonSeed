"""Produce a new source-level diagnostic from a fresh analyse_pdf_provenance run."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import subprocess


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("history", type=Path, help="directory containing frozen diagnosis and recheck")
    parser.add_argument("output", type=Path, help="new file, never overwritten")
    args = parser.parse_args()
    source = (args.run / "source-text.txt").read_bytes()
    manifest = json.loads((args.run / "source-manifest.json").read_bytes())
    result = json.loads((args.run / "bridge-result.json").read_bytes())
    historical = json.loads((args.history / "repair-recheck.json").read_bytes())
    if sha(source) != manifest["text_sha256"] or sha(args.pdf.read_bytes()) != manifest["pdf_sha256"]:
        raise ValueError("source identity mismatch")
    text = source.decode("utf-8")
    claim = next(c for c in result["claims"] if c["claim_id"] == "nds-poppler-C0134")
    binding = next(c for c in result["source_provenance"]["records"] if c["claim_id"] == claim["claim_id"])
    excerpt = text[binding["start"]:binding["end"]]
    if excerpt != binding["source_text"] or binding["page"] != 13:
        raise ValueError("source span mismatch")
    old = {(c["claim_id"], tuple(c["span"])): c["after"] for c in historical["numeric_roles"]}
    records = []
    for c in result["claims"]:
        for n in c["numeric"]:
            key = (c["claim_id"], tuple(n["span"]))
            records.append({"claim_id": c["claim_id"], "page": c["page"], "quote": c["quote"],
                            "span_in_quote": n["span"], "token": n["text"], "previous_role": old.get(key),
                            "role": n["role"], "unit": n["unit"], "currency": n["currency"],
                            "resource": n["resource"], "review": "pending"})
    date = next(n for n in claim["numeric"] if n["role"] == "date" and n["text"] == "11")
    marker = "September 11, 2025"
    if excerpt.count(marker) != 1:
        raise ValueError("date context is not unique")
    start = binding["start"] + excerpt.index(marker) + len("September ")
    if text[start:start+2] != date["text"]:
        raise ValueError("date token source mismatch")
    report = {
        "version": "c0134-post-fix/1", "scope": "development diagnostic, not independent validation",
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "pdf_file": args.pdf.name, "pdf_sha256": manifest["pdf_sha256"], "text_sha256": sha(source),
        "source_manifest_complete": manifest["complete"], "bridge_gate_pass": result["fidelity_gate"]["gate_pass"],
        "historical_recheck_sha256": sha((args.history / "repair-recheck.json").read_bytes()),
        "page": 13, "source_offsets": [binding["start"], binding["end"]], "source_excerpt": excerpt,
        "claim_quote": claim["quote"], "date_source_offsets": [start, start+2],
        "date_context": marker, "previous_role": old[(claim["claim_id"], tuple(date["span"]))],
        "corrected_role": date["role"], "unit": date["unit"], "resource": date["resource"],
        "interpretation": "Calendar day in the caption. The extracted caption and body are interleaved.",
        "genuine_resource_in_this_claim": False,
        "numeric_role_counts": dict(collections.Counter(n["role"] for n in records)),
        "numeric_records": records,
    }
    with args.output.open("x", encoding="utf-8", newline="") as out:
        json.dump(report, out, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
