"""Deterministic candidate mining for HorizonSeed.

Stage 1 of the v4 pipeline.  Scans document text for candidate claim pairs
using purely syntactic/numeric comparison — NO entity resolution, NO LLM
calls, NO Streamlit dependencies.  Works on any plain-text input.

Key insight (from the v2 benchmark analysis):
    When two sentences share high lexical similarity but cite different
    numbers, that is a strong contradiction signal *regardless* of whether
    entity resolution can attribute both claims to the same named entity.

    The 8 ANCHOR-case false negatives all died at the LLM extraction stage
    (0 findings).  This module produces candidates that survive even when
    the LLM extraction returns nothing.

Architecture position:
    document  ──►  deterministic_miner  ──►  candidate merger
                   LLM extraction       ──►        │
                                                    ▼
                                             typed claim graph
                                                    │
                                                    ▼
                                              relationship engine
                                                    │
                                                    ▼
                                                 judge

Dependencies: regex + stdlib only.  No API calls.
"""
from __future__ import annotations

import re
import hashlib
from discovery_trace import stable_item_id
from typing import List, Dict, Any, Tuple

from numeric_roles import classify_numeric_role, is_comparable_numeric_role


# =====================================================================
# Number extraction patterns
# =====================================================================

# Match numbers with optional currency prefix and optional scale suffix.
# Handles: £900m, £900 million, $4.2bn, 50,000, 7.5%, 10% of GDP,
# 300 crore, ₹300 crore, 1.4 trillion yen, etc.
_NUM_WITH_CONTEXT_RE = re.compile(
    r'(?:'
    r'[£€$₹¥]|\bR(?=\s*\d)'  # currency symbol (never the end of "Tier")
    r'|\b(?:USD|EUR|GBP|AUD|CAD|INR|JPY|BRL)'  # currency code
    r')?\s*'
    r'\d+(?:,\d{3})*(?:\.\d+)?'  # digits, grouped thousands, decimals
    r'(?:\s*%)?'            # optional percent
    r'(?:'
    r'\s*(?:million|billion|trillion|thousand|crores?|lakhs?|bn|tn|tnn)'
    r'|\s*[mbk]'            # attached shorthand suffix (500m, 2bn, 3k)
    r')?'
    # Keep common attached physical units/ordinal suffixes outside the raw
    # number, while still not consuming the first letter of a following word.
    r'(?:(?!\w)|(?=(?:st|nd|rd|th|[kmg]?wh?|kg|km|cm|mm|ml)\b))',
    re.IGNORECASE
)

# Simpler number-only pattern for bare digits
_NUM_ONLY_RE = re.compile(
    r'\b(\d+(?:,\d{3})*(?:\.\d+)?)\s*(%|per\s*cent|percent)(?!\w)',
    re.IGNORECASE,
)

# Sentence splitter that does NOT break decimal points.  A '.' is treated as
# a decimal point only when surrounded by digits (e.g. "15.83"); otherwise it
# (or ! ? ; \n) terminates a sentence run.
_SENTENCE_RE = re.compile(
    r'(?:[^.!?;\n]|(?<=\d)\.(?=\d))+(?:[.!?;])?'
)

def _parse_numeric_value(raw: str):
    """Parse a raw numeric string into a float, handling currencies + scale words.

    Returns None if parsing fails.
    """
    s = raw.strip()
    if not s:
        return None

    # Strip currency symbols/codes
    s = re.sub(
        r'^[£€$₹¥R]\s*|(?:USD|EUR|GBP|AUD|CAD|INR|JPY|BRL)\s*',
        '', s, flags=re.IGNORECASE
    ).strip()

    # Determine multiplier.  The suffix may be attached ("500m", "2bn") or
    # separated ("900 million") — match against the end of the string.
    multiplier = 1.0
    # Order matters: longer tokens first (million before m, bn before b).
    scale_map = {
        'trillion': 1e12, 'tn': 1e12,
        'billion': 1e9,   'bn': 1e9, 'b': 1e9,
        'million': 1e6,
        'thousand': 1e3,
        'crore': 1e7,  'crores': 1e7,
        'lakh': 1e5,   'lakhs': 1e5,
        'm': 1e6, 'k': 1e3,
    }
    suffix_m = re.search(
        r'(?<=\d)\s*(trillion|billion|crores?|lakhs?|million|thousand|bn|tn|m|b|k)\s*$',
        s, re.IGNORECASE,
    )
    if suffix_m:
        suffix = suffix_m.group(1).lower()
        mult = scale_map.get(suffix)
        if mult:
            multiplier = mult
            s = s[:suffix_m.start()].strip()

    s = re.sub(r'(?:%|percent|per\s+cent)$', '', s.strip(), flags=re.IGNORECASE).strip()
    s = s.replace(',', '')

    try:
        val = float(s) * multiplier
        return val if val != 0 else None
    except (ValueError, OverflowError):
        return None


def _normalize_sentence(text: str) -> str:
    """Lowercase, remove punctuation, collapse whitespace."""
    text = text.lower()
    text = re.sub(r'[^\w\s]', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


def _word_set(text: str) -> set:
    """Extract the set of significant words (length >= 3) from text."""
    return {w for w in re.findall(r'\b[a-z0-9]{3,}\b', _normalize_sentence(text))}


def _jaccard(a: set, b: set) -> float:
    """Jaccard similarity between two sets."""
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _split_sentences(text: str) -> list:
    """Split text into (sentence, offset) pairs.

    Handles both sentence-ending punctuation and line breaks (the benchmark
    builds documents as ``claim_a\\nclaim_b``).
    """
    results = []
    seen_offsets = set()

    # Split on sentence-ending punctuation (. ! ? ;) but KEEP decimal points
    # intact (don't break "15.83").  A '.' between two digits is not a
    # sentence boundary.  We also split on newlines implicitly by the \b in
    # the pattern via the terminator group which may be '\n'.
    for m in _SENTENCE_RE.finditer(text):
        sent = m.group(0).strip()
        offset = m.start() + len(m.group(0)) - len(m.group(0).lstrip())
        if len(sent) >= 10 and offset not in seen_offsets:
            results.append((sent, offset))
            seen_offsets.add(offset)

    # Line-level split as a fallback (catches ``claim_a\nclaim_b`` where the
    # two claims are short but meaningful).
    for m in re.finditer(r'[^\n]+', text):
        line = m.group(0).strip()
        offset = m.start() + len(m.group(0)) - len(m.group(0).lstrip())
        if len(line) >= 10 and offset not in seen_offsets:
            results.append((line, offset))
            seen_offsets.add(offset)

    return results


_YEAR_RE = re.compile(r'\b(19[5-9]\d|20[0-5]\d)\b')

def _is_yearish(raw: str) -> bool:
    """True if a raw is a bare 4-digit year (1990, 2040) — a temporal label,
    not a magnitude to be compared against another claim's value."""
    s = raw.strip().rstrip('.,;%()"')
    return bool(re.fullmatch(r'\d{4}', s)) and 1900 <= int(s) <= 2099


def _year_near(sentence: str, position: int, radius: int = 45) -> int:
    """Return the nearest 4-digit year near a character offset in a sentence,
    or None."""
    lo = max(0, position - radius)
    hi = min(len(sentence), position + radius)
    window = sentence[lo:hi]
    best = None
    best_dist = None
    for m in _YEAR_RE.finditer(window):
        if classify_numeric_role(sentence, lo + m.start(), lo + m.end()) != 'date':
            continue
        dist = abs((lo + m.start()) - position)
        if best_dist is None or dist < best_dist:
            best_dist = dist
            best = int(m.group(1))
    return best


def _extract_numbers_from_sentence(sentence: str, base_offset: int = 0) -> list:
    """Extract numeric records, retaining non-quantities for temporal callers.

    ``numeric_role`` and ``comparable`` describe eligibility; extraction itself
    never drops a parsed number because of its role. Source spans exclude the
    whitespace consumed by the numeric regex.
    """
    claims = []
    seen_vals = set()
    # Collect all 4-digit years in the WHOLE sentence so distant years (e.g.
    # "1.5 GW ... by 2030") still attach to the magnitude claim.
    sent_years = [int(m.group(1)) for m in re.finditer(_YEAR_RE, sentence)
                  if classify_numeric_role(sentence, m.start(), m.end()) == 'date']
    nearest_year = sent_years[0] if sent_years else None
    if len(sent_years) >= 1:
        # Prefer the MAXIMUM year: for a claim like "55% by 2030 versus
        # 1990", the target horizon is 2030, not the baseline 1990. Using the
        # max keeps trajectory detection correct (55% by 2030 -> 90% by 2040).
        nearest_year = max(sent_years)

    def _attach(claim, m):
        start = m.start() + len(m.group(0)) - len(m.group(0).lstrip())
        end = m.end() - (len(m.group(0)) - len(m.group(0).rstrip()))
        role = classify_numeric_role(sentence, start, end)
        claim.update(pos=base_offset + start, start=base_offset + start,
                     end=base_offset + end, numeric_role=role,
                     comparable=is_comparable_numeric_role(role),
                     is_year=_is_yearish(claim['raw']) and role == 'date')
        claim['year'] = nearest_year
        return claim

    for m in _NUM_WITH_CONTEXT_RE.finditer(sentence):
        raw = m.group(0).strip()
        val = _parse_numeric_value(raw)
        if val is None or val == 0:
            continue
        ctx_start = max(0, m.start() - 40)
        ctx_end = min(len(sentence), m.end() + 40)
        context = sentence[ctx_start:ctx_end]
        key = (round(val, 2), m.start() + len(m.group(0)) - len(m.group(0).lstrip()))
        if key in seen_vals:
            continue
        seen_vals.add(key)
        claim = {
            'raw': raw,
            'value': val,
            'year': _year_near(sentence, m.start()),
            'is_year': _is_yearish(m.group(0).strip()),
            'pos': base_offset + m.start(),
            'start': base_offset + m.start(),
            'end': base_offset + m.end(),
            'context': context,
        }
        claims.append(_attach(claim, m))

    # Also catch bare percentages: "7.5% of GDP"
    for m in _NUM_ONLY_RE.finditer(sentence):
        raw = m.group(0).strip()
        val = _parse_numeric_value(raw)
        if val is None or val == 0:
            continue
        key = (round(val, 2), m.start() + len(m.group(0)) - len(m.group(0).lstrip()))
        if key in seen_vals:
            continue
        seen_vals.add(key)
        claim = {
            'raw': raw,
            'value': val,
            'year': _year_near(sentence, m.start()),
            'is_year': _is_yearish(m.group(0).strip()),
            'pos': base_offset + m.start(),
            'start': base_offset + m.start(),
            'end': base_offset + m.end(),
            'context': sentence[max(0, m.start()-40):min(len(sentence), m.end()+40)],
        }
        claims.append(_attach(claim, m))

    return claims


# =====================================================================
# Core mining logic
# =====================================================================

# Tolerance: two numbers within 2% of each other are treated as "same"
_VALUE_TOLERANCE = 0.02

# Minimum context similarity (Jaccard) between two sentences to consider
# them as potential variants of the same claim.
_MIN_CONTEXT_SIMILARITY = 0.35

# Maximum gap between two sentences (in characters) to be considered a pair.
_MAX_PAIR_DISTANCE = 8000


def _trace_numeric(discovery_trace, stage: str, *, status: str, **data) -> None:
    """Diagnostics must remain passive, including when a recorder fails."""
    if discovery_trace is not None:
        try:
            discovery_trace.record(stage, status=status,
                                   item_id=data.get('candidate_id', ''), data=data)
        except Exception:
            pass


def _source_pair_rejection(sent_a, off_a, sent_b, off_b):
    if (isinstance(off_a, int) and isinstance(off_b, int)
            and off_a >= 0 and off_b >= 0
            and max(off_a, off_b) < min(off_a + len(sent_a), off_b + len(sent_b))):
        return 'overlapping_source'
    normalized_a = re.sub(r'\s+', ' ', sent_a.strip()).rstrip('.!?;').casefold()
    normalized_b = re.sub(r'\s+', ' ', sent_b.strip()).rstrip('.!?;').casefold()
    if normalized_a == normalized_b:
        return 'duplicate_assertion'
    return None


def mine_numeric_candidates(
    doc_text: str,
    min_context_similarity: float = _MIN_CONTEXT_SIMILARITY,
    max_pairs: int = 20,
    discovery_trace=None,
) -> list:
    """Scan a document for candidate claim pairs based on numeric mismatch.

    PURELY DETERMINISTIC — no LLM, no entity resolution.
    Returns a list of candidate dicts with:
        sentence_a/b, number_a/b, value_a/b, context_similarity,
        position_a/b, number_start_a/b, number_end_a/b, numeric_role_a/b, evidence.
    Optional discovery_trace.record receives passive rejection and pre-cap events.
    """
    candidates = []
    seen = set()

    sentences = _split_sentences(doc_text)
    if len(sentences) < 2:
        return candidates

    sent_nums = []
    for sent_text, sent_offset in sentences:
        nums = []
        for number in _extract_numbers_from_sentence(sent_text, sent_offset):
            # Full source context retains labels split at abbreviations (sec.)
            # and dates split by the sentence/line fallback representations.
            role = classify_numeric_role(doc_text, number['start'], number['end'])
            number.update(numeric_role=role, comparable=is_comparable_numeric_role(role))
            if number['comparable']:
                nums.append(number)
            else:
                _trace_numeric(discovery_trace, 'numeric_role', status='rejected',
                               reason='non_comparable_role', **number)
        if nums:
            sent_nums.append((sent_text, sent_offset, nums))

    for i in range(len(sent_nums)):
        sent_a, off_a, nums_a = sent_nums[i]
        words_a = _word_set(sent_a)

        for j in range(i + 1, len(sent_nums)):
            sent_b, off_b, nums_b = sent_nums[j]

            distance = abs(off_a - off_b)
            if distance > _MAX_PAIR_DISTANCE:
                continue

            words_b = _word_set(sent_b)
            sim = _jaccard(words_a, words_b)
            if sim < min_context_similarity:
                continue

            rejection = _source_pair_rejection(sent_a, off_a, sent_b, off_b)
            if rejection:
                _trace_numeric(discovery_trace, 'miner_pair', status='rejected',
                               reason=rejection, position_a=off_a, position_b=off_b)
                continue

            for na in nums_a:
                for nb in nums_b:
                    val_a = na['value']
                    val_b = nb['value']

                    if val_a == val_b:
                        continue

                    lo, hi = sorted([val_a, val_b])
                    if lo > 0 and (hi - lo) / hi < _VALUE_TOLERANCE:
                        continue

                    # TRAJECTORY GUARD: two explicitly-dated claims whose value
                    # rises monotonically across a later year (e.g. "60% by 2023
                    # -> 95% by 2030", "1.5GW by 2025 -> 2GW by 2030") describe a
                    # staged target / build-up, NOT a contradiction. Emitting
                    # these as contradiction candidates would pollute the stream
                    # and recreate the false positives the engine already rejects.
                    ya, yb = na.get('year'), nb.get('year')
                    if (ya is not None and yb is not None
                            and ya != yb
                            and ((ya < yb and val_b > val_a)
                                 or (yb < ya and val_a > val_b))):
                        _trace_numeric(discovery_trace, 'miner_pair', status='rejected',
                                       reason='temporal_trajectory', number_a=na, number_b=nb)
                        continue

                    # De-duplicate physical numeric assertions, even if sentence
                    # and line fallback spans represent them differently.
                    pair_key = (
                        tuple(sorted(((na['start'], na['end']), (nb['start'], nb['end'])))),
                        round(lo, 2),
                        round(hi, 2),
                    )
                    if pair_key in seen:
                        _trace_numeric(discovery_trace, 'miner_pair', status='rejected',
                                       reason='duplicate_source_pair', number_a=na, number_b=nb)
                        continue
                    seen.add(pair_key)

                    evidence = (
                        f"CLAIM A:\n{sent_a.strip()}\n\n"
                        f"CLAIM B:\n{sent_b.strip()}"
                    )

                    candidates.append({
                        'sentence_a': sent_a.strip(),
                        'sentence_b': sent_b.strip(),
                        'number_a': na['raw'],
                        'number_b': nb['raw'],
                        'value_a': val_a,
                        'value_b': val_b,
                        'context_similarity': round(sim, 3),
                        'position_a': off_a,
                        'position_b': off_b,
                        'number_start_a': na['start'],
                        'number_end_a': na['end'],
                        'number_start_b': nb['start'],
                        'number_end_b': nb['end'],
                        'numeric_role_a': na['numeric_role'],
                        'numeric_role_b': nb['numeric_role'],
                        'evidence': evidence,
                    })

    candidates.sort(key=lambda c: c['context_similarity'], reverse=True)
    document_hash = hashlib.sha256(doc_text.encode('utf-8')).hexdigest()
    for rank, candidate in enumerate(candidates, 1):
        candidate['candidate_id'] = stable_item_id('legacy_numeric', document_hash,
            candidate['number_start_a'], candidate['number_end_a'],
            candidate['number_start_b'], candidate['number_end_b'])
        _trace_numeric(discovery_trace, 'miner_candidates_pre_cap', status='observed',
                       rank=rank, score=candidate['context_similarity'], proposer='legacy_numeric', **candidate)
        _trace_numeric(discovery_trace, 'miner_cap', status='kept' if rank <= max_pairs else 'dropped',
                       rank=rank, cap=max_pairs, reason='within_cap' if rank <= max_pairs else 'cap', **candidate)
    return candidates[:max_pairs]
def candidate_to_insight_card(candidate: dict, source_type: str = "deterministic_mined"):
    """Convert a mined candidate dict into an InsightCard.

    Lightweight card constructor — no LLM, no Streamlit.  Carries enough
    metadata for the downstream pipeline (classifier, judge, gates).
    Raises ValueError for an invalid source pair or non-quantity supplied by a
    caller bypassing the miner. Valid mined candidates retain the card API.
    """
    reason = _source_pair_rejection(candidate['sentence_a'], candidate.get('position_a'),
                                    candidate['sentence_b'], candidate.get('position_b'))
    if reason:
        raise ValueError(f'Invalid numeric candidate: {reason}')
    for side in ('a', 'b'):
        role = candidate.get(f'numeric_role_{side}')
        if role is not None and not is_comparable_numeric_role(role):
            raise ValueError(f'Invalid numeric candidate: non-comparable {role}')
        # Reclassify the quoted token; explicit values or stale role metadata
        # must not turn a category or identifier into a quantity.
        sentence = candidate[f'sentence_{side}']
        raw = candidate[f'number_{side}']
        matches = list(re.finditer(re.escape(raw), sentence)) if raw else []
        source_start = candidate.get(f'number_start_{side}')
        sentence_start = candidate.get(f'position_{side}')
        if isinstance(source_start, int) and isinstance(sentence_start, int):
            matches = [m for m in matches if m.start() == source_start - sentence_start]
        if not matches:
            raise ValueError('Invalid numeric candidate: missing source token')
        if not any(is_comparable_numeric_role(
                classify_numeric_role(sentence, m.start(), m.end())) for m in matches):
            raise ValueError('Invalid numeric candidate: non-comparable source token')
    from contradiction_logic import InsightCard

    val_a = candidate['value_a']
    val_b = candidate['value_b']
    sent_a = candidate['sentence_a']
    sent_b = candidate['sentence_b']
    num_a = candidate['number_a']
    num_b = candidate['number_b']
    sim = candidate['context_similarity']

    if val_a > val_b:
        larger, smaller = num_a, num_b
    else:
        larger, smaller = num_b, num_a

    title = f"Conflicting figures: {larger} vs {smaller}"
    description = (
        f"The document states '{sent_a}' and '{sent_b}', which cite "
        f"different figures ({num_a} vs {num_b}) in similar contexts "
        f"(context similarity: {sim:.0%})."
    )
    why_dangerous = (
        "Conflicting documented figures create regulatory and investment "
        "uncertainty. The two statements cite different numeric values for "
        "what appears to be the same subject."
    )

    card = InsightCard(
        title=title,
        description=description,
        real_world_anchor="",
        why_dangerous=why_dangerous,
        signal_type="validation_mismatch",
        source_chunk="",
    )

    # V4.1 provenance: this path is the deterministic miner, so tag it
    # explicitly as "miner" so it is not treated as unknown/empty provenance.
    card.candidate_origin = "miner"
    card._contradiction_type = "internal_structural"
    card._contradiction_strength = "verified_moderate"
    card._evidence_excerpt = candidate.get('evidence', '')
    # NOTE: finding_class / claim_relation are intentionally NOT pre-set here.
    # The miner is a Stage-1 *candidate generator*; the downstream
    # deterministic_finding_gate (Stage-3 relationship engine) and
    # apply_finding_classification decide whether the pair is contradicts,
    # supports (trajectory), delivery_risk, etc. This matches the structural
    # builder (_build_structural_insight_cards), which also leaves
    # finding_class to the gate.
    card._miner_source = source_type
    card.proposal_ids = [candidate['candidate_id']] if candidate.get('candidate_id') else []
    card._miner_context_similarity = sim
    card._structural_entity = ""
    card._structural_claim_a = {
        'raw': num_a, 'value': val_a, 'pos': candidate.get('position_a', 0),
        'numeric_role': candidate.get('numeric_role_a'),
        'source_start': candidate.get('number_start_a'), 'source_end': candidate.get('number_end_a'),
    }
    card._structural_claim_b = {
        'raw': num_b, 'value': val_b, 'pos': candidate.get('position_b', 0),
        'numeric_role': candidate.get('numeric_role_b'),
        'source_start': candidate.get('number_start_b'), 'source_end': candidate.get('number_end_b'),
    }

    return card
