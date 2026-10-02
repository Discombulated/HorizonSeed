"""Structural candidate guards for HorizonSeed v4 proposer layer.

These are NOT contradiction decisions.  They reject a *candidate* for being
the wrong KIND of relationship before it wastes judge/reasoning budget:

  * ``trajectory``  - rising value across a later year = staged build-up
                      (supports/consistency), not a candidate for a value
                      contradiction.  This mirrors the proven max-year guard in
                      deterministic_miner.
  * ``dimension``   - mismatched value dimensions (capacity vs currency,
                      mass vs percent) never describe the same fact.
  * ``scope``       - different scope nouns (capital-city vs national,
                      children vs total population) describe different facts.

Applying these at the proposer layer preserves the recall-aggressive behaviour
(they rarely fire on genuine contradictions) while cutting structural clutter.
"""
from __future__ import annotations

import re
from typing import Dict, Optional, Tuple

from . import CandidateProposal

_TRAJ_YEAR_RE = re.compile(r"\b(19[5-9]\d|20[0-5]\d)\b")
_CAPACITY_UNITS = ("gw", "mw", "kw", "twh", "mwh")
_CURRENCY_UNITS = ("bn", "m", "k", "thousand", "million", "billion", "tn")
_CURRENCY_FREE_TEXT_UNITS = ("thousand", "million", "billion", "trillion", "eur",
                             "usd", "gbp", "inr", "jpy", "crore", "lakh")
_MASS_UNITS = ("mt", "kt", "gt", "kt", "mtco2e", "ktco2e", "gtco2e")
_PCT = "%"


def _extract_value_meta(prop: CandidateProposal) -> Tuple[Optional[float], Optional[int], str, str]:
    """Return (value, year, raw, unit) for both claims via features."""
    fa = prop.features or {}
    va = fa.get("value_a")
    vb = fa.get("value_b")
    raw_a = fa.get("raw_a") or ""
    raw_b = fa.get("raw_b") or ""
    unit_a = _classify_unit(raw_a)
    unit_b = _classify_unit(raw_b)
    ya = fa.get("year_a")
    yb = fa.get("year_b")
    return va, vb, ya, yb, unit_a, unit_b


def _classify_unit(raw: str, sent: str = "") -> str:
    """Classify a claim's value dimension from its raw string AND sentence.

    Raw-string scanning may use short attached suffixes ('m','k','bn') which
    are reliable there; free-text scanning only uses unambiguous full-token
    units and currency symbols to avoid false positives like 'm' in 'programme'.
    """
    low = (raw or "").lower().strip()
    sent_low = (sent or "").lower()
    if "%" in low or " percent" in sent_low:
        return _PCT
    # Capacity units are long/distinct enough to trust in free text.
    if any(re.search(r"\b" + re.escape(u) + r"\b", low) for u in _CAPACITY_UNITS) \
            or any(re.search(r"\b" + re.escape(u) + r"\b", sent_low) for u in _CAPACITY_UNITS):
        return "capacity"
    if re.search(r"\b(?:mt|kt|gt)(?:co2e?)?(?:/year)?\b", low) \
            or re.search(r"\b(?:mt|kt|gt)(?:co2e?)?(?:/year)?\b", sent_low):
        return "mass"
    if any(re.search(r"\b" + re.escape(u) + r"\b", low) for u in _CURRENCY_UNITS) \
            or any(re.search(r"\b" + re.escape(u) + r"\b", sent_low) for u in _CURRENCY_FREE_TEXT_UNITS) \
            or any(s in (sent or "") for s in ("£", "$", "€", "₹")):
        return "currency"
    return "other"


def _is_capacity_vs_currency(ua: str, ub: str) -> bool:
    return {ua, ub} == {"capacity", "currency"}


def _annual_gap_is_trajectory(va, ya, vb, yb) -> bool:
    """True when two dated values rise monotonically across later years."""
    try:
        if va is not None and vb is not None and ya is not None and yb is not None:
            if ya != yb:
                if ya < yb and vb > va:
                    return True
                if yb < ya and va > vb:
                    return True
    except (TypeError, ValueError):
        pass
    return False


def _coarse_year_from_prose(sent: str) -> Optional[int]:
    """Extract a coarse target year from prose like 'end of the decade' /
    'seventh year of the plan'.  Returns a comparable ordinal-ish int or None."""
    low = sent.lower()
    # '2030' spelled with digits
    for m in _TRAJ_YEAR_RE.finditer(sent):
        return int(m.group(1))
    if "end of the decade" in low or "end of decade" in low:
        return 2030
    if "seventh year" in low or "7th year" in low or "seventh year of the plan" in low:
        return 2027
    return None


def classify_structural(prop: CandidateProposal) -> Dict[str, bool]:
    """Classify the structural relationship of a candidate.

    Returns a dict of guard flags (NOT a contradiction verdict).
    """
    fa = prop.features or {}
    result = {
        "trajectory": False,
        "dimension_mismatch": False,
        "scope_mismatch": False,
    }

    va = fa.get("value_a")
    vb = fa.get("value_b")
    raw_a = str(fa.get("raw_a") or "")
    raw_b = str(fa.get("raw_b") or "")

    # Fall back to extracting value/raw/unit from the claim texts when the
    # proposer did not attach numeric features (lexical/entity proposers).
    from deterministic_miner import _extract_numbers_from_sentence
    if va is None or not raw_a:
        nums = _extract_numbers_from_sentence(prop.claim_a_text)
        for n in nums:
            if not n.get("is_year"):
                va = va if va is not None else n["value"]
                raw_a = raw_a or n["raw"]
                break
    if vb is None or not raw_b:
        nums = _extract_numbers_from_sentence(prop.claim_b_text)
        for n in nums:
            if not n.get("is_year"):
                vb = vb if vb is not None else n["value"]
                raw_b = raw_b or n["raw"]
                break

    # Year handling: prefer explicit numeric year features, fall back to prose.
    ya = fa.get("year_a")
    yb = fa.get("year_b")
    if ya is None:
        ya = _coarse_year_from_prose(prop.claim_a_text)
    if yb is None:
        yb = _coarse_year_from_prose(prop.claim_b_text)

    if _annual_gap_is_trajectory(va, ya, vb, yb):
        result["trajectory"] = True

    ua = _classify_unit(raw_a, prop.claim_a_text)
    ub = _classify_unit(raw_b, prop.claim_b_text)
    if _is_capacity_vs_currency(ua, ub) or {ua, ub} == {"capacity", "mass"}:
        result["dimension_mismatch"] = True

    # Scope mismatch: race between a narrow scope and a broader scope frame.
    scope_a = _scope_vec(prop.claim_a_text, fa.get("scope_a"))
    scope_b = _scope_vec(prop.claim_b_text, fa.get("scope_b"))
    if scope_a and scope_b and scope_a != scope_b:
        result["scope_mismatch"] = True

    return result


_NARROW_SCOPE = {"capital-city", "children", "primary", "local",
                 "municipal", "regional", "england"}
_BROAD_SCOPE = {"national", "total", "population", "country", "great britain"}


def _scope_vec(sent: str, scope_feat) -> str:
    """Classify sentence scope as narrow / broad / ''.

    Prefers the numeric proposer's extracted scope_word feature, falls back to
    keyword scanning.
    """
    if scope_feat and isinstance(scope_feat, dict):
        w = (scope_feat.get("scope_word") or "").lower()
        if w in _BROAD_SCOPE:
            return "broad"
        if w in _NARROW_SCOPE:
            return "narrow"
    low = (sent or "").lower()
    if any(k in low for k in _NARROW_SCOPE):
        return "narrow"
    if any(k in low for k in _BROAD_SCOPE):
        return "broad"
    return ""


def should_reject(prop: CandidateProposal) -> Tuple[bool, Dict[str, bool]]:
    """Return (reject, guard_flags) for a candidate.

    A candidate is rejected only on a *clear* structural mismatch that could
    never be a genuine contradiction (trajectory, capacity-vs-currency,
    explicit scope conflict).  This does NOT judge a genuine contradiction.
    """
    flags = classify_structural(prop)
    reject = flags["trajectory"] or flags["dimension_mismatch"] or flags["scope_mismatch"]
    return reject, flags
