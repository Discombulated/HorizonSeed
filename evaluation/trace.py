"""Per-case stage trace for HorizonSeed v4 evaluation.

Every benchmark case produces a StageTrace that records exactly which
proposers fired, what the merge/decision pipeline produced, and which
candidate recall metrics hold.  This is the diagnostic instrumentation
described in the v4 design doc.

Usage::

    trace = StageTrace(case_id="ANCHOR-003")
    trace.record_stage("numeric_proposer", n_proposals=1, detail={...})
    trace.record_stage("semantic_gate", passed=True)
    trace.record_guarded_proposal_result(kept=True)
    print(trace.to_dict())  # JSON-serialisable
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional


class StageTrace:
    """Immutable-ish per-case trace across all pipeline stages."""

    def __init__(self, case_id: str, gold_decision: str = "keep"):
        self.case_id = case_id
        self.gold_decision = gold_decision
        self.stages: Dict[str, Dict[str, Any]] = {}
        self.guarded_proposal_kept: bool = False
        self._proposer_counts: Dict[str, int] = {}
        self._candidate_recall: bool = False  # did any proposer find the pair?
        self._semantic_recall: Optional[bool] = None  # None means this experiment did not measure it
        self._evidence_recall: Optional[bool] = None  # None means this experiment did not measure it
        self._error: Optional[str] = None

    def record_stage(self, stage_name: str, **kwargs: Any) -> None:
        self.stages[stage_name] = kwargs

    def record_proposer(self, proposer_name: str, n_proposals: int, **extra) -> None:
        """Record how many proposals each proposer produced."""
        self._proposer_counts[proposer_name] = n_proposals
        self.stages[f"{proposer_name}"] = {
            "proposals": n_proposals, **extra,
        }

    def record_guarded_proposal_result(self, kept: bool, **kwargs: Any) -> None:
        self.guarded_proposal_kept = kept
        self.stages["guarded_proposal"] = {"kept": kept, **kwargs}

    def set_candidate_recall(self, hit: bool) -> None:
        self._candidate_recall = hit

    def set_semantic_recall(self, hit: bool) -> None:
        self._semantic_recall = hit

    def set_evidence_recall(self, hit: bool) -> None:
        self._evidence_recall = hit

    def set_error(self, msg: str) -> None:
        self._error = msg

    # ---- serialisation ----
    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "case_id": self.case_id,
            "gold_decision": self.gold_decision,
            "stages": dict(self.stages),
            "proposer_counts": dict(self._proposer_counts),
            "candidate_recall": self._candidate_recall,
            "semantic_recall": self._semantic_recall,
            "evidence_recall": self._evidence_recall,
            "guarded_proposal_kept": self.guarded_proposal_kept,
        }
        if self._error:
            d["error"] = self._error
        return d

    def to_json(self, **kw) -> str:
        return json.dumps(self.to_dict(), default=str, **kw)


def trace_list_to_jsonl(traces: List[StageTrace], path: str) -> None:
    """Write a list of StageTrace objects to a JSONL file."""
    with open(path, "w", encoding="utf-8") as f:
        for t in traces:
            f.write(t.to_json() + "\n")
