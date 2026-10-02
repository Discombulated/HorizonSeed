"""V4.2.1 relation-first gate.

This variant distinguishes *semantic incompatibility* from *insufficiently typed
relation*. Multiple proposers may increase candidate confidence, but never
override scope, denominator, modality, time, or decomposition safeguards.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional, Sequence
import re

try:
    from claim_graph import Claim, infer_claim_relation
except ImportError:  # pragma: no cover
    from .claim_graph import Claim, infer_claim_relation

@dataclass(frozen=True)
class RelationGateResult:
    allowed: bool
    relation: str
    reason: str
    rule: str
    confidence_hint: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _norm(x: Any) -> str:
    return re.sub(r"\s+", " ", str(x or "")).strip().casefold()


def _compatible_scope(a: Claim, b: Claim) -> tuple[bool, str]:
    if a.subject and b.subject and _norm(a.subject) != _norm(b.subject):
        return False, "subjects differ"
    if a.temporal_scope and b.temporal_scope and not a.temporal_scope.overlaps(b.temporal_scope):
        return False, "temporal scopes do not overlap"
    if a.scope.geography and b.scope.geography and _norm(a.scope.geography) != _norm(b.scope.geography):
        return False, "geography scopes differ"
    if a.scope.population and b.scope.population and _norm(a.scope.population) != _norm(b.scope.population):
        return False, "population scopes differ"
    # Explicit unit/level scope mismatches remain hard rejects.
    if a.scope.level and b.scope.level and a.scope.level != b.scope.level:
        if {a.scope.level, b.scope.level} & {"per_project", "per_installation", "per_unit"}:
            return False, "unit-level scope differs"
    return True, "scope compatible"


def relation_first_gate(
    claim_a: Claim,
    claim_b: Claim,
    source_text: str = "",
    proposer_count: int = 1,
    proposal_origins: Optional[Sequence[str]] = None,
) -> RelationGateResult:
    ok, scope_reason = _compatible_scope(claim_a, claim_b)
    if not ok:
        return RelationGateResult(False, "unknown", scope_reason, "hard_scope_guard")

    # Cross-predicate relationships are not contradiction candidates.  This
    # includes target-vs-funding, target-vs-requirement, capacity-vs-funding.
    pa = _norm(claim_a.predicate)
    pb = _norm(claim_b.predicate)
    if pa != pb:
        rel = infer_claim_relation(claim_a, claim_b, source_text)
        return RelationGateResult(False, rel, "predicates are not identical", "predicate_compatibility")

    # Different modalities do not create a contradiction merely because values differ.
    if claim_a.modality != claim_b.modality and "unknown" not in (claim_a.modality, claim_b.modality):
        return RelationGateResult(False, "unknown", "claim modalities differ", "modality_guard")

    relation = infer_claim_relation(claim_a, claim_b, source_text)
    if relation == "contradicts":
        return RelationGateResult(True, relation, "typed claims resolve to contradicts", "typed_relation", 1.0)

    # Multi-proposer agreement can recover *relation uncertainty* only when the
    # claims already pass strict semantic compatibility. It never overrides a
    # known non-contradictory relation or any hard semantic guard above.
    origins = {_norm(x) for x in (proposal_origins or ()) if x}
    if relation == "unknown" and proposer_count >= 2 and len(origins) >= 2:
        return RelationGateResult(
            True,
            "candidate_conflict_unresolved",
            "multiple independent proposers agree on a semantically compatible same-predicate pair; downstream verifier must prove contradiction",
            "multi_proposer_uncertainty",
            0.35,
        )
    return RelationGateResult(False, relation, "relation is not contradiction-safe", "relation_first", 0.0)


def proposal_is_eligible(claim_a: Optional[Claim], claim_b: Optional[Claim], source_text: str = "", proposer_count: int = 1, proposal_origins: Optional[Sequence[str]] = None) -> RelationGateResult:
    if claim_a is None or claim_b is None:
        return RelationGateResult(False, "unknown", "both claims are required", "missing_claim")
    return relation_first_gate(claim_a, claim_b, source_text, proposer_count, proposal_origins)
