import hashlib

from horizonseed_engine.document_quality import REVIEW_ASPECTS, assess_pdf_quality
from horizonseed_engine.evidence_bridge import run_bridge


def example(method="pdftotext"):
    text = "Alpha requires 60 MW of grid power capacity in Scotland in 2027."
    digest = hashlib.sha256(text.encode()).hexdigest()
    manifest = {
        "version": "pdf-source-manifest/1", "document_version": "v1",
        "pdf_sha256": "a" * 64, "text_sha256": digest, "complete": True,
        "page_count_matches": True, "coordinate_system": "unicode_code_points_half_open",
        "pages": [{"document_id": "D", "pdf_sha256": "a" * 64, "page": 1,
                   "start": 0, "end": len(text), "text_sha256": digest,
                   "method": method, "sparse": False}],
    }
    review = {
        "version": "pdf-quality-review/1", "document_id": "D", "document_version": "v1",
        "pdf_sha256": "a" * 64, "text_sha256": digest, "reviewer_id": "reviewer-1",
        "independent_review_declared": True,
        "pages": [{"page": 1, **dict.fromkeys(REVIEW_ASPECTS, "reviewed_correct")}],
    }
    return text, manifest, review


def test_review_requires_complete_identity_and_aspect_coverage():
    _, manifest, review = example()
    result = assess_pdf_quality("D", manifest, review)
    assert result["review_complete"]
    assert not result["eligible"]
    assert "review_independence_unverified" in result["reasons"]
    assert not result["review_independence_verified"]
    review["text_sha256"] = "b" * 64
    review["pages"][0].pop("qualifiers")
    result = assess_pdf_quality("D", manifest, review)
    assert not result["eligible"]
    assert "review_mismatch_text_sha256" in result["reasons"]
    assert "page_1_qualifiers_unresolved" in result["reasons"]


def test_ocr_is_provisional_even_with_declared_review():
    text, manifest, review = example("tesseract")
    result = run_bridge("D", text, source_manifest=manifest, quality_review=review)
    gate = result["fidelity_gate"]
    assert not gate["gate_pass"]
    assert "ocr_or_unknown_method" in gate["document_quality"]["reasons"]


def test_native_pdf_without_review_is_provisional():
    text, manifest, _ = example()
    gate = run_bridge("D", text, source_manifest=manifest)["fidelity_gate"]
    assert not gate["gate_pass"]
    assert "missing_review" in gate["document_quality"]["reasons"]


def test_plain_text_does_not_claim_source_interpretation_eligibility():
    gate = run_bridge("D", "Alpha requires 60 MW of grid power capacity in Scotland in 2027.")["fidelity_gate"]
    assert not gate["source_interpretation_release_eligible"]
    assert "supplied_text_origin_and_interpretation_unassessed" in gate["document_quality"]["reasons"]
