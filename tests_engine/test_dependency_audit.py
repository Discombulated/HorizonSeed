import unittest
from horizonseed_engine.dependency_audit import Evidence, Node, Edge, audit_dependency_paths

URL = "https://example.gov/policy.pdf"
def ev(page="10", quote="source text"):
    return Evidence("doc-1", URL, page, "section", quote)

class DependencyAuditTests(unittest.TestCase):
    def setUp(self):
        self.nodes = [
            Node("goal", "sustain operations", "outcome", ev()),
            Node("support", "operational support", "capability", ev("11")),
            Node("industry", "industrial production capacity", "capacity", ev("12")),
            Node("constraint", "overburdened industry", "constraint", ev("13")),
            Node("mitigation", "industrial scaling measures", "instrument", ev("14")),
        ]
        self.edges = [
            Edge("goal", "support", "REQUIRES", ev("11")),
            Edge("support", "industry", "DEPENDS_ON", ev("12")),
            Edge("industry", "constraint", "CONSTRAINED_BY", ev("13")),
            Edge("industry", "mitigation", "MITIGATED_BY", ev("14")),
        ]

    def test_finds_multihop_constraint_and_mitigation(self):
        result = audit_dependency_paths(self.nodes, self.edges, start="goal")
        self.assertTrue(any(p["node_ids"] == ["goal", "support", "industry", "constraint"] for p in result["constraint_paths"]))
        self.assertTrue(any(p["node_ids"] == ["goal", "support", "industry", "mitigation"] for p in result["mitigation_paths"]))
        self.assertEqual(result["verdict"], "INVESTIGATION_LEAD_ONLY")

    def test_no_causal_claim_from_path(self):
        result = audit_dependency_paths(self.nodes, self.edges, start="goal")
        self.assertIn("A graph path is not proof of causation or incompatibility.", result["limitations"])

    def test_unknown_nodes_rejected(self):
        with self.assertRaises(ValueError):
            audit_dependency_paths(self.nodes, [Edge("goal", "missing", "REQUIRES", ev())], start="goal")

    def test_unknown_relation_rejected(self):
        with self.assertRaises(ValueError):
            audit_dependency_paths(self.nodes, [Edge("goal", "support", "RELATED_TO", ev())], start="goal")

    def test_cycles_do_not_loop(self):
        edges = self.edges + [Edge("constraint", "goal", "REQUIRES", ev("15"))]
        result = audit_dependency_paths(self.nodes, edges, start="goal", max_hops=8)
        self.assertTrue(all(len(p["node_ids"]) == len(set(p["node_ids"])) for p in result["paths"]))

if __name__ == "__main__":
    unittest.main()
