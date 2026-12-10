import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from enumerate_run27_c1_option1_boundaries import (
    CONTROL, PARTNER_START, PARTNER_END, PARTNER_PARAGRAPH, SEED,
    insertion_for, rule_r1, rule_r3, shared_windows,
)

SCRIPT = ROOT / "tools" / "enumerate_run27_c1_option1_boundaries.py"
REPORT = ROOT / "docs" / "experiments" / "run27-c1-option1-boundary-enumeration-20261210.json"


def synthetic_canonical_neighborhood():
    lead = "►    Counter Islamic Terrorists. "
    partner = (
        "The Department will maintain a resource-sustainable approach\n"
        "     to countering Islamic terrorists, focused on organizations that possess the capability and\n"
        "     intent to strike the U.S. Homeland."
    )
    assert len(lead) == 33
    assert len(partner) == PARTNER_END - PARTNER_START
    prefix = "x" * (PARTNER_PARAGRAPH[0] - 2) + "\n\n"
    return prefix + lead + partner + "\n\n\n\n                         17\n               UNCLASSIFIED\n\n"


class C1Option1InsertionTests(unittest.TestCase):
    def test_exact_candidate_insertion_strings(self):
        self.assertEqual(insertion_for(47387), CONTROL + "\n\n")
        self.assertEqual(insertion_for(47617), "\n\n" + CONTROL)

    def test_r1_uses_actual_inserted_string_for_both_candidates(self):
        exclusion = (45294, 46411)
        for offset in (47387, 47617):
            with self.subTest(offset=offset):
                result = rule_r1(offset, insertion_for(offset), exclusion)
                self.assertEqual(result["status"], "PASS")
                self.assertEqual(result["insertion_span"], [offset, offset + len(insertion_for(offset))])

    def test_after_insertion_is_standalone_and_footer_stays_separate(self):
        source = synthetic_canonical_neighborhood()
        result = rule_r3(source, 47617)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["insertion_string"], "\n\n" + CONTROL)
        self.assertEqual(result["insertion_span"], [47617, 47617 + len(CONTROL) + 2])
        self.assertEqual(result["control_span_after_insertion"], [47619, 47619 + len(CONTROL)])
        self.assertEqual(result["partner_span_after_insertion"], [PARTNER_START, PARTNER_END])
        self.assertTrue(result["control_is_standalone_paragraph"])
        self.assertFalse(result["control_is_list_item"])
        self.assertTrue(result["partner_remains_list_item"])
        self.assertFalse(result["control_merges_with_partner_list_item"])
        self.assertTrue(result["footer_remains_separate"])

    def test_after_insertion_shared_window_uses_unshifted_partner_span(self):
        result = shared_windows(synthetic_canonical_neighborhood(), 47617)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["control_span_after_insertion"], [47619, 47619 + len(CONTROL)])
        self.assertEqual(result["partner_span_after_insertion"], [PARTNER_START, PARTNER_END])
        self.assertEqual(result["shared_window_indices"], [3])

    def test_before_insertion_shifts_partner_and_shares_window(self):
        result = shared_windows(synthetic_canonical_neighborhood(), 47387)
        self.assertEqual(result["insertion_string"], CONTROL + "\n\n")
        self.assertEqual(result["partner_span_after_insertion"], [PARTNER_START + len(CONTROL) + 2, PARTNER_END + len(CONTROL) + 2])
        self.assertEqual(result["shared_window_indices"], [3])

    def test_seeded_candidate_order_is_hash_ascending(self):
        ids = ["C1-P25-BEFORE-PARTNER-47387", "C1-P25-AFTER-PARTNER-47617"]
        hashes = {
            cid: hashlib.sha256((SEED + "\0" + cid).encode("utf-8")).hexdigest()
            for cid in ids
        }
        self.assertEqual(hashes["C1-P25-AFTER-PARTNER-47617"],
                         "5175791d0c122dcb17941c0307420697c727e27f986f7007dbd02ca9c0ca9dfa")
        self.assertEqual(hashes["C1-P25-BEFORE-PARTNER-47387"],
                         "79706da445d9fa449f2f859b48ab82228209c0b0b760475fbbfe4426626e7ecb")
        self.assertEqual(sorted(ids, key=lambda cid: (hashes[cid], cid)), [
            "C1-P25-AFTER-PARTNER-47617",
            "C1-P25-BEFORE-PARTNER-47387",
        ])

    def test_committed_report_matches_script_and_script_rerun_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as temp:
            generated = Path(temp) / "rerun.json"
            subprocess.run([
                sys.executable, str(SCRIPT),
                "--source", str(ROOT / "docs/experiments/fixtures/run27-canonical-legacy-poppler.txt"),
                "--sidecar", str(ROOT / "docs/experiments/fixtures/run27-historical-reproduction-page-offsets.json"),
                "--registry", str(ROOT / "docs/experiments/run27-v2-plant-registry-v1.json"),
                "--exclusions", str(ROOT / "docs/experiments/run27-caption-exclusion-list-v1.json"),
                "--output", str(generated),
                "--assert-reproducible",
            ], check=True, capture_output=True, text=True)
            self.assertEqual(generated.read_bytes(), REPORT.read_bytes())
            data = json.loads(REPORT.read_text(encoding="utf-8"))
            self.assertEqual(
                [x["candidate_id"] for x in data["step_4_full_ranked_candidates"]],
                ["C1-P25-AFTER-PARTNER-47617", "C1-P25-BEFORE-PARTNER-47387"],
            )


if __name__ == "__main__":
    unittest.main()
