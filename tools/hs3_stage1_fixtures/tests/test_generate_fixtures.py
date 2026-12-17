"""Offline tests for the deterministic fixture generator. No model calls.
Run: python3 -I -m unittest discover -s tools/hs3_stage1_fixtures/tests -p "test_*.py"
"""
import copy
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import generate_fixtures as gf  # noqa: E402


class GeneratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixtures, cls.texts = gf.build(str(ROOT))
        cls.validator = gf.load_validator(str(ROOT))
        cls.nds, cls.chunks = gf.load_approved(str(ROOT))

    def test_counts_and_families(self):
        f = self.fixtures
        self.assertEqual(f["counts"]["plants"], 18)
        self.assertEqual(f["counts"]["pairs"], 9)
        self.assertEqual(f["counts"]["plants_per_family"],
                         {"numeric_resource": 6, "timeline": 6,
                          "scope_exclusivity": 6})
        self.assertEqual(f["counts"]["pairs_per_family"],
                         {"numeric_resource": 3, "timeline": 3,
                          "scope_exclusivity": 3})
        self.assertEqual(f["counts"]["chunks_with_plant"], 18)
        self.assertEqual(f["counts"]["control_chunks"], 2)
        self.assertEqual({c["chunk_id"] for c in f["controls"]}, {0, 2})

    def test_controls_unmodified_and_plant_chunks_changed(self):
        for fc in self.fixtures["fixture_chunks"]:
            if fc["control"]:
                self.assertIsNone(fc["plant_id"])
                self.assertEqual(fc["fixture_sha256"], fc["original_sha256"])
            else:
                self.assertIsNotNone(fc["plant_id"])
                self.assertNotEqual(fc["fixture_sha256"], fc["original_sha256"])

    def test_plants_unique_short_and_in_nonoverlap_core(self):
        for p in self.fixtures["plants"]:
            self.assertLessEqual(p["normalised_length"], 500, p["plant_id"])
            self.assertNotIn(p["text"], self.nds, p["plant_id"])
            core_start, core_end = gf.core_span(self.chunks, p["chunk_id"])
            ins = p["insertion_offset_original"]
            self.assertGreaterEqual(ins, core_start, p["plant_id"])
            self.assertLessEqual(ins + len(p["text"]) + 1, core_end, p["plant_id"])
            fixture = self.texts[p["chunk_id"]]
            s, e = p["plant_span_fixture_chunk_offsets"]
            self.assertEqual(fixture[s:e], p["text"], p["plant_id"])
            self.assertEqual(self.validator.locate_unique(fixture, p["text"]),
                             (s, e), p["plant_id"])
            for cid, other in self.texts.items():
                if cid != p["chunk_id"]:
                    self.assertEqual(
                        self.validator.find_matches(other, p["text"]), [],
                        f"{p['plant_id']} also in chunk {cid}")

    def test_pair_halves_separated(self):
        by_id = {p["plant_id"]: p for p in self.fixtures["plants"]}
        for pair in self.fixtures["pairs"]:
            a, b = (by_id[i] for i in pair["plant_ids"])
            self.assertEqual(a["family"], b["family"])
            self.assertGreaterEqual(abs(a["chunk_id"] - b["chunk_id"]), 3)

    def test_deterministic_regeneration_matches_committed_file(self):
        committed = (ROOT / gf.PATHS["fixtures"]).read_text(encoding="utf-8")
        self.assertEqual(gf.serialise(self.fixtures), committed)
        again, _ = gf.build(str(ROOT))
        self.assertEqual(gf.serialise(again), committed)

    def test_tampered_fixtures_fail_closed(self):
        bad = copy.deepcopy(self.fixtures)
        bad["plants"][0]["chunk_id"] = 0  # move a plant into a control chunk
        with self.assertRaises(SystemExit):
            gf.check_constraints(bad, self.texts, self.nds, self.chunks,
                                 self.validator)
        bad = copy.deepcopy(self.fixtures)
        bad["fixture_chunks"][1]["fixture_sha256"] = "0" * 64
        with self.assertRaises(SystemExit):
            gf.check_constraints(bad, self.texts, self.nds, self.chunks,
                                 self.validator)


if __name__ == "__main__":
    unittest.main()
