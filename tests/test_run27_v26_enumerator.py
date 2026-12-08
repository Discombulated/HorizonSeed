"""Determinism and provisional-state tests for the Run 27 v2.6 enumerator."""
from __future__ import annotations

import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools.enumerate_run27_v26_candidates import (
    canonical_inventory_hash,
    enumerate_inventory,
)

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = json.loads(
    (ROOT / "docs/experiments/run27-v2-plant-registry-v1.json").read_text(encoding="utf-8")
)


class Run27V26EnumeratorTests(unittest.TestCase):
    def test_candidate_hash_is_order_independent_and_stable(self):
        rows = [
            {
                "candidate_id": "b", "family": "P2", "bin": "far", "offset": 20,
                "paragraph_start": 0, "paragraph_end": 40, "pdf_page": 10,
                "printed_page": 2, "source": "text_layer", "nearest_partner": "P2 partner 1",
                "nearest_gap": 16000, "plant_chunk_ids": [2], "partner_chunk_ids": [0],
                "boundary_clearance": 1400, "status": "CAPTION_EXCLUSIONS_PENDING",
                "ignored_field": "not hashed",
            },
            {
                "candidate_id": "a", "family": "P1", "bin": "same_chunk", "offset": 10,
                "paragraph_start": 0, "paragraph_end": 40, "pdf_page": 9,
                "printed_page": 1, "source": "text_layer", "nearest_partner": "P1 partner 1",
                "nearest_gap": 500, "plant_chunk_ids": [0], "partner_chunk_ids": [0],
                "boundary_clearance": 1500, "status": "CAPTION_EXCLUSIONS_PENDING",
            },
        ]
        self.assertEqual(canonical_inventory_hash(rows), canonical_inventory_hash(list(reversed(rows))))
        self.assertEqual(canonical_inventory_hash(rows), canonical_inventory_hash(rows))


    def test_two_full_inventory_builds_have_identical_hash(self):
        phrases = [
            item["text"]
            for family in REGISTRY["families"].values()
            for item in family["detection_partners"]
        ]
        anchor = REGISTRY["families"]["P3"]["geometry_anchors"][0]["text"]
        prefix = "This is a synthetic sentence. " + "|".join(phrases) + "|"
        source = prefix + ("X" * (55766 - len(prefix))) + anchor
        source += "X" * (63020 - len(source))
        sidecar = {
            "alignment_status": "SOURCE_IDENTITY_SUPPORTED_BY_ALIGNMENT",
            "page_records": [{
                "pdf_page": 9, "printed_page": 1, "source": "text_layer",
                "status": "exact_match", "canonical_char_start": 0,
                "canonical_char_end": len(source),
            }],
        }
        caption = {"status": "PENDING_REVIEW", "intervals": []}
        fake_chunker = lambda text: (16000, 14720, [(0, len(text))])
        with patch("tools.enumerate_run27_v26_candidates._chunk_spans", side_effect=fake_chunker):
            first, _, first_stats = enumerate_inventory(
                source, sidecar, REGISTRY, caption,
                "hs-run27-v26-placement-selection-v1-20261208",
            )
        with patch("tools.enumerate_run27_v26_candidates._chunk_spans", side_effect=fake_chunker):
            second, _, second_stats = enumerate_inventory(
                source, sidecar, REGISTRY, caption,
                "hs-run27-v26-placement-selection-v1-20261208",
            )
        self.assertGreater(first_stats["candidate_boundary_count"], 0)
        self.assertEqual(first_stats, second_stats)
        self.assertEqual(canonical_inventory_hash(first), canonical_inventory_hash(second))
        self.assertTrue(all(row["status"] == "CAPTION_EXCLUSIONS_PENDING" for row in first))
        self.assertTrue(all(row["geometry_pass"] in (True, False) for row in first))

    def test_zero_candidate_result_is_reportable_and_pending_is_never_final(self):
        phrases = [
            item["text"]
            for family in REGISTRY["families"].values()
            for item in family["detection_partners"]
        ]
        anchor = REGISTRY["families"]["P3"]["geometry_anchors"][0]["text"]
        prefix = "|".join(phrases) + "|"
        source = prefix + ("X" * (55766 - len(prefix))) + anchor
        source += "X" * (63020 - len(source))
        sidecar = {
            "alignment_status": "SOURCE_IDENTITY_SUPPORTED_BY_ALIGNMENT",
            "page_records": [{
                "pdf_page": 9, "printed_page": 1, "source": "text_layer",
                "status": "exact_match", "canonical_char_start": 0,
                "canonical_char_end": len(source),
            }],
        }
        caption = {"status": "PENDING_REVIEW", "intervals": []}
        first, counts, stats = enumerate_inventory(source, sidecar, REGISTRY, caption,
                                                   "hs-run27-v26-placement-selection-v1-20261208")
        second, _, _ = enumerate_inventory(source, sidecar, REGISTRY, caption,
                                           "hs-run27-v26-placement-selection-v1-20261208")
        self.assertEqual(first, second)
        self.assertEqual(canonical_inventory_hash(first), canonical_inventory_hash(second))
        self.assertEqual(stats["candidate_boundary_count"], 0)
        self.assertEqual(stats["candidate_record_count"], 0)
        self.assertEqual(first, [])
        for family in counts.values():
            for bucket in family.values():
                self.assertEqual(bucket["final_eligible"], 0)
                self.assertGreaterEqual(bucket["rejected_by_rule"]["ambiguous_abbreviation_or_decimal"], 0)


if __name__ == "__main__":
    unittest.main()
