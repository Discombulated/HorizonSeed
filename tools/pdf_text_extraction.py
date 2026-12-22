"""Page-aware PDF text extraction with OCR fallback for image-only pages."""
from __future__ import annotations

import subprocess
import tempfile
import hashlib
from pathlib import Path


def _pdf_page_count(pdf_path: Path) -> int:
    result = subprocess.run(
        ["pdfinfo", str(pdf_path)], check=True, capture_output=True,
        text=True, timeout=30,
    )
    for line in result.stdout.splitlines():
        if line.startswith("Pages:"):
            return int(line.split(":", 1)[1].strip())
    raise RuntimeError("pdfinfo did not report a page count")


def extract_pdf_text(pdf_path: Path, text_path: Path, min_page_chars: int = 40,
                     *, document_id: str | None = None,
                     document_version: str | None = None) -> dict:
    """Extract text page-by-page, OCRing pages with missing/sparse text layers.

    pdftotext preserves page boundaries using form-feed characters. Pages
    with fewer than min_page_chars are rendered at 250 DPI and passed to
    Tesseract. Returned page numbers are 1-based PDF page indices.
    """
    pdf_path = Path(pdf_path)
    text_path = Path(text_path)
    pdf_hash = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    result = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", str(pdf_path), "-"],
        check=True, capture_output=True, text=True, encoding="utf-8", timeout=180,
    )
    page_count = _pdf_page_count(pdf_path)
    pages = result.stdout.split("\f")
    if len(pages) > page_count and not pages[-1].strip():
        pages = pages[:-1]
    page_count_matches = len(pages) == page_count
    pages = (pages + [""] * page_count)[:page_count]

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
                check=True, capture_output=True, text=True, encoding="utf-8", timeout=90,
            )
            image_path = prefix.with_suffix(".png")
            ocr = subprocess.run(
                ["tesseract", str(image_path), "stdout", "--psm", "3", "-l", "eng"],
                check=True, capture_output=True, text=True, encoding="utf-8", timeout=90,
            ).stdout
            if ocr.strip():
                pages[page_no - 1] = ocr
                ocr_pages.append(page_no)

    document_text = "\n\n".join(pages)
    # Keep the historical text output unchanged. The separate representation
    # retains page boundaries and offsets into the exact extracted page text.
    page_separated_text = "\f".join(pages)
    if hashlib.sha256(pdf_path.read_bytes()).hexdigest() != pdf_hash:
        raise ValueError("PDF changed during extraction; source identity is unresolved")
    page_records = []
    offset = 0
    for page_no, page in enumerate(pages, 1):
        sparse = len(page.strip()) < min_page_chars
        page_records.append({
            "document_id": document_id or pdf_path.name,
            "pdf_sha256": pdf_hash, "page": page_no,
            "start": offset, "end": offset + len(page),
            "text_sha256": hashlib.sha256(page.encode("utf-8")).hexdigest(),
            "method": "tesseract" if page_no in ocr_pages else "pdftotext",
            "confidence": None, "sparse": sparse,
            "pdf_byte_offsets": None,
        })
        offset += len(page) + 1
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text(document_text, encoding="utf-8")
    return {
        "document_text": document_text,
        "pdf_pages": page_count,
        "ocr_pages": ocr_pages,
        "page_character_counts": [len(page.strip()) for page in pages],
        "page_separated_text": page_separated_text,
        "source_manifest": {
            "version": "pdf-source-manifest/1", "pdf_sha256": pdf_hash,
            "document_version": document_version,
            "text_sha256": hashlib.sha256(page_separated_text.encode("utf-8")).hexdigest(),
            "coordinate_system": "unicode_code_points_half_open",
            "page_count_matches": page_count_matches,
            "complete": page_count_matches and not any(p["sparse"] for p in page_records),
            "pages": page_records,
        },
    }
