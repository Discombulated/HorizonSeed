"""Page-aware PDF extraction with auditable caption filtering and OCR fallback.

Text is preserved in PyMuPDF block order. Only running headers/footers and
small-font caption strips immediately below a substantial photo are removed.
Chart titles, chart labels, figure source credits, callout boxes and body text
remain in the cleaned source. Every removed text block is written to a JSON
sidecar so the raw/cleaned difference is inspectable.
"""
from __future__ import annotations

import hashlib
import json
import statistics
import subprocess
import tempfile
from pathlib import Path

import fitz


def _block_font_size(page, bbox) -> float | None:
    data = page.get_text("dict")
    for block in data.get("blocks", []):
        if block.get("type") != 0:
            continue
        if any(abs(float(a) - float(b)) > 1.0 for a, b in zip(block.get("bbox", ()), bbox)):
            continue
        sizes = [
            span.get("size", 0.0)
            for line in block.get("lines", [])
            for span in line.get("spans", [])
            if span.get("text", "").strip()
        ]
        return statistics.median(sizes) if sizes else None
    return None


def _overlaps_or_touches(a, b, tolerance: float = 5.0) -> bool:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    return not (
        ax1 < bx0 - tolerance or bx1 < ax0 - tolerance
        or ay1 < by0 - tolerance or by1 < ay0 - tolerance
    )


def _merged_image_regions(boxes):
    """Merge vertically adjacent, horizontally aligned image tiles."""
    boxes = [tuple(map(float, box)) for box in boxes]
    changed = True
    while changed:
        changed = False
        output, used = [], [False] * len(boxes)
        for i, a in enumerate(boxes):
            if used[i]:
                continue
            x0, y0, x1, y1 = a
            used[i] = True
            again = True
            while again:
                again = False
                for j, b in enumerate(boxes):
                    if used[j]:
                        continue
                    bx0, by0, bx1, by1 = b
                    overlap = max(0.0, min(x1, bx1) - max(x0, bx0))
                    min_width = min(x1 - x0, bx1 - bx0)
                    aligned = min_width > 0 and overlap / min_width >= 0.8
                    adjacent = (
                        by0 <= y1 + 5 and by1 >= y0 - 5
                    ) or (
                        y0 <= by1 + 5 and y1 >= by0 - 5
                    )
                    if aligned and adjacent:
                        x0, y0 = min(x0, bx0), min(y0, by0)
                        x1, y1 = max(x1, bx1), max(y1, by1)
                        used[j] = True
                        again = True
                        changed = True
            output.append((x0, y0, x1, y1))
        boxes = output
    return boxes


def _is_photo_caption_block(page, block) -> bool:
    """Detect a caption strip below a substantial photo, not chart text."""
    if len(block) < 7 or block[6] != 0:
        return False
    x0, y0, x1, y1 = map(float, block[:4])
    if y0 < 85 or y1 > page.rect.height - 55:
        return False
    font_size = _block_font_size(page, (x0, y0, x1, y1))
    if font_size is None or font_size > 10.5:
        return False

    images = [tuple(map(float, info["bbox"])) for info in page.get_image_info(xrefs=True)]
    # Caption text is overlaid in a shallow image strip. Chart titles/credits
    # may also overlap image objects, so the strip alone is not sufficient.
    strips = [
        image for image in images
        if image[2] - image[0] > 140
        and image[3] - image[1] <= 50
        and _overlaps_or_touches((x0, y0, x1, y1), image)
    ]
    for strip in strips:
        # Exclude the candidate strip before reconstructing the photograph
        # above it. This also handles photographs stored as adjacent tiles.
        other_images = [image for image in images if not _overlaps_or_touches(strip, image, 1)]
        for region in _merged_image_regions(other_images):
            area = (region[2] - region[0]) * (region[3] - region[1])
            if area < 35000:
                continue
            vertical_gap = y0 - region[3]
            horizontal_overlap = max(0.0, min(x1, region[2]) - max(x0, region[0]))
            denominator = max(1.0, min(x1 - x0, region[2] - region[0]))
            if -8 <= vertical_gap <= 18 and horizontal_overlap / denominator >= 0.65:
                return True
    return False


def _extract_page_blocks(page):
    """Return cleaned text, raw text, and auditable removed-block records."""
    kept, raw, removed = [], [], []
    for block in page.get_text("blocks"):
        if len(block) < 7 or block[6] != 0:
            continue
        x0, y0, x1, y1, value, block_no, _ = block[:7]
        value = value.strip()
        if not value:
            continue
        font_size = _block_font_size(page, (x0, y0, x1, y1))
        record = {
            "page_pdf": page.number + 1,
            "block_no": int(block_no),
            "bbox": [round(float(v), 2) for v in (x0, y0, x1, y1)],
            "font_size": round(float(font_size), 2) if font_size is not None else None,
            "text": value,
        }
        raw.append(value)
        if y0 < 70 or y0 > page.rect.height - 65:
            removed.append({**record, "reason": "RUNNING_HEADER_FOOTER"})
        elif _is_photo_caption_block(page, block):
            removed.append({**record, "reason": "PHOTO_CAPTION"})
        else:
            kept.append(value)
    return "\n\n".join(kept), "\n\n".join(raw), removed


def _ocr_page(pdf_path: Path, page_no: int, tmpdir: Path) -> tuple[str, list[str]]:
    prefix = tmpdir / f"page-{page_no}"
    subprocess.run(
        ["pdftoppm", "-f", str(page_no), "-l", str(page_no),
         "-r", "250", "-singlefile", "-png", str(pdf_path), str(prefix)],
        check=True, capture_output=True, text=True, timeout=90,
    )
    image_path = prefix.with_suffix(".png")
    raw_ocr = subprocess.run(
        ["tesseract", str(image_path), "stdout", "--psm", "3", "-l", "eng"],
        check=True, capture_output=True, text=True, timeout=90,
    ).stdout
    # The signed memo is raster-only. Remove only the standalone security
    # marking, which otherwise interrupts a sentence across PDF pages.
    lines, removed_lines = [], []
    for line in raw_ocr.splitlines():
        if line.strip().upper() == "UNCLASSIFIED":
            removed_lines.append(line)
        else:
            lines.append(line)
    return "\n".join(lines).strip(), removed_lines


def extract_pdf_text(pdf_path: Path, text_path: Path, min_page_chars: int = 40) -> dict:
    """Extract page-by-page, retain page boundaries, and write an audit sidecar."""
    pdf_path, text_path = Path(pdf_path), Path(text_path)
    pages, page_audits = [], []
    with fitz.open(pdf_path) as doc:
        for page in doc:
            cleaned, raw, removed = _extract_page_blocks(page)
            pages.append(cleaned)
            page_audits.append({
                "pdf_page": page.number + 1,
                "raw_block_text": raw,
                "cleaned_text": cleaned,
                "removed_blocks": removed,
                "ocr_fallback_used": False,
                "ocr_removed_lines": [],
            })

    ocr_pages = []
    with tempfile.TemporaryDirectory(prefix="horizonseed-ocr-") as tmp:
        tmpdir = Path(tmp)
        for page_no, page_text in enumerate(pages, 1):
            if len(page_text.strip()) >= min_page_chars:
                continue
            ocr_text, removed_lines = _ocr_page(pdf_path, page_no, tmpdir)
            page_audits[page_no - 1]["ocr_fallback_used"] = True
            page_audits[page_no - 1]["ocr_raw_text"] = ocr_text + (
                "\n" + "\n".join(removed_lines) if removed_lines else ""
            )
            page_audits[page_no - 1]["ocr_removed_lines"] = removed_lines
            pages[page_no - 1] = ocr_text
            page_audits[page_no - 1]["cleaned_text"] = ocr_text
            ocr_pages.append(page_no)

    document_text = "\n\n\f\n\n".join(pages)
    raw_document_text = "\n\n\f\n\n".join(
        item["raw_block_text"] for item in page_audits
    )
    removed_blocks = [
        block for item in page_audits for block in item["removed_blocks"]
    ]
    sidecar = {
        "schema_version": 2,
        "source_pdf": pdf_path.name,
        "pdf_pages": len(pages),
        "extraction_policy": {
            "block_order": "PyMuPDF page.get_text('blocks') order; no global x/y sort",
            "removed_block_rules": [
                "running header/footer by page position",
                "small-font caption strip immediately below a substantial photo",
            ],
            "preserved": [
                "body paragraphs", "callout boxes", "chart titles", "chart labels",
                "figure source credits", "all other text blocks",
            ],
            "ocr": "sparse-page Tesseract fallback; standalone UNCLASSIFIED security markings removed from OCR text",
            "quote_matching": "exact contiguous spans after casefold, whitespace/curly-quote normalization and terminal-punctuation stripping; no fuzzy matcher",
        },
        "raw_text_sha256": hashlib.sha256(raw_document_text.encode("utf-8")).hexdigest(),
        "cleaned_text_sha256": hashlib.sha256(document_text.encode("utf-8")).hexdigest(),
        "raw_char_count": len(raw_document_text),
        "cleaned_char_count": len(document_text),
        "ocr_pages": ocr_pages,
        "removed_block_count": len(removed_blocks),
        "removed_blocks": removed_blocks,
        "pages": page_audits,
    }
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text(document_text, encoding="utf-8")
    sidecar_path = text_path.with_name(text_path.stem + ".removed-blocks.json")
    sidecar_path.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "document_text": document_text,
        "pdf_pages": len(pages),
        "ocr_pages": ocr_pages,
        "page_character_counts": [len(page.strip()) for page in pages],
        "caption_blocks_removed_by_page": [
            sum(1 for block in item["removed_blocks"] if block["reason"] == "PHOTO_CAPTION")
            for item in page_audits
        ],
        "page_furniture_removed_by_page": [
            sum(1 for block in item["removed_blocks"] if block["reason"] == "RUNNING_HEADER_FOOTER")
            for item in page_audits
        ],
        "removed_blocks_path": str(sidecar_path),
        "removed_block_count": len(removed_blocks),
        "raw_text_sha256": sidecar["raw_text_sha256"],
        "cleaned_text_sha256": sidecar["cleaned_text_sha256"],
    }
