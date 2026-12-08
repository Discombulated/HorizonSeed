"""Tests for canonical block-based Run 27 caption/callout exclusions."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from tools.run27_caption_exclusions import (
    derive_blocks, find_nearest_exclusion, is_excluded_by_block, normalize,
)
from tools.enumerate_run27_v26_candidates import _adapt_reproduction_page_table

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "docs/experiments/fixtures/run27-canonical-legacy-poppler.txt").read_text(encoding="utf-8")
SIDECAR_RAW = json.loads((ROOT / "docs/experiments/fixtures/run27-historical-reproduction-page-offsets.json").read_text(encoding="utf-8"))
SIDECAR = _adapt_reproduction_page_table(SIDECAR_RAW, SOURCE)
REGISTER = json.loads((ROOT / "docs/experiments/run27-caption-exclusion-list-v1.json").read_text(encoding="utf-8"))


class Run27CaptionBlockTests(unittest.TestCase):
    def test_register_has_nine_stable_visual_blocks(self):
        blocks = derive_blocks(SOURCE, SIDECAR, REGISTER)
        self.assertEqual(len(blocks), 9)
        self.assertEqual(len({b["id"] for b in blocks}), 9)
        self.assertEqual(sum(b["kind"] == "photo_caption" for b in blocks), 6)
        self.assertEqual(sum(b["kind"] == "callout" for b in blocks), 1)
        self.assertEqual(sum(b["kind"] == "whole_page" for b in blocks), 2)

    def test_all_19_fragments_are_unique_after_whitespace_collapse(self):
        count = 0
        for block in REGISTER["blocks"]:
            for fragment in block.get("fragments", []):
                phrase = normalize(fragment["text"])
                normalized_source = normalize(SOURCE)
                self.assertEqual(normalized_source.count(phrase), 1, fragment["id"])
                count += 1
        self.assertEqual(count, 17)
        self.assertEqual(min(len(normalize(f["text"])) for b in REGISTER["blocks"]
                             for f in b.get("fragments", [])), 19)

    def test_merged_caption_spans_include_interleaved_body_text(self):
        blocks = {b["id"]: b for b in derive_blocks(SOURCE, SIDECAR, REGISTER)}
        for register_block in REGISTER["blocks"]:
            if register_block["kind"] not in {"photo_caption", "callout"}:
                continue
            derived = blocks[register_block["id"]]
            fragments = derived["fragments"]
            self.assertEqual(derived["start"], fragments[0]["start"])
            self.assertEqual(derived["end"], fragments[-1]["end"])
            self.assertEqual(derived["margin_chars"], 300)
            self.assertEqual(derived["fallback"], False)
            if len(fragments) > 1:
                merged = SOURCE[derived["start"]:derived["end"]]
                for left, right in zip(fragments, fragments[1:]):
                    self.assertLess(left["end"], right["start"])
                    self.assertIn(SOURCE[left["end"]:right["start"]], merged)
                    self.assertGreater(right["start"] - left["end"], 0)
        self.assertIn("around the world, in doing so", SOURCE[blocks["CAP-P10"]["start"]:blocks["CAP-P10"]["end"]])
        self.assertIn("The core logic of this Strategy", SOURCE[blocks["CAP-P13"]["start"]:blocks["CAP-P13"]["end"]])
        self.assertIn("obtain a nuclear weapon, including", SOURCE[blocks["CAP-P20"]["start"]:blocks["CAP-P20"]["end"]])
        self.assertIn("they were partners.", SOURCE[blocks["CAP-P21"]["start"]:blocks["CAP-P21"]["end"]])
        self.assertIn("In doing so—as President Trump has so", SOURCE[blocks["CAP-P32"]["start"]:blocks["CAP-P32"]["end"]])

    def test_sentence_boundary_beside_interior_fragment_uses_merged_block(self):
        source = "A" * 100 + "First caption fragment." + (" body text " * 15) + "Second caption fragment." + "Z" * 100
        sidecar = {"page_records": [{
            "pdf_page": 9, "source": "text_layer", "status": "exact_match",
            "canonical_char_start": 0, "canonical_char_end": len(source),
        }]}
        register = {"schema_version": 2, "blocks": [{
            "id": "synthetic-caption", "kind": "photo_caption", "pdf_page": 9,
            "fragments": [
                {"id": "F1", "text": "First caption fragment."},
                {"id": "F2", "text": "Second caption fragment."},
            ],
        }]}
        block = derive_blocks(source, sidecar, register)[0]
        offset = block["fragments"][0]["end"] + 60
        old_fragment_distance = min(
            offset - block["fragments"][0]["end"],
            block["fragments"][1]["start"] - offset,
        )
        distance, nearest = find_nearest_exclusion(offset, [block])
        self.assertGreater(old_fragment_distance, 50)
        self.assertEqual(distance, 0)
        self.assertTrue(is_excluded_by_block(offset, nearest))

    def test_whole_page_exclusion_has_no_additional_margin(self):
        blocks = {b["id"]: b for b in derive_blocks(SOURCE, SIDECAR, REGISTER)}
        page = blocks["WHOLE-P17"]
        self.assertEqual(page["margin_chars"], 0)
        self.assertTrue(is_excluded_by_block(page["start"], page))
        self.assertTrue(is_excluded_by_block(page["end"], page))
        self.assertFalse(is_excluded_by_block(page["start"] - 1, page))
        self.assertFalse(is_excluded_by_block(page["end"] + 1, page))

    def test_missing_or_ambiguous_fragment_falls_back_to_exact_whole_page(self):
        altered = json.loads(json.dumps(REGISTER))
        altered["blocks"][0]["fragments"][1]["text"] = "this phrase does not exist in the source"
        blocks = {b["id"]: b for b in derive_blocks(SOURCE, SIDECAR, altered)}
        fallback = blocks["CAP-P10"]
        page = next(p for p in SIDECAR["page_records"] if p["pdf_page"] == 10)
        self.assertTrue(fallback["fallback"])
        self.assertEqual(fallback["fallback_reason"], "fragment_match_count_0")
        self.assertEqual((fallback["start"], fallback["end"]),
                         (page["canonical_char_start"], page["canonical_char_end"]))
        self.assertEqual(fallback["margin_chars"], 0)

    def test_ambiguous_fragment_falls_back_without_guessing(self):
        altered = json.loads(json.dumps(REGISTER))
        altered["blocks"][0]["fragments"][0]["text"] = "UNCLASSIFIED"
        blocks = {b["id"]: b for b in derive_blocks(SOURCE, SIDECAR, altered)}
        self.assertTrue(blocks["CAP-P10"]["fallback"])
        self.assertTrue(blocks["CAP-P10"]["fallback_reason"].startswith("fragment_match_count_"))


if __name__ == "__main__":
    unittest.main()
