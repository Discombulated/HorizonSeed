#!/usr/bin/env python3
"""Build visual-only review aids for all identified photo-bearing pages and text interleavers."""
from __future__ import annotations
import argparse, base64, hashlib, html, json
from pathlib import Path
from typing import Any
import fitz

EXPECTED_PDF_SHA256 = "ef923286a1619be687e3f42320ba9830232a78c57c967826eaa5b381c5031cc2"
EXPECTED_CANONICAL_SHA256 = "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
EXPECTED_SIDECAR_SHA256 = "53ca480933e3145af351af2f965711c30e85592d1f6176aeb0aada15d36aeefe"
PAGES = (1, 2, 3, 4, 5, 6, 8, 9, 10, 13, 15, 17, 19, 20, 21, 23, 25, 28, 30, 31, 32, 33, 34)
PAGE_LABELS = {19: 11}

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def extract_block_text(block: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    lines, spans_out = [], []
    for line in block.get("lines", []):
        parts = []
        for span in line.get("spans", []):
            value = span.get("text", "")
            parts.append(value)
            spans_out.append({
                "text": value, "font": span.get("font"), "size": span.get("size"),
                "flags": span.get("flags"), "color": span.get("color"),
                "bbox": [round(float(v), 3) for v in span.get("bbox", [])],
            })
        lines.append("".join(parts))
    return "\n".join(lines).strip(), spans_out

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--sidecar", required=True, type=Path)
    parser.add_argument("--canonical", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    pdf_bytes = args.pdf.read_bytes()
    pdf_hash = sha256_bytes(pdf_bytes)
    if pdf_hash != EXPECTED_PDF_SHA256:
        raise SystemExit(f"PDF hash mismatch: {pdf_hash}")
    sidecar_bytes = args.sidecar.read_bytes()
    sidecar_hash = sha256_bytes(sidecar_bytes)
    if sidecar_hash != EXPECTED_SIDECAR_SHA256:
        raise SystemExit(f"Historical sidecar hash mismatch: {sidecar_hash}")
    canonical_bytes = args.canonical.read_bytes()
    canonical_hash = sha256_bytes(canonical_bytes)
    if canonical_hash != EXPECTED_CANONICAL_SHA256:
        raise SystemExit(f"Canonical text hash mismatch: {canonical_hash}")

    sidecar = json.loads(sidecar_bytes)
    if sidecar.get("status") != "PDF_SOURCE_VERIFIED_BY_REPRODUCTION":
        raise SystemExit("Historical sidecar is not source-verified")
    if sidecar.get("pdf_git_blob") != "377176b8b7e4cff6441c6cea4116a8495e807d7c":
        raise SystemExit("Sidecar PDF Git blob does not match pinned source")
    if sidecar.get("cleaned_text_sha256") != EXPECTED_CANONICAL_SHA256:
        raise SystemExit("Sidecar canonical text hash mismatch")
    page_offsets = {int(row["pdf_page"]): row for row in sidecar["page_offsets"]}
    if 19 not in page_offsets:
        raise SystemExit("PDF page 19 missing from historical page-offset sidecar")
    p19 = page_offsets[19]
    if (p19["start_char"], p19["end_char_exclusive"]) != (32445, 34875):
        raise SystemExit("PDF page 19 canonical interval differs from reviewed mapping")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    if doc.page_count != 34:
        raise SystemExit(f"Expected 34 PDF pages, found {doc.page_count}")
    annotated = fitz.open()
    pages, html_sections = [], []

    for pdf_page_number in PAGES:
        page = doc[pdf_page_number - 1]
        width, height = float(page.rect.width), float(page.rect.height)
        page_dict = page.get_text("dict", sort=False)
        blocks = []
        for raw in page_dict.get("blocks", []):
            if raw.get("type") != 0:
                continue
            text_value, spans = extract_block_text(raw)
            if not text_value:
                continue
            blocks.append({
                "block_id": len(blocks) + 1,
                "bbox_pdf_points": [round(float(v), 3) for v in raw["bbox"]],
                "text": text_value, "spans": spans,
                "font_sizes_pt": sorted({round(float(s["size"]), 3) for s in spans if s.get("size") is not None}),
                "fonts": sorted({s["font"] for s in spans if s.get("font")}),
            })

        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False, annots=True)
        png_bytes = pix.tobytes("png")
        (args.output_dir / f"pdf-page-{pdf_page_number:02d}.png").write_bytes(png_bytes)

        out_page = annotated.new_page(width=width, height=height)
        out_page.show_pdf_page(out_page.rect, doc, pdf_page_number - 1)
        for block in blocks:
            x0, y0, x1, y1 = block["bbox_pdf_points"]
            rect = fitz.Rect(x0, y0, x1, y1)
            out_page.draw_rect(rect, color=(0.85, 0.08, 0.08), width=0.65, overlay=True)
            out_page.draw_rect(fitz.Rect(x0, max(0, y0 - 9), min(width, x0 + 24), y0 + 1),
                               color=(0.85, 0.08, 0.08), fill=(1, 1, 1), fill_opacity=0.9, overlay=True)
            out_page.insert_text((x0 + 1, max(7, y0 - 1)), str(block["block_id"]),
                                 fontsize=6, color=(0.65, 0.02, 0.02), overlay=True)

        offsets = page_offsets.get(pdf_page_number)
        pages.append({
            "pdf_page": pdf_page_number, "printed_page": PAGE_LABELS.get(pdf_page_number),
            "page_size_points": {"width": width, "height": height},
            "render_scale": 2, "text_block_count": len(blocks), "blocks": blocks,
            "historical_canonical_page_offsets": offsets,
        })
        image_data = base64.b64encode(png_bytes).decode("ascii")
        svg_rects = []
        for block in blocks:
            x0, y0, x1, y1 = block["bbox_pdf_points"]
            bid = block["block_id"]
            svg_rects.append(
                f'<rect x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}" class="bbox"/>'
                f'<text x="{x0+2}" y="{max(8,y0+8)}" class="block-id">{bid}</text>'
            )
        rows = []
        for block in blocks:
            rows.append(
                '<tr><td>{}</td><td><code>{}</code></td><td>{}</td><td><pre>{}</pre></td></tr>'.format(
                    block["block_id"], html.escape(json.dumps(block["bbox_pdf_points"])),
                    html.escape(", ".join(map(str, block["font_sizes_pt"]))),
                    html.escape(block["text"]))
            )
        printed = f" / printed page {PAGE_LABELS[pdf_page_number]}" if pdf_page_number in PAGE_LABELS else ""
        offset_note = ""
        if offsets:
            offset_note = (f'<p>Historical canonical-text interval: <code>'
                           f'[{offsets["start_char"]}, {offsets["end_char_exclusive"]})</code></p>')
        html_sections.append(f"""
<section class="page-review" id="page-{pdf_page_number}">
<h2>PDF page {pdf_page_number}{printed}</h2>{offset_note}
<p>{len(blocks)} extracted text blocks. Red rectangles show bounding boxes; numeric labels map to the table.</p>
<div class="page-image"><img alt="Rendered PDF page {pdf_page_number}" src="data:image/png;base64,{image_data}">
<svg viewBox="0 0 {width} {height}" preserveAspectRatio="none">{''.join(svg_rects)}</svg></div>
<table><thead><tr><th>Block</th><th>BBox (PDF points)</th><th>Font sizes (pt)</th><th>Extracted text</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></section>""")

    annotated.save(args.output_dir / "run27-visual-review-annotated.pdf", garbage=4, deflate=True)
    annotated.close()
    doc.close()
    manifest = {
        "purpose": "visual review aids only; no candidate inventory or experiment fixtures",
        "visual_text_extractor": "PyMuPDF 1.26.7 diagnostic only; not the canonical Poppler transcription",
        "canonical_offsets_source": "pinned historical Poppler page-offset sidecar",
        "image_embedded_text_extracted": False,
        "pdf_sha256": pdf_hash, "pdf_git_blob": "377176b8b7e4cff6441c6cea4116a8495e807d7c",
        "canonical_text_sha256": canonical_hash, "historical_sidecar_sha256": sidecar_hash,
        "pages": pages,
        "explicit_page_mapping": {"pdf_page_19": "printed_page_11",
                                  "canonical_interval": [p19["start_char"], p19["end_char_exclusive"]]},
        "not_performed": ["candidate enumeration", "candidate selection", "fixture generation",
                          "review-context generation", "model calls", "caption exclusion approval"],
    }
    (args.output_dir / "review-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    nav = "".join(
        f'<li><a href="#page-{p}">PDF page {p}' +
        (f' / printed page {PAGE_LABELS[p]}' if p in PAGE_LABELS else '') + '</a></li>' for p in PAGES)
    document = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Run 27 visual review aids</title>
<style>
body{{font:15px/1.5 system-ui,sans-serif;margin:2rem;max-width:1500px;color:#202124}}
.notice{{padding:1rem;border:2px solid #b45309;background:#fffbeb}}
.page-review{{margin:3rem 0;padding-top:1rem;border-top:2px solid #888}}
.page-image{{position:relative;width:100%;max-width:1100px}}
.page-image img{{display:block;width:100%;height:auto}}
.page-image svg{{position:absolute;inset:0;width:100%;height:100%;overflow:visible}}
.bbox{{fill:rgba(220,30,30,.06);stroke:#d11;stroke-width:.7;vector-effect:non-scaling-stroke}}
.block-id{{font:7px sans-serif;fill:#a00;paint-order:stroke;stroke:white;stroke-width:2px}}
table{{border-collapse:collapse;width:100%;margin:1rem 0 2rem}}
th,td{{border:1px solid #bbb;padding:.45rem;vertical-align:top;text-align:left}}
th{{background:#eee}} pre{{white-space:pre-wrap;overflow-wrap:anywhere;margin:0;font:13px/1.4 ui-monospace,monospace}}
</style></head><body><h1>Run 27 visual review aids</h1>
<div class="notice"><strong>Review only.</strong> Bounding boxes and block text are PyMuPDF 1.26.7 visual diagnostics, not the historical Poppler canonical transcription. Canonical character offsets come only from the pinned historical Poppler sidecar. Text embedded inside images is not extracted by this tool and still requires visual inspection. These aids do not approve exclusions, regenerate candidate counts, create fixtures or contexts, or call models.</div>
<nav><h2>Pages</h2><ul>{nav}</ul></nav>{''.join(html_sections)}</body></html>"""
    (args.output_dir / "visual-review.html").write_text(document, encoding="utf-8")
    print(json.dumps({
        "status": "VISUAL_REVIEW_AIDS_BUILT",
        "pages": [{"pdf_page": p["pdf_page"], "printed_page": p["printed_page"],
                   "text_blocks": p["text_block_count"]} for p in pages],
        "pdf_sha256": pdf_hash, "sidecar_sha256": sidecar_hash, "canonical_sha256": canonical_hash,
        "candidate_inventory_touched": False, "fixtures_or_contexts_created": False, "model_calls": 0,
    }, indent=2))

if __name__ == "__main__":
    main()
