"""Shared types for the structural policy graph + reasoning kernel.

Progress 30-31. Isolated: nothing here imports the extraction/pairing
pipeline, makes a model call, or reads any document. Every result is a
deterministic consequence of explicitly supplied structure, and every
finding carries the assumptions and evidence ids it rests on.

Honesty rules enforced by construction:
- ``UNKNOWN`` is a first-class verdict. Missing structure is never silently
  defaulted to satisfied or violated.
- Absence of a node/edge in the graph is absence *in the graph*, not in the
  world, unless the caller explicitly declares a closed world.
- A ``VIOLATED``/``SATISFIED`` verdict is relative to the stated assumptions;
  it is not a claim about the real policy.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction
from typing import Any, Iterable, Mapping


class ReasoningLimitError(RuntimeError):
    """A declared complexity cap was hit; no (possibly wrong) answer given."""


class Verdict(str, Enum):
    SATISFIED = "satisfied"   # holds under the stated assumptions
    VIOLATED = "violated"     # cannot hold under the stated assumptions
    UNKNOWN = "unknown"       # structure supplied does not decide it


def frac(value: Any) -> Fraction:
    """Exact numeric coercion. Floats go through str() so 0.1 means 1/10,
    not its binary expansion; bools are rejected (they are not quantities)."""
    if isinstance(value, bool):
        raise TypeError("bool is not a quantity")
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, float):
        return Fraction(str(value))
    if isinstance(value, str):
        return Fraction(value.strip())
    raise TypeError(f"cannot coerce {type(value).__name__} to Fraction")


def _jsonable(value: Any) -> Any:
    if value is None or type(value) in (str, int, float, bool):
        return value
    if type(value) is dict:
        return {str(k): _jsonable(v) for k, v in
                sorted(value.items(), key=lambda kv: str(kv[0]))}
    if type(value) in (list, tuple):
        return [_jsonable(v) for v in value]
    if isinstance(value, Fraction):
        return str(value.numerator) if value.denominator == 1 else \
            f"{value.numerator}/{value.denominator}"
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        return {str(k): _jsonable(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted(_jsonable(v) for v in value)
    return value


def canonical_json(payload: Any) -> str:
    return json.dumps(_jsonable(payload), sort_keys=True, separators=(",", ":"))


def content_hash(payload: Any) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def freeze_attrs(attrs: Mapping[str, Any] | None) -> tuple[tuple[str, Any], ...]:
    """Immutable, hashable, order-independent attribute storage."""
    if not attrs:
        return ()
    items = []
    for key, value in attrs.items():
        if not isinstance(key, str) or not key:
            raise ValueError("attribute keys must be non-empty strings")
        if isinstance(value, (list, set, frozenset)):
            value = tuple(sorted(value, key=repr))
        elif isinstance(value, dict):
            raise ValueError(f"attribute {key!r}: nested dicts not allowed; flatten")
        items.append((key, value))
    return tuple(sorted(items))


def thaw_attrs(attrs: Iterable[tuple[str, Any]]) -> dict[str, Any]:
    return {k: (list(v) if isinstance(v, tuple) else v) for k, v in attrs}


@dataclass(frozen=True)
class Finding:
    """One kernel result. ``core`` names the minimal-ish subset of inputs
    responsible (assertion/constraint/demand ids); ``derivation`` is the
    human-readable trace. Both may be empty only for trivial verdicts."""
    rule_id: str
    verdict: Verdict
    subject_ids: tuple[str, ...] = ()
    explanation: str = ""
    assumptions: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()
    core: tuple[str, ...] = ()
    derivation: tuple[str, ...] = ()
    detail: tuple[tuple[str, Any], ...] = field(default=())

    def __post_init__(self):
        if not self.rule_id:
            raise ValueError("finding needs a rule_id")
        object.__setattr__(self, "verdict", Verdict(self.verdict))
        for name in ("subject_ids", "assumptions", "evidence_ids", "core", "derivation"):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        if isinstance(self.detail, Mapping):
            object.__setattr__(self, "detail", freeze_attrs(self.detail))

    def to_dict(self) -> dict[str, Any]:
        return _jsonable({
            "rule_id": self.rule_id, "verdict": self.verdict,
            "subject_ids": self.subject_ids, "explanation": self.explanation,
            "assumptions": self.assumptions, "evidence_ids": self.evidence_ids,
            "core": self.core, "derivation": self.derivation,
            "detail": thaw_attrs(self.detail),
        })
