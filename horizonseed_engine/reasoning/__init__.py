"""Structural policy graph + reasoning kernel (Progress 30-31).

Isolated subpackage: not imported by ``horizonseed_engine/__init__``,
not wired into the extraction/pairing pipeline, no model calls, no
document reading. Deterministic exact reasoning over structure the
caller supplies, with UNKNOWN as a first-class verdict and assumptions
recorded on every finding. See
docs/engineering/PROGRESS_30_31_STRUCTURAL_POLICY_GRAPH_REASONING_KERNEL.md.
"""
from .types import Finding, ReasoningLimitError, Verdict
from .graph import (Edge, EdgeKind, EvidenceRef, Modality, Node, NodeKind,
                    PolicyGraph, Scope, conflict_findings, structural_gaps)
from .kernel import KernelReport, ReasoningKernel

__all__ = [
    "Finding", "ReasoningLimitError", "Verdict",
    "Edge", "EdgeKind", "EvidenceRef", "Modality", "Node", "NodeKind",
    "PolicyGraph", "Scope", "conflict_findings", "structural_gaps",
    "KernelReport", "ReasoningKernel",
]
