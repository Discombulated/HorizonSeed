import unittest
from enumerate_run27_c1_option1_boundaries import (
    CONTROL, CANDIDATES, candidate_id, rule_r1, rule_r2, rule_r3, rule_r5, shared_windows,
)

class C1Option1RuleTests(unittest.TestCase):
    def test_r2_outcomes_for_eight_prior_boundaries_and_after(self):
        expected = {45455:False,45589:False,46115:False,46685:False,47134:False,
                    47387:True,47621:False,47860:False,47617:True}
        for offset, passed in expected.items():
            with self.subTest(offset=offset):
                self.assertEqual(rule_r2(offset)["status"]=="PASS",passed)
                self.assertEqual(candidate_id(offset) is not None,passed)

    def test_candidate_set_is_exactly_before_and_after(self):
        self.assertEqual(set(CANDIDATES),{47387,47617})
        self.assertEqual(candidate_id(47387),"C1-P25-BEFORE-PARTNER-47387")
        self.assertEqual(candidate_id(47617),"C1-P25-AFTER-PARTNER-47617")

    def test_seeded_hashes_are_recorded_for_both_candidates(self):
        import hashlib
        seed = "hs-run27-v26-placement-selection-v1-20261208"
        expected = {
            "C1-P25-BEFORE-PARTNER-47387": "79706da445d9fa449f2f859b48ab82228209c0b0b760475fbbfe4426626e7ecb",
            "C1-P25-AFTER-PARTNER-47617": "5175791d0c122dcb17941c0307420697c727e27f986f7007dbd02ca9c0ca9dfa",
        }
        for cid, digest in expected.items():
            self.assertEqual(hashlib.sha256((seed + "\\0" + cid).encode()).hexdigest(), digest)

    def test_r1_both_candidates_clear_callout_margin(self):
        for offset in (47387,47617):
            with self.subTest(offset=offset):
                self.assertEqual(rule_r1(offset,len(CONTROL)+2,(45294,46411))["status"],"PASS")

    def test_r3_before_is_standalone_after_merges_into_list_item_not_footer(self):
        start,end=47387,47617
        bullet="► "+("x"*(end-start-2))
        source=("p"*47385)+"\n\n"+bullet+"\n\n\n\n17 UNCLASSIFIED"
        before,after=rule_r3(source,start),rule_r3(source,end)
        self.assertEqual(before["status"],"PASS")
        self.assertTrue(before["control_is_standalone_paragraph"])
        self.assertEqual(after["status"],"FAIL")
        self.assertTrue(after["control_merges_with_partner_list_item"])
        self.assertTrue(after["footer_remains_separate"])
        self.assertTrue(after["raw_text_following_insertion"].strip().startswith("17"))

    def test_r4_shared_window_for_both_candidate_offsets(self):
        source="x"*63020
        for offset in (47387,47617):
            with self.subTest(offset=offset):
                result=shared_windows(source,offset)
                self.assertEqual(result["status"],"PASS")
                self.assertEqual(result["shared_window_indices"],[3])

    def test_r5_is_not_applicable_to_controls(self):
        self.assertEqual(rule_r5()["status"],"NOT_APPLICABLE")

if __name__=="__main__":
    unittest.main()
