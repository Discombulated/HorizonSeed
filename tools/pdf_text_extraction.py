"""Page-aware PDF extraction that excludes image-adjacent captions before reflow.

PyMuPDF text blocks preserve paragraph integrity better than pdftotext -layout
when a photograph and its caption sit beside a running text column. Caption
removal is deliberately conservative: a text block must be small-font AND
overlap/touch an embedded image rectangle. Quote matching remains unchanged.
"""
from __future__ import annotations

import statistics
import subprocess
import tempfile
from pathlib import Path

import fitz


def _pdf_page_count(pdf_path: Path) -> int:
    with fitz.open(pdf_path) as doc:
        return len(doc)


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


def _overlaps_or_touches(a, b, tolerance: float = 7.0) -> bool:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    return not (
        ax1 < bx0 - tolerance or bx1 < ax0 - tolerance
        or ay1 < by0 - tolerance or by1 < ay0 - tolerance
    )


def _is_caption_block(page, block) -> bool:
    """Drop only small-font text that overlaps/touches an embedded image."""
    if len(block) < 7 or block[6] != 0:
        return False
    x0, y0, x1, y1, text, block_no = block[:6]
    if not text.strip() or y0 < 85 or y1 > page.rect.height - 55:
        return False
    font_size = _block_font_size(page, (x0, y0, x1, y1))
    if font_size is None or font_size > 10.5:
        return False
    image_boxes = [info["bbox"] for info in page.get_image_info(xrefs=True)]
    if not image_boxes:
        return False
    return any(_overlaps_or_touches((x0, y0, x1, y1), box) for box in image_boxes)


def _extract_page_blocks(page) -> tuple[str, int, int]:
    """Return paragraph text in PDF block order, excluding detected captions."""
    kept = []
    captions_removed = 0
    furniture_removed = 0
    # get_text("blocks") preserves the PDF's paragraph/block sequence. Keep
    # that sequence rather than globally sorting y/x, which can interleave
    # multi-column layouts. Caption blocks are removed before concatenation.
    for block in page.get_text("blocks"):
        if len(block) < 7 or block[6] != 0:
            continue
        # Remove running headers/footers by page position. Body text starts
        # below the 70pt header band and ends above the 65pt footer band.
        if block[1] < 70 or block[1] > page.rect.height - 65:
            furniture_removed += 1
            continue
        if _is_caption_block(page, block):
            captions_removed += 1
            continue
        value = block[4].strip()
        if value:
            kept.append(value)
    return "\n\n".join(kept), captions_removed, furniture_removed


def extract_pdf_text(pdf_path: Path, text_path: Path, min_page_chars: int = 40) -> dict:
    """Extract page-by-page with image-adjacent caption filtering and OCR fallback.

    OCR remains page-local and is used only when cleaned text is sparse.
    Returned page numbers are 1-based PDF indices. Page boundaries are retained
    as form-feed separators so evidence can be traced to its original page.
    """
    pdf_path = Path(pdf_path)
    text_path = Path(text_path)
    pages: list[str] = []
    caption_blocks_removed: list[int] = []
    page_furniture_removed: list[int] = []
    with fitz.open(pdf_path) as doc:
        for page_no, page in enumerate(doc, 1):
            page_text, captions_removed, furniture_removed = _extract_page_blocks(page)
            pages.append(page_text)
            caption_blocks_removed.append(captions_removed)
            page_furniture_removed.append(furniture_removed)

    ocr_pages: list[int] = []
    with tempfile.TemporaryDirectory(prefix="horizonseed-ocr-") as tmp:
        tmpdir = Path(tmp)
        for page_no, page_text in enumerate(pages, 1):
            if len(page_text.strip()) >= min_page_chars:
                continue
            prefix = tmpdir / f"page-{page_no}"
            subprocess.run(
                ["pdftoppm", "-f", str(page_no), "-l", str(page_no),
                 "-r", "250", "-singlefile", "-png", str(pdf_path), str(prefix)],
                check=True, capture_output=True, text=True, timeout=90,
            )
            image_path = prefix.with_suffix(".png")
            ocr = subprocess.run(
                ["tesseract", str(image_path), "stdout", "--psm", "3", "-l", "eng"],
                check=True, capture_output=True, text=True, timeout=90,
            ).stdout
            if ocr.strip():
                pages[page_no - 1] = ocr.strip()
                ocr_pages.append(page_no)

    document_text = "\n\n\f\n\n".join(pages)
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text(document_text, encoding="utf-8")
    return {
        "document_text": document_text,
        "pdf_pages": len(pages),
        "ocr_pages": ocr_pages,
        "page_character_counts": [len(page.strip()) for page in pages],
        "caption_blocks_removed_by_page": caption_blocks_removed,
        "page_furniture_removed_by_page": page_furniture_removed,
    }
