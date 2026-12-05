"""Page-aware PDF text extraction with OCR fallback for image-only pages."""
from __future__ import annotations

import subprocess
import tempfile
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


def extract_pdf_text(pdf_path: Path, text_path: Path, min_page_chars: int = 40) -> dict:
    """Extract text page-by-page, OCRing pages with missing/sparse text layers.

    pdftotext preserves page boundaries using form-feed characters. Pages
    with fewer than min_page_chars are rendered at 250 DPI and passed to
    Tesseract. Returned page numbers are 1-based PDF page indices.
    """
    pdf_path = Path(pdf_path)
    text_path = Path(text_path)
    result = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", str(pdf_path), "-"],
        check=True, capture_output=True, text=True, timeout=180,
    )
    page_count = _pdf_page_count(pdf_path)
    pages = result.stdout.split("\f")
    if len(pages) > page_count and not pages[-1].strip():
        pages = pages[:-1]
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
                check=True, capture_output=True, text=True, timeout=90,
            )
            image_path = prefix.with_suffix(".png")
            ocr = subprocess.run(
                ["tesseract", str(image_path), "stdout", "--psm", "3", "-l", "eng"],
                check=True, capture_output=True, text=True, timeout=90,
            ).stdout
            if ocr.strip():
                pages[page_no - 1] = ocr
                ocr_pages.append(page_no)

    document_text = "\n\n".join(pages)
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text(document_text, encoding="utf-8")
    return {
        "document_text": document_text,
        "pdf_pages": page_count,
        "ocr_pages": ocr_pages,
        "page_character_counts": [len(page.strip()) for page in pages],
    }
