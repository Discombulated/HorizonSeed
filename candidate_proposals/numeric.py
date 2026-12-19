"""Numeric structural candidate proposer.

Strategy ``numeric_structural``: pair two text spans that share a subject and
predicate but cite *different* numeric values for that same fact.  This is the
highest-recall, lowest-precision strategy and is deliberately conservative
about semantics -- it only proposes the pair and never decides contradiction.

Conservative semantics, aggressive recall.  A pair is proposed only when at
least two structural signals agree (same entity + same predicate, or same
entity + same unit, or same predicate + high lexical similarity), per the v4
design doc.

No LLM, no API, stdlib-only.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple
import re

from . import (
    CandidateProposal,
    make_proposal_id,
    NUMERIC,
)

from deterministic_miner import (
    _parse_numeric_value,
    _split_sentences,
    _extract_numbers_from_sentence,
    _word_set,
    _jaccard,
    _VALUE_TOLERANCE,
)

_MIN_CONTEXT_SIMILARITY = 0.30
_MAX_PAIR_DISTANCE = 8000

_PREDICATE_SIGNAL_WORDS = {
    "reduce", "reduction", "cut", "target", "targets", "investment", "invest",
    "funding", "fund", "spend", "spending", "capacity", "power", "emissions",
    "greenhouse", "jobs", "installations", "hectare", "woodland", "forest",
    "percentage", "share", "proportion", "coverage", "procure", "procurement",
}

_FUNCTION_WORDS = {
    "the", "and", "for", "with", "that", "this", "will", "shall", "must",
    "target", "targets", "per", "of", "to", "in", "on", "at", "by", "a",
    "an", "it", "as", "or", "but", "than", "from", "into", "across",
}

_DOMAIN_ENTITY_WORDS = {
    "government", "policy", "strategy", "plan", "scheme", "programme",
    "sector", "economy", "industry", "department", "ministry", "factory",
    "grid", "park", "zone", "city", "country", "region", "tax",
}


def _extract_entities(sent: str) -> set:
    ents = set()
    for m in re.finditer(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b", sent):
        tok = m.group(1).strip()
        if len(tok.split()) <= 4 and tok.lower() not in _FUNCTION_WORDS:
            ents.add(tok)
    ents.update(re.findall(r"\b[A-Z]{2,}\b", sent))
    ents.update(w for w in re.findall(r"\b[a-z]{4,}\b", sent.lower())
                if w in _DOMAIN_ENTITY_WORDS)
    return ents


def _same_entity(sent_a: str, sent_b: str) -> bool:
    """True if both sentences share at least one proper/domain entity."""
    return bool(_extract_entities(sent_a) & _extract_entities(sent_b))
def _predicate_overlap(sent_a: str, sent_b: str) -> float:
    """Jaccard of predicate-signal words between two sentences."""
    a = _word_set(sent_a) & _PREDICATE_SIGNAL_WORDS
    b = _word_set(sent_b) & _PREDICATE_SIGNAL_WORDS
    if not a and not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / max(union, 1)


def _signals_agree(sent_a: str, sent_b: str, sim: float,
                   unit_a: str, unit_b: str) -> Tuple[bool, Dict[str, bool]]:
    """Decide whether two sentences agree on at least TWO structural signals.

    Returns (agree, signals) where signals records which signals fired.
    """
    signals: Dict[str, bool] = {
        "same_entity": _same_entity(sent_a, sent_b),
        "same_predicate": _predicate_overlap(sent_a, sent_b) >= 0.5,
        "same_unit": bool(unit_a and unit_b and unit_a == unit_b),
        "high_lexical": sim >= 0.55,
    }
    fired = [k for k, v in signals.items() if v]
    # Hard rule: 40GW offshore wind vs £160m manufacturing programme never
    # pairs -- no shared signals.
    return len(fired) >= 2, signals


def _scope_modality(sent: str) -> Dict[str, Any]:
    """Extract scope + modality signals from a sentence (no verdict)."""
    out = {
        "momentum_modality": False,     # "will/commit/require"
        "conditional_modality": False,  # "could/may/subject to/scenario"
        "scope_word": "",
    }
    low = sent.lower()
    if re.search(r"\b(will|shall|commits|committed|must|require|targets)\b", low):
        out["momentum_modality"] = True
    if re.search(r"\b(could|may|might|scenario|subject to|aspirational|potential|if)\b", low):
        out["conditional_modality"] = True
    m = re.search(r"\b(of|for|across|in|within)\s+([a-z]{2,})\b", low)
    if m:
        out["scope_word"] = m.group(2)
    return out


def _infer_unit(raw: str) -> str:
    """Infer a coarse unit token from a raw numeric string."""
    low = (raw or "").lower()
    if "%" in low:
        return "%"
    for u in ("bn", "billion", "trillion", "tn"):
        if u in low:
            return "bn"
    if "m" in low and "million" in low:
        return "m"
    if "million" in low or "m" == low:
        return "m"
    if "thousand" in low or "k" == low:
        return "k"
    for u in ("gw", "twh", "mw", "kw", "mt", "kt", "gt"):
        if u in low:
            return u
    return ""
def numeric_propose(document: str, document_id: str = "doc", discovery_trace=None) -> List[CandidateProposal]:
    """Propose numeric-structural span pairs in ``document``.

    Emits ``CandidateProposal`` with a conservative two-signal agreement gate.
    proposal_score reflects signal agreement + lexical similarity + numeric
    gap -- it is a *proposal* strength, NOT a contradiction verdict.
    """
    proposals: List[CandidateProposal] = []
    seen: set = set()

    sentences = _split_sentences(document)
    if len(sentences) < 2:
        return proposals

    sent_nums = []
    for sent_text, sent_offset in sentences:
        nums = _extract_numbers_from_sentence(sent_text, sent_offset)
        if nums:
            sent_nums.append((sent_text, sent_offset, nums))

    for i in range(len(sent_nums)):
        sent_a, off_a, nums_a = sent_nums[i]
        for j in range(i + 1, len(sent_nums)):
            sent_b, off_b, nums_b = sent_nums[j]
            if abs(off_b - off_a) > _MAX_PAIR_DISTANCE:
                continue
            sim = _jaccard(_word_set(sent_a), _word_set(sent_b))

            for na in nums_a:
                for nb in nums_b:
                    # Structural labels (for example, "Line of Effort 1") are
                    # extracted for diagnostics but are not measured quantities.
                    # Do not let them enter the numeric proposer at all.
                    if not na.get("comparable", False) or not nb.get("comparable", False):
                        continue
                    val_a = na["value"]
                    val_b = nb["value"]
                    if val_a == val_b:
                        continue
                    lo, hi = sorted([val_a, val_b])
                    if lo > 0 and (hi - lo) / hi < _VALUE_TOLERANCE:
                        continue

                    # Trajectory guard: rising value across a later year is a
                    # staged build-up, not a contradiction candidate.
                    ya, yb = na.get("year"), nb.get("year")
                    if (ya is not None and yb is not None and ya != yb
                            and ((ya < yb and val_b > val_a)
                                 or (yb < ya and val_a > val_b))):
                        continue
                    # Year-vs-magnitude and year-vs-year guards.
                    if bool(na.get("is_year")) != bool(nb.get("is_year")):
                        continue
                    if bool(na.get("is_year")) and bool(nb.get("is_year")):
                        continue

                    unit_a = _infer_unit(na["raw"])
                    unit_b = _infer_unit(nb["raw"])
                    agree, signals = _signals_agree(
                        sent_a, sent_b, sim, unit_a, unit_b)
                    if not agree:
                        continue

                    span_a = (off_a, off_a + len(sent_a))
                    span_b = (off_b, off_b + len(sent_b))
                    key = make_proposal_id(document_id, NUMERIC, span_a, span_b)
                    if key in seen:
                        continue
                    seen.add(key)

                    # Proposal score = signal agreement * lexical + gap bonus.
                    n_signals = sum(1 for v in signals.values() if v)
                    score = (n_signals / 4.0) * 0.6 + sim * 0.4
                    if lo > 0:
                        score = min(1.0, score + ((hi - lo) / hi) * 0.15)

                    proposals.append(CandidateProposal(
                        proposal_id=key,
                        source_document_id=document_id,
                        claim_a_span=span_a,
                        claim_b_span=span_b,
                        claim_a_text=sent_a.strip(),
                        claim_b_text=sent_b.strip(),
                        proposer=NUMERIC,
                        proposal_score=round(score, 3),
                        features={
                            "value_a": val_a,
                            "value_b": val_b,
                            "raw_a": na["raw"],
                            "raw_b": nb["raw"],
                            "year_a": ya,
                            "year_b": yb,
                            "context_similarity": round(sim, 3),
                            "signals": signals,
                            "signals_agree": n_signals,
                            "scope_a": _scope_modality(sent_a),
                            "scope_b": _scope_modality(sent_b),
                        },
                    ))

    proposals.sort(key=lambda p: p.proposal_score, reverse=True)
    from discovery_trace import trace_proposal_ranks
    trace_proposal_ranks(discovery_trace, "proposer_raw", proposals, cap=20, raw=True)
    trace_proposal_ranks(discovery_trace, "proposer_internal_cap", proposals, cap=20)
    return proposals[:20]
