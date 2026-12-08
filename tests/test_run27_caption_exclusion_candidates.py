from __future__ import annotations

import unittest

from tools.build_run27_caption_exclusion_candidates import (
    _collapse_with_offsets,
    map_caption_to_canonical,
)


class Run27CaptionCandidateMappingTests(unittest.TestCase):
    def test_whitespace_wrapped_caption_maps_to_exact_raw_offsets(self):
        canonical = "Intro text.\n\nPhoto caption\ncontinues here.\n\nBody text."
        result = map_caption_to_canonical("Photo caption continues here.", canonical)
        self.assertEqual(result["mapping_status"], "MAPPED_UNIQUE")
        match = result["matches"][0]
        self.assertEqual(canonical[match["start"]:match["end"]], "Photo caption\ncontinues here.")
        page_local = map_caption_to_canonical("Photo caption continues here.", canonical, base_offset=200)
        self.assertEqual(page_local["matches"][0]["start"], match["start"] + 200)
        self.assertEqual(page_local["matches"][0]["end"], match["end"] + 200)

    def test_multiple_exact_occurrences_are_ambiguous_not_first_match(self):
        canonical = "Caption repeated.\n\nBody.\n\nCaption repeated."
        result = map_caption_to_canonical("Caption repeated.", canonical)
        self.assertEqual(result["mapping_status"], "AMBIGUOUS_MULTIPLE")
        self.assertEqual(len(result["matches"]), 2)

    def test_line_break_hyphen_is_not_silently_normalized(self):
        canonical = "The resource-\nsustainable approach."
        result = map_caption_to_canonical("resource-sustainable", canonical)
        self.assertEqual(result["mapping_status"], "NOT_FOUND")
        self.assertEqual(result["matches"], [])

    def test_collapse_with_offsets_preserves_raw_span_mapping(self):
        canonical = "A\n  caption\tline"
        normalized, starts, ends = _collapse_with_offsets(canonical)
        self.assertEqual(normalized, "A caption line")
        self.assertEqual(canonical[starts[2]:ends[-1]], "caption\tline")


if __name__ == "__main__":
    unittest.main()
