"""Lightweight permanent pipeline trace for HorizonSeed evaluation/debugging."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, Optional
import json
from pathlib import Path


STAGES = (
    "input",
    "llm_extraction",
    "numeric_proposer",
    "lexical_proposer",
    "entity_proposer",
    "candidate_merge",
    "claim_typing",
    "relation_gate",
    "grounding",
    "semantic_gate",
    "judge",
    "dedup",
    "final",
)


@dataclass
class StageState:
    count: int = 0
    kept: int = 0
    rejected: int = 0
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class StageTrace:
    case_id: str
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    stages: Dict[str, StageState] = field(default_factory=dict)
    terminal_stage: str = ""
    terminal_reason: str = ""

    def record(
        self,
        stage: str,
        *,
        count: Optional[int] = None,
        kept: Optional[int] = None,
        rejected: Optional[int] = None,
        **details: Any,
    ) -> None:
        state = self.stages.setdefault(stage, StageState())
        if count is not None: state.count = int(count)
        if kept is not None: state.kept = int(kept)
        if rejected is not None: state.rejected = int(rejected)
        state.details.update(details)

    def terminate(self, stage: str, reason: str) -> None:
        self.terminal_stage = stage
        self.terminal_reason = reason

    def to_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        payload["stages"] = {k: asdict(v) for k, v in self.stages.items()}
        return payload


def append_trace_jsonl(path: str | Path, trace: StageTrace) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(trace.to_dict(), ensure_ascii=False, sort_keys=True) + "\n")