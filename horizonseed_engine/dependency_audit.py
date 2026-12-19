"""Evidence-grounded dependency-chain audit.

This module does not infer edges from text. Callers must supply typed,
source-backed nodes and edges. It reports paths and explicit constraints
as investigation leads; it never labels a path a contradiction or proves
real-world infeasibility.
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import asdict, dataclass
from typing import Iterable

ALLOWED_RELATIONS = {
    "REQUIRES", "ENABLES", "DEPENDS_ON", "CONSTRAINED_BY", "MITIGATED_BY"
}


@dataclass(frozen=True)
class Evidence:
    doc_id: str
    source_url: str
    page: str
    section: str
    quote: str

    def validate(self) -> None:
        if not all((self.doc_id, self.source_url, self.page, self.section, self.quote)):
            raise ValueError("every evidence record needs doc, URL, page, section and quote")


@dataclass(frozen=True)
class Node:
    id: str
    label: str
    kind: str
    evidence: Evidence
    epistemic_status: str = "SOURCE_EXPLICIT"

    def validate(self) -> None:
        if not self.id or not self.label or not self.kind:
            raise ValueError("node id, label and kind are required")
        self.evidence.validate()
        if self.epistemic_status not in {"SOURCE_EXPLICIT", "ANALYST_INTERPRETATION"}:
            raise ValueError("unsupported epistemic_status")


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    relation: str
    evidence: Evidence
    epistemic_status: str = "SOURCE_EXPLICIT"

    def validate(self) -> None:
        if self.relation not in ALLOWED_RELATIONS:
            raise ValueError(f"unsupported relation: {self.relation}")
        self.evidence.validate()
        if self.epistemic_status not in {"SOURCE_EXPLICIT", "ANALYST_INTERPRETATION"}:
            raise ValueError("unsupported epistemic_status")


def audit_dependency_paths(
    nodes: Iterable[Node],
    edges: Iterable[Edge],
    *,
    start: str,
    max_hops: int = 5,
    max_paths: int = 100,
) -> dict:
    """Return bounded simple paths from a target to its prerequisites.

    Paths are directional as supplied. CONSTRAINED_BY and MITIGATED_BY
    edges are retained as typed annotations. Missing paths are not proof
    that a dependency does not exist.
    """
    if isinstance(max_hops, bool) or not isinstance(max_hops, int) or not 1 <= max_hops <= 12:
        raise ValueError("max_hops must be an integer in [1, 12]")
    if isinstance(max_paths, bool) or not isinstance(max_paths, int) or not 1 <= max_paths <= 1000:
        raise ValueError("max_paths must be an integer in [1, 1000]")

    node_map = {}
    for node in nodes:
        node.validate()
        if node.id in node_map:
            raise ValueError(f"duplicate node id: {node.id}")
        node_map[node.id] = node
    if start not in node_map:
        raise ValueError(f"unknown start node: {start}")

    adj = defaultdict(list)
    for edge in edges:
        edge.validate()
        if edge.source not in node_map or edge.target not in node_map:
            raise ValueError("edge references an unknown node")
        adj[edge.source].append(edge)
    for source in adj:
        adj[source].sort(key=lambda e: (e.relation, e.target, e.evidence.page))

    paths = []
    queue = deque([(start, (start,), ())])
    truncated = False
    while queue:
        current, visited, trail = queue.popleft()
        if len(trail) >= max_hops:
            continue
        for edge in adj.get(current, ()):
            if edge.target in visited:
                continue
            new_trail = trail + (edge,)
            paths.append({
                "node_ids": list(visited + (edge.target,)),
                "labels": [node_map[n].label for n in visited + (edge.target,)],
                "relations": [e.relation for e in new_trail],
                "evidence": [asdict(e.evidence) for e in new_trail],
                "epistemic_status": [e.epistemic_status for e in new_trail],
                "hops": len(new_trail),
            })
            if len(paths) >= max_paths:
                truncated = bool(queue) or len(adj.get(current, ())) > 1
                break
            queue.append((edge.target, visited + (edge.target,), new_trail))
        if len(paths) >= max_paths:
            break

    return {
        "schema": "hs.dependency_audit/1.0",
        "start": start,
        "paths": paths,
        "constraint_paths": [p for p in paths if "CONSTRAINED_BY" in p["relations"]],
        "mitigation_paths": [p for p in paths if "MITIGATED_BY" in p["relations"]],
        "coverage": {
            "max_hops": max_hops, "max_paths": max_paths,
            "truncated": truncated,
            "edge_count": sum(len(v) for v in adj.values()),
            "node_count": len(node_map),
        },
        "verdict": "INVESTIGATION_LEAD_ONLY",
        "limitations": [
            "No natural-language extraction is performed by this module.",
            "A graph path is not proof of causation or incompatibility.",
            "Missing edges do not prove that dependencies are absent.",
            "Source authenticity and extraction fidelity must be checked upstream.",
        ],
    }
