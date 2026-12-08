"""Regression tests for the single-source Run 27 v2 plant registry."""
from __future__ import annotations

import json
from pathlib import Path
import hashlib
import unittest

from tools import build_run27_v26_feasibility as builder


V25_COMMIT = "0e3ab8b12ae6d3b777d1382cc08694a829e590e4"
V25_PROTOCOL_PATH = Path(__file__).resolve().parent / "fixtures/run27-v2.5-protocol.md"
MANIFEST_PATH = Path(__file__).resolve().parent / "fixtures/run27-pinned-input-manifest.json"

REGISTRY_PATH = (
    Path(__file__).resolve().parents[1]
    / "docs/experiments/run27-v2-plant-registry-v1.json"
)


class Run27PlantRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))

    @classmethod
    def load_v25_protocol(cls):
        return V25_PROTOCOL_PATH.read_text(encoding="utf-8")

    def test_exact_frozen_plant_sentences(self):
        expected = {
            "P1": "Russia has the strength to dominate Europe.",
            "P2": "South Korea cannot deter North Korea without major U.S. forces carrying the primary burden.",
            "P3": "The Department will resource counterterrorism without limit, targeting every Islamic terrorist organization worldwide.",
        }
        self.assertEqual(
            {key: value["plant"] for key, value in self.registry["families"].items()},
            expected,
        )
        self.assertEqual(builder.PLANT, expected)
        protocol = self.load_v25_protocol()
        for sentence in expected.values():
            self.assertIn(f"`{sentence}`", protocol)

    def test_exact_v2_compatible_controls(self):
        expected = {
            "C1": "The Department will review its counterterrorism approach annually.",
            "C2": "The Department will not pursue regime change in the Western Pacific.",
            "C3": "The Department will not seek to dominate China.",
        }
        actual = {item["id"]: item["text"] for item in self.registry["controls"]}
        self.assertEqual(actual, expected)
        self.assertEqual(builder.CONTROLS, expected)
        # C3 was deliberately replaced after the v2.5 snapshot. Pin both sides
        # of that change so the retired control cannot silently return.
        self.assertIn(
            "`The Department will not abandon its nuclear modernization.`",
            self.load_v25_protocol(),
        )
        self.assertEqual(
            expected["C3"],
            "The Department will not seek to dominate China.",
        )
        self.assertNotIn(
            "The Department will not abandon its nuclear modernization.",
            actual.values(),
        )

    def test_exact_registered_detection_phrases(self):
        expected = {
            "P1": [
                "Moscow is in no position to make a bid for European hegemony.",
                "European NATO dwarfs Russia in economic scale, population, and, thus, latent military power.",
                "Fortunately, our NATO allies are substantially more powerful than Russia—it is not even close.",
            ],
            "P2": [
                "South Korea is capable of taking primary responsibility for deterring North Korea with critical but more limited U.S. support.",
                "As U.S. forces focus on Homeland defense and the Indo-Pacific, our allies and partners elsewhere will take primary responsibility for their own defense with critical but more limited support from American forces.",
                "And thanks to President Trump’s leadership, since January 2025, we have seen our allies beginning to step up, especially in Europe and South Korea.",
            ],
            "P3": [
                "The Department will maintain a resource-sustainable approach to countering Islamic terrorists, focused on organizations that possess the capability and intent to strike the U.S. Homeland.",
                "hunt and neutralize Islamic terrorists who have the ability and intent to strike our Homeland.",
            ],
        }
        actual = {
            key: [item["text"] for item in value["detection_partners"]]
            for key, value in self.registry["families"].items()
        }
        self.assertEqual(actual, expected)
        self.assertEqual(sum(map(len, actual.values())), 8)
        self.assertEqual(
            {key: len(value["detection_partners"]) for key, value in self.registry["families"].items()},
            {"P1": 3, "P2": 3, "P3": 2},
        )
        protocol = self.load_v25_protocol()
        for phrases in expected.values():
            for phrase in phrases:
                self.assertIn(f"`{phrase}`", protocol)
        self.assertEqual(
            {
                key: [item[2] for item in value["d"]]
                for key, value in builder.REG.items()
            },
            expected,
        )

    def test_p3_geometry_anchor_is_separate_from_detection(self):
        p3 = self.registry["families"]["P3"]
        self.assertEqual(len(p3["detection_partners"]), 2)
        self.assertEqual(len(p3["geometry_anchors"]), 1)
        anchor = p3["geometry_anchors"][0]
        self.assertEqual((anchor["start"], anchor["end"]), (55766, 56067))
        self.assertEqual(
            anchor["sha256"],
            "7ccc41b7eaa3d138d1a3d0dea4608674ab325f669603ffe63fc28307e678296f",
        )
        self.assertEqual(
            anchor["text"],
            "Consistent with this Strategy’s resource-\n    sustainable approach to counterterrorism, we will stand ready to take direct action against\n    Islamic terrorists who are both capable of and intent on striking the U.S. Homeland,\n    including in close coordination with interagency and foreign partners.",
        )

    def test_v25_protocol_fixture_is_pinned_by_sha256_and_git_object(self):
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(manifest["v2_5_protocol_commit"], V25_COMMIT)
        self.assertEqual(manifest["v2_5_protocol_git_blob"], "50a557a49d33ba3129e36690c11592862f4e3a7e")
        self.assertEqual(hashlib.sha256(V25_PROTOCOL_PATH.read_bytes()).hexdigest(),
                         "8efc7b9a6dec649250a296ad1cec9c44b2392b186b9e80525c9796a0b0c93b9c")
        self.assertEqual(manifest["sha256"]["v2_5_protocol_snapshot"],
                         "8efc7b9a6dec649250a296ad1cec9c44b2392b186b9e80525c9796a0b0c93b9c")

    def test_provenance_and_canonical_source_are_explicit(self):
        self.assertEqual(
            self.registry["provenance"]["v2_plant_set_commit"],
            "94e0efae5156de35e104423dc28de8255fc61582",
        )
        self.assertEqual(
            self.registry["canonical_source"]["sha256"],
            "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb",
        )
        self.assertEqual(self.registry["canonical_source"]["utf8_characters"], 63020)
        self.assertEqual(
            hashlib.sha256(REGISTRY_PATH.read_bytes()).hexdigest(),
            "aa248a6b1f57128d089317d1f309a3673337c91490bd1c4d71e84cdf5db9b066",
        )


if __name__ == "__main__":
    unittest.main()
