"""
contradiction_logic.py

All pure, Streamlit-free logic for the Horizon Seed policy contradiction
engine: text normalization, number parsing, entity resolution, mechanism
extraction, verification gates, scoring, and deduplication.

Nothing in this module imports streamlit or touches st.session_state.
"""

import re
import math
import os
import json
import datetime
import tempfile
import contextlib
import time
from collections import defaultdict
from dataclasses import dataclass, field, asdict
from typing import Optional, Any, List, Dict, Set, Tuple, Callable


# ============================================================
# CONSTANTS
# ============================================================

DOMAIN_KEYWORDS = {
    "defense": {"dod", "nato", "missile", "nuclear", "combat", "force", "homeland security", "defense", "armed forces", "military"},
    "finance": {"yield", "bond", "derivative", "roi", "fiscal", "budget", "tax", "revenue", "deficit", "interest rate", "monetary", "inflation", "gdp", "debt"},
    "environment": {"epa", "unfccc", "carbon", "emission", "biodiversity", "climate", "conservation", "sustainability", "renewable", "net zero", "decarbonisation", "ccus", "hydrogen", "heat pump", "green bond"},
    "corporate": {"ceo", "shareholder", "eps", "margin", "merger", "acquisition", "stakeholder", "corporate", "venture"},
    "health": {"fda", "who", "cdc", "patient", "treatment", "vaccine", "healthcare", "medicare", "pharma"},
    "disaster": {"flood", "evacuation", "relief", "resilience", "emergency", "disaster", "hurricane", "earthquake", "pandemic"},
}

EVIDENCE_ENTITY_STOPWORDS = {
    "the", "and", "for", "with", "that", "from", "this", "will", "shall",
    "must", "target", "targets", "targeting", "statutory", "diverges",
    "national", "government", "policy", "scheme", "programme", "funding",
    "fund", "budget", "million", "billion", "percent", "mandate", "level",
    "sector", "plan", "strategy", "report", "review", "advice", "expert",
    "independent", "line", "committee", "change", "climate", "action",
    "framework", "mechanism", "instrument", "department", "ministry",
    "secretary", "minister", "conflicting", "figures", "document", "states",
    "cannot", "both", "true", "conflict", "gap", "cluster", "clusters",
}

PROPER_TOKEN_STOPWORDS = {
    "the", "this", "that", "these", "those", "there", "their", "they", "them",
    "then", "than", "thus", "therefore", "with", "without", "which", "while",
    "where", "when", "what", "who", "whom", "whose", "why", "will", "would",
    "could", "should", "shall", "may", "might", "must", "can", "cannot",
    "is", "are", "was", "were", "am", "be", "been", "being", "have", "has",
    "had", "do", "does", "did", "not", "no", "nor", "neither", "either",
    "also", "too", "very", "just", "only", "even", "still", "yet", "for",
    "and", "but", "or", "if", "as", "because", "since", "until", "after",
    "before", "during", "over", "under", "between", "among", "from", "into",
    "onto", "within", "without", "across", "along", "around", "against",
    "through", "above", "below", "up", "down", "out", "off", "on", "in",
    "at", "by", "near", "of", "to", "a", "an", "it", "its", "they", "them",
    "their", "our", "your", "his", "her", "my", "mine", "yours", "ours",
    "theirs", "one", "two", "three", "first", "second", "third", "last",
    "next", "previous", "former", "latter", "same", "such", "other", "another",
    "some", "any", "every", "each", "both", "few", "several", "many", "much",
    "more", "most", "less", "least", "all", "none", "here", "then", "thus",
    "hence", "however", "moreover", "furthermore", "finally", "currently",
    "previously", "recently", "future", "existing", "new", "old", "proposed",
    "potential", "actual", "specific", "particular"
}

STRUCTURAL_VALUE_TOLERANCE = 1.05
CROSS_DIMENSION_PROXIMITY = 2500
STRUCTURAL_MAX_CANDIDATES = 20
SEMANTIC_DEDUP_THRESHOLD = 0.70
MECHANISM_JACCARD_THRESHOLD = 0.40
NGRAM_DEDUP_THRESHOLD = 0.78
CLAIM_PROXIMITY_WINDOW = 2500
ENTITY_SEARCH_WINDOW = 250
GENERIC_MIN_ENTITY_CONFIDENCE = 0.5

SCOPE_BREAKDOWN_MARKERS = (
    "of which", "including", "comprising", "comprises", "consisting of",
    "made up of", "split between", "split across", "broken down",
    "for england", "for scotland", "for wales", "for northern ireland",
    "for ewni", "for great britain",
    "with a further", "ensuring total", "a further", "plus a further",
    # NEW: total-fund vs per-unit/per-recipient breakdown phrasing — the
    # "£80m fund vs £1.58m per project" pattern the guard was missing
    # entirely (no marker category covered per-unit relationships at all).
    "per project", "per installation", "per applicant", "per recipient",
    "per scheme", "per award", "individual grants of", "individual awards of",
    "each recipient", "each project", "up to £", "awards of up to",
    # FIX ROOT-CAUSE #4: modeled/scenario language vs. actual-commitment
    # language — same entity, same dimension, but different KIND of number.
    # An estimate of need under a scenario is not in conflict with an actual
    # total invested.  Catches the UK Infrastructure Bank pattern and
    # similar "scenario estimate vs. actual total" false positives.
    "under a scenario", "scenario", "could require", "estimated to need",
    "modelled", "modeled", "projected requirement", "invested to date",
    "committed to date", "has invested", "has committed",
    "could need", "estimated at", "projection", "in a scenario",
)

_TITLE_LIKE_RE = re.compile(
    r'\b(strategy|plan|programme|policy|framework|roadmap|blueprint|initiative)\b',
    re.IGNORECASE,
)

def looks_like_document_title(entity: str) -> bool:
    words = entity.split()
    return len(words) >= 3 and bool(_TITLE_LIKE_RE.search(entity))


_SCOPE_BREAKDOWN_RE = re.compile(
    "|".join(re.escape(m) for m in SCOPE_BREAKDOWN_MARKERS), re.IGNORECASE
)

_POWER_UNIT_RE      = re.compile(r"\b(\d+(?:,\d{3})*(?:\.\d+)?)\s*(gw|mw|kw)\b", re.IGNORECASE)
_ENERGY_UNIT_RE     = re.compile(r"\b(\d+(?:,\d{3})*(?:\.\d+)?)\s*(twh|gwh|mwh)\b", re.IGNORECASE)
_MASS_UNIT_RE       = re.compile(r"(?<![A-Za-z])([kmg])t(?:co2e?)?\b", re.IGNORECASE)
_MASS_STRIP_RE      = re.compile(r"\b[kmg]t(?:co2e?)?\b", re.IGNORECASE)
_SUFFIX_UNIT_RE     = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(k|m|bn|kt|mt|gt)\b", re.IGNORECASE)
_BILLION_WORD_RE    = re.compile(r"(?<![A-Za-z])billion\b", re.IGNORECASE)
_MILLION_WORD_RE    = re.compile(r"(?<![A-Za-z])million\b", re.IGNORECASE)
_THOUSAND_WORD_RE   = re.compile(r"(?<![A-Za-z])thousand\b", re.IGNORECASE)
_UNIT_STRIP_RE      = re.compile(r"(billion|million|thousand|mtco2e?|ktco2e?|gtco2e?|hectare|bn|gw|twh|gwh|mwh|mw|kw|ha|kt|mt|gt|m|k|%)", re.IGNORECASE)
_YEAR_ONLY_RE       = re.compile(r"(19|20)\d{2}")
_DIGITS_RE          = re.compile(r"(\d+(?:\.\d+)?)")
_NUMERIC_CLAIM_RE   = re.compile(r"([\u00a3$]?\s?\d+(?:,\d{3})*(?:\.\d+)?)\s*(billion|million|thousand|mtco2e?|ktco2e?|gtco2e?|hectare|mwh|gwh|twh|bn|gw|mt|kt|gt|mw|kw|ha|m|k|%)?", re.IGNORECASE)
_SENTENCE_SPLIT_RE  = re.compile(r"(?<=[.!?])\s+|" + chr(92) + r"n+")
_NEGATION_RE        = re.compile(r"\b(not|no|never|without|lack|lacks|lacking)\b")
_PROPER_MULTI_RE    = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b")
_PROPER_ACRONYM_RE  = re.compile(r"\b[A-Z]{2,}\b")
_PROPER_GEO_RE      = re.compile(r"\b(?:Wales|Scotland|England|Northern Ireland|UK|EU|UN|NHS|BBC|ONS|BEIS|CCC|HMT)\b")
_ALNUM_TOKEN_RE     = re.compile(r"[a-z0-9]{3,}")
_NGRAM_SPACE_RE     = re.compile(r"\s+")
_DIGITS_ONLY_RE     = re.compile(r"[\u00a3$,\s]")
_CURRENCY_SYM_RE    = re.compile(r"[\u00a3$\u20ac]")


def is_scope_breakdown_pair(evidence: str, claim_text: str) -> bool:
    claims = extract_number_claims(claim_text)
    if len(claims) < 2:
        return False
    for hay in (evidence or "", claim_text or ""):
        if not hay:
            continue
        positions = sorted(_verbatim_positions(c["raw"], hay) for c in claims[:2])
        flat = [p for sub in positions for p in sub]
        if len(flat) < 2:
            continue
        lo, hi = min(flat), max(flat)
        window = hay[max(0, lo - 30): hi + 30]
        if _SCOPE_BREAKDOWN_RE.search(window):
            return True

    # Some source tables state the decomposition arithmetically without an
    # explicit "including/comprising" marker, e.g. total = loans +
    # contributions.  Treat it as a scope breakdown only when all three
    # values share a dimension, two smaller values sum to the largest within
    # 2%, and nearby prose identifies components.  This is a precision guard,
    # not a general numerical contradiction rule.
    arithmetic_markers = (
        "loan", "contribution", "forgivable", "component", "breakdown",
        "split between", "split across",
    )
    for hay in (evidence or "", claim_text or ""):
        if not hay:
            continue
        all_claims = extract_number_claims(hay)
        by_dimension = {}
        for c in all_claims:
            value = c.get("value")
            dimension = c.get("dimension")
            if isinstance(value, (int, float)) and dimension not in (None, "unitless"):
                by_dimension.setdefault(dimension, []).append(c)
        for group in by_dimension.values():
            if len(group) < 3:
                continue
            largest = max(group, key=lambda c: float(c["value"]))
            rest = [c for c in group if c is not largest]
            largest_value = float(largest["value"])
            if largest_value <= 0:
                continue
            for i, left in enumerate(rest):
                for right in rest[i + 1:]:
                    component_sum = float(left["value"]) + float(right["value"])
                    if abs(component_sum - largest_value) / largest_value > 0.02:
                        continue
                    positions = [
                        int(c.get("start", c.get("pos", 0)))
                        for c in (largest, left, right)
                    ]
                    lo, hi = min(positions), max(positions)
                    nearby = hay[max(0, lo - 100): hi + 140].casefold()
                    if any(marker in nearby for marker in arithmetic_markers):
                        return True
    return False

UNIT_TOKENS = r'installations?|thousand|billion|million|hectare|houses?|tonnes?|homes?|units?|mtco2e?|ktco2e?|gtco2e?|mwh|gwh|twh|bn|gw|mt|kt|gt|mw|kw|ha|%|m|k'

SIGNAL_SEVERITY_WEIGHT = {
    "extinction_hotspot": 8,
    "orphan_artifact": 6,
    "precondition_dependency": 5,
    "value_tension": 4,
    "validation_mismatch": 3,
    "unexpected_merge": 2,
}


FUNCTION_WORD_STOPWORDS = {
    "the", "and", "for", "with", "that", "from", "this", "will", "shall",
    "must", "should", "would", "could", "may", "might", "can", "cannot",
    "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did",
    "not", "no", "nor", "but", "or", "if", "as", "because", "since",
    "while", "when", "where", "what", "which", "who", "whom",
    "all", "any", "some", "each", "every", "few", "many", "much",
    "more", "most", "less", "least",
    "target", "targets", "scheme", "programme", "policy", "plan",
    "strategy", "framework", "instrument", "department",
    "ministry", "secretary", "minister", "government", "document",
    "report", "review", "section", "chapter", "page", "figure",
    "table", "annex", "appendix",
}


def _entity_figure_consistency(insight) -> float:
    try:
        claims = extract_number_claims(
            f"{insight.title} {insight.description} {insight.why_dangerous}"
        )
        if len(claims) < 2:
            return 0.5
        a, b = claims[0], claims[1]
        ctx_a = a.get("context", "")
        ctx_b = b.get("context", "")
        ta = set(re.findall(r"[A-Za-z]{4,}", ctx_a.lower()))
        tb = set(re.findall(r"[A-Za-z]{4,}", ctx_b.lower()))
        ta -= FUNCTION_WORD_STOPWORDS
        tb -= FUNCTION_WORD_STOPWORDS
        if not ta or not tb:
            return 0.5
        overlap = len(ta & tb) / max(len(ta | tb), 1)
        if overlap < 0.05:
            return 0.0
        if overlap > 0.30:
            return 1.0
        return 0.5
    except Exception:
        return 0.5


def normalize_hyphens(text: str) -> str:
    text = (text
            .replace('\u2082', '2').replace('\u2080', '0')
            .replace('\u2081', '1').replace('\u2083', '3')
            .replace('\u2084', '4').replace('\u2085', '5')
            .replace('\u2086', '6').replace('\u2087', '7')
            .replace('\u2088', '8').replace('\u2089', '9'))
    return text.replace('‑', '-').replace('–', '-').replace('—', '-')


def normalize_title(title: str) -> str:
    return re.sub(r'\s+', ' ', title.lower().strip())


def normalize_signal_type(raw: str) -> str:
    if not raw:
        return "unknown"
    cleaned = raw.lower().strip()
    cleaned = re.sub(r"[\-\s]+", "_", cleaned).strip("_")
    mapping = {
        "value_tension": "value_tension",
        "orphan_artifact": "orphan_artifact",
        "extinction_hotspot": "extinction_hotspot",
        "validation_mismatch": "validation_mismatch",
        "unexpected_merge": "unexpected_merge",
        "precondition_dependency": "precondition_dependency",
        "carbon_accounting_gap": "validation_mismatch",
        "offset_integrity_failure": "orphan_artifact",
        "biodiversity_tradeoff": "value_tension",
        "adaptation_mitigation_mismatch": "validation_mismatch",
        "green_subsidy_paradox": "extinction_hotspot",
    }
    return mapping.get(cleaned, cleaned)


def detect_modality(text: str) -> str:
    t = text.lower()
    soft_markers = [
        "could", "may", "might", "scenario", "assuming", "if",
        "consult", "aspirational", "exploratory", "subject to",
        "potential", "possible", "proposed"
    ]
    hard_markers = [
        "will", "shall", "must", "require", "commits", "guarantees",
        "mandates", "legal duty", "statutory"
    ]
    has_soft = any(m in t for m in soft_markers)
    has_hard = any(m in t for m in hard_markers)
    if has_hard and not has_soft:
        return "hard"
    if has_soft and not has_hard:
        return "soft"
    if has_hard and has_soft:
        hard_count = sum(t.count(m) for m in hard_markers)
        soft_count = sum(t.count(m) for m in soft_markers)
        if hard_count >= soft_count:
            return "hard"
        if soft_count >= hard_count * 2:
            return "soft"
        return "mixed"
    return "unknown"


CHUNK_OVERLAP = 0.1

def chunk_text(text: str, chunk_size: int = 35000, overlap: float = CHUNK_OVERLAP):
    if len(text) <= chunk_size:
        yield text
        return
    step = int(chunk_size * (1 - overlap))
    for start in range(0, len(text), step):
        yield text[start:start + chunk_size]


def merge_extractions(chunks_results: List[Dict[str, Any]]) -> Dict[str, Any]:
    import json as _json
    merged = {
        "policy_instruments": [], "actors": [], "numbers": [], "timing": [], "geography": [],
        "dependencies": [], "constraints": [], "preconditions": [], "mandates": []
    }
    seen_instr, seen_actors = set(), set()
    for res in chunks_results:
        if not res:
            continue
        for instr in res.get("policy_instruments", []):
            name = instr.get("name", "") if isinstance(instr, dict) else str(instr)
            if name and name not in seen_instr:
                seen_instr.add(name)
                merged["policy_instruments"].append(instr)
        for a in res.get("actors", []):
            key = _json.dumps(a, sort_keys=True) if isinstance(a, (dict, list)) else str(a)
            if key not in seen_actors:
                seen_actors.add(key)
                merged["actors"].append(a)
        for k in ["numbers", "timing", "geography", "dependencies", "constraints", "preconditions", "mandates"]:
            merged[k].extend(res.get(k, []))

    for k in ["numbers", "timing", "geography", "dependencies", "constraints", "preconditions", "mandates"]:
        seen = set()
        uniq = []
        for item in merged[k]:
            key = _json.dumps(item, sort_keys=True) if isinstance(item, (dict, list)) else str(item)
            if key not in seen:
                seen.add(key)
                uniq.append(item)
        merged[k] = uniq
    return merged


def detect_domain_hints(elements: Dict[str, Any]) -> Dict[str, Any]:
    instruments = [i.get("name", "").lower() for i in elements.get("policy_instruments", []) if isinstance(i, dict)]
    actors = [str(a).lower() for a in elements.get("actors", [])]
    deps = [str(d).lower() for d in elements.get("dependencies", [])]
    cons = [str(c).lower() for c in elements.get("constraints", [])]
    all_text = " ".join(instruments + actors + deps + cons)

    domain_signals = defaultdict(int)
    for domain, terms in DOMAIN_KEYWORDS.items():
        for term in terms:
            if re.search(r'\b' + re.escape(term) + r'\b', all_text):
                domain_signals[domain] += 1

    top_domain = max(domain_signals, key=domain_signals.get, default="general")
    total = sum(domain_signals.values())
    confidence = domain_signals[top_domain] / max(total, 1)
    return {"top_domain": top_domain if confidence > 0.3 else "general", "confidence": confidence, "all_signals": dict(domain_signals)}


def _parse_number_from_value(s: str) -> Optional[float]:
    if not s:
        return None
    s = s.strip().lower().replace('£', '').replace('$', '')

    power_match = re.search(r'\b(\d+(?:,\d{3})*(?:\.\d+)?)\s*(gw|mw|kw)\b', s, re.IGNORECASE)
    if power_match:
        val = float(power_match.group(1).replace(',', ''))
        unit = power_match.group(2).lower()
        return val * {"gw": 1000.0, "mw": 1.0, "kw": 0.001}[unit]

    energy_match = re.search(r'\b(\d+(?:,\d{3})*(?:\.\d+)?)\s*(twh|gwh|mwh)\b', s, re.IGNORECASE)
    if energy_match:
        val = float(energy_match.group(1).replace(',', ''))
        unit = energy_match.group(2).lower()
        return val * {"twh": 1_000_000.0, "gwh": 1_000.0, "mwh": 1.0}[unit]

    multiplier = 1.0

    mass_unit = re.search(r'(?<![A-Za-z])([kmg])t(?:co2e?)?\b', s, re.IGNORECASE)
    if mass_unit:
        multipliers = {'k': 1_000, 'm': 1_000_000, 'g': 1_000_000_000}
        multiplier = multipliers[mass_unit.group(1).lower()]
        s_clean = re.sub(r'(?i)\b[kmg]t(?:co2e?)?\b', '', s).replace(',', '')
        m = re.search(r"(\d+(?:\.\d+)?)", s_clean)
        if m:
            return float(m.group(1)) * multiplier

    suffix_match = re.search(r'(\d+(?:,\d{3})*(?:\.\d+)?)\s*(k|m|bn|kt|mt|gt)\b', s, re.IGNORECASE)
    if suffix_match:
        val = float(suffix_match.group(1).replace(',', ''))
        unit = suffix_match.group(2).lower()
        multipliers = {
            'k': 1_000, 'm': 1_000_000, 'bn': 1_000_000_000,
            'kt': 1_000, 'mt': 1_000_000, 'gt': 1_000_000_000,
        }
        return val * multipliers[unit]
    else:
        if re.search(r'(?<![A-Za-z])billion\b', s, re.IGNORECASE):
            multiplier = 1_000_000_000
        elif re.search(r'(?<![A-Za-z])million\b', s, re.IGNORECASE):
            multiplier = 1_000_000
        elif re.search(r'(?<![A-Za-z])thousand\b', s, re.IGNORECASE):
            multiplier = 1_000

    s_clean = re.sub(r'(?i)(billion|million|thousand|mtco2e?|ktco2e?|gtco2e?|hectare|bn|gw|twh|gwh|mwh|mw|kw|ha|kt|mt|gt|m|k|%)', '', s)
    s_clean = s_clean.replace(',', '')
    if re.fullmatch(r'(19|20)\d{2}', s_clean):
        return None
    m = re.search(r"(\d+(?:\.\d+)?)", s_clean)
    if m:
        try:
            return float(m.group(1)) * multiplier
        except ValueError:
            return None
    return None


def extract_insight_numbers(text: str) -> List[float]:
    nums = []
    for m in re.finditer(
        r'(\d+(?:,\d{3})*(?:\.\d+)?)\s*(billion|million|thousand|mtco2e?|ktco2e?|gtco2e?|hectare|mwh|gwh|twh|bn|gw|mt|kt|gt|mw|kw|ha|m|k|%)?',
        text, re.IGNORECASE
    ):
        raw = m.group(0)
        num = _parse_number_from_value(raw)
        if num is not None:
            nums.append(num)
    return nums


def _unit_dimension(unit_token: str, context_window: str) -> str:
    u = (unit_token or "").lower().rstrip('s')
    u = re.sub(r'^([mkg]t)co2e?$', r'\1', u)
    has_currency_sym = "£" in context_window or "$" in context_window or "€" in context_window
    if u in ("bn", "billion") or (u in ("m", "million", "k", "thousand") and has_currency_sym):
        return "currency"
    if u == "m" and not has_currency_sym:
        mass_context = re.search(
            r'\b(?:ton|tonne|tonnes|t|mt|kt|gt|co2e|carbon|emiss)\b',
            context_window, re.IGNORECASE
        )
        if mass_context:
            return "mass"
    if u in ("gw", "mw", "kw"):
        return "power"
    if u in ("twh", "gwh", "mwh"):
        return "energy"
    if u == "%":
        return "percent"
    if u in ("ha", "hectare"):
        return "area"
    if u in ("home", "house", "installation", "unit"):
        return "count"
    if u in ("tonne", "mt", "kt", "gt"):
        return "mass"
    return "unitless"


def _resolve_entity(text_lower: str, match_start: int, match_end: int,
                     entities: Set[str]) -> Tuple[Optional[str], float]:
    before = text_lower[max(0, match_start - ENTITY_SEARCH_WINDOW):match_start]
    after = text_lower[match_end:match_end + ENTITY_SEARCH_WINDOW]

    before_best, before_dist = None, None
    after_best, after_dist = None, None
    for e in entities:
        idx = before.rfind(e)
        if idx != -1:
            d = len(before) - idx - len(e)
            if before_dist is None or d < before_dist:
                before_best, before_dist = e, d
        idx2 = after.find(e)
        if idx2 != -1:
            if after_dist is None or idx2 < after_dist:
                after_best, after_dist = e, idx2

    if before_best is not None and after_best is not None:
        if before_best != after_best:
            if before_dist <= after_dist:
                best_entity, best_dist = before_best, before_dist
            else:
                best_entity, best_dist = after_best, after_dist
            confidence = max(0.0, 1.0 - (best_dist / ENTITY_SEARCH_WINDOW)) * 0.5
            return best_entity, confidence

    if before_best is not None:
        return before_best, max(0.0, 1.0 - (before_dist / ENTITY_SEARCH_WINDOW))
    if after_best is not None:
        return after_best, max(0.0, 1.0 - (after_dist / ENTITY_SEARCH_WINDOW))
    return None, 0.0


_CLAIM_YEAR_RE = re.compile(r'\b(20\d{2})\b')

_YEAR_SPAN_RE = re.compile(
    r'\bbetween\s+(19|20)\d{2}\s+and\s+(19|20)\d{2}\b'
    r'|\b(19|20)\d{2}\s*(?:to|-|–|—)\s*(19|20)\d{2}\b'
    r'|\bsince\s+(19|20)\d{2}\b',
    re.IGNORECASE,
)

ROLE_PATTERNS = [
    ("funding_cap", r"(\w+(?:\s+\w+){0,4})\s+(?:is\s+)?capped\s+at\s+((?:[^,.]|,(?=\d))+)", 2),
    ("allocation", r"allocated\s+((?:[^,.]|,(?=\d))+?)\s+(?:to|for)\s+(\w+(?:\s+\w+){0,4})", 1),
    ("allocation", r"(\w+(?:\s+\w+){0,4})\s+(?:receives|gets|allocated)\s+((?:[^,.]|,(?=\d))+)", 2),
    ("target", r"(\w+(?:\s+\w+){0,4})\s+targets?\s+((?:[^,.]|,(?=\d))+)", 2),
    ("target", r"sets\s+(?:an?\s+)?(?:target|goal|objective)\s+(?:of|to)\s+((?:[^,.]|,(?=\d))+?)\s+(?:by|for)\s+(\d{4})", 1),
    ("ambition", r"(\w+(?:\s+\w+){0,4})\s+(?:pledges?|commits?|aims?)\s+to\s+(?:deliver|achieve|provide|deploy|install)\s+(.+?)\s+by\s+(\d{4})", 2),
    ("requirement", r"requires\s+((?:[^,]|,(?=\d))+?)\s+by\s+(\d{4})", 1),
    ("budget", r"(?:budget|fund|investment|spend|cost)\s+(?:of|for)\s+([\d,.]+\s*(?:million|billion|bn|m|%|mtco2|gw|twh)?)", 1),
    ("budget", r"(?:grant|payment|subsidy|voucher|rate)\s+of\s+([£$]\s?[\d,.]+\s*(?:million|billion|bn|m|k|thousand)?\s*per\s+\w+(?:\s+\w+){0,2})", 1),
    ("budget", r"([£$]\s?[\d,.]+\s*(?:million|billion|bn|m|k|thousand)?\s*(?:per|/)\s*\w+)", 1),
]


def extract_dated_roles(doc_text: str, entities: Set[str],
                         resolver: Callable = _resolve_entity,
                         min_confidence: float = 0.15) -> List[Dict[str, Any]]:
    text_lower = doc_text.lower()

    def has_negation(match_obj) -> bool:
        window = text_lower[max(0, match_obj.start() - 1000):match_obj.start()]
        sentences = re.split(r'(?<=[.!?])\s+', window)
        for sent in sentences[-2:]:
            if re.search(r'\b(not|no|never|without|lack|lacks|lacking)\b', sent):
                return True
        return False

    hits = []
    for role, pattern, val_idx in ROLE_PATTERNS:
        for m in re.finditer(pattern, text_lower, re.IGNORECASE):
            if has_negation(m):
                continue
            raw_val = m.group(val_idx).strip() if m.lastindex and m.lastindex >= val_idx else ""
            if not raw_val:
                continue
            parsed_val = _parse_number_from_value(raw_val)
            if parsed_val is None:
                continue

            val_start, val_end = m.start(val_idx), m.end(val_idx)
            entity, ent_conf = resolver(text_lower, val_start, val_end, entities)
            if not entity or ent_conf < min_confidence:
                continue

            unit_m = re.search(rf'({UNIT_TOKENS})\b', raw_val, re.IGNORECASE)
            unit_token = unit_m.group(1) if unit_m else ""
            window = doc_text[max(0, val_start - 15): val_end + 15]
            dim = _unit_dimension(unit_token, window)
            # Funding roles carry currency semantics even when policy prose
            # omits the symbol: "a budget of 400m" must be comparable with
            # "£400m" in target/funding structural checks.
            if role in {"funding_cap", "allocation", "budget"} and unit_token.lower() in {
                "m", "million", "bn", "billion", "k", "thousand"
            }:
                dim = "currency"
            ywin = doc_text[max(0, val_start - 60): val_end + 60]
            ym = _CLAIM_YEAR_RE.search(ywin)

            hits.append({
                "entity": entity, "role": role, "raw": raw_val, "value": parsed_val,
                "dimension": dim, "year": ym.group(1) if ym else None,
                "pos": val_start, "start": val_start, "end": val_end,
                "entity_confidence": ent_conf,
            })
    return hits


GENERIC_CLAIM_RE = re.compile(
    rf'([£$]?\s?\d+(?:,\d{{3}})*(?:\.\d+)?)\s*({UNIT_TOKENS})\b',
    re.IGNORECASE
)


def extract_generic_claims(doc_text: str, entities: Set[str],
                            resolver: Callable = _resolve_entity,
                            min_confidence: float = GENERIC_MIN_ENTITY_CONFIDENCE) -> List[Dict[str, Any]]:
    text_lower = doc_text.lower()
    hits = []
    for m in GENERIC_CLAIM_RE.finditer(text_lower):
        raw_val = m.group(0).strip()
        parsed_val = _parse_number_from_value(raw_val)
        if parsed_val is None:
            continue
        entity, ent_conf = resolver(text_lower, m.start(), m.end(), entities)
        if not entity or ent_conf < min_confidence:
            continue
        window = doc_text[max(0, m.start() - 15): m.end() + 15]
        dim = _unit_dimension(m.group(2), window)
        ywin = doc_text[max(0, m.start() - 60): m.end() + 60]
        ym = _CLAIM_YEAR_RE.search(ywin)
        hits.append({
            "entity": entity, "role": "generic", "raw": raw_val, "value": parsed_val,
            "dimension": dim, "year": ym.group(1) if ym else None,
            "pos": m.start(), "start": m.start(), "end": m.end(),
            "entity_confidence": ent_conf,
        })
    return hits


def _pair_up(hits: List[Dict[str, Any]], doc_text: str = "") -> List[Dict[str, Any]]:
    groups = defaultdict(list)
    for h in hits:
        if h["dimension"] != "unitless":
            groups[(h["entity"], h["dimension"])].append(h)

    candidates = []
    seen_pairs = set()
    for (entity, dim), group in groups.items():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                if a["value"] == 0 or b["value"] == 0:
                    continue
                lo, hi = sorted([a["value"], b["value"]])
                if hi <= lo * STRUCTURAL_VALUE_TOLERANCE:
                    continue
                pa0 = a.get("start", a.get("pos", 0))
                pb0 = b.get("start", b.get("pos", 0))
                if abs(pa0 - pb0) > 6000:
                    continue
                if doc_text:
                    pa = a.get("start", a.get("pos", 0))
                    pb = b.get("start", b.get("pos", 0))
                    lo_pos, hi_pos = sorted([pa, pb])
                    window = doc_text[max(0, lo_pos - 50): hi_pos + 250].lower()
                    if any(mk in window for mk in SCOPE_BREAKDOWN_MARKERS):
                        continue
                    # FIX (2026-09-09): Scope the total-vs-subset guard to CURRENCY
                    # only. The original <20% ratio heuristic was added to stop
                    # "£80m total fund vs £1.58m per-project award" false positives,
                    # but it was applying to ANY same-dimension pair. That's the
                    # wrong scope: a large ratio gap between a workforce/capacity
                    # count and a deployment target is often the ENTIRE substance of
                    # a genuine skills-gap or capacity-gap finding (e.g. "3,000
                    # installers vs 600,000 annual deployment target" - ratio 0.5%).
                    # Silently dropping those pairs was discarding the most
                    # important genuine contradictions. Currency is the only
                    # dimension where "total fund vs small per-unit award" reliably
                    # indicates a benign breakdown rather than a real mismatch.
                    lo_val, hi_val = sorted([a["value"], b["value"]])
                    if (dim == "currency"
                            and hi_val > 0
                            and lo_val / hi_val < 0.20):
                        continue
                if a["year"] and b["year"] and a["year"] != b["year"]:
                    continue
                pos_a = a.get("start", a.get("pos", 0))
                pos_b = b.get("start", b.get("pos", 0))
                if (a["year"] is None) != (b["year"] is None):
                    if abs(pos_a - pos_b) > 4000:
                        continue
                # FIX (2026-09-09): the two branches above only fire when at
                # least one claim has a LOCALLY-attached year
                # (extract_number_claims only looks ±40 chars). A figure
                # reported as part of a decade-long series ("Between 2011 and
                # 2021, UK private finance mobilised £4.1bn... £3.3bn...") has
                # the year context far outside that window, so BOTH claims
                # come back year=None and neither branch above ever triggers.
                # Rather than widen the local-year window (risks attaching an
                # unrelated nearby year and creating FALSE mismatches elsewhere
                # that currently work correctly), independently scan the text
                # actually BETWEEN the two claim positions for explicit
                # multi-year-range phrasing — a much stronger, more specific
                # signal that these are different snapshots of a time series,
                # not simultaneous claims.
                if a["year"] is None and b["year"] is None and doc_text:
                    span_lo, span_hi = min(pos_a, pos_b), max(pos_a, pos_b)
                    if _YEAR_SPAN_RE.search(doc_text[max(0, span_lo - 200):span_hi + 50]):
                        continue
                dedup_key = (entity, dim, round(a["value"], 2), round(b["value"], 2))
                if dedup_key in seen_pairs:
                    continue
                seen_pairs.add(dedup_key)
                candidates.append({
                    "entity": entity,
                    "dimension": dim,
                    "claim_a": a,
                    "claim_b": b,
                    "attribution_confidence": min(a["entity_confidence"], b["entity_confidence"]),
                })

    cross_candidates = []
    cross_seen_pairs = set()
    non_currency_dims = {"power", "energy", "mass", "area", "count", "percent"}
    target_roles = {"target", "ambition", "requirement"}
    fund_roles = {"funding_cap", "allocation", "budget"}
    for i in range(len(hits)):
        for j in range(i + 1, len(hits)):
            a, b = hits[i], hits[j]
            da, db = a.get("dimension"), b.get("dimension")
            ra, rb = a.get("role", ""), b.get("role", "")
            if not da or not db or da == db:
                continue
            if not (a.get("entity") and b.get("entity") and a["entity"] == b["entity"]):
                continue
            if not ((da in non_currency_dims and ra in target_roles and db == "currency" and rb in fund_roles) or
                    (db in non_currency_dims and rb in target_roles and da == "currency" and ra in fund_roles)):
                continue
            if a["value"] == 0 or b["value"] == 0:
                continue
            pa = a.get("start", a.get("pos", 0))
            pb = b.get("start", b.get("pos", 0))
            if abs(pa - pb) > CROSS_DIMENSION_PROXIMITY:
                continue
            if a["year"] and b["year"] and a["year"] != b["year"]:
                continue
            lo, hi = sorted([(round(a["value"], 2), a.get("raw", "")), (round(b["value"], 2), b.get("raw", ""))])
            dedup_key = ("cross", a.get("entity", ""), lo, hi, min(pa, pb) // 500)
            if dedup_key in cross_seen_pairs:
                continue
            cross_seen_pairs.add(dedup_key)
            # FIX: sort by role before building the candidate, not by loop
            # position. Without this, claim_a/claim_b assignment was arbitrary
            # and structural_candidate_to_insight (which assumes claim_a=target,
            # claim_b=funding) could describe the pair backwards.
            target_claim, fund_claim = (a, b) if ra in target_roles else (b, a)
            cross_candidates.append({
                "entity": a.get("entity") or b.get("entity"),
                "dimension": "target_funding",
                "dimension_pair": "target_funding",
                "claim_a": target_claim,
                "claim_b": fund_claim,
                "attribution_confidence": min(a.get("entity_confidence", 0.5),
                                              b.get("entity_confidence", 0.5)),
            })
    candidates.extend(cross_candidates)

    candidates.sort(
        key=lambda c: (
            c["attribution_confidence"],
            abs(c["claim_a"]["value"] - c["claim_b"]["value"]) / max(c["claim_a"]["value"], c["claim_b"]["value"]),
        ),
        reverse=True,
    )
    return candidates


def _reconciled_difference_candidates(
    hits: List[Dict[str, Any]], doc_text: str = ""
) -> List[Dict[str, Any]]:
    """PRIORITY-2 FIX: detect pairs where the document itself RECONCILES two
    different numbers (e.g. "£1bn total, of which £400m for X"). These are
    NOT contradictions — the document explicitly explains the relationship.
    But they are still worth surfacing as a *reconciled difference* card so
    the reader can see the breakdown at a glance. The card carries the
    evidence excerpt (the surrounding text that shows the reconciliation)
    so it is grounded, not a bare assertion.
    """
    groups = defaultdict(list)
    for h in hits:
        if h["dimension"] != "unitless":
            groups[(h["entity"], h["dimension"])].append(h)

    candidates = []
    seen_pairs = set()
    for (entity, dim), group in groups.items():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                if a["value"] == 0 or b["value"] == 0:
                    continue
                lo, hi = sorted([a["value"], b["value"]])
                if hi <= lo * STRUCTURAL_VALUE_TOLERANCE:
                    continue
                pa = a.get("start", a.get("pos", 0))
                pb = b.get("start", b.get("pos", 0))
                if abs(pa - pb) > 6000:
                    continue
                if not doc_text:
                    continue
                lo_pos, hi_pos = sorted([pa, pb])
                window = doc_text[max(0, lo_pos - 50): hi_pos + 250].lower()
                if not any(mk in window for mk in SCOPE_BREAKDOWN_MARKERS):
                    continue
                dedup_key = (entity, dim, round(a["value"], 2), round(b["value"], 2))
                if dedup_key in seen_pairs:
                    continue
                seen_pairs.add(dedup_key)
                candidates.append({
                    "entity": entity,
                    "dimension": dim,
                    "claim_a": a,
                    "claim_b": b,
                    "attribution_confidence": min(a["entity_confidence"], b["entity_confidence"]),
                    "reconciled": True,
                })
    return candidates


def find_structural_candidates(doc_text: str, entities: Set[str],
                                resolver: Callable = _resolve_entity,
                                min_confidence: float = 0.15,
                                max_candidates: int = STRUCTURAL_MAX_CANDIDATES,
                                include_generic: bool = True) -> List[Dict[str, Any]]:
    hits = extract_dated_roles(doc_text, entities, resolver=resolver, min_confidence=min_confidence)
    role_based = _pair_up(hits, doc_text=doc_text)
    # PRIORITY-2 FIX: also surface reconciled differences (scope breakdowns)
    # as their own card type so the evidence is not silently dropped.
    reconciled = _reconciled_difference_candidates(hits, doc_text=doc_text)
    role_based.extend(reconciled)
    if include_generic and len(role_based) < max_candidates:
        generic_hits = extract_generic_claims(doc_text, entities, resolver=resolver)
        generic_pairs = _pair_up(generic_hits, doc_text=doc_text)
        for c in generic_pairs:
            c["tier"] = "structural_generic"
        remaining = max_candidates - len(role_based)
        role_based += generic_pairs[:remaining]
    for c in role_based:
        c.setdefault("tier", "structural")
    return role_based[:max_candidates]


def _sentence_window(doc_text: str, pos: int, radius: int = 1) -> str:
    """Return the claim sentence plus up to one adjacent sentence on each side."""
    if not doc_text:
        return ""
    pos = max(0, min(len(doc_text), int(pos)))
    starts = [m.start() for m in re.finditer(r"(?<=[.!?])\s+", doc_text[:pos + 1])]
    ends = [m.end() for m in re.finditer(r"(?<=[.!?])\s+", doc_text[pos:])]
    start_idx = max(0, len(starts) - 1 - radius)
    start = starts[start_idx] if starts else max(0, pos - 260)
    # Find sentence boundary after position.
    m_end = re.search(r"[.!?](?:\s|$)", doc_text[pos:])
    if m_end:
        end = min(len(doc_text), pos + m_end.end())
        for _ in range(radius):
            nxt = re.search(r"[.!?](?:\s|$)", doc_text[end:])
            if not nxt:
                break
            end = min(len(doc_text), end + nxt.end())
    else:
        end = min(len(doc_text), pos + 900)
    return doc_text[start:end].strip()


def _claim_subject_locally_grounded(doc_text: str, claim: Dict[str, Any], entity: str) -> bool:
    """Require the resolved entity to be present near each structural claim.

    Structural pairing is intentionally conservative: a resolver can attach a
    distant heading/entity to an unrelated number. A claim only qualifies when
    the subject is visible in the same claim sentence window (or by two
    meaningful entity tokens nearby).
    """
    if not doc_text or not entity:
        return False
    pos = int(claim.get("start", claim.get("pos", 0)))
    local = _sentence_window(doc_text, pos, radius=1).lower()
    ent = re.sub(r"\s+", " ", str(entity).strip().lower())
    if ent and ent in local:
        return True
    tokens = [t for t in re.findall(r"[a-z]{4,}", ent)
              if t not in FUNCTION_WORD_STOPWORDS and t not in EVIDENCE_ENTITY_STOPWORDS]
    if len(tokens) < 2:
        return False
    return sum(1 for t in set(tokens) if t in local) >= min(2, len(set(tokens)))


def structural_excerpt(doc_text: str, claim_a: Dict, claim_b: Dict, window: int = 600) -> str:
    pieces = []
    for claim in (claim_a, claim_b):
        p = claim.get("start", claim.get("pos", 0))
        # Prefer sentence-local evidence; fall back to the wider historical window
        # only when sentence extraction cannot find usable text.
        sentence = _sentence_window(doc_text, p, radius=1)
        if len(sentence) >= 40:
            pieces.append(sentence[:2600])
        else:
            pieces.append(doc_text[max(0, p - window): p + window])
    return "\n[...]\n".join(pieces)[:6000]


def structural_candidate_to_insight(candidate: Dict[str, Any], doc_text: str) -> 'InsightCard':
    entity = candidate.get("entity", "unknown entity")
    dim = candidate.get("dimension", "value")
    a, b = candidate.get("claim_a"), candidate.get("claim_b")
    if candidate.get("reconciled"):
        # PRIORITY-2 FIX: the document itself explains the relationship
        # between the two numbers (e.g. "£1bn total, of which £400m for X").
        # This is NOT a contradiction — surface it as a reconciled difference
        # with the evidence excerpt so the reader can see the breakdown.
        title = f"{entity}: reconciled {dim} breakdown"
        description = (
            f"The document states '{a.get('raw','')}' and '{b.get('raw','')}' "
            f"for {entity}, with the relationship between them explained "
            f"in the source text."
        )
        why_dangerous = (
            "A documented breakdown that is internally consistent but "
            "worth verifying for scope coverage and completeness."
        )
        card = InsightCard(
            title=title,
            description=description,
            real_world_anchor="",
            why_dangerous=why_dangerous,
            signal_type="validation_mismatch",
            source_chunk="",
        )
        card.candidate_origin = "miner"
        card._contradiction_type = "internal_structural"
        card._evidence_excerpt = structural_excerpt(doc_text, a, b)
        return card
    if candidate.get("dimension_pair") == "target_funding":
        # A target and a smaller budget can BOTH be true simultaneously —
        # this is a funding shortfall, not a logical contradiction.
        # Label it as such instead of the generic "conflicting figures"
        # mislabel that implies the two statements cannot both hold.
        title = f"{entity}: target exceeds available funding"
        description = (
            f"The document states a target of '{a.get('raw','')}' and funding of "
            f"'{b.get('raw','')}' for {entity}, indicating a funding shortfall."
        )
        why_dangerous = (
            "A stated ambition that outpaces its allocated budget creates "
            "delivery risk and investment uncertainty."
        )
        card = InsightCard(
            title=title,
            description=description,
            real_world_anchor="",
            why_dangerous=why_dangerous,
            signal_type="orphan_artifact",
            source_chunk="",
        )
        card.candidate_origin = "miner"
        card._contradiction_type = "internal_structural"
        card._evidence_excerpt = structural_excerpt(doc_text, a, b)
        return card
    title = f"{entity}: conflicting {dim} figures"
    description = (
        f"The document states '{a.get('raw','')}' and '{b.get('raw','')}' "
        f"for {entity}, which cannot both be true."
    )
    why_dangerous = (
        "Conflicting documented figures create regulatory and investment uncertainty."
    )
    card = InsightCard(
        title=title,
        description=description,
        real_world_anchor="",
        why_dangerous=why_dangerous,
        signal_type="validation_mismatch",
        source_chunk="",
    )
    card.candidate_origin = "miner"
    card._contradiction_type = "internal_structural"
    card._evidence_excerpt = structural_excerpt(doc_text, a, b)
    return card


_RANGE_RE = re.compile(
    rf'([£$]?\s?\d+(?:,\d{{3}})*(?:\.\d+)?)\s*(?:-|–|to)\s*(\d+(?:,\d{{3}})*(?:\.\d+)?)\s*({UNIT_TOKENS})?',
    re.IGNORECASE
)
_NUM_CLAIM_RE = re.compile(
    rf'([£$]?\s?\d+(?:,\d{{3}})*(?:\.\d+)?)\s*({UNIT_TOKENS})?',
    re.IGNORECASE
)


def extract_number_claims(text: str) -> List[Dict[str, Any]]:
    claims = []
    consumed = [False] * len(text)
    for m in _RANGE_RE.finditer(text):
        span = range(m.start(), m.end())
        if any(consumed[i] for i in span):
            continue
        lo_raw = re.sub(r'[£$,\s]', '', m.group(1))
        hi_raw = re.sub(r'[£$,\s]', '', m.group(2))
        if re.fullmatch(r'(19|20)\d{2}', lo_raw) and re.fullmatch(r'(19|20)\d{2}', hi_raw):
            for i in span:
                consumed[i] = True
            continue
        unit = m.group(3) or ""
        upper_full = f"{m.group(2)} {unit}".strip() if unit else m.group(2)
        val = _parse_number_from_value(upper_full)
        if val is None:
            continue
        window = text[max(0, m.start() - 15): m.end() + 15]
        # Prefer a year immediately after this number; otherwise a close preceding year.
        after = text[m.end(): m.end() + 28]
        before = text[max(0, m.start() - 18): m.start()]
        ym = _CLAIM_YEAR_RE.search(after) or _CLAIM_YEAR_RE.search(before)
        claims.append({
            "value": val, "raw": upper_full, "dimension": _unit_dimension(unit, window),
            "year": ym.group(1) if ym else None,
            "start": m.start(),
            "end": m.end(),
            "context": text[max(0, m.start()-120):m.end()+120],
        })
        for i in span:
            consumed[i] = True

    for m in _NUM_CLAIM_RE.finditer(text):
        span = range(m.start(), m.end())
        if any(consumed[i] for i in span):
            continue
        num_part = m.group(1)
        digits_only = re.sub(r'[£$,\s]', '', num_part)
        if re.fullmatch(r'(19|20)\d{2}', digits_only):
            continue
        raw_full = m.group(0).strip()
        val = _parse_number_from_value(raw_full)
        if val is None:
            continue
        window = text[max(0, m.start() - 15): m.end() + 15]
        # Prefer a year immediately after this number; otherwise a close preceding year.
        after = text[m.end(): m.end() + 28]
        before = text[max(0, m.start() - 18): m.start()]
        ym = _CLAIM_YEAR_RE.search(after) or _CLAIM_YEAR_RE.search(before)
        claims.append({
            "value": val, "raw": raw_full.lstrip('£$ ').strip(),
            "dimension": _unit_dimension(m.group(2), window),
            "year": ym.group(1) if ym else None,
            "start": m.start(),
            "end": m.end(),
            "context": text[max(0, m.start()-120):m.end()+120],
        })
    return claims


def _positions_within_threshold(pos_a: List[int], pos_b: List[int], threshold: int) -> bool:
    if not pos_a or not pos_b:
        return False
    a_sorted = sorted(pos_a)
    b_sorted = sorted(pos_b)
    j = 0
    for pa in a_sorted:
        while j < len(b_sorted) and b_sorted[j] < pa:
            j += 1
        if j < len(b_sorted) and abs(b_sorted[j] - pa) <= threshold:
            return True
        if j > 0 and abs(b_sorted[j - 1] - pa) <= threshold:
            return True
    return False


def build_doc_claim_index(doc_text: str) -> Dict[str, List[Dict[str, Any]]]:
    claims = extract_number_claims(doc_text)
    index = defaultdict(list)
    for c in claims:
        key = (c.get("dimension") or "unitless", c.get("year"))
        index[key].append(c)
    return dict(index)


def _verbatim_positions(raw_number: str, source_chunk: str) -> List[int]:
    variants = {raw_number, raw_number.replace(',', '')}
    m = re.match(r'^([£$]?\d+(?:,\d{3})*(?:\.\d+)?)\s*(.*)$', raw_number)
    if m and m.group(2):
        variants.add(f"{m.group(1)} {m.group(2)}")
    positions = []
    for v in variants:
        if not v:
            continue
        for m in re.finditer(re.escape(v), source_chunk, re.IGNORECASE):
            positions.append(m.start())
    return positions


def _numeric_claims_grounded(claim_text: str, evidence: str, min_required: int = 2) -> bool:
    """True only if at least `min_required` of the card's OWN numeric claims
    (deduplicated by rounded value + dimension) appear verbatim in the
    evidence. FIX: the prior `any(...)` check let a card with two DIFFERENT
    conflicting figures pass on the strength of just one of them actually
    being in the document — the other could be an external estimate, a
    different scope, or fabricated. Requiring both sides closes exactly the
    gap that let #5, #7, #8, #9, #11 through with only half their claimed
    conflict actually documented."""
    claims = extract_number_claims(claim_text)[:4]
    if len(claims) < 2:
        return True  # nothing to cross-check; other gates still apply
    matched = 0
    seen = set()
    for c in claims:
        key = (round(c.get("value", 0.0), 2), c.get("dimension"))
        if key in seen:
            continue
        if _verbatim_positions(c.get("raw", ""), evidence):
            matched += 1
            seen.add(key)
    return matched >= min(min_required, len(claims))


def build_evidence_excerpt(source_chunk: str, claim_a: Dict, claim_b: Dict, window: int = 600) -> str:
    pieces = []
    for raw in (claim_a["raw"], claim_b["raw"]):
        pos = _verbatim_positions(raw, source_chunk)
        if pos:
            p = pos[0]
            pieces.append(source_chunk[max(0, p - window): p + window])
    return "\n[...]\n".join(pieces) if pieces else source_chunk[:2000]


def _find_doc_claims(
    doc_index: Dict[str, List[Dict[str, Any]]],
    dimension: str,
    claim: Dict[str, Any],
    tolerance: float = 0.05,
) -> List[Dict[str, Any]]:
    key = (dimension, claim.get("year"))
    candidates = doc_index.get(key, [])
    value = claim.get("value")
    if value is None:
        return candidates
    matches = []
    for dc in candidates:
        dv = dc.get("value")
        if dv is None or dv == 0:
            continue
        if abs(value - dv) / max(abs(dv), 1.0) <= tolerance:
            matches.append(dc)
    return matches


_ANTONYM_STEMS = [
    ("includ", "exclud"),
    ("mandat", "volunt"),
    ("statut", "non-statut"),
    ("compuls", "option"),
    ("binding", "non-binding"),
    ("permit", "prohibit"),
    ("allow", "prohibit"),
    ("covered", "not covered"),
    ("in scope", "out of scope"),
]


def _split_sentences(text: str) -> List[str]:
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+|\n+', text) if s.strip()]


def find_antonym_evidence(doc_text: str, insight_text: str, window: int = 600) -> Optional[str]:
    text_lower = insight_text.lower()
    doc_lower = doc_text.lower()
    sentences = _split_sentences(doc_text)
    for stem_a, stem_b in _ANTONYM_STEMS:
        if stem_a not in text_lower or stem_b not in text_lower:
            continue
        sent_a = next((s for s in sentences if stem_a in s.lower()), None)
        sent_b = next((s for s in sentences if stem_b in s.lower()), None)
        if not sent_a or not sent_b or sent_a == sent_b:
            continue
        pos_a = doc_lower.find(sent_a.lower())
        pos_b = doc_lower.find(sent_b.lower())
        if pos_a == -1 or pos_b == -1:
            continue
        excerpt_a = doc_text[max(0, pos_a - window):pos_a + len(sent_a) + window]
        excerpt_b = doc_text[max(0, pos_b - window):pos_b + len(sent_b) + window]
        return f"CLAIM A:\n{excerpt_a}\n\n[...]\n\nCLAIM B:\n{excerpt_b}"[:6000]
    return None


def _context_tokens(text: str) -> Set[str]:
    return set(re.findall(r"[a-z0-9]{3,}", (text or "").lower()))

def _context_score(a: str, b: str) -> float:
    ta, tb = _context_tokens(a), _context_tokens(b)
    if not ta or not tb:
        return 0.0
    return min(1.0, len(ta & tb) / 2.0)

def _rel_diff(a: float, b: float) -> float:
    return abs(a - b) / max(abs(a), abs(b), 1e-9)

def _best_doc_positions(
    claim: Dict[str, Any],
    doc_claims_index: Dict[str, List[Dict[str, Any]]],
    insight_text: str,
    max_candidates: int = 3,
) -> List[Dict[str, Any]]:
    out = []
    dim = claim.get("dimension") or "unitless"
    value = claim.get("value")
    if not value:
        return []
    for (cdim, _cyear), docs in doc_claims_index.items():
        if cdim != dim:
            continue
        for dc in docs:
            dv = dc.get("value")
            if not dv:
                continue
            diff = _rel_diff(value, dv)
            if diff > 0.10:
                continue
            score = 3.0 - 2.5 * diff
            if not claim.get("year") or not dc.get("year") or claim.get("year") == dc.get("year"):
                score += 1.0
            else:
                score += 0.25
            score += 2.0 * _context_score(insight_text, dc.get("context", ""))
            out.append((score, abs(dc.get("start", 0)), dc))
    out.sort(key=lambda x: (-x[0], x[1]))
    return [x[2] for x in out[:max_candidates]]


def build_cross_chunk_evidence(
    doc_text: str,
    insight: 'InsightCard',
    window: int = 600,
    doc_claims_index: Optional[Dict[str, List[Dict[str, Any]]]] = None,
) -> str:
    claim_text = insight.title + " " + insight.description + " " + insight.why_dangerous
    numeric_claims = extract_number_claims(claim_text)
    if len(numeric_claims) >= 2:
        if doc_claims_index is None:
            doc_claims_index = build_doc_claim_index(doc_text)
        by_dim = defaultdict(list)
        for c in numeric_claims:
            if c["dimension"] != "unitless":
                by_dim[c["dimension"]].append(c)
        best_excerpt = ""
        best_score = -1.0
        for dim, group in by_dim.items():
            for i in range(len(group)):
                for j in range(i + 1, len(group)):
                    a, b = group[i], group[j]
                    if not a.get("value") or not b.get("value"):
                        continue
                    lo, hi = sorted([a["value"], b["value"]])
                    if hi <= lo * 1.05:
                        continue
                    da = _best_doc_positions(a, doc_claims_index, claim_text)
                    db = _best_doc_positions(b, doc_claims_index, claim_text)
                    if not da or not db:
                        pos_a = _verbatim_positions(a["raw"], doc_text)
                        pos_b = _verbatim_positions(b["raw"], doc_text)
                        if not pos_a or not pos_b:
                            continue
                        pa, pb = pos_a[0], pos_b[0]
                    else:
                        pa, pb = da[0].get("start"), db[0].get("start")
                    if pa is None or pb is None or pa == pb:
                        continue
                    excerpt_a = doc_text[max(0, pa - window):pa + window]
                    excerpt_b = doc_text[max(0, pb - window):pb + window]
                    combined = f"CLAIM A:\n{excerpt_a}\n\n[...]\n\nCLAIM B:\n{excerpt_b}"
                    diff_ratio = (hi - lo) / hi
                    year_pen = 0.2 if a.get("year") and b.get("year") and a["year"] != b["year"] else 0.0
                    score = (
                        diff_ratio
                        + 0.5 * _context_score(claim_text, excerpt_a)
                        + 0.5 * _context_score(claim_text, excerpt_b)
                        - (abs(pa - pb) / 100000)
                        - year_pen
                    )
                    if score > best_score:
                        best_score = score
                        best_excerpt = combined
        if best_excerpt:
            return best_excerpt[:6000]
    antonym_evidence = find_antonym_evidence(doc_text, claim_text, window)
    if antonym_evidence:
        return antonym_evidence
    return insight.source_chunk[:4000]


def _verify_semantic(insight: 'InsightCard', elements: Dict[str, Any]) -> Tuple[bool, str]:
    claim_text = (
        insight.title + " " + insight.description + " " + insight.why_dangerous
    )
    claim_text_lower = claim_text.lower()

    markers = [
        "target", "needed", "required", "ambition", "allocated", "cap",
        "fund", "shortfall", "gap", "insufficient", "cannot", "falls short",
        "contradicts", "conflict", "undermines", "prevents", "outstrips",
        "surpasses", "falls behind", "lags", "precludes"
    ]

    claims = extract_number_claims(claim_text)
    if len(claims) < 2:
        return False, "none"

    by_dim = defaultdict(list)
    for c in claims:
        if c.get("dimension") not in (None, "unitless"):
            by_dim[c["dimension"]].append(c)

    for dim, group in by_dim.items():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                if a["value"] == 0 or b["value"] == 0:
                    continue
                lo, hi = sorted([a["value"], b["value"]])
                if hi <= lo * 1.05:
                    continue

                start = min(a.get("start", 0), b.get("start", 0))
                end = max(a.get("end", 0), b.get("end", 0))
                window = claim_text_lower[max(0, start - 160): end + 160]

                if any(marker in window for marker in markers):
                    return True, "verified"

    if len(claims) >= 2:
        positions = sorted([c.get("start", 0) for c in claims])
        for i in range(len(positions) - 1):
            if positions[i+1] - positions[i] <= 400:
                window = claim_text_lower[max(0, positions[i]-100):positions[i+1]+100]
                if any(marker in window for marker in markers):
                    return True, "heuristic"

    return False, "none"


def _verify_strict(insight: 'InsightCard', elements: Dict[str, Any],
                    source_chunk: str, doc_claims_index=None) -> Tuple[bool, str, str]:
    claim_text = insight.title + " " + insight.description + " " + insight.why_dangerous
    claims = extract_number_claims(claim_text)
    if len(claims) < 2:
        return False, "none", ""
    by_dim = defaultdict(list)
    for c in claims:
        if c["dimension"] != "unitless":
            by_dim[c["dimension"]].append(c)
    for dim, group in by_dim.items():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                if a["value"] == 0 or b["value"] == 0:
                    continue
                lo, hi = sorted([a["value"], b["value"]])
                if hi <= lo * 1.05:
                    continue
                same_year = not (a["year"] and b["year"] and a["year"] != b["year"])
                pos_a = _verbatim_positions(a["raw"], source_chunk)
                pos_b = _verbatim_positions(b["raw"], source_chunk)
                if pos_a and pos_b and _positions_within_threshold(pos_a, pos_b, CLAIM_PROXIMITY_WINDOW):
                    strength = "verified" if same_year else "heuristic"
                    return True, strength, build_evidence_excerpt(source_chunk, a, b)
                if doc_claims_index is not None:
                    da = _best_doc_positions(a, doc_claims_index, claim_text)
                    db = _best_doc_positions(b, doc_claims_index, claim_text)
                    if da and db:
                        pa, pb = da[0].get("start"), db[0].get("start")
                        if pa is not None and pb is not None and pa != pb:
                            ea = source_chunk[max(0, pa-900):pa+900]
                            eb = source_chunk[max(0, pb-900):pb+900]
                            strength = "verified" if same_year else "heuristic"
                            return True, strength, f"CLAIM A:\n{ea}\n\n[...]\n\nCLAIM B:\n{eb}"[:6000]
    return False, "none", ""


def compute_verification_confidence(
    insight: 'InsightCard',
    elements: Dict[str, Any],
    source_chunk: str = "",
    full_document: str = "",
    doc_claims_index: Optional[Dict[str, List[Dict[str, Any]]]] = None,
) -> Tuple[float, str, Dict[str, Any]]:
    claim_text = f"{insight.title} {insight.description} {insight.why_dangerous}"
    insight._modality = detect_modality(claim_text)
    evidence = {
        "semantic_support": 0.0,
        "verbatim_support": 0.0,
        "mechanism_support": 0.0,
        "modality_penalty": 0.0,
        "details": [],
        # Diagnostic telemetry only. These fields explain which verifier
        # families were applicable; they do not change acceptance thresholds.
        "diagnostics": {
            "claim_numeric_count": len(extract_number_claims(claim_text)),
            "dedicated_quote_fields_present": bool(
                (getattr(insight, "source_quote_a", "") or "").strip()
                and (getattr(insight, "source_quote_b", "") or "").strip()
            ),
            "semantic": {"passed": False, "strength": "none", "reason": ""},
            "strict_numeric": {"passed": False, "strength": "none", "reason": "not_run_no_source"},
            "target_funding": {"passed": False, "strength": "none", "reason": ""},
        },
    }
    semantic_passed, semantic_strength = _verify_semantic(insight, elements)
    evidence["diagnostics"]["semantic"] = {
        "passed": bool(semantic_passed),
        "strength": semantic_strength,
        "reason": (
            "semantic_check_passed" if semantic_passed else
            "fewer_than_two_numeric_claims"
            if evidence["diagnostics"]["claim_numeric_count"] < 2 else
            "no_numeric_semantic_conflict"
        ),
    }
    is_internal = getattr(insight, "_contradiction_type", "") in (
        "internal", "internal_structural")
    if semantic_passed:
        if semantic_strength == "verified":
            evidence["semantic_support"] = 0.60 if is_internal else 0.45
        elif semantic_strength == "heuristic":
            evidence["semantic_support"] = 0.40 if is_internal else 0.30
        evidence["details"].append(f"Semantic: {semantic_strength} (internal={is_internal})")
    else:
        nums = extract_insight_numbers(claim_text)
        if len(nums) >= 2:
            evidence["semantic_support"] = 0.2
            evidence["details"].append("Weak numeric semantic")
    evidence_source = full_document or source_chunk
    if evidence_source:
        verbatim_passed, verbatim_strength, verbatim_excerpt = _verify_strict(
            insight, elements, evidence_source, doc_claims_index=doc_claims_index
        )
        evidence["diagnostics"]["strict_numeric"] = {
            "passed": bool(verbatim_passed),
            "strength": verbatim_strength,
            "reason": (
                "strict_numeric_check_passed" if verbatim_passed else
                "fewer_than_two_numeric_claims"
                if evidence["diagnostics"]["claim_numeric_count"] < 2 else
                "no_source_grounded_comparable_numeric_pair"
            ),
        }
        if verbatim_passed:
            modality_weights = {"hard": 1.0, "mixed": 0.6, "soft": 0.3, "unknown": 0.5}
            modality_weight = modality_weights.get(insight._modality, 0.5)
            if verbatim_strength == "verified":
                evidence["verbatim_support"] = 0.3 * modality_weight
            else:
                evidence["verbatim_support"] = 0.1 * modality_weight
            evidence["details"].append(
                f"Verbatim: {verbatim_strength} (modality={insight._modality})"
            )
            # FIX #3: only overwrite evidence if current excerpt is empty or
            # fails a basic verbatim check -- never clobber a richer excerpt
            # assembled upstream (e.g. Pass 2's two-verbatim-quote assembly).
            if not insight._evidence_excerpt or not _verbatim_positions(
                    insight.title, insight._evidence_excerpt):
                insight._evidence_excerpt = verbatim_excerpt

    mechanism_passed, mechanism_strength, mechanism_excerpt = _verify_mechanism_cross(
        insight, elements, evidence_source, doc_claims_index
    )
    target_funding_pattern = bool(
        has_target_funding_conflict(insight._evidence_excerpt or "", claim_text)
        or has_target_funding_conflict(evidence_source, claim_text)
    )
    evidence["diagnostics"]["target_funding"] = {
        "passed": bool(mechanism_passed),
        "strength": mechanism_strength or "none",
        "reason": (
            "target_funding_check_passed" if mechanism_passed else
            "target_funding_pattern_not_found" if not target_funding_pattern else
            "target_funding_evidence_not_reconstructed"
        ),
    }
    if mechanism_passed:
        modality_weights = {"hard": 1.0, "mixed": 0.6, "soft": 0.3, "unknown": 0.5}
        weight = modality_weights.get(insight._modality, 0.5)
        evidence["mechanism_support"] = (0.30 if mechanism_strength == "verified" else 0.18) * weight
        evidence["details"].append(f"Mechanism: {mechanism_strength}")
        if not insight._evidence_excerpt:
            insight._evidence_excerpt = mechanism_excerpt

    modality_penalties = {
        "hard": 0.0,
        "mixed": -0.05,
        "soft": -0.15,
        "unknown": -0.10,
    }
    evidence["modality_penalty"] = modality_penalties.get(insight._modality, -0.10)
    if evidence["verbatim_support"] == 0 and evidence["semantic_support"] >= 0.3:
        evidence["semantic_support"] += 0.15
        evidence["details"].append("Semantic bonus (non-numeric)")
    raw = (
        evidence["semantic_support"]
        + evidence["verbatim_support"]
        + evidence.get("mechanism_support", 0.0)
        + evidence["modality_penalty"]
    )
    confidence = max(0.0, min(1.0, raw))
    if confidence >= 0.8:
        strength = "verified_strong"
    elif confidence >= 0.6:
        strength = "verified_moderate"
    elif confidence >= 0.4:
        strength = "heuristic_strong"
    elif confidence >= 0.2:
        strength = "heuristic_weak"
    else:
        strength = "unverified"
    # FIX ROOT-CAUSE #2: semantic_passed only checks the LLM's OWN narrative
    # (title + description + why_dangerous) for a text pattern — it never
    # touches the document.  Flooring confidence to 0.60 on that self-referential
    # signal let cards past _numeric_claims_grounded's two-sided verbatim check
    # (verbatim_support == 0) get rescued right back to MEDIUM.  The floor now
    # requires verbatim_support > 0, meaning the document itself actually
    # grounds at least one side of the claim.
    if (is_internal and semantic_passed
            and evidence["verbatim_support"] > 0
            and strength in ("heuristic_strong", "heuristic_weak")):
        strength = "verified_moderate"
        confidence = max(confidence, 0.60)
    insight._verification_confidence = confidence
    insight._verification_evidence = evidence

    ev_check = insight._evidence_excerpt or ""
    if ev_check:
        card_claims = extract_number_claims(
            f"{insight.title} {insight.description} {insight.why_dangerous}"
        )
        has_num = _numeric_claims_grounded(
            f"{insight.title} {insight.description} {insight.why_dangerous}", ev_check
        )
        has_ent = _evidence_has_title_entities(ev_check, insight)
        is_structural = getattr(insight, "_contradiction_type", "") == "internal_structural"
        gate_passed = has_num if is_structural else (has_num and has_ent)
        if not gate_passed:
            insight._evidence_excerpt = ""
            strength = "heuristic_weak"
            if confidence >= 0.2:
                confidence = min(confidence, 0.2)
                insight._verification_confidence = confidence

    return confidence, strength, evidence


def _verify_mechanism_cross(
    insight: "InsightCard",
    elements: Dict[str, Any],
    evidence_source: str,
    doc_claims_index: Optional[Dict[str, List[Dict[str, Any]]]] = None,
) -> Tuple[bool, str, str]:
    claim_text = f"{insight.title} {insight.description} {insight.why_dangerous}"
    ev = insight._evidence_excerpt or ""
    if not has_target_funding_conflict(ev, claim_text):
        if not has_target_funding_conflict(evidence_source, claim_text):
            return False, "", ""
    better = build_target_funding_evidence(evidence_source, insight, doc_claims_index)
    if better:
        ev = better
    if not ev:
        return False, "", ""
    strength = "verified" if _INSUFF_RE.search(claim_text) else "heuristic"
    return True, strength, ev


def build_target_funding_evidence(
    doc_text: str,
    insight: "InsightCard",
    doc_claims_index: Optional[Dict[str, List[Dict[str, Any]]]] = None,
    window: int = 900,
) -> str:
    claim_text = f"{insight.title} {insight.description} {insight.why_dangerous}"
    if doc_claims_index is None:
        doc_claims_index = build_doc_claim_index(doc_text)
    nums = extract_number_claims(claim_text)
    fund_candidates = [n for n in nums if n.get("dimension") == "currency"]
    target_candidates = [n for n in nums if n.get("dimension") not in ("currency", "unitless", "percent")]
    if not fund_candidates or not target_candidates:
        return ""

    # FIX: previously searched the WHOLE document for any number matching the
    # claimed value+dimension, then paired fund/target purely by position
    # distance — with no check that the two numbers were even about the same
    # topic. Now: require the local text AROUND each candidate number to
    # contain at least one of the card's own entities, so a found number only
    # counts as evidence for THIS card if it's actually discussed near the
    # thing the card is about.
    
    # Extract title entities (same logic as _evidence_has_title_entities)
    card_text = f"{insight.title} {insight.description}"
    proper_entities = _extract_proper_entities(card_text)
    if not proper_entities:
        generic_tokens = re.findall(r"[a-z]{4,}", card_text.lower())
        filtered_generic = [t for t in generic_tokens if t not in EVIDENCE_ENTITY_STOPWORDS]
        entity_list = filtered_generic[:3]  # Use top 3 generic entities
    else:
        entity_list = [e.lower() for e in proper_entities]

    def _entity_nearby(pos: int) -> bool:
        if not entity_list:
            return True  # no entity to check against; don't over-reject
        local = doc_text[max(0, pos - window):pos + window].lower()
        return any(e in local for e in entity_list)

    fund_docs = []
    for fund in fund_candidates:
        positions = _best_doc_positions(fund, doc_claims_index, claim_text)
        if positions:
            cand_pos = positions[0].get("start")
            if cand_pos is not None and _entity_nearby(cand_pos):
                fund_docs.append((fund, cand_pos))
        else:
            verb_pos = _verbatim_positions(fund["raw"], doc_text)
            if verb_pos:
                cand_pos = verb_pos[0]
                if _entity_nearby(cand_pos):
                    fund_docs.append((fund, cand_pos))
    
    target_docs = []
    for tgt in target_candidates:
        positions = _best_doc_positions(tgt, doc_claims_index, claim_text)
        if positions:
            cand_pos = positions[0].get("start")
            if cand_pos is not None and _entity_nearby(cand_pos):
                target_docs.append((tgt, cand_pos))
        else:
            verb_pos = _verbatim_positions(tgt["raw"], doc_text)
            if verb_pos:
                cand_pos = verb_pos[0]
                if _entity_nearby(cand_pos):
                    target_docs.append((tgt, cand_pos))

    if not fund_docs or not target_docs:
        return ""

    best_pair = None
    best_score = float('inf')
    for f, fpos in fund_docs:
        for t, tpos in target_docs:
            dist = abs(fpos - tpos)
            gap = abs(f["value"] - t["value"]) / max(abs(f["value"]), abs(t["value"]))
            score = dist - gap * 1000
            if score < best_score:
                best_score = score
                best_pair = (f, fpos, t, tpos)

    if not best_pair:
        return ""
    f, fpos, t, tpos = best_pair
    ea = doc_text[max(0, fpos - window):fpos + window]
    eb = doc_text[max(0, tpos - window):tpos + window]
    return f"CLAIM A:\n{ea}\n\n[...]\n\nCLAIM B:\n{eb}"[:6000]


def verify_contradiction_mechanism(
    insight: 'InsightCard',
    elements: Dict[str, Any],
    source_chunk: str = "",
    full_document: str = "",
    doc_claims_index: Optional[Dict[str, List[Dict[str, Any]]]] = None,
) -> Tuple[bool, str, str]:
    confidence, strength, evidence = compute_verification_confidence(
        insight, elements, source_chunk, full_document, doc_claims_index=doc_claims_index
    )
    passed = confidence >= 0.35 and bool(insight._evidence_excerpt)
    return passed, strength, insight._evidence_excerpt


def _safe_verify_mechanism(card, elements, source_chunk, doc_text, doc_claims_index, debug_expander=None):
    """Wraps verify_contradiction_mechanism so a single bad card can't take
    down the whole Pass 2 run. Mirrors the try/except already used around
    compute_verification_confidence at the recurrence-tracking stage."""
    try:
        return verify_contradiction_mechanism(
            card, elements, source_chunk, full_document=doc_text, doc_claims_index=doc_claims_index
        )
    except Exception as e:
        if debug_expander:
            debug_expander.write(f"⚠️ Verification failed for '{card.title}' (kept as unverified, not dropped): {type(e).__name__}: {e}")
        return False, "unverified", ""


_TARGET_RE = re.compile(
    r"\b(targets?|targeting|ambition|pledge|pledges|commits|commitment|requires?|requirement|mandates?|goal|objective|deploy|install|deliver|provide|achieve)\b",
    re.IGNORECASE,
)
_FUND_RE = re.compile(
    r"\b(fund|funding|budget|investment|invest|allocate|allocation|spend|cost|grant|subsidy|payment|cash|money)\b",
    re.IGNORECASE,
)
_INSUFF_RE = re.compile(
    r"\b(too small|underfunded|under-funded|not enough|insufficient|shortfall|gap|cannot|can't|fails to|outpaces|exceeds|unable|inadequate|not sufficient)\b",
    re.IGNORECASE,
)

def has_two_numeric_conflicts(text: str) -> bool:
    claims = extract_number_claims(text)
    if len(claims) < 2:
        return False
    by_dim = defaultdict(list)
    for c in claims:
        if c["dimension"] != "unitless":
            by_dim[c["dimension"]].append(c)
    for dim, group in by_dim.items():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                if a["value"] == 0 or b["value"] == 0:
                    continue
                lo, hi = sorted([a["value"], b["value"]])
                if hi > lo * 1.05:
                    return True
    return False

def has_target_funding_conflict(text: str, insight_text: str = "") -> bool:
    text = text or ""
    nums = extract_number_claims(text)
    if len(nums) < 2:
        return False
    currency = [n for n in nums if n.get("dimension") == "currency"]
    quantity = [n for n in nums if n.get("dimension") not in ("currency", "unitless", "percent")]
    if not currency or not quantity:
        return False
    if not _TARGET_RE.search(text) or not _FUND_RE.search(text):
        return False
    return bool(_INSUFF_RE.search(f"{text} {insight_text or ''}"))


def grounding_score(insight: 'InsightCard', elements: Dict[str, Any]) -> float:
    grounded_desc = getattr(insight, "_grounded_description", insight.description)
    grounded_why = getattr(insight, "_grounded_why_dangerous", insight.why_dangerous)
    text = (insight.title + " " + grounded_desc + " " + grounded_why).lower()
    ent_matches = 0
    for key in ["policy_instruments", "actors", "dependencies", "constraints", "preconditions", "mandates"]:
        for item in elements.get(key, []):
            if isinstance(item, dict):
                name = item.get("name", "").lower() if key == "policy_instruments" else str(item).lower()
            else:
                name = str(item).lower()
            if name and re.search(r'\b' + re.escape(name) + r'\b', text):
                ent_matches += 1

    if ent_matches == 0:
        return 0.0
    insight_nums = extract_insight_numbers(text)
    doc_nums = []
    for raw in elements.get("numbers", []):
        val = _parse_number_from_value(str(raw))
        if val is not None:
            doc_nums.append(val)
    for instr in elements.get("policy_instruments", []):
        desc = instr.get("description", "") if isinstance(instr, dict) else ""
        doc_nums.extend(extract_insight_numbers(desc))
    for actor in elements.get("actors", []):
        doc_nums.extend(extract_insight_numbers(str(actor)))
    grounded_nums = [v for v in insight_nums if any(abs(v - d) < 0.01 for d in doc_nums)]
    num_ratio = len(grounded_nums) / max(1, len(insight_nums)) if insight_nums else 0.5
    return min(1.0, (ent_matches * 0.3) + (num_ratio * 0.7))


def extract_mechanism_roles(text: str, elements: Dict[str, Any]) -> Set[Tuple[str, str, str]]:
    text_lower = text.lower()
    entities = set()
    for key in ["policy_instruments", "actors", "dependencies", "constraints", "preconditions", "mandates"]:
        for item in elements.get(key, []):
            if isinstance(item, dict):
                name = item.get("name", "").lower() if key == "policy_instruments" else str(item).lower()
            else:
                name = str(item).lower()
            if name and len(name) > 2:
                entities.add(name)
    entities.update({"fund", "scheme", "programme", "policy", "act", "strategy", "target", "goal", "budget", "investment"})

    triples = set()

    def has_negation(match_obj) -> bool:
        window = text_lower[max(0, match_obj.start() - 1000):match_obj.start()]
        sentences = re.split(r'(?<=[.!?])\s+', window)
        for sent in sentences[-2:]:
            if re.search(r'\b(not|no|never|without|lack|lacks|lacking)\b', sent):
                return True
        return False

    for role, pattern, val_idx in ROLE_PATTERNS:
        for m in re.finditer(pattern, text_lower, re.IGNORECASE):
            if has_negation(m):
                continue
            val = m.group(val_idx).strip() if m.lastindex and m.lastindex >= val_idx else ""
            entity = None
            if m.lastindex >= 1 and val_idx != 1:
                cand = m.group(1).strip()
                if any(e in cand for e in entities) or len(cand.split()) <= 5:
                    entity = cand
            if not entity:
                prefix = text_lower[:m.start()]
                for e in sorted(entities, key=len, reverse=True):
                    if e in prefix[-200:]:
                        entity = e
                        break
            if entity and val:
                triples.add((entity, role, val))
    return triples


@dataclass
class InsightCard:
    title: str
    description: str
    real_world_anchor: str
    why_dangerous: str
    signal_type: str = "unknown"
    # v3: semantic class shown to the user. Do not infer contradiction-ness from confidence.
    finding_class: str = "contradiction"
    claim_relation: str = "unknown"
    confidence: str = "medium"
    _confidence_score: float = 50.0
    _contradiction_strength: str = "heuristic"
    _anchor_support: str = "UNKNOWN"
    _contradiction_type: str = "unknown"
    _mechanism_roles: Set[Tuple[str, str, str]] = field(default_factory=set)
    _entity_fingerprint: str = ""
    _recurrence_count: int = 0
    _cluster_size: int = 1
    source_chunk: str = ""
    _evidence_excerpt: str = ""
    _modality: str = "unknown"
    _verification_confidence: float = 0.0
    _verification_evidence: Dict[str, Any] = field(default_factory=dict)
    _grounded_description: str = ""
    _grounded_why_dangerous: str = ""
    failure_actors: List[str] = field(default_factory=list)
    timing_window: str = ""
    causal_chain: List[str] = field(default_factory=list)
    third_order_effect: str = ""
    scenario_raw: str = ""
    source_quote_a: str = ""
    source_quote_b: str = ""
    _judge_raw: str = ""
    # ---- Multi-agent ("swarm") divergence fields (2026-09-04) ----
    agent_id: str = ""                     # which independent detector produced this card
    _agent_agreement: int = 1              # how many independent agents surfaced the same finding
    _agreement_agents: List[str] = field(default_factory=list)  # ids of agreeing agents
    # ---- Cross-document / cross-run memory fields (2026-09-04) ----
    _memory_count: int = 0                 # occurrences of this pattern across ALL runs+docs (persistent)
    _memory_distinct_docs: int = 0         # how many distinct documents it has appeared in
    _memory_materialized: bool = False     # was this pattern previously confirmed/materialized?
    _swarm_cluster_id: Optional[int] = None
    # ---- Structural provenance / locality (v3.1) ----
    _structural_entity: str = ""
    _structural_claim_a: Dict[str, Any] = field(default_factory=dict)
    _structural_claim_b: Dict[str, Any] = field(default_factory=dict)
    _priority_boost: float = 0.0
    # ---- V4.1 provenance / dual-gate trace (2026-09-11) ----
    # Where the card came from: "llm" | "numeric_structural" |
    # "lexical_similarity" | "entity_pairing" | "miner" | "structural" |
    # "merged".  A proposal (candidate) becomes a finding (InsightCard) ONLY
    # after claim-extraction -> typing -> relation -> semantic gates ->
    # evidence -> judge.  The candidate_origin field lets any downstream
    # consumer attribute the result to the originating proposer.
    candidate_origin: str = ""
    # Deterministic v2-contract gate verdict for this candidate ("keep" or
    # "reject:<family>"), computed WITHOUT API.  Kept alongside the real
    # pipeline outcome so we can isolate where a regression happened.
    _v2_gate_result: str = ""
    # Actual pipeline outcome for the same candidate ("keep"/"reject" +
    # which stage dropped it).
    _v4_gate_result: str = ""
    # Identifiers + features of the underlying proposal (when proposer-born).
    proposal_ids: List[str] = field(default_factory=list)
    proposal_features: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        d = asdict(self)
        d['_mechanism_roles'] = list(self._mechanism_roles)
        return d

    @classmethod
    def from_dict(cls, data: Dict):
        payload = dict(data)
        roles = payload.pop('_mechanism_roles', [])
        obj = cls(**payload)
        obj._mechanism_roles = set(tuple(r) for r in roles)
        return obj


class RecurrenceTracker:
    """Tracks a contradiction pattern's recurrence.

    The legacy behaviour tracked recurrence only WITHIN a single run (a plain
    dict of fingerprint -> count inside st.session_state['recurrence_store']).
    That store was reset every run, so it could never answer the question that
    makes adversarial intelligence defensible across documents: "have I seen
    this contradiction pattern before, in a different policy document, and did
    it subsequently materialize?"

    This upgraded tracker keeps BOTH run-local recurrence AND a PERSISTENT
    cross-document/cross-run memory. The persistent store is a JSON file on
    disk (path or an injected path) keyed by the same mechanism-role
    fingerprint, and records, per pattern:

      * count            - total occurrences across all runs+docs
      * distinct_docs    - how many distinct documents it has appeared in
      * docs             - per-doc occurrence counts (keyed by doc hash)
      * first_seen       - ISO timestamp of first sighting
      * last_seen        - ISO timestamp of most recent sighting
      * materialized     - True once the pattern was confirmed (verified /
                           judged) in some run, marking it as a real risk
                           rather than a speculative lead
      * avg_judge_score  - rolling mean of the independent judge 0-1 scores
      * n_scores         - how many judge scores contributed

    The whole store is pure-logic (no streamlit), thread-agnostic for reads and
    safely appended from the main thread on register().
    """

    def __init__(self, store: Dict[str, int], memory_path: Optional[str] = None,
                 doc_id: str = "", lock: Any = None):
        # Legacy run-local recurrence store (fingerprint -> count). Combines
        # in-run recurrence with persisted counts so both feed `get_boost`.
        self.store = store
        self.doc_id = doc_id or ""
        self.memory_path = memory_path
        self._lock = lock
        self._memory: Dict[str, Dict[str, Any]] = {}
        self._local_deltas: Dict[str, Dict[str, Any]] = {}
        self.persistence_error: Optional[str] = None
        if self.memory_path:
            self._load_memory()

    # ---- persistent memory (de)serialization ----
    def _load_memory(self) -> None:
        try:
            if self.memory_path and os.path.exists(self.memory_path):
                with open(self.memory_path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    self._memory = data
                else:
                    self.persistence_error = "memory store is not a JSON object"
        except Exception:
            self.persistence_error = "memory store could not be loaded"
            self._memory = {}

    @contextlib.contextmanager
    def _file_lock(self, lock_path: str, timeout: float = 10.0, poll: float = 0.05):
        """Guard the read-merge-write cycle with a bounded advisory lock."""
        lock_dir = os.path.dirname(lock_path)
        if lock_dir and not os.path.exists(lock_dir):
            os.makedirs(lock_dir, exist_ok=True)
        try:
            import fcntl
            fh = open(lock_path, "a+")
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                yield
            finally:
                try:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                finally:
                    fh.close()
            return
        except ImportError:
            pass

        deadline = time.time() + timeout
        fd = None
        while True:
            try:
                fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                break
            except FileExistsError:
                if time.time() >= deadline:
                    break
                time.sleep(poll)
        try:
            yield
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                    os.unlink(lock_path)
                except OSError:
                    pass

    def _write_memory_file(self, data: Dict[str, Any]) -> None:
        d = os.path.dirname(self.memory_path)
        if d and not os.path.exists(d):
            os.makedirs(d, exist_ok=True)
        fd, temp_path = tempfile.mkstemp(
            prefix=".horizonseed-memory-", suffix=".tmp", dir=d or None
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, sort_keys=True)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(temp_path, self.memory_path)
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def save_memory(self) -> None:
        if not self.memory_path:
            return
        lock_path = self.memory_path + ".lock"
        try:
            with self._file_lock(lock_path):
                base = {}
                try:
                    if os.path.exists(self.memory_path):
                        with open(self.memory_path, "r", encoding="utf-8") as fh:
                            loaded = json.load(fh)
                        if isinstance(loaded, dict):
                            base = loaded
                except Exception:
                    base = dict(self._memory)

                now = datetime.datetime.now().isoformat(timespec="seconds")
                for fp, delta in self._local_deltas.items():
                    rec = base.setdefault(fp, {
                        "count": 0, "distinct_docs": 0, "docs": {},
                        "first_seen": None, "last_seen": None,
                        "materialized": False, "avg_judge_score": None, "n_scores": 0,
                    })
                    rec["count"] = rec.get("count", 0) + delta.get("count", 0)
                    for doc_id, n in delta.get("docs", {}).items():
                        rec.setdefault("docs", {})[doc_id] = (
                            rec.get("docs", {}).get(doc_id, 0) + n
                        )
                    rec["distinct_docs"] = len(rec.get("docs", {}))
                    if delta.get("count", 0) or delta.get("materialized"):
                        if not rec.get("first_seen"):
                            rec["first_seen"] = now
                        rec["last_seen"] = now
                    for score in delta.get("scores", []):
                        n = rec.get("n_scores", 0)
                        mean = rec.get("avg_judge_score")
                        rec["avg_judge_score"] = (
                            float(score) if mean is None
                            else (mean * n + float(score)) / (n + 1)
                        )
                        rec["n_scores"] = n + 1
                    if delta.get("materialized"):
                        rec["materialized"] = True

                self._write_memory_file(base)
                self._memory = base
                self.persistence_error = None
        except Exception:
            self.persistence_error = "memory store could not be saved"

    # ---- fingerprinting ----
    def get_fingerprint(self, insight: 'InsightCard') -> str:
        if not insight._mechanism_roles:
            return f"{normalize_title(insight.title)}|{insight.signal_type}"
        sorted_roles = sorted({f"{e}:{r}" for e, r, v in insight._mechanism_roles})
        return "|".join(sorted_roles)

    # ---- registration ----
    def register(self, insight: 'InsightCard', judge_score: Optional[float] = None) -> int:
        fp = self.get_fingerprint(insight)
        count = self.store.get(fp, 0) + 1
        self.store[fp] = count

        if not (self.memory_path or self._memory):
            return count  # legacy mode: run-local only

        # Update the persistent cross-run store.
        rec = self._memory.setdefault(
            fp, {"count": 0, "distinct_docs": 0, "docs": {},
                 "first_seen": None, "last_seen": None,
                 "materialized": False, "avg_judge_score": None, "n_scores": 0})
        rec["count"] = rec.get("count", 0) + 1
        if self.doc_id:
            rec.setdefault("docs", {})[self.doc_id] = rec.get("docs", {}).get(self.doc_id, 0) + 1
            rec["distinct_docs"] = len(rec.get("docs", {}))
        now = datetime.datetime.now().isoformat(timespec="seconds")
        if not rec.get("last_seen"):
            rec["first_seen"] = now
        rec["last_seen"] = now

        # Fold an independent-judge score into the rolling mean.
        if judge_score is not None:
            n = rec.get("n_scores", 0)
            mean = rec.get("avg_judge_score")
            if mean is None:
                mean = float(judge_score)
            else:
                mean = (mean * n + float(judge_score)) / (n + 1)
            rec["avg_judge_score"] = mean
            rec["n_scores"] = n + 1

        delta = self._local_deltas.setdefault(
            fp, {"count": 0, "docs": {}, "scores": [], "materialized": False}
        )
        delta["count"] += 1
        if self.doc_id:
            delta["docs"][self.doc_id] = delta["docs"].get(self.doc_id, 0) + 1
        if judge_score is not None:
            delta["scores"].append(float(judge_score))

        # Materialize if the card reached a verified/judge-confirmed verdict.
        if self._is_materialized_verdict(insight):
            self.materialize(insight)

        return count

    @staticmethod
    def _is_materialized_verdict(insight: 'InsightCard') -> bool:
        strength = getattr(insight, "_contradiction_strength", "") or ""
        if strength in ("verified_strong", "verified_moderate"):
            return True
        judge = getattr(insight, "_judge_score", None)
        if judge is not None and judge >= 0.7:
            return True
        return False


    def materialize(self, insight: 'InsightCard') -> bool:
        """Mark a pattern as confirmed/materialized in the persistent store.
        Returns True if this call flipped the flag from False -> True.
        """
        fp = self.get_fingerprint(insight)
        rec = self._memory.get(fp)
        if rec is None:
            rec = self._memory.setdefault(
                fp, {"count": 0, "distinct_docs": 0, "docs": {},
                     "first_seen": None, "last_seen": None,
                     "materialized": False, "avg_judge_score": None, "n_scores": 0})
        if rec.get("materialized"):
            return False
        rec["materialized"] = True
        delta = self._local_deltas.setdefault(
            fp, {"count": 0, "docs": {}, "scores": [], "materialized": False}
        )
        delta["materialized"] = True
        return True

    def attach_memory(self, insight: 'InsightCard') -> None:
        """Write cross-run memory facts onto the card for scoring/display."""
        fp = self.get_fingerprint(insight)
        rec = self._memory.get(fp)
        if not rec:
            insight._memory_count = self.store.get(fp, 0)
            insight._memory_distinct_docs = 0
            insight._memory_materialized = False
            return
        insight._memory_count = rec.get("count", 0)
        insight._memory_distinct_docs = rec.get("distinct_docs", 0)
        insight._memory_materialized = bool(rec.get("materialized", False))

    def get_memory_record(self, insight: 'InsightCard') -> Optional[Dict[str, Any]]:
        fp = self.get_fingerprint(insight)
        return self._memory.get(fp)

    def get_boost(self, insight: 'InsightCard') -> float:
        """Return a *priority* boost, never a truth/confidence boost.

        Recurrence is evidence that a pattern is worth investigating again; it
        is not evidence that the current occurrence is true.  The old behavior
        could create a self-reinforcing hallucination loop where one mistaken
        materialization increased future confidence.  Callers should use this
        only for ranking/triage, never for contradiction confidence.
        """
        fp = self.get_fingerprint(insight)
        count = self.store.get(fp, 0)
        priority = 0.0
        if count > 1:
            priority = min(15, 5 * math.log2(count))
        rec = self._memory.get(fp)
        if rec and rec.get("distinct_docs", 0) >= 2:
            priority = max(priority, min(10.0, 3.0 * math.log2(rec.get("distinct_docs", 2))))
        return priority

    def get_count(self, insight: 'InsightCard') -> int:
        fp = self.get_fingerprint(insight)
        return self.store.get(fp, 0)

    def get_memory_path(self) -> Optional[str]:
        return self.memory_path

    def get_memory_stats(self) -> Dict[str, Any]:
        total_patterns = len(self._memory)
        materialized = sum(1 for r in self._memory.values() if r.get("materialized"))
        multi_doc = sum(1 for r in self._memory.values() if r.get("distinct_docs", 0) >= 2)
        return {"total_patterns": total_patterns, "materialized": materialized,
                "multi_doc": multi_doc, "path": self.memory_path,
                "persistence_error": self.persistence_error}


def _cross_agent_similar(card_a: 'InsightCard', card_b: 'InsightCard',
                         cos_sim_fn: Optional[Callable[[Any, Any], Any]] = None) -> bool:
    """Return True if two cards from different agents describe the SAME finding.

    Uses the same similarity signals the pipeline already trusts for dedup:
    mechanism-role Jaccard first (the strongest anti-hallucination signal), then
    optional semantic cosine similarity on title+description, then 4-gram
    Jaccard as a deterministic fallback.
    """
    if _mechanism_jaccard(card_a._mechanism_roles, card_b._mechanism_roles) >= MECHANISM_JACCARD_THRESHOLD:
        return True
    text_a = f"{card_a.title}. {card_a.description}"
    text_b = f"{card_b.title}. {card_b.description}"
    if cos_sim_fn is not None:
        try:
            import numpy as _np
            va = _np.array(cos_sim_fn([text_a], [text_b]))
            sim = float(va[0][0]) if va.ndim == 2 else float(va[0] if va.ndim == 1 else va)
            if sim >= SEMANTIC_DEDUP_THRESHOLD:
                return True
        except Exception:
            pass
    na = _char_ngrams(text_a, n=4)
    nb = _char_ngrams(text_b, n=4)
    return _jaccard(na, nb) >= NGRAM_DEDUP_THRESHOLD


def reconcile_multi_agent(cards: List['InsightCard'],
                          cos_sim_fn: Optional[Callable[[Any, Any], Any]] = None):
    """Merge candidate streams from independent agents into ONE reconciled
    stream carrying the divergence signal.

    A card corroborated by several independent detectors is stronger; a card
    found by only one is a lead to interrogate, not a verdict.

    Returns (reconciled_cards, clusters). Each reconciled card has
    ``_agent_agreement`` (>=1) and ``_agreement_agents`` (agent id list).
    """
    n = len(cards)
    if n == 0:
        return [], []
    used = [False] * n
    clusters = []
    for i in range(n):
        if used[i]:
            continue
        cluster = [i]
        used[i] = True
        for j in range(i + 1, n):
            if used[j]:
                continue
            if _cross_agent_similar(cards[i], cards[j], cos_sim_fn):
                cluster.append(j)
                used[j] = True
        clusters.append(cluster)

    reconciled = []
    for cl in clusters:
        members = [cards[idx] for idx in cl]
        # Pick representative using *evidence* not the (often-default)
        # confidence score. This avoids the regression where reconciliation
        # happened before judge scoring updated _confidence_score.
        def _rep_key(x: 'InsightCard') -> float:
            # Evidence-first heuristics:
            ev = (getattr(x, "_evidence_excerpt", None) or "")
            ev_len = len(ev.strip())
            # Prefer structural cards only if they have non-empty evidence; the
            # final structural verbatim gate will still blank invalid evidence.
            is_struct = getattr(x, "_contradiction_type", "") == "internal_structural"
            struct_bonus = 10_000.0 if is_struct and ev_len > 0 else 0.0
            verified_bonus = 50_000.0 if getattr(x, "_doc_only_verified", False) else 0.0
            title_ok = _evidence_has_title_entities(ev, x)
            title_bonus = 2500.0 if title_ok else 0.0
            # If confidence was already computed, let it break ties last.
            conf = float(getattr(x, "_confidence_score", 0.0) or 0.0)
            return struct_bonus + verified_bonus + title_bonus + ev_len + conf

        rep = max(members, key=_rep_key)
        agents = []
        seen_agents = set()
        for m in members:
            aid = m.agent_id or ""
            if aid and aid not in seen_agents:
                seen_agents.add(aid)
                agents.append(aid)
        rep._agent_agreement = len(seen_agents)
        rep._agreement_agents = agents
        reconciled.append(rep)
    return reconciled, clusters


def tag_multi_agent_clusters(
    cards: List['InsightCard'],
    cos_sim_fn: Optional[Callable[[Any, Any], Any]] = None,
) -> List['InsightCard']:
    """Tag every swarm card with its similarity cluster without collapsing it."""
    if not cards:
        return []
    used = [False] * len(cards)
    clusters = []
    for i in range(len(cards)):
        if used[i]:
            continue
        cluster = [i]
        used[i] = True
        for j in range(i + 1, len(cards)):
            if not used[j] and _cross_agent_similar(cards[i], cards[j], cos_sim_fn):
                cluster.append(j)
                used[j] = True
        clusters.append(cluster)

    for cluster_id, indices in enumerate(clusters):
        agents = []
        seen = set()
        for index in indices:
            agent_id = cards[index].agent_id or ""
            if agent_id and agent_id not in seen:
                seen.add(agent_id)
                agents.append(agent_id)
        for index in indices:
            cards[index]._swarm_cluster_id = cluster_id
            cards[index]._agent_agreement = max(1, len(seen))
            cards[index]._agreement_agents = list(agents)
    return cards


def reconcile_multi_agent_post_score(cards: List['InsightCard'], discovery_trace=None) -> List['InsightCard']:
    """Keep the highest-confidence member of each tagged swarm cluster."""
    if discovery_trace is not None:
        from discovery_trace import trace_card, card_trace_id
        for card in cards:
            trace_card(discovery_trace, "reconcile_multi_agent_post_score.input", card,
                       status="entered")
    groups = defaultdict(list)
    singles = []
    for card in cards:
        cluster_id = getattr(card, "_swarm_cluster_id", None)
        if cluster_id is None:
            singles.append(card)
        else:
            groups[cluster_id].append(card)

    representatives = []
    for members in groups.values():
        if len(members) == 1:
            representatives.append(members[0])
            continue
        representatives.append(max(members, key=lambda x: (
            float(getattr(x, "_confidence_score", 0.0) or 0.0),
            len((getattr(x, "_evidence_excerpt", "") or "").strip()),
        )))
    result = singles + representatives
    if discovery_trace is not None:
        for card in singles:
            trace_card(discovery_trace, "reconcile_multi_agent_post_score.output", card,
                       status="kept", reason="untagged_card",
                       extra={"survivor_id": card_trace_id(card), "dropped_id": None})
        for members, chosen in zip(groups.values(), representatives):
            for card in members:
                kept = card is chosen
                trace_card(discovery_trace, "reconcile_multi_agent_post_score.output", card,
                           status="kept" if kept else "dropped",
                           reason="tagged_swarm_cluster_confidence_then_evidence_length",
                           extra={"cluster_id": card._swarm_cluster_id,
                                  "cluster_member_ids": [card_trace_id(m) for m in members],
                                  "survivor_id": card_trace_id(chosen),
                                  "dropped_id": None if kept else card_trace_id(card),
                                  "confidence_score": card._confidence_score,
                                  "survivor_confidence_score": chosen._confidence_score,
                                  "evidence_length": len((card._evidence_excerpt or "").strip()),
                                  "survivor_evidence_length": len((chosen._evidence_excerpt or "").strip())})
    return result


def _extract_proper_entities(text: str) -> Set[str]:
    proper = set(re.findall(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b', text))
    proper.update(re.findall(r'\b[A-Z]{2,}\b', text))
    for m in re.finditer(r'\b(?:Wales|Scotland|England|Northern Ireland|UK|EU|UN|NHS|BBC|ONS|BEIS|CCC|HMT)\b', text):
        proper.add(m.group(0))
    return {p for p in proper if p.lower() not in PROPER_TOKEN_STOPWORDS}


def _evidence_has_title_entities(evidence: str, card: 'InsightCard') -> bool:
    if not evidence:
        return False

    card_text = f"{card.title} {card.description}"
    proper_entities = _extract_proper_entities(card_text)

    if not proper_entities:
        generic_tokens = re.findall(r"[a-z]{4,}", card_text.lower())
        filtered_generic = [t for t in generic_tokens if t not in EVIDENCE_ENTITY_STOPWORDS]
        if len(filtered_generic) < 2:
            return False
        evidence_lower = evidence.lower()
        matches = sum(1 for t in filtered_generic if t in evidence_lower)
        return matches >= 2

    evidence_lower = evidence.lower()
    for entity in proper_entities:
        if entity.lower() in evidence_lower:
            return True

    return False


def _structural_evidence_valid(evidence: str, card: 'InsightCard') -> bool:
    if not evidence:
        return False
    claim_a = getattr(card, "_structural_claim_a", {}) or {}
    claim_b = getattr(card, "_structural_claim_b", {}) or {}
    claims = [claim_a, claim_b] if claim_a and claim_b else extract_number_claims(card.description)[:2]
    if len(claims) < 2:
        return False
    if not all(_verbatim_positions(c.get("raw", ""), evidence) for c in claims[:2]):
        return False

    # Stronger provenance rule for structural cards: the resolved subject must
    # be locally visible around BOTH numeric claims. This prevents a broad
    # concatenated excerpt from laundering an unrelated £500m figure into a
    # "local authorities: conflicting currency figures" card.
    entity = getattr(card, "_structural_entity", "") or ""
    if entity and card.source_chunk:
        doc_text = card.source_chunk
        if not (_claim_subject_locally_grounded(doc_text, claims[0], entity)
                and _claim_subject_locally_grounded(doc_text, claims[1], entity)):
            return False
    return True


def _mechanism_jaccard(roles_a: Set[Tuple], roles_b: Set[Tuple]) -> float:
    if not roles_a or not roles_b:
        return 0.0
    struct_a = set((e, r) for e, r, v in roles_a)
    struct_b = set((e, r) for e, r, v in roles_b)
    if not (struct_a | struct_b):
        return 0.0
    return len(struct_a & struct_b) / len(struct_a | struct_b)


def _char_ngrams(text: str, n: int = 4) -> Set[str]:
    text = re.sub(r'\s+', ' ', text.lower()).strip()
    if len(text) < n:
        return {text}
    return {text[i:i + n] for i in range(len(text) - n + 1)}


def _jaccard(a: Set[str], b: Set[str]) -> float:
    if not a or not b:
        return 0.0
    union = len(a | b)
    if union == 0:
        return 0.0
    return len(a & b) / union



def _deterministic_finding_key(card: 'InsightCard') -> str:
    """Stable semantic key used before embedding/title deduplication."""
    nums = _text_claim_numbers(card)
    vals = []
    for c in nums[:4]:
        year = c.get("year")
        # Normalize a missing year to a stable sentinel so mixed-type
        # tuples (str|None, float, ...) remain sortable. None would win
        # every comparison and crash the sort on Python 3.
        year_sort = year if year is not None else ""
        vals.append((str(c.get("dimension")), round(float(c.get("value", 0.0)), 6), year_sort, str(c.get("role", ""))))
    vals.sort()
    entity = re.sub(r"[^a-z0-9]+", " ", str(getattr(card, "title", "")).lower()).strip()
    # Collapse common surface wording around the same policy mechanism.
    for token in ("mismatch", "gap", "funding", "target", "ambition", "vs", "and", "the", "deployment"):
        entity = re.sub(rf"\b{re.escape(token)}\b", " ", entity)
    entity = re.sub(r"\s+", " ", entity).strip()
    relation = str(getattr(card, "claim_relation", "unknown"))
    return f"{entity}|{relation}|{vals}"


def deterministic_deduplicate(insights: List['InsightCard'], discovery_trace=None) -> List['InsightCard']:
    """Prefer the strongest evidence card for the same typed semantic finding."""
    if discovery_trace is not None:
        from discovery_trace import trace_card, card_trace_id
        traced_keys = []
    buckets: Dict[str, 'InsightCard'] = {}
    for card in insights:
        key = _deterministic_finding_key(card)
        if discovery_trace is not None:
            traced_keys.append((card, key))
            trace_card(discovery_trace, "deterministic_deduplicate.input", card,
                       status="entered", extra={"semantic_key": key})
        current = buckets.get(key)
        if current is None:
            buckets[key] = card
            continue
        cur_score = (getattr(current, "_confidence_score", 0.0), getattr(current, "_judge_score", 0.0) or 0.0)
        new_score = (getattr(card, "_confidence_score", 0.0), getattr(card, "_judge_score", 0.0) or 0.0)
        if new_score > cur_score:
            buckets[key] = card
            if discovery_trace is not None:
                trace_card(discovery_trace, "deterministic_deduplicate", current,
                           status="replaced", reason="same_semantic_key_higher_score",
                           extra={"semantic_key": key, "dropped_id": card_trace_id(current),
                                  "survivor_id": card_trace_id(card),
                                  "removed_score": cur_score, "survivor_score": new_score})
    if discovery_trace is not None:
        for card, key in traced_keys:
            survivor = buckets[key]
            kept = card is survivor
            trace_card(discovery_trace, "deterministic_deduplicate.output", card,
                       status="kept" if kept else "dropped", reason="same_semantic_key",
                       extra={"semantic_key": key, "survivor_id": card_trace_id(survivor),
                              "dropped_id": None if kept else card_trace_id(card)})
    return list(buckets.values())

def deduplicate_insights(
    insights: List['InsightCard'],
    elements: Dict[str, Any],
    embed_fn: Optional[Callable[[List[str]], Any]] = None,
    cos_sim_fn: Optional[Callable[[Any, Any], Any]] = None,
    sim_probe: Optional[Callable[[int, int, float, str, str], None]] = None,
    discovery_trace=None,
):
    if discovery_trace is not None:
        from discovery_trace import trace_call, trace_card, card_trace_id
        cluster_edges = []
        for card in insights:
            trace_card(discovery_trace, "deduplicate_insights.input", card, status="entered")
    n = len(insights)
    if n == 0:
        return [], [], "none"

    use_semantic = embed_fn is not None and cos_sim_fn is not None
    cos_sim = None
    dedup_path_label = "mechanism-only"
    if use_semantic:
        texts = [f"{i.title}. {i.description}" for i in insights]
        embeddings = embed_fn(texts)
        cos_sim = cos_sim_fn(embeddings, embeddings)
        dedup_path_label = "semantic"
    else:
        texts = [f"{i.title}. {i.description}" for i in insights]
        _ngrams = [_char_ngrams(t, n=4) for t in texts]
        cos_sim = [[0.0] * n for _ in range(n)]
        for a in range(n):
            for b in range(a + 1, n):
                sim = _jaccard(_ngrams[a], _ngrams[b])
                cos_sim[a][b] = cos_sim[b][a] = sim
        use_semantic = True
        dedup_path_label = "ngram"

    used = [False] * n
    clusters = []
    for i in range(n):
        if used[i]:
            continue
        cluster = [i]
        used[i] = True
        for j in range(i + 1, n):
            if used[j]:
                continue
            is_dup = False
            if use_semantic and dedup_path_label == "semantic" and float(cos_sim[i][j]) >= SEMANTIC_DEDUP_THRESHOLD:
                is_dup = True
                if discovery_trace is not None:
                    dup_reason = "semantic_similarity"
            elif use_semantic and dedup_path_label == "ngram" and float(cos_sim[i][j]) >= NGRAM_DEDUP_THRESHOLD:
                is_dup = True
                if discovery_trace is not None:
                    dup_reason = "ngram_similarity"
            elif _mechanism_jaccard(insights[i]._mechanism_roles, insights[j]._mechanism_roles) >= MECHANISM_JACCARD_THRESHOLD:
                is_dup = True
                if discovery_trace is not None:
                    dup_reason = "mechanism_jaccard"
            if sim_probe is not None:
                sim_probe(i, j, float(cos_sim[i][j]), insights[i].title, insights[j].title)
            if is_dup:
                cluster.append(j)
                used[j] = True
                if discovery_trace is not None:
                    edge = {"seed_id": card_trace_id(insights[i]),
                            "member_id": card_trace_id(insights[j]), "reason": dup_reason,
                            "similarity": float(cos_sim[i][j]),
                            "threshold": (SEMANTIC_DEDUP_THRESHOLD if dup_reason == "semantic_similarity"
                                          else NGRAM_DEDUP_THRESHOLD if dup_reason == "ngram_similarity"
                                          else MECHANISM_JACCARD_THRESHOLD)}
                    if dup_reason == "mechanism_jaccard":
                        edge["mechanism_similarity"] = _mechanism_jaccard(
                            insights[i]._mechanism_roles, insights[j]._mechanism_roles)
                    cluster_edges.append((i, edge))
        clusters.append(cluster)

    reps = [max((insights[idx] for idx in cl), key=lambda x: x._confidence_score) for cl in clusters]
    path = f"{dedup_path_label}+mechanism" if use_semantic else "mechanism-only"
    if discovery_trace is not None:
        for cl, rep in zip(clusters, reps):
            edges = [edge for seed, edge in cluster_edges if seed == cl[0]]
            details = {"seed_id": card_trace_id(insights[cl[0]]),
                       "survivor_id": card_trace_id(rep),
                       "cluster_member_ids": [card_trace_id(insights[idx]) for idx in cl],
                       "cluster_edges": edges, "path": path,
                       "selection_reason": "highest_confidence_first_on_tie"}
            trace_call(discovery_trace, "record", "deduplicate_insights.cluster",
                       status="observed", item_id=card_trace_id(rep), data=details)
            for idx in cl:
                card = insights[idx]
                kept = card is rep
                trace_card(discovery_trace, "deduplicate_insights.output", card,
                           status="kept" if kept else "dropped",
                           reason="cluster_member_selected_by_confidence" if edges else "singleton",
                           extra={**details, "dropped_id": None if kept else card_trace_id(card)})
    return reps, clusters, path



def _text_claim_numbers(insight: 'InsightCard') -> List[Dict[str, Any]]:
    return extract_number_claims(
        f"{insight.title} {insight.description} {insight.why_dangerous}"
    )[:6]


FINDING_CLASSES = {"contradiction", "delivery_risk", "external_critique"}


def classify_finding_class(insight: 'InsightCard') -> str:
    """Classify the *kind* of finding without using its confidence score.

    contradiction      = two document claims cannot both hold under compatible scope/time/predicate
    delivery_risk      = target/ambition + funding/delivery mechanism may be insufficient, but can coexist
    external_critique  = the claim depends on evidence outside the document
    """
    ctype = str(getattr(insight, "_contradiction_type", "") or "").lower()
    if ctype in {"external_critique", "external", "externalcritique"}:
        return "external_critique"
    signal = str(getattr(insight, "signal_type", "") or "").lower()
    title = f"{insight.title} {insight.description}".lower()
    if signal == "orphan_artifact" or any(x in title for x in (
        "funding shortfall", "funding gap", "target exceeds available funding",
        "target vs funding", "target outpaces", "underfund", "insufficient funding",
        "modest fund", "not matched by funding", "funding does not match"
    )):
        return "delivery_risk"
    return "contradiction"


def _explicit_insufficiency(text: str) -> bool:
    t = (text or "").lower()
    return any(x in t for x in (
        "insufficient", "not enough", "shortfall", "inadequate", "falls short",
        "will not be enough", "unlikely to be sufficient", "underfunded", "under-funded",
        "funding gap", "does not provide enough", "cannot meet the target"
    ))


def _is_target_funding_pair(claims: List[Dict[str, Any]]) -> bool:
    if len(claims) < 2:
        return False
    roles = {str(c.get("role", "")).lower() for c in claims}
    dims = {str(c.get("dimension", "")).lower() for c in claims}
    target_roles = {"target", "ambition", "requirement"}
    fund_roles = {"funding_cap", "allocation", "budget"}
    return bool(roles & target_roles) and bool(roles & fund_roles) and "currency" in dims


def _source_explicit_insufficiency(evidence: str) -> bool:
    """Only trust delivery-risk language when it appears in source evidence, not generated prose."""
    t = (evidence or "").lower()
    return any(x in t for x in (
        "insufficient", "not enough", "shortfall", "inadequate", "falls short",
        "will not be enough", "unlikely to be sufficient", "underfunded", "under-funded",
        "funding gap", "does not provide enough", "cannot meet the target",
        "cannot deliver", "not sufficient to", "insufficient to",
    ))


def _cross_measurement_conflict(claim_text: str) -> bool:
    """Reject superficially comparable numbers that measure different investment constructs."""
    t = claim_text.lower()
    pairs = (
        ("domestic green investment", "inward investment"),
        ("government capital investment", "inward investment"),
        ("mobilised", "committed"),
    )
    return any(a in t and b in t for a, b in pairs)


def _percentage_total_component_pair(text: str) -> bool:
    """Return True only when nearby source language explicitly relates a
    smaller percentage to a larger total (component/subset, not conflict)."""
    matches = list(re.finditer(r"(?<![\w.])(\d+(?:\.\d+)?)\s*%", text or "", re.IGNORECASE))
    subset_markers = (
        "core", "hard capabilities", "hard-capabilities", "military capabilities",
        "component", "subset", "portion", "share of", "part of",
    )
    for i, left in enumerate(matches):
        for right in matches[i + 1:]:
            lv, rv = float(left.group(1)), float(right.group(1))
            if lv == rv or min(lv, rv) <= 0:
                continue
            smaller, larger = (left, right) if lv < rv else (right, left)
            # Keep contexts local to each number. A generic "total" elsewhere
            # in a long document must not turn unrelated measures into a subset.
            small_ctx = text[max(0, smaller.start() - 90):smaller.end() + 90].casefold()
            between = text[min(left.end(), right.end()):max(left.start(), right.start())].casefold()
            # Require an explicit grammatical scope relation between the
            # figures. Nearby words like "core" and "total" in separate
            # sentences are not enough to establish a subset.
            relationship_markers = (
                "including", "comprising", "comprises", "of which",
                "made up of", "consists of", "within that total",
                "part of", "subset of",
            )
            if (any(m in small_ctx for m in subset_markers)
                    and any(m in between for m in relationship_markers)):
                return True
    return False


def _precondition_dependency_language(claim_text: str) -> bool:
    t = claim_text.lower()
    return any(k in t for k in (
        "skills pipeline", "qualified installers", "installer gap", "workforce pipeline",
        "skills bottleneck", "skills shortage", "must be increased to",
        "capacity must grow", "requires installers", "requires a workforce",
        "jobs ambition vs", "jobs vs skills",
    ))


def deterministic_finding_gate(insight: 'InsightCard', doc_text: str = "") -> Tuple[str, str]:
    """Cheap, deterministic gate before judge calls.

    Returns (decision, reason), where decision is keep, delivery_risk, or reject.
    This is intentionally conservative: when semantics are not provable, it refuses
    to label a pair a contradiction rather than upgrading a sufficiency critique.
    """
    claims = _text_claim_numbers(insight)
    ev = getattr(insight, "_evidence_excerpt", "") or ""
    combined = f"{insight.title} {insight.description} {insight.why_dangerous} {ev}"

    # A named component/subset and its stated aggregate are compatible.
    # This guard runs before generic dimension/tolerance checks so 3.5% core
    # capabilities inside a 5% total cannot be promoted as a contradiction.
    if _percentage_total_component_pair(combined):
        insight.finding_class = "external_critique"
        insight.claim_relation = "subset_of"
        return "reject", "percentage component is a subset of the stated total"

    # Target-vs-funding is never a logical contradiction. It is a delivery relationship,
    # but we only keep it when the SOURCE evidence itself establishes insufficiency.
    if _is_target_funding_pair(claims) or getattr(insight, "signal_type", "") == "orphan_artifact":
        if _source_explicit_insufficiency(ev):
            insight.finding_class = "delivery_risk"
            insight.claim_relation = "funds"
            return "delivery_risk", "source explicitly alleges funding insufficiency"
        insight.finding_class = "delivery_risk"
        insight.claim_relation = "funds"
        return "reject", "unsupported target/funding sufficiency inference"

    # A workforce prerequisite and an aggregate jobs target are related, not contradictory.
    if _precondition_dependency_language(combined):
        insight.finding_class = "delivery_risk"
        insight.claim_relation = "depends_on"
        return "reject", "precondition dependency, not a contradiction"

    # Investment totals with different measurement bases (domestic vs inward, mobilised vs committed)
    # cannot be compared as if they were the same predicate.
    if _cross_measurement_conflict(combined):
        insight.finding_class = "external_critique"
        insight.claim_relation = "measures"
        return "reject", "numeric claims use different investment measurement bases"

    # Two percentages at different target years are normally a trajectory, not a contradiction,
    # when the later target moves monotonically in the same direction (e.g. 68% by 2030 -> 78% by 2035).
    pct = [c for c in claims if c.get("dimension") == "percent"]
    if len(pct) >= 2:
        years = []
        for c in pct[:2]:
            y = c.get("year")
            if y:
                try: years.append((int(y), float(c["value"])))
                except Exception: pass
        t = combined.lower()
        if len(years) == 2 and any(k in t for k in ("cut", "reduction", "target", "share", "low-carbon", "low carbon")):
            (y1, v1), (y2, v2) = sorted(years)
            if y1 != y2 and ((v2 >= v1 and any(k in t for k in ("cut", "reduction", "low-carbon", "low carbon"))) or v2 >= v1):
                insight.finding_class = "contradiction"
                insight.claim_relation = "supports"
                return "reject", "monotonic percentage trajectory, not a contradiction"

    # Mixed dimensions cannot by themselves prove contradiction (e.g. MtCO2e vs % generation).
    dims = {str(c.get("dimension")) for c in claims if c.get("dimension") not in (None, "unitless")}
    if len(dims) >= 2:
        insight.finding_class = "contradiction"
        insight.claim_relation = "unknown"
        return "reject", f"numeric claims use incompatible dimensions: {sorted(dims)}"

    # A small numeric delta is only meaningful when the values describe the
    # same measured construct. Generated card prose can contain unrelated values.
    # Require matching dimensions, time scope, and at least two shared metric
    # terms in the local claim contexts before applying reporting tolerance.
    if len(claims) >= 2:
        metric_stop = {
            "the", "and", "for", "from", "with", "that", "this", "into",
            "are", "was", "were", "has", "have", "had", "its", "their",
            "than", "over", "under", "by", "to", "of", "in", "on", "at",
            "percent", "per", "cent", "million", "billion", "trillion",
        }
        claim_text = f"{insight.title} {insight.description} {insight.why_dangerous}"
        for i, left in enumerate(claims[:6]):
            for right in claims[i + 1:6]:
                if left.get("dimension") != right.get("dimension"):
                    continue
                if left.get("year") != right.get("year"):
                    continue
                left_raw = re.sub(r"^[\d,.$£€₹\s]+", "", str(left.get("raw", ""))).casefold().strip()
                right_raw = re.sub(r"^[\d,.$£€₹\s]+", "", str(right.get("raw", ""))).casefold().strip()
                # Units and dimensions alone do not establish that two
                # values measure the same construct. Compare local claim
                # contexts around each number and require at least two shared,
                # non-generic metric terms within separate clauses.
                metric_stop.update({
                    "national", "security", "policy", "government", "programme",
                    "program", "strategy", "plan", "target", "targets", "measure",
                    "rate", "total", "overall", "reported", "figure", "figures",
                    "commitment", "commitments", "spending", "amount",
                })
                separators = list(re.finditer(
                    r"[.!?;]|\b(?:versus|vs\.?|but|whereas|while|however)\b",
                    claim_text, re.IGNORECASE,
                ))
                def metric_clause(position, value_end):
                    clause_start = max(
                        (match.end() for match in separators if match.end() <= position),
                        default=0,
                    )
                    clause_end = min(
                        (match.start() for match in separators if match.start() >= value_end),
                        default=len(claim_text),
                    )
                    return claim_text[clause_start:clause_end]
                left_start = int(left.get("start", left.get("pos", 0)))
                right_start = int(right.get("start", right.get("pos", 0)))
                left_end = int(left.get("end", left_start))
                right_end = int(right.get("end", right_start))
                left_context = metric_clause(left_start, left_end)
                right_context = metric_clause(right_start, right_end)
                left_terms = {w for w in re.findall(r"[a-z]{3,}", left_context.lower()) if w not in metric_stop}
                right_terms = {w for w in re.findall(r"[a-z]{3,}", right_context.lower()) if w not in metric_stop}
                if len(left_terms & right_terms) < 2:
                    continue
                a, b = left.get("value"), right.get("value")
                if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                    hi, lo = max(abs(float(a)), abs(float(b))), min(abs(float(a)), abs(float(b)))
                    if hi > 0 and (hi - lo) / hi <= 0.04:
                        insight.finding_class = "contradiction"
                        insight.claim_relation = "unknown"
                        return "reject", "numeric difference is within 4% tolerance for comparable claims"
    insight.finding_class = classify_finding_class(insight)
    insight.claim_relation = "contradicts" if insight.finding_class == "contradiction" else "unknown"
    return "keep", "no deterministic hard rejection"


def apply_finding_classification(insights: List['InsightCard']) -> List['InsightCard']:
    for ins in insights:
        ins.finding_class = classify_finding_class(ins)
        if ins.finding_class == "delivery_risk":
            ins.claim_relation = "funds"
        elif ins.finding_class == "external_critique":
            ins.claim_relation = "unknown"
        else:
            ins.claim_relation = "contradicts"
    return insights


def score_insights(
    insights: List['InsightCard'],
    elements: Dict[str, Any],
    all_raw: List['InsightCard'],
    tracker: RecurrenceTracker
) -> List['InsightCard']:
    fingerprints = {}
    for ins in all_raw:
        if ins._mechanism_roles:
            fp = "|".join(sorted([f"{e}:{r}" for e, r, v in ins._mechanism_roles]))
        else:
            fp = normalize_title(ins.title) + "|" + ins.signal_type
        fingerprints[id(ins)] = fp

    for ins in insights:
        g_score = grounding_score(ins, elements) * 40
        if ins._contradiction_type in ("internal", "internal_structural") and g_score < 20:
            g_score = 20
        verification_bonus = getattr(ins, "_verification_confidence", 0.0) * 25

        grounded_desc = getattr(ins, "_grounded_description", ins.description)
        grounded_why = getattr(ins, "_grounded_why_dangerous", ins.why_dangerous)
        text = f"{ins.title} {grounded_desc} {grounded_why}".lower()

        rec_boost = 0.0  # recurrence is a ranking/priority signal, not truth evidence
        priority_boost = tracker.get_boost(ins)

        # Multi-agent divergence signal: a finding corroborated by N>1
        # INDEPENDENT detectors is meaningfully stronger than a single-detector
        # lead. Linear, capped, and never allowed to dominate the verdict.
        agreement = int(getattr(ins, "_agent_agreement", 1) or 1)
        distinct_models = len(set(getattr(ins, "_agreement_models", []) or []))
        agreement_bonus = (min(8.0, 4.0 * (agreement - 1))
                           if distinct_models >= 2 else 0.0)

        # v3: cross-run memory is PRIORITY ONLY. It never enters the truth/evidence score.
        memory_bonus = 0.0

        my_fp = fingerprints.get(id(ins), "")
        max_overlap = 0.0
        for other in all_raw:
            if other is ins:
                continue
            other_fp = fingerprints.get(id(other), "")
            if my_fp and other_fp:
                t1 = set(my_fp.split("|"))
                t2 = set(other_fp.split("|"))
                if t1 | t2:
                    overlap = len(t1 & t2) / len(t1 | t2)
                    if overlap > max_overlap:
                        max_overlap = overlap
        uniq_bonus = 10 * (1 - max_overlap)

        anchor_pen = 0

        severity_bonus = SIGNAL_SEVERITY_WEIGHT.get(ins.signal_type, 0)

        total = (
            g_score
            + verification_bonus
            + uniq_bonus
            + rec_boost
            + anchor_pen
            + severity_bonus
            + agreement_bonus
        )

        if ins._contradiction_strength in ("verified_strong", "verified_moderate"):
            total = max(total, 65)
        elif ins._contradiction_strength in ("heuristic_strong",):
            total = max(total, 45)

        ins._confidence_score = max(0, min(100, total))
        ins._priority_boost = priority_boost
        ins.confidence = "high" if ins._confidence_score >= 80 else "medium" if ins._confidence_score >= 50 else "low"

    # FIX ROOT-CAUSE #3: orphan_artifact cards are policy-tension observations,
    # not logical contradictions — cap them at LOW unless the document itself
    # explicitly calls out the insufficiency.  Must run AFTER confidence banding
    # (so the score exists) and BEFORE enforce_evidence_gate (so the evidence
    # gate can still apply its own separate empty-excerpt rule).
    insights = apply_signal_type_confidence_cap(insights)

    return enforce_evidence_gate(insights)


def apply_signal_type_confidence_cap(insights: List['InsightCard']) -> List['InsightCard']:
    """Keep delivery-risk cards honest in the evidence band while preserving them as a first-class class.

    The cap is a UI/evidence-score safeguard, not a semantic claim that the finding is false.
    Explicit source-language insufficiency can exceed the cap because the document itself alleges the gap.
    """
    insufficiency_markers = (
        "insufficient", "not enough", "shortfall", "inadequate", "falls short",
        "will not be enough", "unlikely to be sufficient", "underfunded", "under-funded",
        "funding gap", "does not provide enough", "cannot meet the target",
    )
    for c in insights:
        c.finding_class = classify_finding_class(c)
        if c.finding_class == "delivery_risk":
            ev = (getattr(c, "_evidence_excerpt", "") or "").lower()
            if not any(m in ev for m in insufficiency_markers):
                c._confidence_score = min(c._confidence_score, 45)
                c.confidence = "low"
            c.claim_relation = "funds"
    return insights


def enforce_evidence_gate(insights: List['InsightCard']) -> List['InsightCard']:
    for ins in insights:
        if not (ins._evidence_excerpt or "").strip():
            ins._confidence_score = min(ins._confidence_score, 30)
            ins._contradiction_strength = "unverified"
            ins.confidence = "low"
    return insights
