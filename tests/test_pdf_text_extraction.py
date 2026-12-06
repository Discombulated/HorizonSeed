from pathlib import Path
from unittest.mock import patch
import subprocess
import sys

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from pdf_text_extraction import extract_pdf_text


def _make_pdf(path: Path, *, with_caption=True):
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    page.insert_text((60, 100), "FIRST SOURCE SENTENCE.", fontsize=12)
    page.insert_text((60, 140), "The readiness passage continues without interruption.", fontsize=12)
    if with_caption:
        # A small-font caption deliberately overlaps an image rectangle.
        pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 12, 12), 0)
        pix.clear_with(220)
        page.insert_image(fitz.Rect(60, 300, 260, 420), stream=pix.tobytes("png"))
        page.insert_text((65, 430), "Photo caption: illustrative scene.", fontsize=8)
        page.insert_text((60, 480), "SECOND SOURCE PARAGRAPH.", fontsize=12)
    doc.save(path)
    doc.close()


def test_image_adjacent_caption_removed_but_source_blocks_kept(tmp_path):
    pdf = tmp_path / "input.pdf"
    _make_pdf(pdf)
    output = tmp_path / "source-extracted.txt"

    result = extract_pdf_text(pdf, output)

    assert result["pdf_pages"] == 1
    assert result["caption_blocks_removed_by_page"] == [1]
    assert "FIRST SOURCE SENTENCE." in result["document_text"]
    assert "The readiness passage continues without interruption." in result["document_text"]
    assert "Photo caption: illustrative scene." not in result["document_text"]
    assert "SECOND SOURCE PARAGRAPH." in result["document_text"]
    assert output.read_text(encoding="utf-8") == result["document_text"]


def test_ocr_fallback_runs_only_for_sparse_cleaned_pages(tmp_path):
    pdf = tmp_path / "input.pdf"
    doc = fitz.open()
    doc.new_page(width=300, height=400)
    doc.new_page(width=300, height=400)
    doc.save(pdf)
    doc.close()
    output = tmp_path / "source-extracted.txt"
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd[0])
        if cmd[0] == "pdftoppm":
            Path(cmd[-1] + ".png").write_bytes(b"image")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        if cmd[0] == "tesseract":
            return subprocess.CompletedProcess(cmd, 0, stdout="OCR RECOVERED SIGNED MEMO TEXT", stderr="")
        raise AssertionError(cmd)

    with patch("pdf_text_extraction.subprocess.run", side_effect=fake_run):
        result = extract_pdf_text(pdf, output)

    assert result["pdf_pages"] == 2
    assert result["ocr_pages"] == [1, 2]
    assert "OCR RECOVERED SIGNED MEMO TEXT" in result["document_text"]
    assert calls.count("tesseract") == 2
    assert output.read_text(encoding="utf-8") == result["document_text"]


def test_no_ocr_when_all_pages_have_sufficient_text(tmp_path):
    pdf = tmp_path / "input.pdf"
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    page.insert_textbox(fitz.Rect(60, 80, 540, 200),
                        "This is a sufficiently long text layer. " * 5, fontsize=12)
    doc.save(pdf)
    doc.close()

    with patch("pdf_text_extraction.subprocess.run") as run:
        result = extract_pdf_text(pdf, tmp_path / "out.txt")
    assert result["ocr_pages"] == []
    assert len(result["document_text"]) > 100
    run.assert_not_called()
