import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from canonical_alignment_coverage import build_coverage_report


class CoverageReportTests(unittest.TestCase):
    def test_mixed_failed_page_and_unassigned_gap(self):
        segments = [
            {"kind": "exact_page_aligned_text", "canonical_char_start": 0, "canonical_char_end": 4, "canonical_chars": 4, "pdf_page": 1},
            {"kind": "unmatched_canonical_span", "canonical_char_start": 4, "canonical_char_end": 7, "canonical_chars": 3},
            {"kind": "exact_page_aligned_text", "canonical_char_start": 7, "canonical_char_end": 10, "canonical_chars": 3, "pdf_page": 3},
        ]
        unaligned = [
            {"pdf_page": 2, "source": "ocr", "runner_page_chars": 5, "runner_page_sha256": "abc", "reason": "not found"},
            {"pdf_page": None, "source": "canonical_gap_unassigned", "canonical_char_start": 4, "canonical_char_end": 7, "canonical_chars": 3},
        ]
        report = build_coverage_report(10, segments, unaligned, [{"pdf_page": 1, "source": "text_layer", "status": "exact_match"}, {"pdf_page": 2, "source": "ocr", "status": "unaligned"}], [1, 2], "sha")
        self.assertEqual(report["coverage_counts"]["exact_page_aligned_text"], 7)
        self.assertEqual(report["coverage_counts"]["unmatched_canonical_span"], 3)
        self.assertEqual(report["unaligned_page_details"][0]["pdf_page"], 2)
        self.assertEqual(report["ocr_pages_detected"], [1, 2])

    def test_empty_unaligned_list_with_fully_aligned_document(self):
        segments = [{"kind": "exact_page_aligned_text", "canonical_char_start": 0, "canonical_char_end": 4, "canonical_chars": 4}]
        report = build_coverage_report(4, segments, [], [{"pdf_page": 1, "source": "text_layer", "status": "exact_match"}], [], "sha")
        self.assertEqual(report["accounted_characters"], 4)
        self.assertEqual(report["unaligned_spans"], [])
        self.assertEqual(report["unaligned_page_details"], [])
        self.assertEqual(report["coverage_partition_status"], "COMPLETE_NON_OVERLAPPING_PARTITION")

    def test_overlap_is_rejected_even_when_totals_could_match(self):
        segments = [
            {"kind": "exact_page_aligned_text", "canonical_char_start": 0, "canonical_char_end": 6, "canonical_chars": 6},
            {"kind": "unmatched_canonical_span", "canonical_char_start": 5, "canonical_char_end": 10, "canonical_chars": 5},
        ]
        with self.assertRaisesRegex(ValueError, "gap/overlap"):
            build_coverage_report(10, segments, [], [], [], "sha")


if __name__ == "__main__":
    unittest.main()
