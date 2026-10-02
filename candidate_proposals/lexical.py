"""Lexical similarity candidate proposer.

Strategy ``lexical_similarity``: pair two sentences whose high word overlap
(co-significant-word Jaccard ≥ 0.40) suggests they describe the same policy
fact, but which diverge on a content-bearing token (different number, negation,
or modality).

This proposer catches the cases where the *surface structure* is nearly
identical and the difference is a single substitution — the classic
\"anchor mutation\" pattern.  No LLM, no API, stdlib-only.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from . import CandidateProposal, make_proposal_id, LEXICAL
from deterministic_miner import _word_set, _jaccard, _split_sentences

# Only propose a pair when the sentences share enough words to be
# clearly about the same topic.
_MIN_JACCARD = 0.38

# Maximum character distance to bother comparing (prevents O(n^2) on long
# documents where distant sentences coincidentally overlap).
_MAX_DISTANCE = 6000

# Negation markers — if one sentence has negation and the other doesn't,
# that is a strong divergence worth flagging.
_NEGATION_RE = re.compile(r"\b(not|no|never|without|lack|lacking|lacks)\b",
                          re.IGNORECASE)


def _negation_set(sent: str) -> bool:
    return bool(_NEGATION_RE.search(sent))


def _numeric_tokens(sent: str) -> List[str]:
    """Return all number-like tokens in the sentence."""
    return re.findall(
        r"[£€$₹]?\s?\d[\d,]*(?:\.\d+)?\s*(?:%|million|billion|trillion|"
        r"thousand|crore|bn|tn|m|b|k|gw|mw|twh|ha)?",
        sent, re.IGNORECASE,
    )


def lexical_propose(document: str, document_id: str = "doc", discovery_trace=None) -> List[CandidateProposal]:
    """Emit CandidateProposals for sentence pairs with high lexical overlap
    but divergent content.
    """
    proposals: List[CandidateProposal] = []
    seen: set = set()

    sentences = _split_sentences(document)
    if len(sentences) < 2:
        return proposals

    for i in range(len(sentences)):
        sent_a, off_a = sentences[i]
        words_a = _word_set(sent_a)
        if len(words_a) < 3:
            continue
        for j in range(i + 1, len(sentences)):
            sent_b, off_b = sentences[j]
            if abs(off_b - off_a) > _MAX_DISTANCE:
                continue
            words_b = _word_set(sent_b)
            if len(words_b) < 3:
                continue

            sim = _jaccard(words_a, words_b)
            if sim < _MIN_JACCARD:
                continue

            # Must differ on something meaningful (not just whitespace/case).
            nums_a = _numeric_tokens(sent_a)
            nums_b = _numeric_tokens(sent_b)
            neg_a = _negation_set(sent_a)
            neg_b = _negation_set(sent_b)

            # Require a concrete divergence: different numbers, or different
            # negation, or number-vs-no-number.
            divergent = (
                nums_a != nums_b
                or neg_a != neg_b
                or (bool(nums_a) != bool(nums_b))
            )
            if not divergent:
                continue

            span_a = (off_a, off_a + len(sent_a))
            span_b = (off_b, off_b + len(sent_b))
            key = make_proposal_id(document_id, LEXICAL, span_a, span_b)
            if key in seen:
                continue
            seen.add(key)

            # Score: high lexical sim = high proposal strength.
            score = min(1.0, sim * 1.2)
            # Bonus if negation flips.
            if neg_a != neg_b:
                score = min(1.0, score + 0.15)

            proposals.append(CandidateProposal(
                proposal_id=key,
                source_document_id=document_id,
                claim_a_span=span_a,
                claim_b_span=span_b,
                claim_a_text=sent_a.strip(),
                claim_b_text=sent_b.strip(),
                proposer=LEXICAL,
                proposal_score=round(score, 3),
                features={
                    "jaccard": round(sim, 3),
                    "nums_a": nums_a,
                    "nums_b": nums_b,
                    "negation_divergent": neg_a != neg_b,
                },
            ))

    proposals.sort(key=lambda p: p.proposal_score, reverse=True)
    from discovery_trace import trace_proposal_ranks
    trace_proposal_ranks(discovery_trace, "proposer_raw", proposals, cap=20, raw=True)
    trace_proposal_ranks(discovery_trace, "proposer_internal_cap", proposals, cap=20)
    return proposals[:20]
