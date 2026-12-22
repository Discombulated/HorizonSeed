"""Conservative PDF interpretation quality checks, separate from span binding.

Review records are supplied assertions. This module cannot establish reviewer
independence or verify the original visual document on its own.
"""

VERSION = "document-quality/1"
REVIEW_ASPECTS = ("reading_order", "tables", "qualifiers", "cross_page_sentences")


def assess_pdf_quality(doc_id, manifest, review=None):
    """Assess a PDF manifest already checked by source_provenance.bind_claims.

    OCR remains provisional until a separately validated OCR protocol exists.
    Every page needs an explicit review of each aspect, including absence.
    """
    reasons = []
    if not isinstance(manifest, dict):
        return {"version": VERSION, "eligible": False, "review_complete": False,
                "reasons": ["missing_pdf_manifest"], "review_independence_verified": False}
    pages = manifest.get("pages")
    if not isinstance(pages, list) or not pages:
        reasons.append("missing_pages")
        pages = []
    for page in pages:
        if not isinstance(page, dict) or page.get("method") != "pdftotext":
            reasons.append("ocr_or_unknown_method")
            break
    if not isinstance(review, dict):
        reasons.append("missing_review")
    else:
        if review.get("version") != "pdf-quality-review/1":
            reasons.append("unsupported_review_version")
        if review.get("document_id") != doc_id or any(
                not isinstance(p, dict) or p.get("document_id") != doc_id for p in pages):
            reasons.append("review_mismatch_document_id")
        for key in ("document_version", "pdf_sha256", "text_sha256"):
            if not manifest.get(key) or review.get(key) != manifest.get(key):
                reasons.append("review_mismatch_" + key)
        if not isinstance(review.get("reviewer_id"), str) or not review["reviewer_id"].strip():
            reasons.append("missing_reviewer")
        if review.get("independent_review_declared") is not True:
            reasons.append("independence_not_declared")
        rows = review.get("pages")
        if not isinstance(rows, list):
            rows = []
        by_page = {}
        for row in rows:
            number = row.get("page") if isinstance(row, dict) else None
            if type(number) is not int or number in by_page:
                reasons.append("invalid_review_page")
                continue
            by_page[number] = row
        expected = {p.get("page") for p in pages if isinstance(p, dict)}
        if set(by_page) != expected:
            reasons.append("review_page_coverage_mismatch")
        for number in sorted(n for n in expected if type(n) is int):
            row = by_page.get(number, {})
            for aspect in REVIEW_ASPECTS:
                if row.get(aspect) not in ("reviewed_correct", "reviewed_absent"):
                    reasons.append(f"page_{number}_{aspect}_unresolved")
    complete = not reasons
    if complete:
        reasons.append("review_independence_unverified")
    return {"version": VERSION, "eligible": False, "review_complete": complete, "reasons": reasons,
            "review_independence_verified": False}
