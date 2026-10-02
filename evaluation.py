"""Evaluation primitives for human-grounded HorizonSeed benchmarking."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Adjudication:
    finding_id: str
    label: str  # contradiction | tension | benign | unsupported | duplicate
    severity: int = 0  # 1-5
    evidence_ok: bool = False
    scope_ok: bool = False
    rationale: str = ""
    adjudicator: str = ""


@dataclass
class BenchmarkCase:
    case_id: str
    document_id: str
    expected_findings: List[Adjudication] = field(default_factory=list)


def precision(adjudications: List[Adjudication]) -> float:
    positives = [a for a in adjudications if a.label in {"contradiction", "tension"}]
    return sum(a.evidence_ok and a.scope_ok for a in positives) / max(1, len(positives))


def evidence_grounding_rate(adjudications: List[Adjudication]) -> float:
    return sum(a.evidence_ok for a in adjudications) / max(1, len(adjudications))
