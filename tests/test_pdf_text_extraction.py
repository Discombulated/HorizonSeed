from pathlib import Path
from unittest.mock import patch
import subprocess
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from pdf_text_extraction import extract_pdf_text


def test_ocr_fallback_runs_only_for_sparse_pages(tmp_path):
    pdf = tmp_path / "input.pdf"
    pdf.write_bytes(b"%PDF-test")
    output = tmp_path / "source-extracted.txt"
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd[0])
        if cmd[0] == "pdftotext":
            text = "PAGE ONE HAS REAL TEXT " + "x" * 50 + "\f\fPAGE THREE HAS REAL TEXT " + "x" * 50
            return subprocess.CompletedProcess(cmd, 0, stdout=text, stderr="")
        if cmd[0] == "pdfinfo":
            return subprocess.CompletedProcess(cmd, 0, stdout="Pages:          3\n", stderr="")
        if cmd[0] == "pdftoppm":
            Path(cmd[-1] + ".png").write_bytes(b"image")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        if cmd[0] == "tesseract":
            return subprocess.CompletedProcess(cmd, 0, stdout="OCR RECOVERED SIGNED MEMO TEXT", stderr="")
        raise AssertionError(cmd)

    with patch("pdf_text_extraction.subprocess.run", side_effect=fake_run):
        result = extract_pdf_text(pdf, output)

    assert result["pdf_pages"] == 3
    assert result["ocr_pages"] == [2]
    assert "OCR RECOVERED SIGNED MEMO TEXT" in result["document_text"]
    assert calls.count("tesseract") == 1
    assert output.read_text(encoding="utf-8") == result["document_text"]
    manifest = result["source_manifest"]
    # OCR recovered some text, but it remains below the minimum threshold.
    assert not manifest["complete"]
    assert manifest["pages"][1]["sparse"]
    assert manifest["pages"][1]["method"] == "tesseract"
    for page in manifest["pages"]:
        text = result["page_separated_text"][page["start"]:page["end"]]
        assert text and page["pdf_byte_offsets"] is None


def test_no_ocr_when_all_pages_have_sufficient_text(tmp_path):
    pdf = tmp_path / "input.pdf"
    pdf.write_bytes(b"%PDF-test")
    page = "This is a sufficiently long text layer. " * 3

    def fake_run(cmd, **kwargs):
        if cmd[0] == "pdftotext":
            return subprocess.CompletedProcess(cmd, 0, stdout=page + "\f" + page, stderr="")
        if cmd[0] == "pdfinfo":
            return subprocess.CompletedProcess(cmd, 0, stdout="Pages: 2\n", stderr="")
        raise AssertionError(f"OCR should not run: {cmd}")

    with patch("pdf_text_extraction.subprocess.run", side_effect=fake_run):
        result = extract_pdf_text(pdf, tmp_path / "out.txt")
    assert result["ocr_pages"] == []
    assert len(result["document_text"]) > 200
    assert result["source_manifest"]["complete"]


def test_changed_pdf_is_not_recorded_as_original(tmp_path):
    pdf = tmp_path / "input.pdf"
    pdf.write_bytes(b"original")

    def fake_run(cmd, **kwargs):
        if cmd[0] == "pdftotext":
            pdf.write_bytes(b"changed")
            return subprocess.CompletedProcess(cmd, 0, stdout="A" * 60, stderr="")
        if cmd[0] == "pdfinfo":
            return subprocess.CompletedProcess(cmd, 0, stdout="Pages: 1\n", stderr="")
        raise AssertionError(cmd)

    with patch("pdf_text_extraction.subprocess.run", side_effect=fake_run):
        with pytest.raises(ValueError, match="changed during extraction"):
            extract_pdf_text(pdf, tmp_path / "out.txt")
    assert not (tmp_path / "out.txt").exists()
