"""Candidate merger: merge, deduplicate, and rank proposals from all proposers.

The merger receives a flat list of CandidateProposal objects from multiple
proposers (numeric, lexical, entity, llm) and produces a single ranked list
with duplicate removal.

Two proposals are considered duplicates if they cover the same two sentences
regardless of proposer.  When duplicates exist, the merger:
  1. Keeps the highest-scoring proposal as primary.
  2. Records all contributing proposers in the ``proposer_chain`` feature.
  3. Boosts score when multiple independent proposers agree (multi-signal
     confirmation — exactly the "at least two structural signals agree" rule).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
from dataclasses import asdict, dataclass
import re as _re

from claim_graph import Claim
from discovery_trace import trace_call, trace_card, trace_proposal_ranks


@dataclass(frozen=True)
class _NumericClaim(Claim):
    numeric_role: str = "unknown"
    comparable: bool = False
    numeric_tokens: tuple = ()
    category_scope: tuple = ()
    selected_raw: str = ""
    original_value: Any = None

from candidate_proposals import (
    CandidateProposal,
    _span_overlap,
    _dedup_key_lexical,
    LLM,
)

# Multi-proposer boost: each additional agreeing proposer adds this to the
# final score.
_MULTI_PROPOSER_BOOST = 0.12


def _proposals_overlap(a: CandidateProposal, b: CandidateProposal) -> bool:
    """True if two proposals share the same sentence spans (any overlap)."""
    return (
        _span_overlap(a.claim_a_span, b.claim_a_span) > 0
        and _span_overlap(a.claim_b_span, b.claim_b_span) > 0
    )


def merge_proposals(
    all_proposals: List[CandidateProposal],
    max_candidates: int = 20,
    discovery_trace=None,
) -> List[CandidateProposal]:
    """Merge proposals from multiple proposers into a single ranked list.

    Deduplicates on sentence-pair overlap (not exact id match — small offset
    shifts between proposers are common).  For each cluster, keeps the
    highest-scoring proposal and annotates it with the full proposer chain.
    """
    if not all_proposals:
        return []

    # Sort by score descending so the first in each cluster is the "primary".
    sorted_props = sorted(all_proposals, key=lambda p: p.proposal_score, reverse=True)

    clusters: List[Dict[str, Any]] = []  # {"primary": CandidateProposal, "proposers": [...], "max_score": float}

    for rank, prop in enumerate(sorted_props, 1):
        trace_call(discovery_trace, "record_proposal", "merge_pre", prop,
                   extra={"rank": rank, "pre_id": prop.proposal_id})
        merged = False
        for cluster in clusters:
            if _proposals_overlap(prop, cluster["primary"]):
                cluster["proposers"].add(prop.proposer)
                cluster["max_score"] = max(cluster["max_score"], prop.proposal_score)
                cluster["members"].append(prop.proposal_id)
                trace_call(discovery_trace, "record_proposal", "merge", prop,
                           status="merged", reason="sentence_pair_overlap",
                           extra={"pre_id": prop.proposal_id,
                                  "post_id": cluster["primary"].proposal_id,
                                  "merged_to": cluster["primary"].proposal_id,
                                  "survivor_id": cluster["primary"].proposal_id})
                merged = True
                break
        if not merged:
            clusters.append({
                "primary": prop,
                "proposers": {prop.proposer},
                "max_score": prop.proposal_score,
                "members": [prop.proposal_id],
            })

    # Build final list: boost multi-proposer clusters and rank.
    results: List[CandidateProposal] = []
    for cluster in clusters:
        primary = cluster["primary"]
        chain = sorted(cluster["proposers"])
        n_proposers = len(chain)

        # Boost: multi-proposer agreement is a strong structural signal.
        boosted_score = min(
            1.0,
            cluster["max_score"] + (n_proposers - 1) * _MULTI_PROPOSER_BOOST,
        )

        # Create a new proposal with boosted score and enriched features.
        enriched = CandidateProposal(
            proposal_id=primary.proposal_id,
            source_document_id=primary.source_document_id,
            claim_a_span=primary.claim_a_span,
            claim_b_span=primary.claim_b_span,
            claim_a_text=primary.claim_a_text,
            claim_b_text=primary.claim_b_text,
            proposer=chain[0],  # primary proposer
            proposal_score=round(boosted_score, 3),
            features=dict(primary.features),
        )
        enriched.features["proposer_chain"] = chain
        enriched.features["n_proposers"] = n_proposers
        enriched.features["original_score"] = primary.proposal_score
        # Keep the existing card attribution contract; all merge edges live in
        # telemetry, including identities discarded before the final cap.
        trace_call(discovery_trace, "record_proposal", "merge_post", enriched,
                   extra={"pre_ids": cluster["members"], "post_id": enriched.proposal_id,
                          "survivor_id": enriched.proposal_id})
        results.append(enriched)

    # Final sort.
    results.sort(key=lambda p: p.proposal_score, reverse=True)
    trace_proposal_ranks(discovery_trace, "merge_cap", results, cap=max_candidates)
    return results[:max_candidates]


# =====================================================================
# V4.2: Relation-first proposal gate (proposal eligibility, not verdict)
# =====================================================================
# After a `CandidateProposal` has been converted to typed `Claim` objects,
# call the relation-first gate.  A rejected proposal is traced but does NOT
# create an InsightCard for the contradiction funnel.
# =====================================================================

# Import the V4.2 relation-first gate.
from relation_first_gate import proposal_is_contradiction_eligible


# ---- V4.2 typed-claim builder (gate metadata only, never a verdict) ----
_PREDICATE_SIGNALS = {
    "target": ("target", "ambition", "goal", "objective"),
    "requirement": ("require", "requirement", "mandate"),
    "funding": ("fund", "invest", "spend", "grant", "allocation", "budget"),
    "capacity": ("capacity", "gw", "mw", "twh"),
    "count": ("count", "jobs", "households", "installations", "homes", "units"),
    "value": ("value", "amount", "total", "revenue", "figure"),
}
_PREDICATE_WORD_MAP = {w: p for p, ws in _PREDICATE_SIGNALS.items() for w in ws}
_BROAD_SCOPE = {"national", "country", "population", "total", "great britain", "uk"}
_NARROW_SCOPE = {"capital-city", "capital", "children", "regional", "local", "england", "municipal"}


def _extract_predicate(text: str) -> str:
    low = (text or "").lower()
    for word, pred in _PREDICATE_WORD_MAP.items():
        if _re.search(r"\b" + _re.escape(word) + r"\w*", low):
            return pred
    return "value"


def _extract_subject(text: str) -> str:
    m = _re.search(r"\b([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*)\b", (text or "")[:200])
    if m:
        return m.group(1)
    return ""


def _extract_number(text: str):
    selected, _, _ = _numeric_source(text)
    return selected.get("value") if selected else None


def _numeric_source(text, value_feat=None, raw_feat=""):
    """Resolve only evidenced quantities; explicit features cannot bypass roles."""
    from deterministic_miner import _extract_numbers_from_sentence
    from numeric_roles import classify_numeric_role, is_comparable_numeric_role
    tokens = []
    categories = set()
    category_label = ""
    for original in _extract_numbers_from_sentence(text or ""):
        token = dict(original)
        start, end = token.get("start", -1), token.get("end", -1)
        # Re-evaluate source context even if features supplied a numeric value.
        role = classify_numeric_role(text, start, end)
        token.update(numeric_role=role, comparable=is_comparable_numeric_role(role))
        tokens.append(token)
        if role == "categorical":
            digit = _re.search(r"\d", text[start:end])
            digit_start = start + digit.start() if digit else start
            label = _re.search(r"([A-Za-z]+)\s*[:#.-]?\s*$", text[:digit_start])
            if label and label.group(1).casefold() not in {"and", "or", "to"}:
                category_label = label.group(1).casefold()
            categories.add((category_label, token["value"]))
    quantities = [n for n in tokens if n["comparable"]]
    if value_feat is not None:
        quantities = [n for n in quantities if n.get("value") == value_feat]
    if raw_feat:
        matches = [n for n in quantities if n.get("raw", "").strip() == raw_feat.strip()]
        if matches:
            quantities = matches
        elif value_feat is not None:
            # A mismatched raw reference must not borrow an unrelated quantity.
            quantities = []
    selected = quantities[0] if quantities else None
    return selected, tuple(tokens), tuple(sorted(categories))


def _extract_year(text: str):
    from deterministic_miner import _extract_numbers_from_sentence
    for n in _extract_numbers_from_sentence(text or ""):
        if n.get("is_year"):
            return n.get("value")
    # Role-aware extraction already covers year tokens. A regex fallback here
    # would turn a rejected year-like quantity (e.g. 1900 households) back into
    # a temporal label.
    return None


def _classify_gate_unit(text: str) -> str:
    low = (text or "").lower()
    def has_token(pattern: str) -> bool:
        return bool(_re.search(pattern, low))

    if "%" in low or has_token(r"\bpercent\b"):
        return "percent"
    if has_token(r"\b(?:gw|mw|kw|twh|mwh)\b"):
        return "capacity"
    # Use boundaries (plus the common MtCO2 spelling).  Substring matching
    # turns words such as "MTEF" into a false mass unit.
    if has_token(r"\b(?:mt|kt|gt)(?:co2e?)?(?:/year)?\b"):
        return "mass"
    if any(symbol in low for symbol in ("£", "$", "€", "₹")) or has_token(
        r"\b(?:billion|million|thousand|bn|tn|usd|eur|gbp|inr)\b"
    ) or has_token(r"\d\s*[mbk]\b"):
        return "currency"
    return "count"


def _gate_scope_kind(feat, text: str) -> str:
    w = ((feat or {}).get("scope_word") or "").lower()
    low = (text or "").lower()
    if w in _BROAD_SCOPE or any(k in low for k in ("national", "country", "population", "total", "uk")):
        return "broad"
    if w in _NARROW_SCOPE or any(k in low for k in ("capital", "children", "regional", "local", "england")):
        return "narrow"
    return ""


def _typed_side_claim(prop, text, value_feat, raw_feat, year_feat, scope_feat, side, subject):
    """Build one typed Claim for a side of a proposal (gate metadata only)."""
    from claim_graph import Claim, Scope, TemporalScope
    selected, tokens, categories = _numeric_source(text, value_feat, raw_feat)
    value = selected["value"] if selected else None
    raw = selected["raw"] if selected else ""
    year = year_feat if year_feat is not None else _extract_year(text)
    # Preserve the prior unit-context contract when a proposer did not supply
    # a raw amount; selecting a quantity must not erase its GW/%/currency unit.
    unit = _classify_gate_unit(raw_feat or text) if selected else None
    kind = _gate_scope_kind(scope_feat, text)
    geo = "national" if kind == "broad" else ("subnational" if kind == "narrow" else "")
    base = scope_feat or {}
    low = (text or "").lower()
    if base.get("conditional_modality") or _re.search(r"\b(could|may|might|scenario|subject to)\b", low):
        modality = "conditional"
    elif base.get("momentum_modality") or _re.search(r"\b(will|shall|must|committed|require)\b", low):
        modality = "committed"
    else:
        modality = "asserted"
    span_a, span_b = prop.claim_a_span, prop.claim_b_span
    start = span_a[0] if side == "a" else span_b[0]
    end = span_a[1] if side == "a" else span_b[1]
    category_key = ",".join(f"{label}:{number:g}" for label, number in categories)
    return _NumericClaim(
        id=f"gate_{prop.proposal_id}_{side}",
        subject=subject + (f"|category:{category_key}" if category_key else ""),
        predicate=_extract_predicate(text),
        value=value,
        unit=unit,
        scope=Scope(geography=geo, programme=category_key or None),
        temporal_scope=TemporalScope(as_of_year=year),
        modality=modality,
        source_document_id=prop.source_document_id,
        source_start=start,
        source_end=end,
        source_quote=text,
        extraction_method="proposer_typed",
        extraction_confidence=0.0,
        numeric_role=selected["numeric_role"] if selected else (tokens[0]["numeric_role"] if tokens else "unknown"),
        comparable=bool(selected), numeric_tokens=tokens, category_scope=categories,
        selected_raw=raw, original_value=value_feat,
    )


def proposal_to_typed_claims(prop):
    """Return (claim_a, claim_b) typed Claims for relation-gating a proposal."""
    feats = prop.features or {}
    ta, tb = prop.claim_a_text, prop.claim_b_text
    shared = feats.get("shared_entities")
    if isinstance(shared, list) and shared:
        subject = ",".join(str(x) for x in shared[:2])
    else:
        subj_a, subj_b = _extract_subject(ta), _extract_subject(tb)
        subject = subj_a if (subj_a and subj_a == subj_b) else (subj_a or subj_b or "shared_fact")
    ca = _typed_side_claim(prop, ta, feats.get("value_a"), str(feats.get("raw_a") or ""),
                           feats.get("year_a"), feats.get("scope_a"), "a", subject)
    cb = _typed_side_claim(prop, tb, feats.get("value_b"), str(feats.get("raw_b") or ""),
                           feats.get("year_b"), feats.get("scope_b"), "b", subject)
    return ca, cb


# =====================================================================
# Adapter: CandidateProposal -> InsightCard
# =====================================================================
# Converts a merged, guard-passed CandidateProposal into an InsightCard
# that flows through the EXISTING gates/judge/dedup pipeline unchanged.
# This is the canonical representation boundary: after this point,
# the v4 proposer layer is indistinguishable from any other card source.
# =====================================================================

def _record_trace(discovery_trace, stage, item, *, status="observed", reason="", extra=None):
    if discovery_trace is None:
        return
    try:
        if hasattr(discovery_trace, "record_proposal") and item is not None and hasattr(item, "claim_a_text"):
            trace_call(discovery_trace, "record_proposal", stage, item, status=status, reason=reason, extra=extra)
        elif hasattr(discovery_trace, "record_card") and item is not None and hasattr(item, "title"):
            trace_card(discovery_trace, stage, item, status=status, reason=reason, extra=extra)
    except Exception:
        pass


def _proposal_shape_rejection(prop: CandidateProposal):
    """Classify obvious source-shape noise before numeric relation inference."""
    a_start, a_end = prop.claim_a_span
    b_start, b_end = prop.claim_b_span
    if max(a_start, b_start) < min(a_end, b_end):
        return ("overlapping_source_spans",
                "candidate spans overlap; the pair does not contain two independent source passages")

    def heading_key(value):
        text = _re.sub(r"^\s*(?:line of effort\s+\d+\s*[:.-]?\s*)", "", str(value or ""), flags=_re.I)
        text = _re.sub(r"^\s*\d+[.)]\s*", "", text)
        return _re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()

    raw_a, raw_b = str(prop.claim_a_text or ""), str(prop.claim_b_text or "")
    key_a, key_b = heading_key(raw_a), heading_key(raw_b)
    heading_like = lambda value: (
        bool(_re.match(r"^\s*(?:line of effort\s+\d+|\d+[.)])", value, _re.I))
        or (value.strip().isupper() and len(value.split()) >= 3)
    )
    if key_a and key_a == key_b and (heading_like(raw_a) or heading_like(raw_b)):
        return ("duplicate_heading",
                "both spans express the same heading after numbering and typography normalization")

    ordinal = _re.compile(r"^\s*(?:line of effort|pillar|strategic objective|objective)\s+\d+\s*[:.-]", _re.I)
    if ordinal.search(raw_a) and ordinal.search(raw_b):
        return ("structural_label_pair",
                "numbered structural labels are categories, not measured quantities")
    return None


def proposal_to_insight_card(
    prop: CandidateProposal, discovery_trace=None,
) -> "InsightCard":
    """Convert a guard-passed CandidateProposal into an InsightCard.

    Preserves all provenance:
      - claim_a_span / claim_b_span  -> stored on _structural_claim_*
      - proposer                       -> agent_id + description
      - proposal_score                 -> _confidence_score
      - feature evidence               -> _evidence_excerpt + features

    The downstream pipeline (deterministic_finding_gate, judge,
    evidence gate, dedup) operates exactly as it does for cards
    produced by the deterministic miner or LLM extraction.
    """
    from contradiction_logic import InsightCard
    # ---- V4.2: build typed Claims and run the relation-first gate ----
    # The gate is a proposal-eligibility filter, NOT a contradiction decision.
    # A non-eligible proposal is traced and dropped here; it never becomes a
    # card in the contradiction funnel. Downsream grounding/semantic/judge
    # still apply to everything the gate allows.
    claim_a, claim_b = proposal_to_typed_claims(prop)
    trace_call(discovery_trace, "record_claim", "typed_claim_a", claim_a, extra={"proposal_id": prop.proposal_id})
    trace_call(discovery_trace, "record_claim", "typed_claim_b", claim_b, extra={"proposal_id": prop.proposal_id})

    shape_rejection = _proposal_shape_rejection(prop)
    if shape_rejection:
        from relation_first_gate import RelationGateResult
        _rule, _reason = shape_rejection
        _gate = RelationGateResult(False, "unknown", _reason, _rule)
    elif not claim_a.comparable or not claim_b.comparable:
        from relation_first_gate import RelationGateResult
        if prop.proposer == "numeric_structural":
            _gate = RelationGateResult(
                False, "unknown",
                "numeric proposal contains structural labels rather than two comparable measured quantities",
                "noncomparable_numeric_role",
            )
        else:
            _gate = RelationGateResult(
                False, "unknown",
                "non-numeric proposer pair is not eligible for the numeric contradiction gate",
                "non_numeric_pair_not_eligible",
            )
    else:
        _gate = proposal_is_contradiction_eligible(claim_a, claim_b, prop.evidence_text)
    normalized = {"claim_a": asdict(claim_a), "claim_b": asdict(claim_b),
                  "allowed": bool(_gate.allowed), "relation": _gate.relation,
                  "reason": _gate.reason, "rule": _gate.rule}
    trace_call(discovery_trace, "record_proposal", "relation_gate", prop,
               status="kept" if _gate.allowed else "rejected", reason=_gate.reason,
               extra={**normalized, "normalized_relation": normalized})
    if not _gate.allowed:
        # Trace-only; DO NOT create an InsightCard for contradiction flow.
        return None

    # Continue with InsightCard creation for allowed proposals
    claim_a_text = prop.claim_a_text
    claim_b_text = prop.claim_b_text
    features = prop.features or {}

    title = f"Conflicting figures in same context: {claim_a_text} vs {claim_b_text}"
    description = (
        f"The document states '{claim_a_text}' and '{claim_b_text}', citing "
        f"different values for what appears to be the same policy fact "
        f"(proposed by {prop.proposer}, score {prop.proposal_score:.2f})."
    )
    why_dangerous = (
        f"Two statements describe the same subject with different numeric "
        f"values, creating regulatory and investment uncertainty. "
        f"Proposer agreement: {features.get('n_proposers', 1)} signal(s) "
        f"from {', '.join(features.get('proposer_chain', [prop.proposer]))}."
    )

    # ---- V4.1 provenance (2026-09-11): replace the hardcoded internal_structural
    # / verified_moderate auto-pass with structured origin tracking.  The
    # candidate_origin identifies which proposer generated the card so downstream
    # consumers (gates, judge, diagnostic) can apply the correct contract.
    # Canonical origin tokens map from the proposer constants (candidate_proposals
    # package): llm / numeric_structural / lexical_similarity / entity_pairing.
    _PROPOSER_ORIGIN_MAP = {
        "numeric_structural": "numeric",
        "lexical_similarity": "lexical",
        "entity_pairing": "entity",
        "table_row": "table_row",
        "llm": "llm",
        "miner": "miner",
        "merged": "merged",
        "structural": "structural",
    }
    candidate_origin = _PROPOSER_ORIGIN_MAP.get(prop.proposer, "entity_pairing")

    _v2_gate_result = features.get("_v2_gate_result", "")
    _v4_gate_result = features.get("_v4_gate_result", "")

    card = InsightCard(
        title=title,
        description=description,
        real_world_anchor="",
        why_dangerous=why_dangerous,
        signal_type="validation_mismatch",
        source_chunk=f"{claim_a_text}\n{claim_b_text}",
    )
    # ---- V4.1 provenance: NO hardcoded _contradiction_type / _contradiction_strength ----
    # The card's _contradiction_type and _contradiction_strength will be set by the
    # downstream gate/judge pipeline exactly as every other proposer-born card.  This
    # restores the V2 contract: no auto-pass.  The origin field lets us trace where
    # each card came from and apply family-specific classifiers.
    card.candidate_origin = candidate_origin
    card._v2_gate_result = _v2_gate_result
    card._v4_gate_result = _v4_gate_result
    card._evidence_excerpt = prop.evidence_text
    card._confidence_score = round(prop.proposal_score * 100, 2)
    card.agent_id = f"proposer:{prop.proposer}"
    card._miner_source = f"v4_proposal:{prop.proposer}"
    card._miner_context_similarity = features.get(
        "context_similarity", features.get("jaccard", 0.0)
    )
    card._structural_entity = features.get("shared_entities", [""])[0] if isinstance(features.get("shared_entities"), list) else ""
    card._structural_claim_a = {
        "raw": claim_a.selected_raw,
        "value": claim_a.value,
        "pos": next(n["start"] for n in claim_a.numeric_tokens if n["comparable"] and n["raw"] == claim_a.selected_raw) + prop.claim_a_span[0],
        "numeric_role": claim_a.numeric_role, "comparable": claim_a.comparable,
    }
    card._structural_claim_b = {
        "raw": claim_b.selected_raw,
        "value": claim_b.value,
        "pos": next(n["start"] for n in claim_b.numeric_tokens if n["comparable"] and n["raw"] == claim_b.selected_raw) + prop.claim_b_span[0],
        "numeric_role": claim_b.numeric_role, "comparable": claim_b.comparable,
    }
    card.normalized_relation = normalized
    # Record the proposal identifiers and features for attribution/regression isolation.
    # Prefer the merged feature list when present (multi-proposer merges), but never
    # drop to an empty list: proposal_ids is the only link back to the proposal that
    # produced this card, so an empty value makes the trace's proposal -> card edge
    # unreconstructable. Features may not carry the key on the single-proposer path.
    _merged_ids = [str(i) for i in (features.get("proposal_ids") or []) if i]
    card.proposal_ids = _merged_ids or [str(prop.proposal_id)]
    card.proposal_features = features.get("proposal_features", {})
    card_id = trace_card(discovery_trace, "card_created", card)
    _record_trace(discovery_trace, "proposal_to_card", prop,
                  extra={"card_id": card_id, "survivor_id": card_id})
    return card


# =====================================================================
# Integration wrapper: proposers -> merge -> guard filter
# =====================================================================

def propose_and_filter(
    doc_text: str,
    doc_id: str = "doc",
    max_proposals: int = 20,
    discovery_trace=None,
):
    """Run all v4 proposers, merge, apply structural guards, return cards.

    Returns (kept_proposals, proposal_counts) where:
      - kept_proposals: List[CandidateProposal] surviving should_reject
      - proposal_counts: dict proposer_name -> n_proposals (pre-merge)

    This is the single entry point for integrating v4 into app.py.
    """
    from candidate_proposals import NUMERIC, LEXICAL, ENTITY
    from candidate_proposals.numeric import numeric_propose
    from candidate_proposals.lexical import lexical_propose
    from candidate_proposals.entity import entity_propose
    from candidate_proposals.guards import should_reject

    # --- Run all proposers (recall-aggressive, no LLM) ---
    numeric_props = numeric_propose(doc_text, doc_id, discovery_trace=discovery_trace)
    lexical_props = lexical_propose(doc_text, doc_id, discovery_trace=discovery_trace)
    entity_props = entity_propose(doc_text, doc_id, discovery_trace=discovery_trace)
    for proposals in (numeric_props, lexical_props, entity_props):
        trace_proposal_ranks(discovery_trace, "proposer_cap", proposals, cap=max_proposals)
    numeric_props = numeric_props[:max_proposals]
    lexical_props = lexical_props[:max_proposals]
    entity_props = entity_props[:max_proposals]

    proposal_counts = {
        NUMERIC: len(numeric_props),
        LEXICAL: len(lexical_props),
        ENTITY: len(entity_props),
    }
    if discovery_trace is not None:
        for proposer, proposals in ((NUMERIC, numeric_props), (LEXICAL, lexical_props), (ENTITY, entity_props)):
            for proposal in proposals:
                trace_call(discovery_trace, "record_proposal", "proposer", proposal, extra={"proposer_name": proposer})

    all_proposals = numeric_props + lexical_props + entity_props

    if not all_proposals:
        return [], proposal_counts

    # --- Merge (dedup + multi-proposer boost) ---
    merged = merge_proposals(all_proposals, max_candidates=max_proposals, discovery_trace=discovery_trace)

    # --- Apply structural guards (reject impossible pairs) ---
    kept = []
    for prop in merged:
        reject, flags = should_reject(prop)
        trace_call(discovery_trace, "record_proposal", "structural_guard", prop,
                   status="rejected" if reject else "kept",
                   reason=",".join(key for key, value in flags.items() if value) if reject else "",
                   extra={"flags": flags, "reject": reject,
                          "dropped_id": prop.proposal_id if reject else None,
                          "survivor_id": None if reject else prop.proposal_id})
        if reject:
            continue
        kept.append(prop)

    return kept, proposal_counts
