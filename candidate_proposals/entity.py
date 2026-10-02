"""Entity-pairing candidate proposer.

Strategy ``entity_pairing``: pair two sentences that share a named entity
(proper noun, acronym, or domain term) AND that contain at least one numeric
claim.  This catches cases where the same actor/region/programme is referenced
with different values in separate sentences.

No LLM, no API, stdlib-only.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Set, Tuple

from . import CandidateProposal, make_proposal_id, ENTITY
from deterministic_miner import (
    _extract_numbers_from_sentence,
    _split_sentences,
    _word_set,
    _jaccard,
)

# ---------- lightweight NER (same entity-list used by numeric.py) ----------

_FUNCTION_WORDS = {
    "the", "and", "for", "with", "that", "this", "will", "shall", "must",
    "target", "targets", "per", "of", "to", "in", "on", "at", "by", "a",
    "an", "it", "as", "or", "but", "than", "from", "into", "across",
    "reduce", "reduction", "cut", "investment", "funding", "capacity",
}

_GEOGRAPHIC = {
    "england", "scotland", "wales", "northern ireland", "uk", "eu",
    "united kingdom", "japan", "norway", "china", "india", "usa",
    "united states", "germany", "france", "australia", "canada",
    "nato", "ons", "beis", "nhs", "hmrc", "ofgem", "ccc",
}


def _extract_entities(sent: str) -> Set[str]:
    """Return set of entity tokens (lowered) found in *sent*."""
    ents: Set[str] = set()
    low = sent.lower()
    # Proper nouns
    for m in re.finditer(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b", sent):
        tok = m.group(1).strip()
        if len(tok.split()) <= 4 and tok.lower() not in _FUNCTION_WORDS:
            ents.add(tok.lower())
    # Acronyms
    for m in re.finditer(r"\b[A-Z]{2,}\b", sent):
        low_tok = m.group(0).lower()
        if low_tok not in _FUNCTION_WORDS:
            ents.add(low_tok)
    # Domain entities
    for ent in _GEOGRAPHIC:
        if ent in low:
            ents.add(ent)
    # Domain nouns
    for w in ("government", "policy", "strategy", "plan", "scheme",
              "programme", "sector", "economy", "industry", "department",
              "ministry", "fund", "agency", "authority", "board"):
        if w in low:
            ents.add(w)
    return ents


def _max_entity_overlap(a: Set[str], b: Set[str]) -> bool:
    return bool(a & b)


def entity_propose(document: str, document_id: str = "doc", discovery_trace=None) -> List[CandidateProposal]:
    """Emit CandidateProposals for entity-sharing sentence pairs that also
    both contain numeric claims."""
    proposals: List[CandidateProposal] = []
    seen: set = set()

    sentences = _split_sentences(document)
    if len(sentences) < 2:
        return proposals

    # Pre-compute: entities + numeric presence per sentence.
    sent_data = []
    for sent_text, sent_offset in sentences:
        ents = _extract_entities(sent_text)
        nums = _extract_numbers_from_sentence(sent_text, sent_offset)
        if nums:
            sent_data.append((sent_text, sent_offset, ents, nums))

    for i in range(len(sent_data)):
        sent_a, off_a, ents_a, nums_a = sent_data[i]
        for j in range(i + 1, len(sent_data)):
            sent_b, off_b, ents_b, nums_b = sent_data[j]
            # Both must contain at least one numeric claim (this is a
            # *numeric* entity proposer; pure entity divergence is a
            # different problem).
            if not _max_entity_overlap(ents_a, ents_b):
                continue

            # Require at least one pair of differing numbers.
            has_different = False
            for na in nums_a:
                for nb in nums_b:
                    if na["value"] != nb["value"]:
                        has_different = True
                        break
                if has_different:
                    break
            if not has_different:
                continue

            span_a = (off_a, off_a + len(sent_a))
            span_b = (off_b, off_b + len(sent_b))
            key = make_proposal_id(document_id, ENTITY, span_a, span_b)
            if key in seen:
                continue
            seen.add(key)

            shared_ents = sorted(ents_a & ents_b)
            sim = _jaccard(_word_set(sent_a), _word_set(sent_b))
            # Entity-weighted score: shared entity = strong structural signal.
            ent_component = min(len(shared_ents) / 3.0, 1.0) * 0.5
            sim_component = sim * 0.3
            num_component = 0.2  # both have numbers = baseline agreement
            score = min(1.0, ent_component + sim_component + num_component)

            proposals.append(CandidateProposal(
                proposal_id=key,
                source_document_id=document_id,
                claim_a_span=span_a,
                claim_b_span=span_b,
                claim_a_text=sent_a.strip(),
                claim_b_text=sent_b.strip(),
                proposer=ENTITY,
                proposal_score=round(score, 3),
                features={
                    "shared_entities": shared_ents,
                    "num_a": len(nums_a),
                    "num_b": len(nums_b),
                    "jaccard": round(sim, 3),
                },
            ))

    proposals.sort(key=lambda p: p.proposal_score, reverse=True)
    from discovery_trace import trace_proposal_ranks
    trace_proposal_ranks(discovery_trace, "proposer_raw", proposals, cap=20, raw=True)
    trace_proposal_ranks(discovery_trace, "proposer_internal_cap", proposals, cap=20)
    return proposals[:20]
