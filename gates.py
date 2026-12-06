"""Pure-logic scoring/gating functions for HorizonSeed.

Moved out of app.py (2026-09-11) so they can be imported and unit-tested
without a running Streamlit session.  Every function here is a pure
function of (card, evidence, config) — no st.* calls, no session state.

Dependencies are one-way: gates -> contradiction_logic and qualitative_relation.
"""
import re
import unicodedata
from typing import Optional, Set

from contradiction_logic import (
    apply_signal_type_confidence_cap,   # re-exported for test convenience
    _structural_evidence_valid,
    PROPER_TOKEN_STOPWORDS,
    extract_number_claims,
    _verbatim_positions,
    find_antonym_evidence,
    is_scope_breakdown_pair,
)
from qualitative_relation import find_normalized_source_span


# ============================================================
# Generic-entity blocklist and constants (from HermesHorizon).
# ============================================================

GENERIC_ENTITY_BLOCKLIST = {
    "government", "uk government", "hm government", "united kingdom",
    "beis", "ons", "office for national statistics", "dit",
    "industry", "sector", "economy", "strategy", "policy", "plan",
    "climate change", "emissions", "carbon", "transport", "energy",
    "environment", "net zero", "biodiversity", "renewables", "heat",
    "offshore wind", "ukri", "peatland", "woodland", "forestry",
    "net zero strategy", "build back greener", "build back better",
    "nuclear", "wind", "solar", "green growth", "energy security",
    "levelling up", "industrial strategy",
}

FALSE_POSITIVE_TITLE_PHRASES = {
    "net zero strategy",
    "build back greener",
    "heat network transformation programme",
}

RHETORICAL_HEDGE_MARKERS = [
    "while acknowledging", "will be balanced",
    "is expected to be reconciled", "subject to further consultation",
    "will be kept under review", "in due course", "where appropriate",
    "as appropriate", "will need to be carefully managed",
    "recognises the need to balance", "seeks to balance",
]

EXTERNAL_CRITIQUE_MARKERS = [
    "fragmented grant schemes", "mismatch between subsidy size",
    "under-funded storage", "funding shortfall", "insufficient funding",
    "too small to meet", "does not quantify", "fails to consider",
    "ignores the need", "underfunded", "not enough funding",
]

_AGENT_ATTRIBUTION_MARKERS = [
    "according to", "research indicates", "research suggests",
    "analysis suggests", "analysis indicates", "experts argue",
    "experts suggest", "analysts argue", "analysts suggest",
    "studies suggest", "studies indicate", "the report argues",
    "the analysis argues", "commission on", "commission argues",
    "the authors argue", "the authors suggest",
]


def _entity_is_blocked(entity_lower: str) -> bool:
    """Word-boundary blocklist check on an already-lowercased entity."""
    for blocked in GENERIC_ENTITY_BLOCKLIST:
        if re.search(r"\b" + re.escape(blocked) + r"\b", entity_lower):
            return True
    return False


def _card_blocked(title, description):
    """True if a card's title/description contains a curated false-positive phrase."""
    t = (title or "").lower()
    d = (description or "").lower()
    for phrase in FALSE_POSITIVE_TITLE_PHRASES:
        pl = phrase.lower()
        if pl in t or pl in d:
            return True
    return False


def _is_rhetorical_hedge(card) -> bool:
    """PRIORITY-6 FIX: drop cards whose 'contradiction' is really just a
    policy tension the document itself already flags and hedges around."""
    text = f"{card.title} {card.description} {card.why_dangerous}".lower()
    return any(marker in text for marker in RHETORICAL_HEDGE_MARKERS)


# ============================================================
# FIX (2026-09-09): Self-reconciliation gate for LLM-generated cards.
# ============================================================

_SELF_RECONCILIATION_MARKERS = (
    "includes areas not covered",
    "includes areas not",
    "figures updated",
    "different scope",
    "not directly comparable",
    "methodology differs",
    "methodology has",
    "revised estimate",
    "superseded by",
    "excludes",
    "on a like-for-like basis",
    "not on a like-for-like",
    "revised since",
    "updated since",
    "since revised",
    "not intended to be",
    "not meant to be",
    "not designed to be",
    "covers a broader",
    "broader definition",
    "narrower definition",
    "wider scope",
    "narrower scope",
    "different methodology",
    "using a different",
    "not a direct comparison",
    "no direct comparison",
)


def override_signal_type(card, current_signal):
    text = f"{card.title} {card.description}".lower()
    if current_signal == "extinction_hotspot":
        if any(k in text for k in ["fund", "shortfall", "underfund", "budget", "finance", "allocation", "leverage", "subsidy"]):
            return "orphan_artifact"
        if any(k in text for k in ["accounting", "emissions accounting", "territorial", "consumption", "metrics", "baseline", "conflating"]):
            return "validation_mismatch"
        if any(k in text for k in ["competing", "trade-off", "market neutrality", "targets", "specific technologies"]):
            return "value_tension"
        if any(k in text for k in ["depends", "dependent on", "requires", "external condition", "prerequisite"]):
            return "precondition_dependency"
    if current_signal in ("orphan_artifact", "value_tension"):
        if any(k in text for k in ["accounting", "baseline", "headroom", "metric",
                                    "figure", "discrepancy", "conflating", "double-count"]):
            return "validation_mismatch"
    return current_signal


def _apply_judge_evidence_gates(insight, model_score: float) -> float:
    evidence = insight._evidence_excerpt or ""
    if not evidence.strip():
        return min(model_score, 0.3)

    # ---- V4.1: Non-contradiction family gate (deterministic, no API) ----
    # For proposer-born cards, run the deterministic family classifier
    # BEFORE any other gate.  Cards flagged as non-contradiction families
    # get a near-zero cap immediately, preventing any downstream gate from
    # resurrecting them.
    _family = classify_non_contradiction_family(insight)
    if _family:
        return min(model_score, 0.05)

    if getattr(insight, "_contradiction_type", "") == "internal_structural":
        struct_claims = [c for c in extract_number_claims(
            f"{insight.title} {insight.description} {insight.why_dangerous}")[:4] if c.get("raw")]
        if struct_claims and not all(
            _verbatim_positions(c["raw"], evidence) for c in struct_claims):
            return min(model_score, 0.20)

    # ---- V4.1 IRRELEVANT anchor cap (TIGHTENED) ----
    # Original: only capped non-internal cards because internal cards use the
    # document as their own anchor.  BUT proposer-born "internal" cards often
    # use self-reinforcing same-programme data under different scopes — the
    # classifier labels them "internal" (self-contradicting) when they are
    # really scope-split pairs.  For these, the anchor IS irrelevant: the
    # document doesn't contradict itself, it just has a total and a component.
    # Fix: apply the IRRELEVANT cap to ALL cards, but use a softer floor for
    # proven-internal cards (those with evidence-verified dual numeric claims
    # verbatim in the evidence excerpt) and a hard floor for proposer-born
    # cards whose anchor support is IRRELEVANT.
    _anchor = getattr(insight, "_anchor_support", "")
    if _anchor == "IRRELEVANT":
        _origin = getattr(insight, "candidate_origin", "") or ""
        # Any non-llm/non-miner card (incl. empty/unknown provenance) with an
        # IRRELEVANT anchor gets the hard cap: IRRELEVANT evidence must never
        # become a verified contradiction, regardless of judge score.
        if _origin not in ("llm", "miner"):
            return min(model_score, 0.20)
        _is_internal = getattr(insight, "_contradiction_type", "") in ("internal", "internal_structural")
        if not _is_internal:
            return min(model_score, 0.20)
    card_text = f"{insight.title} {insight.description} {insight.why_dangerous}"
    claims = extract_number_claims(card_text)
    if claims and not any(_verbatim_positions(c["raw"], evidence) for c in claims[:4]):
        return min(model_score, 0.50)
    return model_score


def _has_direct_doc_grounding(card, doc_text):
    claim_text = f"{card.title} {card.description} {card.why_dangerous}"
    if find_antonym_evidence(doc_text, claim_text):
        return True
    claims = extract_number_claims(claim_text)
    return sum(1 for c in claims[:4] if _verbatim_positions(c["raw"], doc_text)) >= 2


def _normalize_source_quote(text: str) -> str:
    """Normalize typography and whitespace only; never paraphrase evidence."""
    value = unicodedata.normalize("NFKC", str(text or "")).casefold()
    value = value.translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "‑": "-"}))
    return re.sub(r"\s+", " ", value).strip()


def _quote_is_verbatim(quote: str, doc_text: str) -> bool:
    """Require a substantive quote to map to a contiguous source span.

    Keep matching exact after typography/whitespace normalization. The shared
    source-span matcher additionally handles known PDF furniture and the
    documented NDS OCR duplication. A terminal punctuation difference is
    tolerated because OCR/PDF extraction can change a sentence-final comma or
    full stop; no internal words are deleted or paraphrased.
    """
    raw_quote = str(quote or "").strip()
    normalized_quote = _normalize_source_quote(raw_quote)
    if len(normalized_quote) < 24:
        return False
    normalized_doc = _normalize_source_quote(doc_text)
    if normalized_quote in normalized_doc:
        return True

    # Normalize only the known OCR duplication documented for the NDS source.
    quote_variants = {
        raw_quote,
        re.sub(r"\\bwill\\s+do(?=\\s+not\\s+do\\b)", "will", raw_quote, flags=re.IGNORECASE),
    }
    for variant in quote_variants:
        # Sentence-final punctuation is not part of the substantive quotation.
        variant = re.sub(r"[\\s.,;:!?]+$", "", variant)
        if len(_normalize_source_quote(variant)) >= 24:
            if find_normalized_source_span(variant, doc_text) is not None:
                return True
    return False


def _has_dual_contradiction_grounding(card, doc_text) -> bool:
    # The previous gate ignored the two dedicated source-quote fields and only
    # checked numbers or a small antonym vocabulary. That discarded prose-only
    # contradictions even when both quoted passages were verbatim.
    quote_a = getattr(card, "source_quote_a", "") or ""
    quote_b = getattr(card, "source_quote_b", "") or ""
    # If either dedicated quote field is supplied, both sides must pass
    # exact normalized source matching. Numeric tokens elsewhere in the card
    # must not silently downgrade a paraphrased quote into "dual" grounding.
    if quote_a or quote_b:
        return (
            _quote_is_verbatim(quote_a, doc_text)
            and _quote_is_verbatim(quote_b, doc_text)
            and _normalize_source_quote(quote_a) != _normalize_source_quote(quote_b)
        )
    claim_text = f"{card.title} {card.description} {card.why_dangerous}"
    claims = extract_number_claims(claim_text)
    if len(claims) < 2:
        return False
    return sum(1 for c in claims[:4] if _verbatim_positions(c["raw"], doc_text)) >= 2


def _has_agent_attribution(card) -> bool:
    text = f"{card.title} {card.description} {card.why_dangerous}".lower()
    return any(m in text for m in _AGENT_ATTRIBUTION_MARKERS)


def should_filter_agent_attribution(card) -> bool:
    """Only suppress attributed prose when the card is an external critique.

    Internal contradictions are grounded in what the document itself says;
    phrases such as "according to the strategy" are normal source attribution,
    not evidence that the finding is an external critique.
    """
    if getattr(card, "finding_class", "contradiction") != "external_critique":
        return False
    return _has_agent_attribution(card)


def _numeric_role_consistent(card) -> bool:
    claims = extract_number_claims(
        f"{card.title} {card.description} {card.why_dangerous}")
    if len(claims) < 2:
        return True
    roles = getattr(card, "_mechanism_roles", set()) or set()
    role_names = {r.lower() for _e, r, _v in roles if isinstance(r, str)}
    if len(role_names) < 2:
        dims = {c.get("dimension") for c in claims[:2] if c.get("dimension")}
        if len(dims) == 2 and "currency" in dims:
            return False
        return True
    funding_like = {"funding", "fund", "budget", "finance", "allocation",
                    "leverage", "subsidy", "investment", "spending"}
    target_like = {"target", "capacity", "cap", "limit", "ambition",
                   "commitment", "pledge"}
    has_funding = bool(role_names & funding_like)
    has_target = bool(role_names & target_like)
    if has_funding and has_target:
        return False
    dims = {c.get("dimension") for c in claims[:2] if c.get("dimension")}
    if len(dims) == 2 and "currency" in dims:
        return False
    return True


def _is_scope_breakdown_card(card) -> bool:
    claim_text = f"{card.title} {card.description} {card.why_dangerous}"
    evidence = getattr(card, "_evidence_excerpt", "") or ""
    return is_scope_breakdown_pair(evidence, claim_text)


def _strip_prose(text: str) -> str:
    if not text:
        return text
    t = text.strip()
    first_obj = t.find('{')
    first_arr = t.find('[')
    starts = [i for i in (first_obj, first_arr) if i != -1]
    if not starts:
        return text
    start = min(starts)
    last_obj = t.rfind('}')
    last_arr = t.rfind(']')
    ends = [i for i in (last_obj, last_arr) if i != -1]
    end = max(ends) + 1 if ends else len(t)
    trimmed = t[start:end]
    if len(trimmed) < len(t) and (trimmed[:1] in '{[' and trimmed[-1:] in '}]'):
        return trimmed
    return text


def _card_claims_year_mismatched(card) -> bool:
    claims = extract_number_claims(
        f"{card.title} {card.description} {card.why_dangerous}")
    if len(claims) < 2:
        return False
    best_pair = None
    best_dist = float('inf')
    for i in range(len(claims)):
        for j in range(i + 1, len(claims)):
            a, b = claims[i], claims[j]
            dist = abs(a.get("start", 0) - b.get("start", 0))
            if dist < best_dist:
                best_dist = dist
                best_pair = (a, b)
    if not best_pair:
        return False
    year_a = best_pair[0].get("year")
    year_b = best_pair[1].get("year")
    if year_a is None or year_b is None:
        return False
    return year_a != year_b


def _looks_self_reconciled(evidence: str) -> bool:
    """Check whether the evidence excerpt contains language that explicitly
    reconciles or explains the difference between two numbers."""
    ev = (evidence or "").lower()
    return any(m in ev for m in _SELF_RECONCILIATION_MARKERS)


# ---- V4.1.1 (2026-09-15): Broader non-contradiction family signals ----
# The base classifier relied on explicit 4-digit years and a fixed set of
# scope-breakdown markers.  Benchmark FPs like "10% of GDP by the seventh
# year" vs "10% of GDP by the end of the decade" (same plan, STAGED horizon)
# and "$12B total envelope" vs "$3B regional tranche" (scope split) slipped
# through.  These helpers add conservative detectors that ONLY fire when the
# two claims reference DIFFERENT horizons or DIFFERENT scope/geography
# qualifiers — never when both sides are identical.

_ORDINAL_YEAR_RE = re.compile(
    r"(?:by|in|within|over|at)\s+(?:the\s+)?(?:first|second|third|fourth|"
    r"fifth|sixth|seventh|eighth|ninth|tenth|11th|12th|13th|14th|15th|16th|"
    r"17th|18th|19th|20th|[0-9]+(?:st|nd|rd|th)?)\s+year",
    re.IGNORECASE,
)
_DURATIVE_HORIZON_RE = re.compile(
    r"by\s+(?:the\s+)?end\s+of\s+(?:the\s+)?(?:decade|century|plan|period)|"
    r"by\s+(?:the\s+)?start\s+of\s+(?:the\s+)?(?:decade|century|plan|period)|"
    r"the\s+end\s+of\s+the\s+decade|"
    r"by\s+(?:the\s+)?end\s+of\s+(?:the\s+)?decade",
    re.IGNORECASE,
)


def _distinct_horizons_phrases(text_lower: str):
    """Return the set of distinct horizon qualifiers (ordinal years, durative
    end-of-plan/decade phrases, explicit years) that appear in a card's text.
    A genuine contradiction pairs the SAME horizon on both sides; a staged
    target or trajectory pairs DIFFERENT horizons."""
    found = set()
    for m in _ORDINAL_YEAR_RE.finditer(text_lower):
        found.add("ordinal:" + re.sub(r"\s+", " ", m.group(0)).strip())
    for m in _DURATIVE_HORIZON_RE.finditer(text_lower):
        found.add("durative:" + re.sub(r"\s+", " ", m.group(0)).strip())
    years = set(re.findall(r"\b(?:by|in|for|within)\s+(20\d{2})\b", text_lower))
    for y in sorted(years):
        found.add("year:" + y)
    return sorted(found)


def _card_claims_distinct_horizon(card) -> bool:
    """True when the card's claims reference two DIFFERENT time horizons
    (ordinal years, durative end-of-decade/plan, or explicit years).  This is
    the staged-target / trajectory signature and does NOT fire when both
    claims share one horizon (a genuine same-horizon contradiction)."""
    evidence = (getattr(card, "_evidence_excerpt", "") or "")
    text = f"{card.title} {card.description} {card.why_dangerous} {evidence}"
    horizons = _distinct_horizons_phrases(text.lower())
    if len(horizons) < 2:
        return False
    seen = set(h.split(":", 1)[1] for h in horizons)
    return len(seen) >= 2


_SCOPE_GEO_SPLIT_PAIRS = (
    # (broader qualifier, narrower/sub qualifier)
    (r"\btotal\s+(?:envelope|budget|fund|envelope|programme)\b", r"\bregional\b"),
    (r"\bnational\b", r"\bregional\b"),
    (r"\bnational\b", r"\bcapital(?:-city)?\b"),
    (r"\bnational\b", r"\blocal\b"),
    (r"\boverall\b", r"\bregional\b"),
    (r"\btotal population\b", r"\bamong\s+(?:children|people|adults|women|men|youth|pupils|patients)\b"),
    (r"\btotal\b", r"\btranche\b"),
)


def _split_claim_spans(evidence_lower: str):
    """Split structural evidence into per-claim spans.  Handles both the
    'CLAIM A:' / 'CLAIM B:' layout and newline-separated mirrored statements."""
    if not evidence_lower:
        return []
    spans = [s.strip() for s in re.split(r"\bclaim a:\s*|\bclaim b:\s*", evidence_lower) if s.strip()]
    if len(spans) >= 2:
        return spans[:2]
    # Newline-separated mirrored excerpt: split on the first two full lines.
    lines = [ln.strip() for ln in re.split(r"\n+", evidence_lower) if ln.strip()]
    if len(lines) >= 2:
        return lines[:2]
    return [evidence_lower]


def _card_claims_scope_or_geo_split(card):
    """Detect cards where the two claims reference DIFFERENT scopes,
    geographies, or denominators even though both numbers belong to the same
    programme (e.g. '$12B total envelope' vs '$3B regional tranche', or
    'capital-city bus' vs 'national bus strategy', or '90% among children' vs
    '70% across total population').  A genuine contradiction uses the SAME
    scope for both sides, so the split-markers must appear on DIFFERENT spans."""
    text = f"{card.title} {card.description} {card.why_dangerous}".lower()
    evidence = (getattr(card, "_evidence_excerpt", "") or "").lower()
    hay = f"{evidence} {text}"
    spans = _split_claim_spans(evidence)
    if len(spans) < 2:
        return None
    for broad, narrow in _SCOPE_GEO_SPLIT_PAIRS:
        b_idx = next((i for i, s in enumerate(spans) if re.search(broad, s)), None)
        n_idx = next((i for i, s in enumerate(spans) if re.search(narrow, s)), None)
        if (b_idx is not None and n_idx is not None and b_idx != n_idx
                and re.search(broad, hay) and re.search(narrow, hay)):
            return "scope_or_geography_split"
    return None


# ============================================================
# V4.1 (2026-09-11): Deterministic "non-contradiction family"
# classifier.  This is the reusable v2-contract gate for dual-gate
# tracing: given a candidate card, decide WITHOUT any API whether it
# belongs to a family that must NOT be emitted as a contradiction
# finding.  Returns "" when the card is a genuine contradiction
# candidate (keep), or a family token when it should be rejected:
#   - "programme_total":  a total that legitimately subsumes components
#   - "staged_target":    phased/milestone targets across different years
#   - "trajectory":       a current-state vs projected-path claim
#   - "self_reconciled":  the evidence explicitly explains the gap
#   - "dimension_mismatch": two claims measure different dimensions
#   - "same_value":       both claims carry the same numeric value
# ============================================================

_NON_CONTRADICTION_DIMENSION_PAIRS = {
    ("currency", "currency"),
    ("percentage", "percentage"),
    ("count", "count"),
    ("capacity", "capacity"),
}

_STAGED_TARGET_MARKERS = (
    "by 20", "by 203", "by 204", "by 205", "over the period",
    "interim", "milestone", "phase", "staged", "trajectory",
    "annual", "per year", "by year",
)

_TRAJECTORY_MARKERS = (
    "currently", "today", "projected", "expected to reach",
    "aims to reach", "is set to reach", "is planned to",
    "trajectory to", "path to", "roadmap", "forecast",
)


def _to_float(v) -> Optional[float]:
    """Safely coerce a numeric value (float, int, or parseable string)
    to float, or None if not coercible.  Never raises.

    Handles currency symbols (£/$/€), thousand-commas, leading/trailing
    whitespace, trailing '%', and magnitude suffixes (million/m/bn/b/k).
    """
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        s = str(v).strip()
        if not s:
            return None
        # Remove currency symbols and thousand-commas.
        s = s.replace(",", "").replace("£", "").replace("$", "").replace("€", "")
        if s.endswith("%"):
            s = s[:-1].strip()
        lower = s.lower()
        mult = 1.0
        for suffix, scalar in (
            (" billion", 1e9), ("billion", 1e9), ("trillion", 1e12),
            (" million", 1e6), ("million", 1e6), ("m", 1e6),
            ("k", 1e3), (" thousand", 1e3), ("thousand", 1e3),
            ("bn", 1e9),
        ):
            if lower.endswith(suffix):
                mult = scalar
                s = lower[: -len(suffix)].strip()
                break
        return float(s) * mult
    except (TypeError, ValueError):
        return None


def classify_non_contradiction_family(card) -> str:
    """Deterministically classify a proposer-born candidate into a
    non-contradiction family, or return "" to keep it as a candidate.

    This gate is deliberately conservative (high precision, may sacrifice
    recall).  It pairs with the tightening in `_apply_judge_evidence_gates`:
    a card flagged here is either dropped outright in the judge gate or
    capped to a near-zero score so it cannot surface as a high-confidence
    contradiction.
    """
    claim_a = getattr(card, "_structural_claim_a", None) or {}
    claim_b = getattr(card, "_structural_claim_b", None) or {}
    card_text = f"{card.title} {card.description} {card.why_dangerous}"
    card_lower = card_text.lower()
    evidence = (getattr(card, "_evidence_excerpt", "") or "").lower()

    # ---- Value source: prefer structural claims (proposer cards always
    # carry them); fall back to text extraction for cards without them. ----
    claims = extract_number_claims(card_text)
    _v_a = claim_a.get("value")
    _v_b = claim_b.get("value")
    value_a = _to_float(_v_a)
    value_b = _to_float(_v_b)
    if value_a is None and value_b is None:
        if len(claims) >= 2:
            value_a = _to_float(claims[0].get("value"))
            value_b = _to_float(claims[1].get("value"))
        else:
            # Fewer than two distinct numeric claims: a proposer over-promotion.
            return "no_dual_claim"

    # ---- same_value: both sides carry an identical numeric value. ----
    if (
        value_a is not None and value_b is not None
        and abs(value_a - value_b) < 1e-6
    ):
        return "same_value"

    # ---- dimension / unit mismatch ----
    if not claims:
        claims = extract_number_claims(card_text)
    dims = {c.get("dimension") for c in claims[:2] if c.get("dimension")}
    if len(dims) == 2 and ("currency" in dims or "percentage" in dims) and "count" in dims:
        return "dimension_mismatch"
    units = {c.get("unit") for c in claims[:2] if c.get("unit")}
    if len(units) == 2 and len(units & {"£", "$", "€", "%", "million", "billion"}) >= 1:
        return "dimension_mismatch"

    # ---- self_reconciled ----
    if _looks_self_reconciled(evidence):
        return "self_reconciled"

    # ---- staged_target: claims reference distinct milestone years under
    # a phased programme.  A target for 2030 and a different figure for
    # 2050 under the SAME programme is a staged trajectory, not a conflict.
    if _card_claims_year_mismatched(card):
        if any(m in card_lower for m in _STAGED_TARGET_MARKERS):
            return "staged_target"
        if any(m in card_lower for m in _TRAJECTORY_MARKERS):
            return "trajectory"

    # ---- staged_target (broad): claims reference DIFFERENT ordinal/durative
    # horizons of the SAME programme (e.g. 'by the seventh year' vs 'by the
    # end of the decade').  Distinct horizons are THE staged-target signature,
    # so fire directly; same-horizon pairs are genuine contradictions and are
    # NOT flagged here (this detector requires >=2 distinct horizon phrases).
    if _card_claims_distinct_horizon(card):
        return "staged_target"

    # ---- scoped / geography denominator mismatch: different unit scopes per claim
    # e.g., 'national total' vs 'regional tranche' or 'among children' vs 'total population'
    # Detect via claim span markers and pair the scopes on different spans.
    if _card_claims_scope_or_geo_split(card):
        return "scope_or_geography_split"

    # ---- programme_total: a headline total vs a component/scope figure
    # that the document frames as part of the whole (already covered by
    # is_scope_breakdown_pair in the pipeline, but re-checked here for the
    # deterministic v2-contract trace).
    if is_scope_breakdown_pair(evidence, card_text):
        return "programme_total"

    return ""


def _cross_topic_orphan_card(card) -> bool:
    """Conservative guard against LLM cards that pair TWO UNRELATED policy
    instruments/subjects under one orphan/shortfall narrative.

    Returns True only when BOTH the entity check AND the mechanism-role
    check agree the pairing is cross-subject.
    """
    evidence = (getattr(card, "_evidence_excerpt", "") or "").strip()
    if not evidence:
        return False

    m_a = re.search(r"CLAIM A:\s*(.*?)\s*CLAIM B:\s*", evidence, re.DOTALL)
    if m_a is not None:
        span_a = m_a.group(1).strip()
        m_b = re.search(r"CLAIM B:\s*(.*)", evidence, re.DOTALL)
        span_b = (m_b.group(1) if m_b else "").strip()
    else:
        m_a2 = re.search(r"CLAIM A:\s*(.*)", evidence, re.DOTALL)
        m_b = re.search(r"CLAIM B:\s*(.*)", evidence, re.DOTALL)
        span_a = (m_a2.group(1) if m_a2 else "").strip()
        span_b = (m_b.group(1) if m_b else "").strip()
    if not span_a or not span_b:
        return False

    def _meaningful_unique_entities(text: str) -> Set[str]:
        proper = set()
        proper.update(re.findall(r"\b[A-Z]{1,2}(?:&[A-Z]{1,2})?\b|\b[A-Z]{2,}\b", text))
        for m in re.finditer(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b", text):
            phrase = m.group(0).strip()
            if phrase.lower() not in PROPER_TOKEN_STOPWORDS:
                proper.add(phrase)
        proper.update(re.findall(r"\b(?:Wales|Scotland|England|Northern Ireland|UK|EU|UN|NHS|BBC|ONS|BEIS|CCC|HMT)\b", text))
        return {p for p in proper if p.lower() not in PROPER_TOKEN_STOPWORDS} - PROPER_TOKEN_STOPWORDS

    ent_a = _meaningful_unique_entities(span_a)
    ent_b = _meaningful_unique_entities(span_b)

    if not ent_a or not ent_b:
        return False
    if ent_a & ent_b:
        return False

    roles = getattr(card, "_mechanism_roles", set()) or set()
    role_entities = {e for e, _r, _v in roles if isinstance(e, str) and len(e.strip()) >= 2}
    if len(role_entities) < 2:
        return False
    low = {e.lower() for e in role_entities}

    def _subjects_overlap() -> bool:
        subs = [re.findall(r"[a-z0-9]+(?:&[a-z0-9]+)*|[a-z0-9]{4,}", s or "") for s in low]
        if len(subs) < 2:
            return True
        base = set(subs[0])
        if not base:
            return True
        for s in subs[1:]:
            if set(s) & base:
                return True
        return False

    return not _subjects_overlap()


# ============================================================
# Fix #3 / #4 (2026-09-02): CONSOLIDATED FINAL GATE PASS
# ============================================================

def apply_final_gates(insights, judge_weight: float = 0.40, debug_expander=None,
                      discovery_trace=None, trace_stage='final_gates'):
    """Single consolidated post-scoring gate. Verdict is a pure function of
    (card, evidence, judge_score) — see module comment above for the fixed
    step order and why this replaced three separate side-effect passes."""

    if discovery_trace is not None:
        from discovery_trace import trace_card, card_trace_id

        def snapshot(card):
            return {name: getattr(card, attr, None) for name, attr in (
                ("confidence_score", "_confidence_score"),
                ("confidence", "confidence"), ("judge_score", "_judge_score"),
                ("contradiction_strength", "_contradiction_strength"),
                ("evidence_excerpt", "_evidence_excerpt"),
                ("finding_class", "finding_class"), ("claim_relation", "claim_relation"),
            )}

        def changed(card, before, reason, status="demoted", extra=None):
            after = snapshot(card)
            if before != after:
                trace_card(discovery_trace, trace_stage, card, status=status,
                           reason=reason, extra={"before": before, "after": after,
                                                 **(extra or {})})

        for c in insights:
            trace_card(discovery_trace, f"{trace_stage}.input", c,
                       status="entered", extra=snapshot(c))

    # Step 1: judge weighting (blend judge score into confidence).
    for c in insights:
        j = getattr(c, "_judge_score", None)
        if j is None:
            continue
        if discovery_trace is not None:
            before = snapshot(c)
        verification_component = c._confidence_score * (1 - judge_weight)
        judge_component = (j * 100.0) * judge_weight
        c._confidence_score = max(0.0, min(100.0, verification_component + judge_component))
        c.confidence = "high" if c._confidence_score >= 80 else "medium" if c._confidence_score >= 50 else "low"
        if discovery_trace is not None:
            changed(c, before, "judge_weighting",
                    "demoted" if c._confidence_score < before["confidence_score"] else "updated",
                    {"judge_weight": judge_weight})

    # Step 2: structural-card demotion on independently-failed doc-only
    # verification.
    demoted = 0
    for c in insights:
        if getattr(c, "_contradiction_type", "") != "internal_structural":
            continue
        already_flagged = bool(getattr(c, "_structural_reject_reason", None))
        doc_only_ok = _structural_evidence_valid(c._evidence_excerpt or "", c)
        if already_flagged or not doc_only_ok:
            if discovery_trace is not None:
                before = snapshot(c)
            if c._contradiction_strength not in ("heuristic_weak",):
                demoted += 1
            c._contradiction_strength = "heuristic_weak"
            c._evidence_excerpt = ""
            c.confidence = "low"
            c._confidence_score = min(c._confidence_score, 30)
            if discovery_trace is not None:
                changed(c, before, "structural_doc_only_verification_failed", extra={
                    "structural_reject_reason": getattr(c, "_structural_reject_reason", None),
                    "already_flagged": already_flagged, "doc_only_ok": doc_only_ok,
                })
    if demoted and debug_expander:
        debug_expander.write(f"🛡️ apply_final_gates: demoted {demoted} structural card(s) with failed doc-only verification")

    # ---- V4.1 Step 2b: Non-contradiction family demotion (deterministic, no API) ----
    # Proposer-born cards that the deterministic classifier flags as
    # non-contradiction families (programme totals, staged targets,
    # trajectories, self-reconciled, dimension mismatches, same-value)
    # are demoted to low confidence with unverified strength.  This is
    # the second place the v2-contract gate is applied (first is in
    # _apply_judge_evidence_gates, which caps to 0.05).  The double
    # application ensures the gate fires even if a card bypasses the
    # judge gate.
    fam_demoted = 0
    for c in insights:
        # Signal cards have a separate, class-specific source contract and are
        # intentionally not dual-claim contradiction candidates.  Do not let
        # the contradiction-family classifier turn a validated signal into a
        # blank-evidence, low-score card after the main pipeline has accepted
        # it.
        if getattr(c, "_signal_proposal", None) is not None:
            continue
        _fam = classify_non_contradiction_family(c)
        if _fam:
            if discovery_trace is not None:
                before = snapshot(c)
            if c._contradiction_strength not in ("heuristic_weak", "unverified"):
                fam_demoted += 1
            c._contradiction_strength = "unverified"
            c._evidence_excerpt = ""
            c.confidence = "low"
            c._confidence_score = min(c._confidence_score, 10)
            if discovery_trace is not None:
                changed(c, before, "non_contradiction_family:" + _fam,
                        extra={"family": _fam})
            if debug_expander:
                debug_expander.write(f"🛡️ V4.1 family gate: demoted {c.title} (family={_fam})")
    if fam_demoted and debug_expander:
        debug_expander.write(f"🛡️ apply_final_gates: demoted {fam_demoted} proposer card(s) via non-contradiction family classifier")

    # Step 3: orphan_artifact cap re-asserted AFTER judge weighting.
    if discovery_trace is not None:
        before_cap = [(c, snapshot(c)) for c in insights]
    insights = apply_signal_type_confidence_cap(insights)
    if discovery_trace is not None:
        for c, before in before_cap:
            capped = (c._confidence_score != before["confidence_score"]
                      or c.confidence != before["confidence"])
            changed(c, before,
                    "delivery_risk_without_source_insufficiency" if capped else "finding_classification",
                    "demoted" if capped else "updated")

    # Step 4: evidence gate, applied LAST so nothing above can re-inflate.
    for c in insights:
        if not (c._evidence_excerpt or "").strip():
            if discovery_trace is not None:
                before = snapshot(c)
            c._confidence_score = min(c._confidence_score, 30)
            c._contradiction_strength = "unverified"
            c.confidence = "low"
            if discovery_trace is not None:
                changed(c, before, "empty_evidence_soft_cap")

    # Step 5: evidence hard gate — contradiction cards MUST have evidence.
    # INVARIANT: no source span = no contradiction.  This is not a score
    # adjustment; cards without evidence_excerpt are removed entirely when
    # their finding_class is "contradiction" (or unset, which defaults to
    # contradiction).  delivery_risk and external_critique cards keep the
    # softer Step 4 cap since they may legitimately use different evidence
    # structures.  The deterministic candidate miner (Stage 3) is expected
    # to feed this gate with properly-grounded candidates.
    if discovery_trace is not None:
        before_filter = insights
    insights = [
        c for c in insights
        if not (
            getattr(c, "finding_class", "contradiction") == "contradiction"
            and not (c._evidence_excerpt or "").strip()
        )
    ]

    if discovery_trace is not None:
        kept_ids = {id(c) for c in insights}
        for c in before_filter:
            kept = id(c) in kept_ids
            trace_card(discovery_trace, f"{trace_stage}.output", c,
                       status="kept" if kept else "dropped",
                       reason="" if kept else "contradiction_without_evidence",
                       extra={**snapshot(c), "survivor_id": card_trace_id(c) if kept else None,
                              "dropped_id": None if kept else card_trace_id(c)})

    return insights
