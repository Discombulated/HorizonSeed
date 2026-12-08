#!/usr/bin/env python3
"""Build the block-based Run 27 exclusion evidence table and page-image review."""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
from pathlib import Path
import sys

import fitz

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.enumerate_run27_v26_candidates import _adapt_reproduction_page_table
from tools.run27_caption_exclusions import derive_blocks


EXPECTED_PDF_SHA256 = "ef923286a1619be687e3f42320ba9830232a78c57c967826eaa5b381c5031cc2"
EXPECTED_SOURCE_SHA256 = "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
EXPECTED_SIDECAR_SHA256 = "53ca480933e3145af351af2f965711c30e85592d1f6176aeb0aada15d36aeefe"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--canonical", required=True, type=Path)
    parser.add_argument("--sidecar", required=True, type=Path)
    parser.add_argument("--register", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    pdf_bytes = args.pdf.read_bytes()
    source_bytes = args.canonical.read_bytes()
    sidecar_bytes = args.sidecar.read_bytes()
    register_bytes = args.register.read_bytes()
    for label, actual, expected in (
        ("PDF", digest(pdf_bytes), EXPECTED_PDF_SHA256),
        ("canonical text", digest(source_bytes), EXPECTED_SOURCE_SHA256),
        ("historical sidecar", digest(sidecar_bytes), EXPECTED_SIDECAR_SHA256),
    ):
        if actual != expected:
            raise SystemExit(f"{label} SHA-256 mismatch: {actual}")

    source = source_bytes.decode("utf-8")
    sidecar = _adapt_reproduction_page_table(json.loads(sidecar_bytes), source_bytes.decode("utf-8"))
    register = json.loads(register_bytes)
    register_status = register.get("status")
    if register_status not in {"PENDING_REVIEW", "COMPLETE"}:
        raise SystemExit("Evidence export requires a valid pending or approved register")
    blocks = derive_blocks(source, sidecar, register)
    if len(blocks) != 9:
        raise SystemExit(f"Expected nine exclusion blocks, got {len(blocks)}")

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    if doc.page_count != 34:
        raise SystemExit("Pinned PDF page count mismatch")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    audit = []
    for block in blocks:
        start, end = block["start"], block["end"]
        if block["kind"] == "whole_page" or block.get("fallback"):
            before = ""
            after = ""
            covered = source[start:end]
        else:
            before = source[max(0, start - 100):start]
            after = source[end:min(len(source), end + 100)]
            covered = source[start:end]

        page = doc[block["pdf_page"] - 1]
        pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
        image_data = base64.b64encode(pix.tobytes("png")).decode("ascii")
        kind_label = "Whole-page exclusion" if block["kind"] == "whole_page" else block["kind"].replace("_", " ").title()
        if block.get("fallback"):
            kind_label += " (whole-page fallback: " + block["fallback_reason"] + ")"

        context_html = ""
        if before or after:
            context_html = (
                '<div class="context"><b>100 characters before:</b><pre>' + html.escape(before) +
                '</pre><b>100 characters after:</b><pre>' + html.escape(after) + '</pre></div>'
            )
        else:
            context_html = '<p class="muted">No external context: exact page boundary is the exclusion cut.</p>'

        rows.append(f"""
<tr id="{html.escape(block['id'])}">
<td class="block-meta"><b>{html.escape(block['id'])}</b><br>{html.escape(kind_label)}<br>
PDF page {block['pdf_page']}<br>Canonical [{start}, {end})<br>
Margin: {block['margin_chars']} chars</td>
<td class="page-image"><img alt="PDF page {block['pdf_page']}" src="data:image/png;base64,{image_data}"></td>
<td class="evidence"><b>Exact canonical text covered ({end-start} characters)</b>
<pre>{html.escape(covered)}</pre>{context_html}</td>
</tr>""")
        audit.append({
            "block_id": block["id"], "kind": block["kind"], "pdf_page": block["pdf_page"],
            "start": start, "end": end, "covered_characters": end-start,
            "margin_chars": block["margin_chars"], "fallback": block.get("fallback", False),
            "fallback_reason": block.get("fallback_reason"),
            "fragment_audit": block["fragments"],
            "before_context": before, "covered_text": covered, "after_context": after,
        })

    doc.close()
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Run 27 exclusion evidence review</title>
<style>
body{{font:14px/1.45 system-ui,sans-serif;color:#202124;margin:22px}}
h1{{font-size:22px}} .notice{{border:2px solid #a65b00;padding:12px;background:#fff9eb;margin:12px 0 20px}}
table{{border-collapse:collapse;width:100%;table-layout:fixed}} td,th{{border:1px solid #999;padding:8px;vertical-align:top}}
th{{background:#eee}} .block-meta{{width:13%;font-size:12px}} .page-image{{width:28%}}
.page-image img{{width:100%;height:auto;display:block}} .evidence{{width:59%}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.4 ui-monospace,monospace;margin:6px 0 12px}}
.context{{border-top:1px dashed #aaa;margin-top:10px;padding-top:8px}} .muted{{color:#555;font-style:italic}}
tr{{break-inside:avoid}} @media print{{body{{margin:8mm}} table{{font-size:9pt}} .page-image img{{max-height:180mm;object-fit:contain}}}}
</style></head><body>
<h1>Run 27 v2.6 exclusion evidence review</h1>
<div class="notice"><b>Register status: {html.escape(register_status)}.</b> This report maps the nine visual blocks to the immutable legacy Poppler canonical text. Redrawn page thumbnails are from the pinned PDF using PyMuPDF for visual comparison only; all character offsets come from the historical Poppler page-offset sidecar. No counts were regenerated and no exclusions were approved.</div>
<p><b>Canonical SHA-256:</b> {EXPECTED_SOURCE_SHA256}<br>
<b>PDF SHA-256:</b> {EXPECTED_PDF_SHA256}<br><b>Historical sidecar SHA-256:</b> {EXPECTED_SIDECAR_SHA256}<br>
<b>Register SHA-256:</b> {digest(register_bytes)}<br>
<b>Margin policy:</b> inclusive ±300 characters around each merged caption/callout span; zero additional margin for whole-page exclusions. Missing/ambiguous/out-of-order fragments trigger whole-page fallback.</p>
<table><thead><tr><th>Block</th><th>PDF page image</th><th>Exact canonical evidence and context</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
</body></html>"""
    (args.output_dir / "run27-exclusion-evidence-review.html").write_text(document, encoding="utf-8")
    (args.output_dir / "run27-exclusion-evidence-audit.json").write_text(
        json.dumps({
            "status": register_status,
            "canonical_sha256": EXPECTED_SOURCE_SHA256,
            "pdf_sha256": EXPECTED_PDF_SHA256,
            "sidecar_sha256": EXPECTED_SIDECAR_SHA256,
            "register_sha256": digest(register_bytes),
            "blocks": audit,
            "candidate_inventory_regenerated": False,
            "fixtures_or_contexts_created": False,
            "model_calls": 0,
        }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "EXCLUSION_EVIDENCE_EXPORTED",
        "blocks": len(blocks),
        "whole_page_blocks": sum(b["kind"] == "whole_page" for b in blocks),
        "register_sha256": digest(register_bytes),
        "inventory_regenerated": False,
        "model_calls": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
