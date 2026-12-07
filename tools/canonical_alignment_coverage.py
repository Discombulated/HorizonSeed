"""Validated character-coverage report construction for Run 27 alignment."""

def build_coverage_report(canonical_length, segments, unaligned, page_records, ocr_pages, canonical_sha):
    ordered = sorted(segments, key=lambda item: item["canonical_char_start"])
    cursor = 0
    for segment in ordered:
        start, end = segment["canonical_char_start"], segment["canonical_char_end"]
        if start != cursor:
            raise ValueError(f"canonical coverage gap/overlap at {cursor}; next start is {start}")
        if end < start or segment["canonical_chars"] != end - start:
            raise ValueError("canonical coverage segment length mismatch")
        cursor = end
    if cursor != canonical_length:
        raise ValueError(f"canonical coverage ends at {cursor}, expected {canonical_length}")

    kinds = ("exact_page_aligned_text", "recognized_page_separator", "unmatched_canonical_span")
    counts = {kind: sum(x["canonical_chars"] for x in ordered if x["kind"] == kind) for kind in kinds}
    if sum(counts.values()) != canonical_length:
        raise ValueError("coverage category totals do not equal canonical character count")

    page_details = [
        {
            "pdf_page": item["pdf_page"],
            "source": item["source"],
            "runner_page_chars": item["runner_page_chars"],
            "runner_page_sha256": item["runner_page_sha256"],
            "reason": item["reason"],
        }
        for item in unaligned
        if item.get("source") in ("ocr", "text_layer") and item.get("pdf_page") is not None
    ]
    return {
        "schema_version": 1,
        "kind": "complete_canonical_character_coverage_accounting",
        "canonical_text_sha256": canonical_sha,
        "canonical_text_characters": canonical_length,
        "coverage_partition_status": "COMPLETE_NON_OVERLAPPING_PARTITION",
        "coverage_counts": counts,
        "coverage_percentages": {key: (value / canonical_length * 100 if canonical_length else 0) for key, value in counts.items()},
        "accounted_characters": sum(counts.values()),
        "unaccounted_characters": canonical_length - sum(counts.values()),
        "page_status_counts": {
            status: sum(1 for page in page_records if page.get("status") == status)
            for status in ("exact_match", "unaligned", "empty_page_text")
        },
        "ocr_pages_detected": sorted(int(page) for page in ocr_pages),
        "ocr_page_records": [page for page in page_records if page.get("source") == "ocr"],
        "unaligned_page_details": page_details,
        "segments": ordered,
        "unaligned_spans": unaligned,
        "unmatched_canonical_spans": [x for x in ordered if x["kind"] == "unmatched_canonical_span"],
        "interpretation": "Unmatched runner page text has no fabricated canonical offsets. Canonical gaps are not attributed to a PDF page; adjacent page IDs, when available, are context only.",
    }
