"""Explainable survival rule for gate-kept candidates.

This does not force a finding through the judge. It prevents a verified,
dual-grounded contradiction candidate from disappearing silently without a
recorded downstream reason.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict

@dataclass(frozen=True)
class SurvivalDecision:
    keep: bool
    reason: str
    requires_judge: bool = True


def audit_gate_to_final(*, gate_kept: bool, dual_grounded: bool, relation: str, judge_score: float | None, evidence_ok: bool) -> SurvivalDecision:
    if not gate_kept:
        return SurvivalDecision(False, "semantic gate rejected")
    if relation == "contradicts" and not dual_grounded:
        return SurvivalDecision(False, "contradiction lacks dual document grounding")
    if relation == "contradicts" and dual_grounded and not evidence_ok:
        return SurvivalDecision(False, "contradiction evidence contract failed")
    return SurvivalDecision(True, "eligible for final judge/retention", True)
