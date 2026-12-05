"""V4.2 relation-first verification for proposer-born contradiction candidates.

This module is intentionally small and deterministic. A candidate proposer is
allowed to be noisy, but a contradiction-oriented proposal is only promotable
when its typed claims resolve to the explicit ``contradicts`` relation.

It never assigns a finding class, score, or judge result. It only answers:
'May this proposal enter the contradiction verification funnel?'
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional
import re

try:
    from claim_graph import Claim, infer_claim_relation
except ImportError:  # pragma: no cover - supports package-style imports
    from .claim_graph import Claim, infer_claim_relation


CONTRADICTION_ALLOWED = "contradicts"


@dataclass(frozen=True)
class RelationGateResult:
    allowed: bool
    relation: str
    reason: str
    rule: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().casefold()


def _numeric_values(text: str) -> list[float]:
    values: list[float] = []
    for m in re.finditer(
        r"(?:[£$€]|\bUSD\s*)?\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(million|billion|m|bn|k|thousand|percent|%)?",
        str(text or ""),
        re.I,
    ):
        try:
            value = float(m.group(1).replace(",", ""))
        except ValueError:
            continue
        suffix = (m.group(2) or "").casefold()
        if suffix in {"billion", "bn"}:
            value *= 1e9
        elif suffix in {"million", "m"}:
            value *= 1e6
        elif suffix in {"thousand", "k"}:
            value *= 1e3
        values.append(value)
    return values


def _is_decomposition_support(a: Claim, b: Claim, source_text: str) -> bool:
    """Recognize explicit whole/component accounting so it cannot become conflict."""
    text = _norm(source_text)
    if not text:
        text = f"{a.source_quote} {b.source_quote}".casefold()

    # If the text explicitly uses accounting language, treat it as support unless
    # there is a same-predicate contradiction already proved by the graph.
    accounting = any(tok in text for tok in (
        "total includes", "comprises", "comprising", "consists of", "made up of",
        "broken down into", "of which", "including", "combined with",
    ))
    if not accounting:
        return False

    vals = _numeric_values(text)
    if len(vals) < 3:
        return False

    # For a simple two-component decomposition, see whether a largest value is
    # approximately the sum of two smaller values. This is only a rejection
    # safeguard; it never declares a contradiction.
    largest = max(vals)
    rest = sorted(vals, reverse=True)[1:8]
    for i, x in enumerate(rest):
        for y in rest[i + 1:]:
            if max(abs(x), abs(y), 1.0) == 0:
                continue
            if abs((x + y) - largest) / max(abs(largest), 1.0) <= 0.02:
                return True
    return False


def relation_first_gate(
    claim_a: Claim,
    claim_b: Claim,
    source_text: str = "",
) -> RelationGateResult:
    """Return whether a typed proposal is eligible for contradiction verification."""
    # Numbered policy headings are labels, not quantitative propositions.
    # Comparing "Line of Effort 1" with "Line of Effort 4" is a category error.
    heading_a = _norm(claim_a.source_quote)
    heading_b = _norm(claim_b.source_quote)
    ordinal_heading = re.compile(r"^(?:line of effort|pillar|strategic objective|objective)\s+\d+\s*[:.-]")
    if ordinal_heading.search(heading_a) and ordinal_heading.search(heading_b):
        return RelationGateResult(False, "unknown",
            "numbered section labels are not comparable quantities", "ordinal_heading_labels")

    # Scope incompatibility is a hard precondition failure. The underlying
    # claim_graph intentionally keeps this conservative because some callers
    # may need to reason about scope separately; this proposal gate is stricter.
    if claim_a.scope.geography and claim_b.scope.geography:
        if _norm(claim_a.scope.geography) != _norm(claim_b.scope.geography):
            return RelationGateResult(False, "unknown", "geography scopes differ", "scope_mismatch")
    if claim_a.scope.population and claim_b.scope.population:
        if _norm(claim_a.scope.population) != _norm(claim_b.scope.population):
            return RelationGateResult(False, "measures", "population scopes differ", "scope_mismatch")

    # Explicit whole/component accounting outranks a same-predicate numeric
    # conflict. The pair may be mathematically different because one value is
    # the total and the other is a component of that total.
    if _is_decomposition_support(claim_a, claim_b, source_text):
        return RelationGateResult(False, "supports", "explicit whole/component accounting detected", "decomposition_support")

    relation = infer_claim_relation(claim_a, claim_b, source_text)

    if relation == CONTRADICTION_ALLOWED:
        return RelationGateResult(True, relation, "typed claims explicitly resolve to contradicts", "typed_relation")

    reasons = {
        "funds": "claims describe a funding relationship, not logical incompatibility",
        "depends_on": "claims describe a dependency/precondition, not logical incompatibility",
        "enables": "claims describe an enabling relationship, not logical incompatibility",
        "supports": "claims are mutually supportive/non-conflicting",
        "measures": "claims describe different metrics rather than conflicting propositions",
        "supersedes": "claims require temporal supersession handling rather than direct contradiction",
        "unknown": "typed relation is not proven contradictory",
    }
    return RelationGateResult(False, relation, reasons.get(relation, "relation is not contradiction-safe"), "relation_first")


def proposal_is_contradiction_eligible(
    claim_a: Optional[Claim],
    claim_b: Optional[Claim],
    source_text: str = "",
) -> RelationGateResult:
    if claim_a is None or claim_b is None:
        return RelationGateResult(False, "unknown", "both typed claims are required", "missing_claim")
    return relation_first_gate(claim_a, claim_b, source_text)