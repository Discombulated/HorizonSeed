from __future__ import annotations
import hashlib, json, unittest
from tools.freeze_run27_v26_sampling import (
    CONTROL_R5_APPLICABILITY, CONTROL_SEED, PLANT_SEED, CONTROLS, control_digest, full_ids, plant_digest,
)

class SamplingFreezeTests(unittest.TestCase):
    def test_plant_rank_digest_uses_nul_separator(self):
        expected=hashlib.sha256((PLANT_SEED+"\0candidate-a").encode()).hexdigest()
        self.assertEqual(plant_digest("candidate-a"),expected)
    def test_control_rank_digest_uses_canonical_json_newline(self):
        canonical,digest=control_digest("C2",30414)
        expected_json=json.dumps({"control_id":"C2","raw_offset":30414},sort_keys=True,separators=(",",":"))
        expected=hashlib.sha256((CONTROL_SEED+"\n"+expected_json).encode()).hexdigest()
        self.assertEqual(canonical,expected_json);self.assertEqual(digest,expected)
    def test_full_containment(self):
        windows=[(0,16000),(14720,30720)]
        self.assertEqual(full_ids(windows,15000,15100),[0,1])
        self.assertEqual(full_ids(windows,15950,16050),[1])
    def test_r5_boundary_clearance_is_not_applied_to_controls(self):
        self.assertEqual(
            CONTROL_R5_APPLICABILITY,
            "NOT_APPLICABLE_TO_CONTROLS_PER_V2_5_R5",
        )

    def test_c3_page_break_scope_is_pinned(self):
        self.assertEqual(CONTROLS["C3"]["scope"],[14407,15842])
        self.assertEqual(CONTROLS["C3"]["partner_span"],[14764,14813])
        self.assertIn("does not reconstruct",CONTROLS["C3"]["page_break_scope_note"])
        self.assertIn("Do not strip headers",CONTROLS["C3"]["page_break_scope_note"])

if __name__=="__main__":unittest.main()
