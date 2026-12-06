from pathlib import Path
from unittest.mock import patch
import json
import re
import subprocess
import sys
import unicodedata

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from pdf_text_extraction import extract_pdf_text


QUOTE_TRANSLATION = str.maketrans({
    "‘": "'", "’": "'", "‛": "'",
    "“": '"', "”": '"', "„": '"',
    "–": "-", "—": "-", "\u00a0": " ",
})


def _norm_quote(value):
    value = unicodedata.normalize("NFKC", str(value)).translate(QUOTE_TRANSLATION)
    value = re.sub(r"\s+", " ", value).strip().casefold()
    return re.sub(r"""[\s.,;:!?…'")\]}]+$""", "", value)


def _make_pdf(path: Path, *, with_caption=True):
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    page.insert_text((60, 100), "FIRST SOURCE SENTENCE.", fontsize=12)
    page.insert_text((60, 140), "The readiness passage continues without interruption.", fontsize=12)
    if with_caption:
        pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 12, 12), 0)
        pix.clear_with(220)
        # A substantial photo followed by a shallow caption strip, matching
        # the layout pattern used by the NDS photographs.
        page.insert_image(fitz.Rect(60, 250, 280, 430), stream=pix.tobytes("png"))
        page.insert_image(fitz.Rect(60, 432, 280, 465), stream=pix.tobytes("png"))
        page.insert_text((65, 450), "Photo caption: illustrative scene.", fontsize=8)
        page.insert_text((60, 500), "SECOND SOURCE PARAGRAPH.", fontsize=12)
    doc.save(path)
    doc.close()


def test_photo_caption_removed_but_body_blocks_and_sidecar_are_kept(tmp_path):
    pdf = tmp_path / "input.pdf"
    _make_pdf(pdf)
    output = tmp_path / "source-extracted.txt"

    result = extract_pdf_text(pdf, output)
    sidecar = json.loads(Path(result["removed_blocks_path"]).read_text(encoding="utf-8"))

    assert result["pdf_pages"] == 1
    assert result["caption_blocks_removed_by_page"] == [1]
    assert "FIRST SOURCE SENTENCE." in result["document_text"]
    assert "The readiness passage continues without interruption." in result["document_text"]
    assert "Photo caption: illustrative scene." not in result["document_text"]
    assert "SECOND SOURCE PARAGRAPH." in result["document_text"]
    assert output.read_text(encoding="utf-8") == result["document_text"]
    assert sidecar["removed_block_count"] == 1
    assert sidecar["removed_blocks"][0]["reason"] == "PHOTO_CAPTION"
    assert "Photo caption: illustrative scene." in sidecar["pages"][0]["raw_block_text"]
    assert "Photo caption: illustrative scene." in sidecar["pages"][0]["removed_blocks"][0]["text"]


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
            return subprocess.CompletedProcess(
                cmd, 0, stdout="UNCLASSIFIED\nOCR RECOVERED SIGNED MEMO TEXT", stderr=""
            )
        raise AssertionError(cmd)

    with patch("pdf_text_extraction.subprocess.run", side_effect=fake_run):
        result = extract_pdf_text(pdf, output)

    sidecar = json.loads(Path(result["removed_blocks_path"]).read_text(encoding="utf-8"))
    assert result["pdf_pages"] == 2
    assert result["ocr_pages"] == [1, 2]
    assert "OCR RECOVERED SIGNED MEMO TEXT" in result["document_text"]
    assert "UNCLASSIFIED" not in result["document_text"]
    assert calls.count("tesseract") == 2
    assert sidecar["pages"][0]["ocr_removed_lines"] == ["UNCLASSIFIED"]
    assert output.read_text(encoding="utf-8") == result["document_text"]


def test_no_ocr_when_all_pages_have_sufficient_text(tmp_path):
    pdf = tmp_path / "input.pdf"
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    page.insert_textbox(
        fitz.Rect(60, 80, 540, 200),
        "This is a sufficiently long text layer. " * 5,
        fontsize=12,
    )
    doc.save(pdf)
    doc.close()

    with patch("pdf_text_extraction.subprocess.run") as run:
        result = extract_pdf_text(pdf, tmp_path / "out.txt")
    assert result["ocr_pages"] == []
    assert len(result["document_text"]) > 100
    run.assert_not_called()


def test_nds_all_17_gold_quotes_and_graphic_text_survive_clean_extraction(tmp_path):
    root = Path(__file__).resolve().parents[1]
    repo_pdf = root / "data" / "2026-national-defense-strategyHorizon.pdf"
    if not repo_pdf.is_file():
        import pytest
        pytest.skip("NDS source PDF is not included in this checkout")

    result = extract_pdf_text(repo_pdf, tmp_path / "source-extracted.txt")
    sidecar = json.loads(Path(result["removed_blocks_path"]).read_text(encoding="utf-8"))
    goldset = json.loads((root / "tools" / "nds_gold_set.json").read_text(encoding="utf-8"))
    page_texts = result["document_text"].split("\n\n\f\n\n")

    # Gold-set acceptance gate: every one of the 17 evidence quotes must be
    # an exact contiguous normalized span on its registered PDF page.
    evidence_rows = [
        (item["id"], evidence["pdf_page"], evidence["quote"])
        for item in goldset["gold"]
        for evidence in item["evidence"]
    ]
    assert len(evidence_rows) == 17
    missing = [
        (gold_id, pdf_page, quote)
        for gold_id, pdf_page, quote in evidence_rows
        if _norm_quote(quote) not in _norm_quote(page_texts[pdf_page - 1])
    ]
    assert missing == [], f"Gold quote coverage {17 - len(missing)}/17; missing={missing}"

    # Explicit coverage guards for text that must not be mistaken for captions.
    page_11 = page_texts[18]
    page_17 = page_texts[24]
    assert "$26 Trillion" in page_11
    assert "$2 Trillion" in page_11
    assert "Nominal GDP in Trillions of U.S. Dollars (2024)" in page_11
    assert "SOURCE: World Bank (2024)" in page_11
    assert _norm_quote("Trump Corollary to the Monroe Doctrine") in _norm_quote(page_17)

    # A7's photo caption is removed while the underlying source sentence is
    # contiguous across the page boundary. The historical Run 27 tally remains
    # frozen; this is a prospective extraction regression only.
    a7_source = page_texts[20] + " " + page_texts[21]
    assert "President Donald J. Trump speaks at the NATO Hague Summit" not in page_texts[20]
    assert _norm_quote("Taken together, our alliance network is far wealthier than all our potential adversaries combined. As a result, if our allies and partners invest properly in their defenses, consistent with the new global standard set at the Hague Summit, together we can generate more than enough forces to deter potential opponents, including if they act concurrently") in _norm_quote(a7_source)

    # The photo caption must be present in the raw sidecar and absent from the
    # cleaned page; every deletion must carry an allowed reason and source block.
    assert sidecar["raw_char_count"] > sidecar["cleaned_char_count"]
    assert sidecar["removed_block_count"] == len(sidecar["removed_blocks"])
    assert all(
        block["reason"] in {"RUNNING_HEADER_FOOTER", "PHOTO_CAPTION"}
        for block in sidecar["removed_blocks"]
    )
    assert any(
        block["page_pdf"] == 21 and block["reason"] == "PHOTO_CAPTION"
        and "NATO Hague Summit" in block["text"]
        for block in sidecar["removed_blocks"]
    )
    assert {5, 6}.issubset(set(result["ocr_pages"]))
    assert result["ocr_pages"] == [
        page["pdf_page"] for page in sidecar["pages"] if page["ocr_fallback_used"]
    ]
    assert all(
        line.strip().upper() == "UNCLASSIFIED"
        for page in sidecar["pages"]
        for line in page["ocr_removed_lines"]
    )
