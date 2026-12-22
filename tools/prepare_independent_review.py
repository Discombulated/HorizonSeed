"""Build a pending review packet from pinned annotation pointers and diagnostics."""
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import quote


def sha(data):
    return hashlib.sha256(data).hexdigest()


class TableCells(HTMLParser):
    def __init__(self):
        super().__init__()
        self.row = -1
        self.column = 0
        self.cells = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row += 1
            self.column = 0
        if tag in ("td", "th"):
            attrs = dict(attrs)
            self.current = {"row": self.row, "column": self.column, "tag": tag,
                            "rowspan": attrs.get("rowspan", "1"),
                            "colspan": attrs.get("colspan", "1"), "text": ""}
            self.column += 1

    def handle_data(self, data):
        if self.current is not None:
            self.current["text"] += data

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.current is not None:
            self.current["text_sha256"] = sha(self.current.pop("text").encode())
            self.cells.append(self.current)
            self.current = None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("annotation", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--images", type=Path, help="directory of images downloaded at the pinned revision")
    args = parser.parse_args()
    root = Path("docs/recovery-gate0-1")
    pointers = json.loads((root / "reference-review-candidates.json").read_bytes())
    raw = args.annotation.read_bytes()
    if sha(raw) != pointers["annotation_sha256"]:
        raise ValueError("annotation hash mismatch")
    pages = {d["page_info"]["image_path"]: d for d in json.loads(raw)}
    packet = []
    for kind, candidates in pointers["candidates"].items():
        for n, candidate in enumerate(candidates):
            entries = candidate if kind == "cross_page_candidates" else [candidate]
            pages_out = []
            for entry in entries:
                page = pages[entry["image_path"]]
                blocks = {b["anno_id"]: b for b in page["layout_dets"]}
                selected = []
                for pointer in entry["blocks"]:
                    block = blocks[pointer["anno_id"]]
                    if sha((block.get("text") or "").encode()) != pointer["text_sha256"]:
                        raise ValueError("annotation block mismatch")
                    table = TableCells()
                    table.feed(block.get("html") or "")
                    selected.append({"annotation_id": pointer["anno_id"], "category": pointer["category"],
                                     "annotated_order": pointer["order"], "polygon": pointer["polygon"],
                                     "text_sha256": pointer["text_sha256"],
                                     "text_excerpt": " ".join((block.get("text") or "").split()[:12]),
                                     "table_cells": table.cells})
                image_hash = sha((args.images / entry["image_path"]).read_bytes()) if args.images else None
                pages_out.append({"image_path": entry["image_path"], "image_sha256": image_hash,
                                  "original_document_sha256": None,
                                  "dataset_page_no": page["page_info"].get("page_no"),
                                  "image_url": "https://huggingface.co/datasets/opendatalab/OmniDocBench/resolve/"
                                               + pointers["dataset_revision"] + "/images/" + quote(entry["image_path"]),
                                  "blocks": selected})
            packet.append({"id": f"{kind}-{n+1}", "kind": kind, "pages": pages_out,
                           "status": "pending", "review": None, "disagreement": None})
    report = {"version": "independent-review-packet/1", "status": "pending",
              "dataset_revision": pointers["dataset_revision"], "annotation_sha256": sha(raw),
              "note": "Annotation order and cell positions are proposals. Table spans may require visual alignment. "
                      "Verify original images, qualifier scope and cross-page continuity independently.",
              "cases": packet, "numeric_review_file": "c0134-post-fix-v1.json",
              "numeric_review_file_sha256": sha((root / "c0134-post-fix-v1.json").read_bytes()),
              "decision_template": {"reviewer_identifier": None, "review_date": None,
                                    "source_identity": None, "expected_reading_order": None,
                                    "table_row_column_associations": None, "numeric_interpretation": None,
                                    "qualifier_scope": None, "cross_page_continuation": None,
                                    "decision": "pending", "rationale": None,
                                    "second_review": None, "disagreement_resolution": None}}
    with args.output.open("x", encoding="utf-8", newline="") as out:
        json.dump(report, out, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
