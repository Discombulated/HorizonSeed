"""Candidate proposal layer for HorizonSeed v4.

This package contains the heterogeneous, deterministic *candidate proposer*
strategies described in the v4 design:

    Document
       │
       ├── LLM extraction        (llm)         -- expensive, ambiguous
       ├── numeric structural    (numeric)     -- same proposition, diff value
       ├── lexical similarity    (lexical)     -- high-overlap, diff content
       └── entity pairing        (entity)      -- same subject/predicate
       │
       └──►  candidate merger  ──►  typed claim graph ──► relation engine
                                            │
                                            ▼
                                       hard gates / judge

Critical architectural boundary (per the v4 design doc):

    Candidate generator  ≠  Contradiction verifier

Proposers only answer "these two text spans might describe the same policy
fact".  They NEVER decide whether the pair *contradicts*.  That decision is
left to the downstream typed claim graph, relation engine, semantic gates, and
judge -- which is what preserves the v2 92.9% precision.

Every proposer returns a list of ``CandidateProposal`` objects.  Each carries
an explicit *span* in the source document (so evidence/provenance is preserved
end-to-end) and a *proposal_score* (recall-aggressive, pre-verification).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
import hashlib
import copy

# Proposer type names (single source of truth).
LLM = "llm"
NUMERIC = "numeric_structural"
LEXICAL = "lexical_similarity"
ENTITY = "entity_pairing"
TABLE_ROW = "table_row"

ALL_PROPOSERS = (NUMERIC, LEXICAL, ENTITY, TABLE_ROW, LLM)


class CandidateProposal:
    """A span-pair that *might* describe the same policy fact.

    This is deliberately a plain container, NOT an InsightCard.  It carries
    provenance (source spans) and proposer metadata, but no verdict.
    """

    __slots__ = (
        "proposal_id", "source_document_id",
        "claim_a_span", "claim_b_span",
        "claim_a_text", "claim_b_text",
        "proposer", "proposal_score", "features",
    )

    def __init__(
        self,
        proposal_id: str,
        source_document_id: str,
        claim_a_span: Tuple[int, int],
        claim_b_span: Tuple[int, int],
        claim_a_text: str,
        claim_b_text: str,
        proposer: str,
        proposal_score: float,
        features: Optional[Dict[str, Any]] = None,
    ):
        self.proposal_id = proposal_id
        self.source_document_id = source_document_id
        self.claim_a_span = claim_a_span
        self.claim_b_span = claim_b_span
        self.claim_a_text = claim_a_text
        self.claim_b_text = claim_b_text
        self.proposer = proposer
        self.proposal_score = float(proposal_score)
        self.features = features or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "source_document_id": self.source_document_id,
            "claim_a_span": list(self.claim_a_span),
            "claim_b_span": list(self.claim_b_span),
            "claim_a_text": self.claim_a_text,
            "claim_b_text": self.claim_b_text,
            "proposer": self.proposer,
            "proposal_score": self.proposal_score,
            "features": copy.deepcopy(self.features),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "CandidateProposal":
        return cls(
            proposal_id=d["proposal_id"],
            source_document_id=d.get("source_document_id", ""),
            claim_a_span=tuple(d["claim_a_span"]),
            claim_b_span=tuple(d["claim_b_span"]),
            claim_a_text=d["claim_a_text"],
            claim_b_text=d["claim_b_text"],
            proposer=d["proposer"],
            proposal_score=d.get("proposal_score", 0.0),
            features=d.get("features") or {},
        )

    # ---- convenience helpers used by the merger / graph downstream ----
    @property
    def evidence_text(self) -> str:
        """Human-readable evidence block (source-grounded)."""
        return (
            f"CLAIM A:\n{self.claim_a_text}\n\n"
            f"CLAIM B:\n{self.claim_b_text}"
        )

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return (f"<CandidateProposal {self.proposer} {self.proposal_id} "
                f"score={self.proposal_score:.2f}>")


def make_proposal_id(
    source_document_id: str,
    proposer: str,
    span_a: Tuple[int, int],
    span_b: Tuple[int, int],
    salt: str = "",
) -> str:
    """Deterministic proposal id from its provenance (same input ⇒ same id)."""
    raw = f"{source_document_id}|{proposer}|{span_a[0]}-{span_a[1]}|{span_b[0]}-{span_b[1]}|{salt}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def _span_overlap(a: Tuple[int, int], b: Tuple[int, int]) -> int:
    """Length of overlapping character range between two spans (0 if none)."""
    lo = max(a[0], b[0])
    hi = min(a[1], b[1])
    return max(0, hi - lo)


def _dedup_key_lexical(prop: CandidateProposal) -> Tuple:
    """Normalized dedup key tolerant to small span shifts / proposer diffs."""
    a = " ".join(_significant_words(prop.claim_a_text))
    b = " ".join(_significant_words(prop.claim_b_text))
    if a > b:
        a, b = b, a
    return (a, b)


def _significant_words(text: str) -> List[str]:
    import re as _re
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "will", "shall",
        "is", "are", "was", "were", "be", "to", "of", "in", "on", "at", "by",
        "a", "an", "it", "as", "or", "but", "than", "per",
    }
    return _re.findall(r"\b[a-z0-9]{3,}\b", (text or "").lower())