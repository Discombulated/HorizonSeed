import hashlib
from unittest.mock import patch

from tools.verify_document_identity import page_count, page_text_hash, verify
from horizonseed_engine.pdf import write_pdf


def entry(tmp_path, name="a.pdf", **changes):
    data = b"example source bytes"
    (tmp_path / name).write_bytes(data)
    case = {"source_file": name, "source_sha256": hashlib.sha256(data).hexdigest(),
            "source_kind": "original_document", "page": 1, "page_text_sha256": "b"*64,
            "split": "development"}
    return dict(case, **changes)


def inspect(cases, root):
    with patch("tools.verify_document_identity.page_count", return_value=2), \
         patch("tools.verify_document_identity.page_text_hash", return_value="b"*64):
        return verify({"cases": cases}, root)


def test_renamed_source_cannot_cross_splits(tmp_path):
    result = inspect([entry(tmp_path), entry(tmp_path, "b.pdf", page=2, split="holdout")], tmp_path)
    assert not result["pass"]
    assert any(e["reason"] == "cross_split_document" for e in result["errors"])


def test_unknown_and_changed_sources_fail(tmp_path):
    case = entry(tmp_path)
    (tmp_path / "a.pdf").write_bytes(b"changed")
    result = inspect([{}, case], tmp_path)
    assert [e["reason"] for e in result["errors"]] == [
        "missing_or_invalid_source_identity", "source_hash_mismatch"]


def test_duplicate_and_invalid_page_mappings_fail(tmp_path):
    case = entry(tmp_path)
    result = inspect([case, dict(case), dict(case, page=3),
                      dict(case, page=2, page_text_sha256="c"*64)], tmp_path)
    reasons = {e["reason"] for e in result["errors"]}
    assert {"duplicate_page", "page_out_of_range", "page_text_hash_mismatch"} <= reasons


def test_slices_and_missing_mapping_remain_unresolved(tmp_path):
    result = inspect([entry(tmp_path, source_kind="page_slice", page_text_sha256=None)], tmp_path)
    assert {e["reason"] for e in result["errors"]} == {
        "original_document_unconfirmed", "missing_page_mapping"}


def test_reviewed_equivalent_documents_and_duplicate_images(tmp_path):
    first = entry(tmp_path, reviewed_document_group="reviewed-A", image_sha256="a"*64)
    second = entry(tmp_path, "b.pdf", reviewed_document_group="reviewed-A",
                   image_sha256="a"*64, split="holdout")
    (tmp_path / "b.pdf").write_bytes(b"other source bytes")
    second["source_sha256"] = hashlib.sha256(b"other source bytes").hexdigest()
    result = inspect([first, second], tmp_path)
    assert {"duplicate_image", "cross_split_reviewed_group"} <= {e["reason"] for e in result["errors"]}


def test_real_pdf_page_mapping(tmp_path):
    pdf = tmp_path / "source.pdf"
    write_pdf(str(pdf), "Example", [("Section", "The annual attendance is 120 people.")])
    assert page_count(pdf) == 1
    case = {"source_file": pdf.name, "source_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
            "source_kind": "original_document", "page": 1,
            "page_text_sha256": page_text_hash(pdf, 1), "split": "holdout"}
    assert verify({"cases": [case]}, tmp_path)["pass"]
    case["page_text_sha256"] = "0"*64
    assert not verify({"cases": [case]}, tmp_path)["pass"]
