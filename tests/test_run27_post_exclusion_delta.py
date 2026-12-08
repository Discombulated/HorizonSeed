"""Regression checks for the pinned Run 27 pre-exclusion comparison baseline."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = json.loads((ROOT / "docs/experiments/fixtures/run27-v26-provisional-baseline.json").read_text(encoding="utf-8"))


class Run27PostExclusionBaselineTests(unittest.TestCase):
    def test_baseline_is_pinned_to_the_3252_record_provisional_run(self):
        self.assertEqual(BASELINE["schema_version"], "run27-v26-provisional-baseline-v1")
        self.assertEqual(BASELINE["status"], "CAPTION_EXCLUSIONS_PENDING")
        self.assertEqual(BASELINE["candidate_record_count"], 3252)
        self.assertEqual(BASELINE["candidate_boundary_count"], 271)
        self.assertEqual(BASELINE["source_run_id"], 48160408383)
        self.assertEqual(BASELINE["source_commit"], "1adc2fc38400d248c882ddcaa4a6c8c0629e6467")
        self.assertEqual(BASELINE["provisional_inventory_sha256"],
                         "50504a22c627a9a48eeab9c6ad71982ab7a6b10e2e81f8b72cfa55f197662817")

    def test_all_twelve_cells_have_complete_rejection_accounting(self):
        self.assertEqual(len(BASELINE["cells"]), 12)
        for cell_id, cell in BASELINE["cells"].items():
            self.assertEqual(cell["considered"], 435, cell_id)
            self.assertEqual(sum(cell["rejected_by_rule"].values()), 435, cell_id)
            self.assertEqual(
                cell["raw_geometry_pass"],
                cell["provisional_geometry_pass"] + cell["rejected_by_rule"]["far_distance_chunk_separation_or_boundary_margin_failed"]
                if cell_id.endswith("/far") else cell["raw_geometry_pass"],
            )

    def test_preregistered_p3_zero_cells_are_pinned(self):
        self.assertEqual(BASELINE["cells"]["P3/same_paragraph"]["raw_geometry_pass"], 0)
        self.assertEqual(BASELINE["cells"]["P3/far"]["raw_geometry_pass"], 0)


if __name__ == "__main__":
    unittest.main()
