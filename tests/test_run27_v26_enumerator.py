"""Regression tests for deterministic provisional enumeration and source-layout parsing."""
from __future__ import annotations

import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools.run27_caption_exclusions import derive_blocks
from tools.enumerate_run27_v26_candidates import (
    PINNED_SEED,
    PINNED_REGISTRY_SHA256,
    PINNED_SIDECAR_SHA256,
    _adapt_reproduction_page_table,
    _load_and_verify,
    _paragraph_kind,
    _paragraphs,
    _partner_inventory,
    _sentence_boundaries,
    _verify_post_insertion_integrity,
    _adjacent_geometry_passes,
    _adjacent_rejection_reason,
    _boundary_clearance,
    canonical_inventory_hash,
    enumerate_inventory,
)

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "docs/experiments/run27-v2-plant-registry-v1.json"
SOURCE_PATH = ROOT / "docs/experiments/fixtures/run27-canonical-legacy-poppler.txt"
SIDECAR_PATH = ROOT / "docs/experiments/fixtures/run27-historical-reproduction-page-offsets.json"
CAPTION_PATH = ROOT / "docs/experiments/run27-caption-exclusion-list-v1.json"
MANIFEST_PATH = ROOT / "tests/fixtures/run27-pinned-input-manifest.json"
DRAFT_PATH = ROOT / "docs/experiments/planted-contradiction-distance-v2.6-review-draft.md"
REGISTRY = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))

def synthetic_source_and_registry(lead: str = ""):
    phrases = [
        item["text"]
        for family in REGISTRY["families"].values()
        for item in family["detection_partners"]
    ]
    anchor_text = REGISTRY["families"]["P3"]["geometry_anchors"][0]["text"]
    prefix = lead + "|".join(phrases) + "|"
    source = prefix + ("X" * (55766 - len(prefix))) + anchor_text
    source += "X" * (63020 - len(source))
    registry = json.loads(json.dumps(REGISTRY))
    for family in registry["families"].values():
        for item in family["detection_partners"]:
            item["start"] = source.index(item["text"])
            item["end"] = item["start"] + len(item["text"])
        for item in family.get("geometry_anchors", []):
            item["start"] = source.index(item["text"])
            item["end"] = item["start"] + len(item["text"])
    return source, registry


class Run27V26EnumeratorTests(unittest.TestCase):
    def test_adjacent_clearance_threshold_and_structural_precedence(self):
        self.assertFalse(_adjacent_geometry_passes(True, False, False, 1279))
        self.assertTrue(_adjacent_geometry_passes(True, False, False, 1280))
        self.assertTrue(_adjacent_geometry_passes(True, False, False, 1281))
        self.assertFalse(_adjacent_geometry_passes(False, False, False, 2000))
        self.assertFalse(_adjacent_geometry_passes(True, True, False, 2000))
        self.assertFalse(_adjacent_geometry_passes(True, False, True, 2000))
        # An earlier structural exclusion preserves the old geometry diagnostic.
        self.assertTrue(_adjacent_geometry_passes(
            True, False, False, 1279, structurally_rejected=True,
        ))

    def test_adjacent_clearance_rejection_reason_requires_clearance_only_failure(self):
        self.assertEqual(
            _adjacent_rejection_reason(True, False, False, 1279),
            "adjacent_boundary_clearance_failed",
        )
        self.assertEqual(
            _adjacent_rejection_reason(True, False, False, 1280),
            "no_immediately_adjacent_chunk_partner",
        )
        self.assertEqual(
            _adjacent_rejection_reason(True, True, False, 100),
            "no_immediately_adjacent_chunk_partner",
        )
        self.assertEqual(
            _adjacent_rejection_reason(True, False, True, 100),
            "no_immediately_adjacent_chunk_partner",
        )
        self.assertEqual(
            _adjacent_rejection_reason(False, False, False, 100),
            "no_immediately_adjacent_chunk_partner",
        )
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
        source, synthetic_registry = synthetic_source_and_registry("This is a synthetic sentence. ")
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
            first, _, first_stats, first_ledger = enumerate_inventory(
                source, sidecar, synthetic_registry, caption, PINNED_SEED,
            )
        with patch("tools.enumerate_run27_v26_candidates._chunk_spans", side_effect=fake_chunker):
            second, _, second_stats, second_ledger = enumerate_inventory(
                source, sidecar, synthetic_registry, caption, PINNED_SEED,
            )
        self.assertGreater(first_stats["candidate_boundary_count"], 0)
        self.assertEqual(first_stats, second_stats)
        self.assertEqual(canonical_inventory_hash(first), canonical_inventory_hash(second))
        self.assertEqual(first_ledger, second_ledger)
        self.assertEqual(first_stats["rejection_ledger_event_count"], len(first_ledger))
        self.assertTrue(all(row["status"] == "CAPTION_EXCLUSIONS_PENDING" for row in first))
        self.assertTrue(all(row["geometry_pass"] in (True, False) for row in first))

    def test_zero_candidate_result_is_reportable_and_pending_is_never_final(self):
        source, synthetic_registry = synthetic_source_and_registry()
        sidecar = {
            "alignment_status": "SOURCE_IDENTITY_SUPPORTED_BY_ALIGNMENT",
            "page_records": [{
                "pdf_page": 9, "printed_page": 1, "source": "text_layer",
                "status": "exact_match", "canonical_char_start": 0,
                "canonical_char_end": len(source),
            }],
        }
        caption = {"status": "PENDING_REVIEW", "intervals": []}
        first, counts, stats, ledger = enumerate_inventory(source, sidecar, synthetic_registry, caption, PINNED_SEED)
        second, _, _, second_ledger = enumerate_inventory(source, sidecar, synthetic_registry, caption, PINNED_SEED)
        self.assertEqual(first, second)
        self.assertEqual(canonical_inventory_hash(first), canonical_inventory_hash(second))
        self.assertEqual(ledger, second_ledger)
        self.assertEqual(stats["rejection_ledger_event_count"], len(ledger))
        self.assertEqual(stats["candidate_boundary_count"], 0)
        self.assertEqual(stats["candidate_record_count"], 0)
        self.assertEqual(first, [])
        for family in counts.values():
            for bucket in family.values():
                self.assertEqual(bucket["final_eligible"], 0)


    def test_caption_exclusion_uses_frozen_300_character_boundary_margin(self):
        source, synthetic_registry = synthetic_source_and_registry("This is a synthetic sentence. ")
        sidecar = {
            "alignment_status": "SOURCE_IDENTITY_SUPPORTED_BY_ALIGNMENT",
            "page_records": [{
                "pdf_page": 9, "printed_page": 1, "source": "text_layer",
                "status": "exact_match", "canonical_char_start": 0,
                "canonical_char_end": len(source),
            }],
        }
        caption = {"schema_version": 2, "status": "COMPLETE", "blocks": [{"id": "SYNTH-CAP", "kind": "photo_caption", "pdf_page": 9, "fragments": [{"id": "SYNTH-F1", "text": "This is a synthetic sentence."}]}]}
        fake_chunker = lambda text: (16000, 14720, [(0, len(text))])
        with patch("tools.enumerate_run27_v26_candidates._chunk_spans", side_effect=fake_chunker):
            candidates, _, stats, ledger = enumerate_inventory(
                source, sidecar, synthetic_registry, caption, PINNED_SEED,
            )
        nearby = [row for row in candidates if row["offset"] == len("This is a synthetic sentence.")]
        self.assertTrue(nearby)
        self.assertTrue(all(row["structural_rejection"] == "reviewed_caption_exclusion_margin" for row in nearby))
        self.assertTrue(all(row["caption_exclusion_margin_chars"] == 300 for row in nearby))
        self.assertTrue(all(row["caption_boundary_distance"] <= 300 for row in nearby))
        self.assertEqual(stats["rejection_ledger_event_count"], len(ledger))
        self.assertTrue(any(row["family_bin_outcomes"] for row in ledger))

    def test_historical_reproduction_sidecar_adapts_34_exact_pages(self):
        source = SOURCE_PATH.read_text(encoding="utf-8")
        raw = json.loads(SIDECAR_PATH.read_text(encoding="utf-8"))
        adapted = _adapt_reproduction_page_table(raw, source)
        self.assertEqual(len(adapted["page_records"]), 34)
        self.assertEqual(adapted["alignment_status"], "SOURCE_IDENTITY_SUPPORTED_BY_ALIGNMENT")
        self.assertEqual(adapted["page_records"][17]["pdf_page"], 18)
        self.assertEqual(adapted["page_records"][17]["printed_page"], 10)
        self.assertEqual(adapted["page_records"][17]["status"], "exact_match")
        self.assertEqual(adapted["page_records"][17]["source"], "text_layer")
        self.assertEqual([x["pdf_page"] for x in adapted["page_records"] if x["source"] == "ocr"], [1, 3, 5, 6])

    def test_startup_verifies_real_pinned_source_sidecar_registry_and_seed(self):
        source, sidecar, caption, inputs = _load_and_verify(
            SOURCE_PATH, SIDECAR_PATH, REGISTRY_PATH, CAPTION_PATH,
            PINNED_SIDECAR_SHA256, PINNED_REGISTRY_SHA256, PINNED_SEED,
        )
        self.assertEqual(len(source), 63020)
        self.assertEqual(len(sidecar["page_records"]), 34)
        self.assertEqual(inputs["sidecar_sha256"], PINNED_SIDECAR_SHA256)
        self.assertEqual(inputs["sidecar_workflow_run_id"], 47847944360)
        self.assertEqual(inputs["sidecar_artifact_id"], 16072497246)
        self.assertEqual(inputs["sidecar_source_commit"], "9370e3f33005af93ccb45b863e93a2e7dd31e310")
        self.assertEqual(caption["status"], "COMPLETE")
        self.assertEqual(caption["reviewer"], "Vineet Nandwana")
        self.assertEqual(caption["reviewed_at"], "2026-12-09")

    def test_real_canonical_text_sentence_boundary_counts(self):
        source = SOURCE_PATH.read_text(encoding="utf-8")
        _partner_inventory(source, REGISTRY)
        paragraphs = list(_paragraphs(source))
        events = [(start + offset, kind) for start, _, paragraph in paragraphs
                  for offset, kind in _sentence_boundaries(paragraph)]
        actual = sum(kind in {"sentence_boundary", "paragraph_end"} for _, kind in events)
        ambiguous = sum(kind not in {"sentence_boundary", "paragraph_end"} for _, kind in events)
        structurally_eligible = [
            (start, paragraph) for start, _, paragraph in paragraphs
            if _paragraph_kind(paragraph) is None
        ]
        eligible_events = [(start + offset, kind) for start, paragraph in structurally_eligible
                           for offset, kind in _sentence_boundaries(paragraph)]
        eligible_actual = sum(kind in {"sentence_boundary", "paragraph_end"} for _, kind in eligible_events)
        eligible_ambiguous = sum(kind not in {"sentence_boundary", "paragraph_end"} for _, kind in eligible_events)
        self.assertEqual((actual, ambiguous), (354, 81))
        self.assertEqual((eligible_actual, eligible_ambiguous), (271, 37))

    def test_printed_page_10_manual_sample_has_20_sentence_boundaries(self):
        source = SOURCE_PATH.read_text(encoding="utf-8")
        raw = json.loads(SIDECAR_PATH.read_text(encoding="utf-8"))
        page = raw["page_offsets"][17]  # PDF page 18, printed page 10
        page_text = source[page["start_char"]:page["end_char_exclusive"]]
        events = [kind for _, _, paragraph in _paragraphs(page_text)
                  for _, kind in _sentence_boundaries(paragraph)]
        self.assertEqual(sum(k in {"sentence_boundary", "paragraph_end"} for k in events), 20)
        self.assertEqual(sum(k not in {"sentence_boundary", "paragraph_end"} for k in events), 5)



    def test_post_insertion_integrity_round_trips_and_detects_partner_mutation(self):
        source, synthetic_registry = synthetic_source_and_registry()
        plant = synthetic_registry["families"]["P1"]["plant"]
        modified = source[:0] + " " + plant + source[0:]
        self.assertEqual(_verify_post_insertion_integrity(source, modified, 0, plant, synthetic_registry), [])
        partner = synthetic_registry["families"]["P1"]["detection_partners"][0]
        offset = partner["start"] + 5
        modified_inside = source[:offset] + " " + plant + source[offset:]
        issues = _verify_post_insertion_integrity(source, modified_inside, offset, plant, synthetic_registry)
        self.assertIn(f"detection_partner_mutated:P1/{partner['label']}", issues)

    def test_heading_numbered_heading_and_ambiguous_short_line_classification(self):
        self.assertEqual(_paragraph_kind("STRATEGIC PRIORITIES"), "heading")
        self.assertEqual(_paragraph_kind("2.1 Strategic priorities"), "heading")
        self.assertEqual(_paragraph_kind("A Short Mixed Case Line"), "AMBIGUOUS_HEADING_OR_BODY")
        self.assertIsNone(_paragraph_kind("The Department will continue to act."))

    def test_abbreviations_and_initials_are_not_sentence_splits(self):
        text = "The U.S. Homeland and DoW remain protected. Next sentence."
        events = list(_sentence_boundaries(text))
        actual = [offset for offset, kind in events if kind in {"sentence_boundary", "paragraph_end"}]
        ambiguous = [kind for _, kind in events if kind not in {"sentence_boundary", "paragraph_end"}]
        self.assertEqual(len(actual), 2)
        self.assertEqual(ambiguous, ["ambiguous_abbreviation_or_decimal"])
        self.assertNotIn(text.index("U.S.") + len("U.S."), actual)

    def test_wrapped_lines_bullets_hyphens_and_form_feed(self):
        wrapped = "The resource-\n    sustainable approach continues. The Department acts."
        wrapped_events = [kind for _, kind in _sentence_boundaries(wrapped)]
        self.assertEqual(sum(k in {"sentence_boundary", "paragraph_end"} for k in wrapped_events), 2)
        self.assertIn("resource-\n    sustainable", wrapped)
        bullet = "► The first bullet line\n   continues with a hanging indent."
        self.assertEqual(_paragraph_kind(bullet), "list_item")
        page_split = list(_paragraphs("First page sentence.\fSecond page sentence."))
        self.assertEqual(len(page_split), 2)
        self.assertTrue(all("\f" not in paragraph for _, _, paragraph in page_split))
        self.assertEqual([paragraph.strip() for _, _, paragraph in page_split],
                         ["First page sentence.", "Second page sentence."])

    def test_every_registered_partner_sentence_ends_at_a_boundary(self):
        source = SOURCE_PATH.read_text(encoding="utf-8")
        paragraphs = list(_paragraphs(source))
        for family in REGISTRY["families"].values():
            for partner in family["detection_partners"]:
                start, end = partner["start"], partner["end"]
                raw_span = source[start:end]
                self.assertEqual(" ".join(raw_span.split()), " ".join(partner["text"].split()))
                containing = [(pstart, paragraph) for pstart, pend, paragraph in paragraphs
                              if pstart <= start and end <= pend]
                self.assertEqual(len(containing), 1, partner["label"])
                pstart, paragraph = containing[0]
                local_end = end - pstart
                events = dict(_sentence_boundaries(paragraph))
                self.assertIn(events.get(local_end), {"sentence_boundary", "paragraph_end"},
                              partner["label"])


    def test_protocol_draft_records_provisional_inventory_and_computed_zero_cells(self):
        draft = DRAFT_PATH.read_text(encoding="utf-8")
        self.assertIn("48053889582", draft)
        self.assertIn("16163458952", draft)
        self.assertIn("50504a22c627a9a48eeab9c6ad71982ab7a6b10e2e81f8b72cfa55f197662817", draft)
        self.assertIn("| P1 | 11 | 67 | 114 | 35 |", draft)
        self.assertIn("| P2 | 8 | 108 | 100 | 24 |", draft)
        self.assertIn("| P3 | 0 | 71 | 168 | 0 |", draft)
        self.assertIn("candidate_set_sha256", draft)
        self.assertIn("computed zero results", draft)

    def test_pinned_input_manifest_hashes_match_files(self):
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        for key, path in manifest["paths"].items():
            self.assertEqual(
                __import__("hashlib").sha256((ROOT / path).read_bytes()).hexdigest(),
                manifest["sha256"][key],
                key,
            )


if __name__ == "__main__":
    unittest.main()


class Run27VisualExclusionRegisterTests(unittest.TestCase):
    def test_approved_visual_exclusions_are_exactly_mapped_and_frozen(self):
        source = SOURCE_PATH.read_text(encoding="utf-8")
        sidecar_raw = json.loads(SIDECAR_PATH.read_text(encoding="utf-8"))
        sidecar = _adapt_reproduction_page_table(sidecar_raw, source)
        exclusions = json.loads(CAPTION_PATH.read_text(encoding="utf-8"))
        self.assertEqual(exclusions["schema_version"], 2)
        self.assertEqual(exclusions["status"], "COMPLETE")
        self.assertEqual(exclusions["reviewer"], "Vineet Nandwana")
        self.assertEqual(exclusions["reviewed_at"], "2026-12-09")
        self.assertEqual(exclusions["canonical_source_sha256"],
                         "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb")
        self.assertEqual(exclusions["canonical_source_chars"], len(source))
        self.assertEqual(len(exclusions["blocks"]), 9)
        self.assertEqual(sum(b["kind"] == "photo_caption" for b in exclusions["blocks"]), 6)
        self.assertEqual(sum(b["kind"] == "callout" for b in exclusions["blocks"]), 1)
        self.assertEqual(sum(b["kind"] == "whole_page" for b in exclusions["blocks"]), 2)
        derived = derive_blocks(source, sidecar, exclusions)
        self.assertEqual(len(derived), 9)
        self.assertEqual(sum(len(b["fragments"]) for b in derived), 17)
        self.assertTrue(all("start" not in b and "end" not in b for b in exclusions["blocks"]))

        by_id = {b["id"]: b for b in derived}
        for block in exclusions["blocks"]:
            resolved = by_id[block["id"]]
            if block["kind"] == "whole_page":
                page = next(p for p in sidecar["page_records"] if p["pdf_page"] == block["pdf_page"])
                self.assertEqual((resolved["start"], resolved["end"]),
                                 (page["canonical_char_start"], page["canonical_char_end"]))
                self.assertEqual(resolved["margin_chars"], 0)
            else:
                self.assertFalse(resolved["fallback"])
                self.assertEqual(resolved["start"], resolved["fragments"][0]["start"])
                self.assertEqual(resolved["end"], resolved["fragments"][-1]["end"])
                self.assertEqual(resolved["margin_chars"], 300)
                for fragment in resolved["fragments"]:
                    self.assertEqual(fragment["match_count"], 1)
                    self.assertEqual(" ".join(fragment["text"].split()), fragment["normalized_text"])

    def test_pre_regeneration_predictions_are_written_to_protocol(self):
        draft = DRAFT_PATH.read_text(encoding="utf-8")
        self.assertIn("10.10 Visual-review decisions and pre-regeneration predictions", draft)
        self.assertIn("10.11 Block-based exclusion units and deterministic fallback rules", draft)
        self.assertIn("Apply the inclusive ±300 canonical-character margin to the merged interval only", draft)
        self.assertIn("Apply no additional character margin", draft)
        self.assertIn("PDF pages 17 and 19 will trigger whole-page fallback", draft)
        self.assertIn("P1 detection partner 3", draft)
        self.assertIn("PDF page 21 caption fragments", draft)
        self.assertIn("PDF page 28 caption fragments", draft)
        self.assertIn("must not be run against it as a final exclusion list", draft)
