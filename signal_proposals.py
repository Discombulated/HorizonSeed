"""Separate proposal paths for non-contradiction finding classes.

These proposers only create hypotheses. They never assign final findings.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any, Dict, List
import re

@dataclass(frozen=True)
class SignalProposal:
    proposal_id: str
    signal_type: str
    finding_class: str
    source_span: str
    rationale: str
    score: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _has_any(text: str, terms: tuple[str, ...]) -> bool:
    t = str(text or "").casefold()
    return any(x in t for x in terms)


def _has_explicit_insufficiency(text: str) -> bool:
    """Recognize source-language insufficiency, not mere ambition prose.

    The benchmark contains both ordinary target/funding statements and
    explicit delivery shortfalls.  Keep this detector narrow so a new signal
    card cannot be created from a target plus an otherwise neutral budget.
    """
    t = str(text or "").casefold()
    if _has_any(t, (
        "insufficient", "shortfall", "funding gap", "not enough",
        "falls short", "underfunded", "under-funded", "cannot meet",
        "cannot deliver", "inadequate", "not sufficient",
    )):
        return True
    return bool(re.search(
        r"\b(?:only|just)\b[^.\n]{0,100}\b(?:available|existing|current)\b"
        r"|\bno\s+(?:recruitment|funding|delivery|implementation)\s+plan\b"
        r"|\bno\s+plan\s+(?:exists|is\s+in\s+place)\b",
        t,
    ))


def propose_delivery_risk(text: str, proposal_id: str = "") -> List[SignalProposal]:
    t = str(text or "")
    target = _has_any(t, (
        "target", "ambition", "aims to", "by 2030", "by 2035",
        "will deliver", "requires", "full rollout", "deployment",
    ))
    insuff = _has_explicit_insufficiency(t)
    mechanism = _has_any(t, (
        "fund", "budget", "allocation", "investment", "programme",
        "program", "scheme", "strategy", "policy", "plan",
        "infrastructure", "rollout", "deployment", "recruitment",
        "teacher", "workforce", "staff", "capacity",
    ))
    if target and insuff and mechanism:
        return [SignalProposal(proposal_id or "delivery-risk-1", "delivery_risk", "delivery_risk", t[:2000], "document contains an ambition plus an explicit insufficiency/constraint and delivery mechanism", 0.8)]
    return []


def propose_external_critique(text: str, proposal_id: str = "") -> List[SignalProposal]:
    t = str(text or "")
    external = _has_any(t, (
        "external report", "independent analysis", "think tank", "think-tank",
        "study finds", "critics say", "external evidence", "outside evidence",
    ))
    challenge = _has_any(t, (
        "unlikely", "unrealistic", "infeasible", "not achievable",
        "overstated", "risks", "concerns", "more realistic",
    ))
    if external and challenge:
        return [SignalProposal(proposal_id or "external-critique-1", "external_critique", "external_critique", t[:2000], "document itself references external evidence challenging a policy claim", 0.6)]
    return []
