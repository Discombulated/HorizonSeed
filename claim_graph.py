"""Canonical claim/evidence model for HorizonSeed.

This module deliberately contains no Streamlit or LLM calls.  LLMs may propose
claims, but contradiction verification should operate on these typed objects.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Optional, Tuple
import hashlib
import re


ClaimRelation = Literal["contradicts", "supports", "depends_on", "funds", "enables", "supersedes", "measures", "unknown"]

Modality = Literal["asserted", "committed", "planned", "projected", "estimated", "conditional", "hypothetical", "historical", "unknown"]


@dataclass(frozen=True)
class Scope:
    geography: Optional[str] = None
    population: Optional[str] = None
    programme: Optional[str] = None
    level: Optional[str] = None  # programme/project/unit/sector/national/etc.


@dataclass(frozen=True)
class TemporalScope:
    start_year: Optional[int] = None
    end_year: Optional[int] = None
    as_of_year: Optional[int] = None

    def overlaps(self, other: "TemporalScope") -> bool:
        a0 = self.start_year or self.as_of_year
        a1 = self.end_year or self.as_of_year
        b0 = other.start_year or other.as_of_year
        b1 = other.end_year or other.as_of_year
        if None in (a0, a1, b0, b1):
            return True
        return max(a0, b0) <= min(a1, b1)


@dataclass(frozen=True)
class Claim:
    id: str
    subject: str
    predicate: str
    value: Any
    unit: Optional[str]
    scope: Scope = field(default_factory=Scope)
    temporal_scope: TemporalScope = field(default_factory=TemporalScope)
    modality: Modality = "unknown"
    source_document_id: str = ""
    source_start: int = -1
    source_end: int = -1
    source_quote: str = ""
    extraction_method: str = "unknown"
    extraction_confidence: float = 0.0

    @property
    def canonical_key(self) -> tuple:
        return (
            self.subject.casefold().strip(),
            self.predicate.casefold().strip(),
            self.unit.casefold().strip() if self.unit else None,
            self.scope.level,
        )


@dataclass(frozen=True)
class ContradictionCandidate:
    claim_a: Claim
    claim_b: Claim
    relation: str
    reason: str
    evidence_independent: bool = False


def stable_claim_id(subject: str, predicate: str, value: Any, source_start: int) -> str:
    raw = f"{subject}|{predicate}|{value}|{source_start}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:20]


def claims_are_scope_compatible(a: Claim, b: Claim) -> bool:
    if a.subject.casefold().strip() != b.subject.casefold().strip():
        return False
    if not a.temporal_scope.overlaps(b.temporal_scope):
        return False
    # Explicit per-unit claims are not automatically comparable to programme totals.
    if a.scope.level and b.scope.level and a.scope.level != b.scope.level:
        if {a.scope.level, b.scope.level} & {"per_project", "per_installation", "per_unit"}:
            return False
    return True


def _monotonic_trajectory(a: Claim, b: Claim) -> bool:
    """Later, stronger percentage targets are a trajectory, not a contradiction."""
    if a.unit != "percent" or b.unit != "percent":
        return False
    ya = a.temporal_scope.as_of_year or a.temporal_scope.end_year
    yb = b.temporal_scope.as_of_year or b.temporal_scope.end_year
    if ya is None or yb is None or ya == yb:
        return False
    return yb > ya and float(b.value) >= float(a.value)



def infer_claim_relation(a: Claim, b: Claim, source_text: str = "") -> ClaimRelation:
    """Infer the semantic relationship between two typed claims conservatively.

    Predicate mismatch is a relationship signal, not a contradiction signal:
    targets, funding, requirements, capacity, and counts can be related without
    being logically incompatible.
    """
    sa, sb = a.subject.casefold().strip(), b.subject.casefold().strip()
    pa, pb = a.predicate.casefold().strip(), b.predicate.casefold().strip()
    if sa and sb and sa != sb:
        # Do not infer contradiction from merely different subjects.
        return "unknown"
    if {pa, pb} <= {"target", "requirement"} and pa != pb:
        return "depends_on"
    if {pa, pb} == {"target", "funding"}:
        return "funds"
    if {pa, pb} == {"capacity", "funding"}:
        return "funds"
    if {pa, pb} <= {"count", "value"} and pa != pb:
        return "measures"
    if pa == pb and a.unit == b.unit and claims_are_scope_compatible(a, b):
        if numeric_claims_conflict(a, b):
            return "contradicts"
        return "supports"
    return "unknown"

def numeric_claims_conflict(a: Claim, b: Claim, relative_tolerance: float = 0.04) -> bool:
    if not claims_are_scope_compatible(a, b):
        return False
    if a.predicate != b.predicate:
        return False
    if not isinstance(a.value, (int, float)) or not isinstance(b.value, (int, float)):
        return False
    if a.unit != b.unit:
        return False
    if _monotonic_trajectory(a, b) or _monotonic_trajectory(b, a):
        return False
    if a.modality != b.modality and "unknown" not in (a.modality, b.modality):
        return False
    scale = max(abs(float(a.value)), abs(float(b.value)), 1e-12)
    return abs(float(a.value) - float(b.value)) / scale > relative_tolerance
