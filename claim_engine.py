"""Deterministic claim graph builder and contradiction gate for HorizonSeed.

LLMs can propose candidate cards. This module is deliberately LLM-free: it
turns document-local numeric claims into typed claims, applies scope/time
compatibility rules, and emits only auditable contradiction candidates.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple
import re

from claim_graph import Claim, ContradictionCandidate, Scope, TemporalScope, stable_claim_id, numeric_claims_conflict, infer_claim_relation


_ROLE_TO_PREDICATE = {
    "funding_cap": "funding",
    "allocation": "funding",
    "budget": "funding",
    "target": "target",
    "ambition": "target",
    "requirement": "requirement",
    "capacity": "capacity",
    "count": "count",
    "generic": "value",
}

_LEVEL_PATTERNS = (
    ("per_project", re.compile(r"\bper\s+(?:project|programme)\b|\bfor each project\b", re.I)),
    ("per_installation", re.compile(r"\bper\s+installation\b|\bfor each installation\b", re.I)),
    ("per_unit", re.compile(r"\bper\s+unit\b|\bfor each unit\b", re.I)),
    ("programme", re.compile(r"\b(?:programme|program|fund|scheme|initiative)\b", re.I)),
)

_YEAR_RANGE_RE = re.compile(r"\b(?:between|from)\s+(19\d{2}|20\d{2})\s+(?:and|to)\s+(19\d{2}|20\d{2})\b", re.I)
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")


@dataclass(frozen=True)
class ClaimBuildResult:
    claims: List[Claim] = field(default_factory=list)
    candidates: List[ContradictionCandidate] = field(default_factory=list)
    rejected: List[Dict[str, Any]] = field(default_factory=list)


def _scope_level(text: str, start: int, end: int) -> Optional[str]:
    # Scope markers must be local to the claim. A programme sentence can mention
    # a per-project award later in the same paragraph; using a 180-char window
    # would incorrectly stamp the programme total as per-project.
    before = text[max(0, start - 70):start]
    after = text[end:min(len(text), end + 55)]
    # Downstream qualifiers such as "per project" apply to the immediately
    # preceding amount, not every amount in the sentence.
    if re.search(r"\bper\s+(?:project|programme)\b|\bfor each project\b", after, re.I):
        return "per_project"
    if re.search(r"\bper\s+installation\b|\bfor each installation\b", after, re.I):
        return "per_installation"
    if re.search(r"\bper\s+unit\b|\bfor each unit\b", after, re.I):
        return "per_unit"
    # Otherwise only use local programme language before the number.
    if re.search(r"\b(?:programme|program|fund|scheme|initiative)\b", before, re.I):
        return "programme"
    return None


def _temporal_scope(text: str, start: int, end: int) -> TemporalScope:
    window = text[max(0, start - 220): min(len(text), end + 220)]
    m = _YEAR_RANGE_RE.search(window)
    if m:
        return TemporalScope(start_year=int(m.group(1)), end_year=int(m.group(2)))
    years = [int(y) for y in _YEAR_RE.findall(window)]
    if years:
        return TemporalScope(as_of_year=years[-1])
    return TemporalScope()


def _modality(text: str, start: int, end: int) -> str:
    window = text[max(0, start - 180): min(len(text), end + 180)].lower()
    if any(x in window for x in ("if ", "provided that", "subject to", "conditional")):
        return "conditional"
    if any(x in window for x in ("will ", "shall ", "must ")):
        return "committed"
    if any(x in window for x in ("plan to", "plans to", "proposes to", "proposed")):
        return "planned"
    if any(x in window for x in ("expected", "projected", "forecast")):
        return "projected"
    if any(x in window for x in ("estimated", "estimate")):
        return "estimated"
    return "asserted"


def build_numeric_claims(doc_text: str, numeric_hits: Iterable[Dict[str, Any]], source_document_id: str = "") -> List[Claim]:
    claims: List[Claim] = []
    for hit in numeric_hits:
        subject = str(hit.get("entity") or "").strip()
        if not subject:
            continue
        predicate = _ROLE_TO_PREDICATE.get(str(hit.get("role") or "generic"), str(hit.get("role") or "value"))
        start = int(hit.get("start", hit.get("pos", -1)))
        end = int(hit.get("end", start))
        value = hit.get("value")
        unit = hit.get("dimension") or None
        level = _scope_level(doc_text, start, end)
        scope = Scope(level=level)
        temporal = _temporal_scope(doc_text, start, end)
        # Prefer an explicit year attached by the upstream deterministic hit.
        # This avoids a broad local-text window assigning the later year to both claims.
        if hit.get("year"):
            try:
                temporal = TemporalScope(as_of_year=int(hit.get("year")))
            except (TypeError, ValueError):
                pass
        modality = _modality(doc_text, start, end)
        cid = stable_claim_id(subject, predicate, value, start)
        quote = doc_text[max(0, start - 180): min(len(doc_text), end + 180)].strip()
        claims.append(Claim(
            id=cid,
            subject=subject,
            predicate=predicate,
            value=value,
            unit=unit,
            scope=scope,
            temporal_scope=temporal,
            modality=modality,
            source_document_id=source_document_id,
            source_start=start,
            source_end=end,
            source_quote=quote,
            extraction_method="deterministic_numeric",
            extraction_confidence=float(hit.get("entity_confidence", 0.0)),
        ))
    return claims


def _same_explicit_year_range_context(a: Claim, b: Claim) -> bool:
    # If both figures sit inside the same explicit multi-year range, and neither
    # claim has its own as-of year, treat them as a time-series/reporting range,
    # not simultaneous claims.
    if a.temporal_scope.start_year is None or b.temporal_scope.start_year is None:
        return False
    if a.temporal_scope != b.temporal_scope:
        return False
    return a.temporal_scope.start_year != a.temporal_scope.end_year


def find_numeric_contradictions(claims: List[Claim]) -> List[ContradictionCandidate]:
    out: List[ContradictionCandidate] = []
    seen = set()
    for i, a in enumerate(claims):
        for b in claims[i + 1:]:
            if not numeric_claims_conflict(a, b):
                continue
            if _same_explicit_year_range_context(a, b):
                continue
            if a.scope.level != b.scope.level and {a.scope.level, b.scope.level} & {"per_project", "per_installation", "per_unit"}:
                continue
            key = tuple(sorted((a.id, b.id)))
            if key in seen:
                continue
            seen.add(key)
            out.append(ContradictionCandidate(
                claim_a=a,
                claim_b=b,
                relation="contradicts",
                reason=(f"Same subject/predicate/unit claims {a.value:g} and {b.value:g} "
                        f"for compatible scope/time."),
                evidence_independent=True,
            ))
    return out


def build_claim_graph(doc_text: str, numeric_hits: Iterable[Dict[str, Any]], source_document_id: str = "") -> ClaimBuildResult:
    claims = build_numeric_claims(doc_text, numeric_hits, source_document_id)
    candidates = find_numeric_contradictions(claims)
    return ClaimBuildResult(claims=claims, candidates=candidates)


def candidate_supports_card(card_text: str, candidates: List[ContradictionCandidate]) -> bool:
    """Check whether a generated card contains both sides of a typed candidate."""
    numbers = []
    for m in re.finditer(r"[£$]?\s?\d[\d,]*(?:\.\d+)?\s*(?:k|m|million|bn|billion|thousand|percent|%)?", card_text, re.I):
        raw = m.group(0)
        digits = re.sub(r"[^0-9.]", "", raw)
        try:
            value = float(digits)
        except ValueError:
            continue
        mult = raw.lower()
        if "billion" in mult or re.search(r"\bbn\b", mult): value *= 1e9
        elif "million" in mult or re.search(r"\bm\b", mult): value *= 1e6
        elif "thousand" in mult or re.search(r"\bk\b", mult): value *= 1e3
        numbers.append(value)
    for c in candidates:
        a, b = float(c.claim_a.value), float(c.claim_b.value)
        if any(abs(x-a) / max(abs(a), 1.0) < .001 for x in numbers) and any(abs(x-b) / max(abs(b), 1.0) < .001 for x in numbers):
            return True
    return False
