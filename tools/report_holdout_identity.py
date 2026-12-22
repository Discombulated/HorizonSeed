"""Report filename-level source leads without treating PDF slices as full documents."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

REVISION = "d8d5c0c0325c268dafd55f60ce6284cd63779262"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("annotation", type=Path)
    p.add_argument("evidence_dir", type=Path, help="saved tree listings and downloaded PDF slices")
    p.add_argument("output", type=Path)
    a = p.parse_args()
    docs = Path("docs/recovery-gate0-1")
    selection = json.loads((docs / "heldout-selection.json").read_bytes())
    development = json.loads((docs / "omnidocbench-selection.json").read_bytes())
    raw = a.annotation.read_bytes()
    if sha(raw) != selection["annotation_sha256"]:
        raise ValueError("annotation hash mismatch")
    annotation = {r["page_info"]["image_path"]: r["page_info"] for r in json.loads(raw)}
    listings, trees = {}, {}
    for folder in ("ori_pdfs", "pdfs"):
        data = (a.evidence_dir / ("tree-" + folder + ".json")).read_bytes()
        trees[folder] = {"sha256": sha(data), "entries": len(json.loads(data))}
        for row in json.loads(data):
            listings[(folder, PurePosixPath(row["path"]).stem)] = row
    records = []
    for case in selection["cases"]:
        name = case["image_path"]
        stem = PurePosixPath(name).stem
        info = annotation[name]
        leads = []
        for folder in ("ori_pdfs", "pdfs"):
            row = listings.get((folder, stem))
            if row:
                data = (a.evidence_dir / row["path"]).read_bytes()
                oid = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
                if oid != row["oid"]:
                    raise ValueError("dataset Git blob mismatch")
                leads.append({"path": row["path"], "git_blob": oid, "sha256": sha(data),
                              "url": "https://huggingface.co/datasets/opendatalab/OmniDocBench/resolve/"
                                     + REVISION + "/" + row["path"],
                              "mapping": "filename correspondence only; single-page PDF"})
        records.append({"index": case["index"], "image_path": name, "image_sha256": case["image_sha256"],
                        "dataset_page_no": info.get("page_no"), "dataset_sample_id": info.get("sample_id"),
                        "source_leads": leads, "original_document_sha256": None,
                        "original_document_page": None, "status": "unresolved",
                        "reason": "slice found, full original unavailable" if leads
                                  else "no matching source filename in inspected listings"})
    dev_hashes = {c["image_sha256"] for c in development["cases"]}
    report = {"version": "holdout-identity-review/1", "status": "unresolved",
              "frozen_selection_sha256": sha((docs / "heldout-selection.json").read_bytes()),
              "annotation_revision": selection["dataset_revision"], "annotation_sha256": sha(raw),
              "source_listing_revision": REVISION, "listings": trees, "cases": records,
              "duplicate_holdout_images": len(records) - len({c["image_sha256"] for c in records}),
              "development_image_overlap": sorted(dev_hashes & {c["image_sha256"] for c in records}),
              "limitations": ["PDF slices do not establish full original document identity",
                              "Filename hints do not establish semantic equivalence or original page mapping",
                              "Document-level split separation remains unverified"]}
    with a.output.open("x", encoding="utf-8", newline="") as out:
        json.dump(report, out, indent=2)


if __name__ == "__main__":
    main()
