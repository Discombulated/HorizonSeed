"""HorizonSeed engine: commitments vs machinery, evidence first.

Two extraction paths: the offline demo (deterministic sentence selector,
acceptance by construction, not a model result) and saved pilot records
(records.analyse_from_records; the pilot rev1 HAS run -- M0 93.94%,
G3 6.06% FAIL >5%, G4 1.04%, G5 98.33% 59/60, cap 120/200 after rev1, cumulative 198/200, records not
local). Pairing is heuristic in both. See ENGINE_README.md limitations
before citing anything.
"""
__version__ = "0.1.0"  # demo; not a validated release

from .pipeline import analyse, analyse_documents
from .records import analyse_from_records, classify_unsupported
from .validator import validate_occurrence, g4_union
from .feasibility import production_ceiling
from .evidence_bridge import run_bridge, BRIDGE_VERSION
from .formal import FORMAL_VERSION, SourceRegistry, smt_solve
from .discovery import run_discovery, verify_proof_object, DISCOVERY_VERSION
from .analyst_queue import build_analyst_queue, QUEUE_VERSION
from .dependency_audit import (
    Evidence as DependencyEvidence,
    Node as DependencyNode,
    Edge as DependencyEdge,
    audit_dependency_paths,
)

__all__ = ["analyse", "analyse_documents", "analyse_from_records",
           "classify_unsupported", "validate_occurrence",
           "g4_union", "production_ceiling", "run_bridge",
           "BRIDGE_VERSION", "FORMAL_VERSION", "SourceRegistry", "smt_solve",
           "run_discovery", "verify_proof_object", "DISCOVERY_VERSION",
           "build_analyst_queue", "QUEUE_VERSION",
           "DependencyEvidence", "DependencyNode", "DependencyEdge",
           "audit_dependency_paths", "__version__"]

from .fidelity_gate import assess_document as assess_fidelity_gate, gate_findings
from .proof_eligibility import ELIGIBILITY_VERSION
