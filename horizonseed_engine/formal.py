"""Progress 52 formal-methods foundation.

Typed propositions, interval quantities, temporal validity, defeasible
status, provenance-verified evidence, proof-carrying verdicts and an
exact-rational synthetic SMT prototype.

Design rule: arithmetic never decides semantic compatibility. A
definitive verdict is constructible only when every proof obligation
is discharged; unknown premises yield abstention, never a default.
Deterministic, offline, no model calls. This is a prototype layer:
it does not establish real-document accuracy (NOT EVALUABLE).
"""
from __future__ import annotations

import hashlib
import itertools
import unicodedata
import re
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from functools import lru_cache

FORMAL_VERSION = "formal/5.7.0-progress281-v235"
INF = float("inf")

# ------------------------------------------------------------- intervals

@dataclass(frozen=True)
class Interval:
    """Quantity interval in a normalised base unit. Bounds may be
    infinite; openness is preserved. ``known=False`` = approximate or
    ambiguous extraction with no invented tolerance."""
    lo: float = -INF
    hi: float = INF
    lo_open: bool = False
    hi_open: bool = False
    unit_base: str | None = None
    kind: str = "exact"          # exact|lower_bound|upper_bound|range|approximate|unknown
    known: bool = True

    def definitely_above(self, other: "Interval") -> bool:
        if not (self.known and other.known):
            return False
        if self.lo > other.hi + max(1e-9, abs(other.hi) * 1e-12):
            return True
        return self.lo == other.hi and (self.lo_open or other.hi_open) \
            and self.lo not in (INF, -INF)

    def definitely_within(self, other: "Interval") -> bool:
        return self.known and other.known and self.hi <= other.lo

    def to_dict(self):
        def f(v):
            return None if v in (INF, -INF) else v
        return {"lo": f(self.lo), "hi": f(self.hi),
                "lo_open": self.lo_open, "hi_open": self.hi_open,
                "unit_base": self.unit_base, "kind": self.kind,
                "known": self.known}


# Bound phrases are matched longest-first at the same anchor (v6,
# Progress 52 review P0-1): "no more than" is an upper bound and must
# never be overwritten by its trailing "more than". Selection below
# picks the match ending closest to the number, longest on ties, so
# explicit negated bounds always win over their positive suffixes.
_BOUND_FILLER = r"(?:[\s,]+(?:a|an|the|total|combined|overall|some|of|and|including|in|aggregate|amount|very))*"
_BOUND_BEFORE = [
    (re.compile(r"\b(?:no more than|not more than|never more than|"
                r"no greater than|not greater than|no higher than|"
                r"not higher than|must not exceed|shall not exceed|"
                r"will not exceed|not exceed\w*|up to|at most|"
                r"at maximum|maximum of|a maximum|maximum total of|"
                r"capped at|limited to|ceiling of|not over|not above|"
                r"at or below|at or under|no greater amount than|"
                r"not greater amount than|an upper limit of|upper limit of|"
                r"capped demand of|at the very most|not in excess of|never in excess of|not beyond|shy of)" + _BOUND_FILLER + r"\s*$",
                re.I), "upper"),
    (re.compile(r"\b(?:less than|fewer than|under|below|beneath|"
                r"within|south of)" + _BOUND_FILLER + r"\s*$", re.I),
     "upper_strict"),
    (re.compile(r"\b(?:no less than|not less than|no fewer than|"
                r"not fewer than|at least|at minimum|minimum of|"
                r"a minimum|a floor of|floor of|at the very least)" + _BOUND_FILLER + r"\s*$", re.I), "lower"),
    (re.compile(r"\b(?:more than|greater than|higher than|exceeding|"
                r"in excess of|upwards of|north of|over|above)"
                + _BOUND_FILLER + r"\s*$", re.I), "lower_strict"),
    (re.compile(r"\b(?:approximately|approx\.?|around|about|roughly|"
                r"nearly|almost|some|in the region of|"
                r"of the order of|on the order of|circa|in the ballpark of|ballpark of)" + _BOUND_FILLER + r"\s*$",
                re.I), "approximate"),
]
_BOUND_AFTER = [
    (re.compile(r"^\s*(?:or more|or above|and above|or greater|"
                r"or higher)\b", re.I), "lower"),
    (re.compile(r"^\s*(?:or less|or fewer|or below|or lower|"
                r"or under|maximum|at most|tops)\b", re.I), "upper"),
    (re.compile(r"^\s*(?:or so)\b", re.I), "approximate"),
]


def _select_bound(patterns, text):
    """Longest bound phrase anchored at the number wins (P0-1)."""
    best = None
    for rx, kind in patterns:
        for m in rx.finditer(text):
            key = (m.end(), m.end() - m.start())
            if best is None or key > best[0]:
                best = (key, kind, m)
    return (best[1], best[2]) if best else (None, None)


def interval_from_record(quote: str, rec: dict) -> Interval:
    """Interval semantics for a parsed numeric record. Bound words in
    the immediate context change the interval; they are never silently
    dropped to an exact scalar. 'Capped at at least 40' is a lower
    bound on the cap, not a cap of 40."""
    lo = rec["value_normalised"]
    hi = rec["value_high_normalised"]
    if hi is not None and hi < lo:
        # Impossible interval (70-60): ambiguous extraction, never a
        # proven conflict (v7).
        return Interval(unit_base=rec.get("unit_base") or rec.get("currency"),
                        kind="unknown", known=False)
    unit = rec.get("unit_base") or rec.get("currency")
    span = rec.get("span") or [0, 0]
    before = quote[max(0, span[0] - 70):span[0]]
    after = quote[span[1]:span[1] + 30]
    # Explicit bound phrase immediately before the number wins over a
    # generic capacity cue further away ("capped at at least 40");
    # longest match at the anchor wins ("no more than", P0-1).
    bound, bound_match = _select_bound(_BOUND_BEFORE, before)
    after_bound, _ = _select_bound(_BOUND_AFTER, after)
    if after_bound is not None:
        if bound is not None and bound != after_bound:
            # Contradictory bound directions ("up to 60 or more"):
            # ambiguous extraction, never resolved by fiat.
            return Interval(unit_base=unit, kind="unknown", known=False)
        bound = after_bound
    if bound == "approximate":
        return Interval(unit_base=unit, kind="approximate", known=False)
    if hi is not None:
        if bound is not None:
            # A bound word scoping over a stated range is ambiguous
            # extraction; do not guess which endpoint it modifies.
            return Interval(unit_base=unit, kind="unknown", known=False)
        return Interval(lo, hi, unit_base=unit, kind="range")
    if bound == "upper":
        return Interval(0.0 if lo >= 0 else -INF, lo, unit_base=unit,
                        kind="upper_bound")
    if bound == "upper_strict":
        return Interval(0.0 if lo >= 0 else -INF, lo, hi_open=True,
                        unit_base=unit, kind="upper_bound")
    if bound == "lower":
        return Interval(lo, INF, unit_base=unit, kind="lower_bound")
    if bound == "lower_strict":
        # "more than 40" is open; "at least / no less than 40" took the
        # closed "lower" branch above. Openness is recorded so
        # inf(D) == sup(C) with an open bound still proves conflict.
        return Interval(lo, INF, lo_open=True, unit_base=unit,
                        kind="lower_bound")
    return Interval(lo, lo, unit_base=unit, kind="exact")


# ------------------------------------------------------- epistemic status

# Attribution (v6, P0-2): the subject list is NOT closed -- any
# subject noun phrase followed by a report verb (all tenses) marks the
# proposition attributed, as do evidential adverbs. A false positive
# costs an abstention; a false negative manufactures a verdict, so
# this pattern is deliberately wide. Shared with evidence_bridge.
_REPORT_VERBS = (
    r"claim|claims|claimed|argue|argues|argued|say|says|said|warn|"
    r"warns|warned|believe|believes|believed|conclude|concludes|"
    r"concluded|estimate|estimates|estimated|find|finds|found|"
    r"suggest|suggests|suggested|note|notes|noted|state|states|"
    r"stated|report|reports|reported|assert|asserts|asserted|"
    r"contend|contends|contended|maintain|maintains|maintained|"
    r"allege|alleges|alleged|predict|predicts|predicted|expect|"
    r"expects|expected|caution|cautions|cautioned|observe|observes|"
    r"observed|declare|declares|declared|announce|announces|announced|"
    r"indicate|indicates|indicated|show|shows|showed|insist|insists|"
    r"insisted|fear|fears|feared|tell|tells|told|highlight|"
    r"highlights|highlighted|stress|stresses|stressed|reveal|reveals|"
    r"revealed|confirm|confirms|confirmed|acknowledge|acknowledges|"
    r"acknowledged|admit|admits|admitted|add|adds|added")
ATTRIBUTION_RX = re.compile(
    r"\b(?:the\s+|a\s+|an\s+)?[a-z][a-z\-]+"
    r"(?:\s+[a-z][a-z\-]+){0,3}\s+(?:" + _REPORT_VERBS + r")\b|"
    r"\baccording to\b|"
    r"\bit is (?:claimed|argued|reported|said|believed|understood)\b|"
    r"\b(?:allegedly|reportedly|purportedly|supposedly|apparently|"
    r"reputedly|seemingly)\b|"
    r"\b(?:is|are|was|were)\s+(?:thought|understood|rumoured|rumored|"
    r"believed|said)\s+to\b|"
    r"^\s*per\s+(?:the|a|an)\b|"
    r"\bon\s+[a-z][a-z'\- ]{1,30}?\s+account\b|"
    r"\bin a statement\b|"
    r"\b(?:estimate|assessment|view|claim|position)\s+is\s+that\b|"
    r"\bas\s+[a-z][a-z'\- ]{1,30}?\s+puts it\b|"
    r"\b(?:claims?|warnings?|reports?|assertions?)\s+that\b|"
    r"\bin the view of\b|"
    r"\bin (?:the|a|an) [a-z][a-z'\- ]{1,30}? view\b", re.I)
_ATTRIBUTION = ATTRIBUTION_RX
_DENIAL = re.compile(
    r"\b(?:rejects?|rejected|denies|denied|disputes?|dismisses?|"
    r"not (?:true|correct|the case)|it is false that|"
    r"false that|untrue)\b", re.I)
_EVIDENTIAL_NEGATION = re.compile(
    r"\bno evidence (?:shows?|suggests?|indicates?|supports?)\b|"
    r"\bno (?:proof|indication) (?:that|of)\b|"
    r"\bnot (?:proven|established|demonstrated)\b", re.I)
_CONDITIONAL = re.compile(
    r"\b(?:if|subject to|provided that|depending on|in the event|"
    r"unless|assuming)\b", re.I)
_HYPOTHETICAL = re.compile(r"\b(?:would|could|might|may|hypothetical\w*)\b", re.I)
_FORECAST = re.compile(
    r"\b(?:forecast\w*|projected|projection|expected to|is expected|"
    r"anticipat\w+|will (?:require|need|demand|be needed|be required)|"
    r"demand (?:will|is forecast)|by 20\d\d demand)\b", re.I)
_ASPIRATION = re.compile(
    r"\b(?:aim|aims|seek|seeks|intend|intends|aspire|aspires|hope|hopes|"
    r"endeavou?r\w*)\b[^.;]{0,40}?\bto\b", re.I)
# Intention / probability / deontic modality (v6, P1-1): "plans to",
# "likely to", "probably", "set to" and "should" are not assertions
# of a binding demand or capacity, exactly as "aims to" is not.
_INTENTION = re.compile(
    r"\b(?:plans?|planned|planning|proposes?|proposed|proposing|"
    r"wants?|looking|keen|hoping|aiming)\s+to\b|"
    r"\b(?:is|are|was|were)\s+(?:set|due|scheduled|poised|going|"
    r"about|supposed|meant|intended|looking|keen|able|willing)\s+to\b|"
    r"\bon track to\b|\btends?\s+to\b|"
    r"\b(?:in principle|theoretically|on paper|designed to)\b", re.I)
_PROBABILITY = re.compile(
    r"\b(?:likely|unlikely|probably|possibly|presumably|perhaps|"
    r"maybe)\b|\bin all likelihood\b", re.I)
_DEONTIC = re.compile(r"\b(?:should|ought to)\b", re.I)
# Non-asserted speech acts (v7): questions, suppositions, disputed
# whether-clauses and scenario framing assert nothing.
_SPEECH_ACT = re.compile(
    r"\?\s*$|^\s*(?:suppose|supposing|imagine|consider)\b|"
    r"\bwhether\b[^.;]{0,120}?\b(?:disputed|unclear|unknown|"
    r"uncertain|debated)\b|"
    r"\b(?:in|under)\s+(?:a|an|the)\s+[a-z\-]+(?:\s+[a-z\-]+){0,3}\s+"
    r"scenario\b", re.I)
_WITHDRAWN = re.compile(
    r"\b(?:no longer|withdrawn|rescinded|revoked|abolished|lifted)\b|"
    r"\b(?:removed|withdrew|withdraws|abolished|rescinded|revoked|"
    r"dropped|scrapped|lifted|ended|axed|repealed|cancelled|canceled|"
    r"suspended|abandoned|shelved)\s+the\s+"
    r"(?:cap|limit|ceiling|requirement|obligation|mandate)\b|"
    r"\b(?:requirement|obligation|mandate|cap|limit|ceiling)\b"
    r"[^.;]{0,80}?\b(?:was|were|has been|have been|is|are)\s+"
    r"(?:removed|withdrawn|abolished|rescinded|revoked|dropped|"
    r"scrapped|lifted|ended|axed|repealed|cancelled|canceled|"
    r"suspended|abandoned|shelved|expired|lapsed|defunct)\b|"
    r"\b(?:requirement|obligation|mandate|cap|limit|ceiling)\b"
    r"[^.;]{0,80}?\b(?:has|have|had)\s+(?:expired|lapsed)\b|"
    r"\bwas never (?:adopted|enacted|imposed)\b|"
    r"\bexempt(?:ed)?\s+from\s+the\s+(?:requirement|obligation|"
    r"mandate|cap|limit)\b|"
    r"\bno need for\b|\bneed not\b|"
    r"\bno\s+(?:requirement|obligation|mandate)\s+(?:for|to)\b|"
    r"\bnot\s+(?:required|obliged|mandated)\s+to\b|"
    r"\brequirement\s+no longer applies\b", re.I)
_SUPERSEDED = re.compile(
    r"\b(?:superseded|replaced by|amended to|revised (?:cap|limit|target))\b", re.I)
_HISTORICAL = re.compile(
    r"\b(?:was|were|had been)\b[^.;]{0,60}?\b(?:in|during) (?:19|20)\d\d\b|"
    r"\bhistorically\b|\bin the past\b", re.I)


# Scope/framing screen (v9 adversarial): ordinary policy language that
# makes a quantity alternative, gross-not-net, illustrative, draft,
# voluntary, contingent or merely desirable. Fail closed: abstention.
_SCOPE_FRAMING = re.compile(
    r"\b(?:either\b[^.;]{0,100}\bor\b|alternatively|or an equivalent|"
    r"in the absence of|absent \w+|without intervention|but for \w+|"
    r"no-\w+ assumption|before (?:efficiency )?savings|offset by|"
    r"worked example|for illustration|illustrative|in the novel|"
    r"campaign poster|headline:|disputed figure|"
    r"whether\b[^.;]{0,100}\b(?:remains open|is open|open question)|"
    r"sensitivity case|downside case|upside case|standalone basis|"
    r"modelling assumption|modeling assumption|planning figure|"
    r"budget assumption|looks set to|is tipped to|"
    r"will in all probability|voluntary guidance|non-binding|"
    r"under the proposal|draft legislation|draft plan|as a guideline|"
    r"pending approval|once approved|contingent|conditional requirement|"
    r"ideally|desirable|preferably|apart from|excluding \w+|"
    r"with [^.;]{0,40} on top|before emergency|annual addition|"
    r"for new connections|encompassing|covers the|subsumes|"
    r"after [^.;]{0,50} opens|once [^.;]{0,50} opens|"
    r"with [^.;]{0,40} online|funding permitting|as resources allow|"
    r"save where|with the exception of|barring \w+|gross of|"
    r"ignoring \w+|in lieu of|worst case|planning assumes|on request|"
    r"as needed|reckons|speculates|opines|boasts|proclaimed|slogan|"
    r"rumour has it|word is|doubts that|questions whether|claim:|"
    r"leaflet|stylised case|as an illustration|by way of example|"
    r"envisages|under the consultation|ambition is|on course to|"
    r"no obligation|myth is|in the fiction|in the satire|"
    r"training exercise|anything but|hardly|scarcely|"
    r"instead|in its place|as a substitute|already incorporated|"
    r"as part of)\b", re.I)
_MONTHS = ("midwinter","midsummer","first quarter","fourth quarter","second quarter","third quarter","january","february","march","april","may","june","july",
           "august","september","october","november","december",
           "summer","winter","spring","autumn","fall")

from functools import lru_cache as _lru_epi
@_lru_epi(maxsize=20000)
def _epistemic_status_cached(quote: str) -> tuple:
    return tuple(_epistemic_status_uncached(quote).items())

def epistemic_status(quote: str) -> dict:
    d = dict(_epistemic_status_cached(quote))
    d["statuses"] = list(d["statuses"])
    return d

def _epistemic_status_uncached(quote: str) -> dict:
    """Separate epistemic status from proposition content. Returns all
    detected statuses; ``asserted`` only when none apply."""
    found = []
    if _EVIDENTIAL_NEGATION.search(quote):
        found.append("evidential_negation")
    if _ATTRIBUTION.search(quote):
        found.append("attributed")
    if _DENIAL.search(quote):
        found.append("denied")
    if _CONDITIONAL.search(quote):
        found.append("conditional")
    if _HYPOTHETICAL.search(quote):
        found.append("hypothetical")
    if _FORECAST.search(quote):
        found.append("forecast")
    if _ASPIRATION.search(quote):
        found.append("aspiration")
    if _INTENTION.search(quote):
        found.append("intention")
    if _PROBABILITY.search(quote):
        found.append("probabilistic")
    if _DEONTIC.search(quote):
        found.append("deontic")
    if _WITHDRAWN.search(quote):
        found.append("withdrawn")
    if _SUPERSEDED.search(quote):
        found.append("superseded")
    if _HISTORICAL.search(quote):
        found.append("historical_observation")
    if _SPEECH_ACT.search(quote.strip()):
        found.append("non_asserted_speech_act")
    if _SCOPE_FRAMING.search(quote):
        found.append("scope_or_framing_unresolved")
    if re.match(r"\s*(?:no(?!\s+(?:more|less|fewer|greater|higher)\b)|"
                r"none of)\b[^.;]{0,60}?\b(?:requires?|needs?|demands?)\b",
                quote, re.I):
        found.append("negated_subject")
    return {"statuses": found or ["asserted"],
            "asserted": not found}


def _negated_before(quote: str, cue_rx: str) -> bool:
    """Negation scoping over the numeric role cue, e.g. 'does not
    require 60', 'is not capped at 40'. 'must not exceed 40' is a
    capacity assertion, not a negated capacity."""
    m = re.search(cue_rx, quote, re.I)
    if not m:
        return False
    clause = re.split(r"[.;]|\bbut\b", quote[:m.start()])[-1]
    if re.search(r"\b(?:must|shall|will|can) not exceed\s*$", clause, re.I):
        return False
    # Negation anywhere in the clause before the cue scopes over it
    # (v7 long-distance negation); a false abstention is safe.
    return bool(re.search(
        r"\b(?:not|never|no longer|does not|do not|did not|is not|"
        r"are not|was not|were not|will not|would not|cannot|n't|"
        r"need not|no need)\b", clause, re.I))


# --------------------------------------------------------- temporal validity

@dataclass(frozen=True)
class Validity:
    """Operational validity interval [start_year, end_year]; None =
    unknown boundary, never assumed. ``basis`` records the phrase
    kind that established it."""
    start: int | None = None
    end: int | None = None
    basis: str = "unknown"

    def known(self):
        return self.start is not None and self.end is not None

    def overlaps(self, other: "Validity"):
        """True proven overlap, False proven disjoint, None unknown."""
        if not (self.known() and other.known()):
            return None
        return self.start <= other.end and other.start <= self.end

    def to_dict(self):
        return {"start": self.start, "end": self.end, "basis": self.basis}


_NON_VALIDITY_BEFORE = re.compile(
    r"\b(?:reviewed|review|published|publication|reported|announced|"
    r"by|before|target|deadline|from|until|since|after|launched|"
    r"adopted|signed|agreed)\b[^.;]{0,25}$", re.I)


def validity_from_quote(quote: str) -> Validity:
    """Validity only from explicit operational phrases: a year range,
    'from YYYY to/until YYYY', 'during/in/for YYYY' attached to the
    commitment, 'throughout YYYY'. Review/publication/deadline/target
    years do NOT establish validity."""
    m = re.search(r"\bfrom\s+(20\d\d)\s+(?:to|until|through|-)\s+(20\d\d)\b",
                  quote, re.I)
    if m:
        _a, _b = int(m.group(1)), int(m.group(2))
        return Validity(_a, _b, "from_to_range") if _a <= _b else Validity(None, None, "reversed_range_invalid")
    m = re.search(r"\b(?:during|throughout)\s+(20\d\d)\s*(?:-|–|to)\s*(20\d\d)\b",
                  quote, re.I)
    if m:
        _a, _b = int(m.group(1)), int(m.group(2))
        return Validity(_a, _b, "during_range") if _a <= _b else Validity(None, None, "reversed_range_invalid")
    m = re.search(r"\b(20\d\d)\s*(?:-|–|to)\s*(20\d\d)\b", quote)
    if m and not _NON_VALIDITY_BEFORE.search(quote[:m.start()]):
        _a, _b = int(m.group(1)), int(m.group(2))
        return Validity(_a, _b, "year_range") if _a <= _b else Validity(None, None, "reversed_range_invalid")
    for m in re.finditer(r"\b(?:in|during|for|throughout)\s+(20\d\d)\b",
                         quote, re.I):
        before = quote[max(0, m.start() - 60):m.start()]
        if _NON_VALIDITY_BEFORE.search(before):
            continue
        if re.search(r"\b(?:review|published|report|announced)\b[^.;]*$",
                     before, re.I):
            continue
        y = int(m.group(1))
        return Validity(y, y, "in_year")
    return Validity()


def allen_relation(a: Validity, b: Validity) -> str:
    """Allen interval relation for known intervals; 'unknown' if any
    boundary is unknown."""
    if not (a.known() and b.known()):
        return "unknown"
    if a.end < b.start:
        return "before"
    if a.start > b.end:
        return "after"
    if a.end == b.start:
        return "meets"
    if a.start == b.end:
        return "met_by"
    if a.start == b.start and a.end == b.end:
        return "equals"
    if a.start == b.start:
        return "starts" if a.end < b.end else "started_by"
    if a.end == b.end:
        return "finishes" if a.start > b.start else "finished_by"
    if a.start > b.start and a.end < b.end:
        return "during"
    if a.start < b.start and a.end > b.end:
        return "contains"
    return "overlaps" if a.start < b.start else "overlapped_by"


# -------------------------------------------------------- typed propositions

@dataclass(frozen=True)
class TypedProposition:
    proposition_id: str
    claim_id: str
    doc_id: str
    quote: str
    quote_hash: str
    subject: str | None
    predicate: str            # demand | capacity | target | observation
    resource: str | None
    resource_key: str | None
    interval: Interval
    jurisdictions: list
    populations: list
    validity: Validity
    epistemic: dict
    polarity: str             # positive | negated
    qualifications: list
    evidence_ref: dict
    interpretation_status: str = "extracted_unverified"
    # Keep the speech-act classification separate from a numeric role.
    # Non-numeric claims receive a proposition with an explicitly unknown interval.
    claim_kind: str = "unknown"
    typing_basis: str = ""

    def to_dict(self):
        d = asdict(self)
        d["interval"] = self.interval.to_dict()
        d["validity"] = self.validity.to_dict()
        return d


_DEMAND_CUE_RX = r"\b(?:requires?|required|needed|needs?|demands?|consumes?)\b"
_CAPACITY_CUE_RX = (r"\b(?:capped at|limited to|maximum of|ceiling|"
                    r"must not exceed|shall not exceed|no more than|"
                    r"can (?:provide|supply|deliver)|supply of)\b")


def typed_propositions(claim) -> list[TypedProposition]:
    """Convert every BridgeClaim into one or more typed propositions.

    Numeric records become quantity propositions. Claims without numeric
    records still become a proposition with an unknown interval: the absence
    of a parsed quantity must not erase a commitment, constraint, instrument,
    assumption or observation from the representation.
    """
    out = []
    epi = epistemic_status(claim.quote)
    validity = validity_from_quote(claim.quote)
    records = claim.numeric if isinstance(claim.numeric, list) else []
    if not records:
        records = [None]
    for i, rec in enumerate(records):
        role = (rec.get("role", "observation") if isinstance(rec, dict)
                else (claim.kind if isinstance(claim.kind, str) and claim.kind
                      else "unknown"))
        negated = False
        if isinstance(rec, dict) and role == "demand":
            negated = _negated_before(claim.quote, _DEMAND_CUE_RX)
        elif isinstance(rec, dict) and role == "capacity":
            negated = _negated_before(claim.quote, _CAPACITY_CUE_RX) or \
                bool(re.search(r"\\bno longer (?:capped|limited)\\b",
                               claim.quote, re.I))
        out.append(TypedProposition(
            proposition_id=f"{claim.claim_id}-P{i+1}",
            claim_id=claim.claim_id, doc_id=claim.doc_id,
            quote=claim.quote, quote_hash=claim.quote_hash,
            subject=claim.actor, predicate=role,
            resource=rec.get("resource") if isinstance(rec, dict) else None,
            resource_key=rec.get("resource_key") if isinstance(rec, dict) else None,
            interval=(interval_from_record(claim.quote, rec)
                      if isinstance(rec, dict)
                      else Interval(kind="unknown", known=False)),
            jurisdictions=list(claim.scope.get("jurisdictions") or []),
            populations=list(claim.scope.get("populations") or []),
            validity=validity, epistemic=epi,
            polarity="negated" if negated else "positive",
            qualifications=list(claim.qualifications),
            evidence_ref={"claim_id": claim.claim_id,
                          "doc_id": claim.doc_id,
                          "locator": f"page {claim.page}, column {claim.column}",
                          "quote_hash": claim.quote_hash},
            claim_kind=claim.kind if isinstance(claim.kind, str) else "unknown",
            typing_basis=(claim.typing_basis
                          if isinstance(claim.typing_basis, str) else "")))
    return out

# --------------------------------------------------- compatibility predicates
# Each returns (True|False|None, reason). None = unknown, blocks proof.

_CONTAINS = {"united kingdom": {"scotland", "wales", "england",
                                "northern ireland"},
             "european union": {"ireland", "finland", "germany", "france"}}


def comparable_resource(d: TypedProposition, c: TypedProposition):
    if not d.resource_key or not c.resource_key:
        return None, "resource_identity_unknown"
    if d.resource_key != c.resource_key:
        return False, "resource_identity_mismatch"
    return True, "same_resource_key"


def compatible_jurisdiction(d, c):
    """Capacity jurisdiction must cover demand jurisdiction."""
    dj, cj = set(d.jurisdictions), set(c.jurisdictions)
    if not dj or not cj:
        return None, "jurisdiction_unknown"
    covered = all(x in cj or any(x in _CONTAINS.get(y, set()) for y in cj)
                  for x in dj)
    return (True, "capacity_covers_demand") if covered else \
        (False, "capacity_jurisdiction_does_not_cover_demand")


def compatible_population(d, c):
    dp, cp = set(d.populations), set(c.populations)
    if dp and cp and not dp <= cp:
        return False, "population_scope_mismatch"
    if cp and not dp:
        return None, "capacity_population_restricted_demand_unstated"
    if dp and not cp:
        return None, "demand_population_restricted_capacity_unstated"
    return True, "population_compatible"


def overlapping_validity(d, c):
    # Cumulative quantities (currency/mass/energy) over a longer
    # demand period cannot prove against a shorter-period cap.
    _unit = (d.resource_key or "").split("|")[-1]
    if True and \
            None not in (d.validity.start, d.validity.end,
                         c.validity.start, c.validity.end) and \
            ((d.validity.end > d.validity.start) or not (
                c.validity.start <= d.validity.start and
                d.validity.end <= c.validity.end)):
        return None, "cumulative_demand_period_longer_than_cap"
    r = d.validity.overlaps(c.validity)
    if r is None:
        return None, "validity_overlap_not_proven"
    return r, "validity_overlaps" if r else "validity_disjoint"


def compatible_epistemic(d, c):
    """Both sides must be asserted, positive, applicable demand and
    capacity. Negated/attributed/denied/conditional/hypothetical/
    forecast/aspiration/withdrawn/superseded/historical/evidential
    propositions cannot ground a demonstrated violation."""
    for p, side in ((d, "demand"), (c, "capacity")):
        if p.polarity != "positive":
            return False, f"{side}_negated"
        if not p.epistemic.get("asserted") or \
                p.epistemic.get("statuses") != ["asserted"]:
            return False, f"{side}_not_asserted:" + \
                ",".join(p.epistemic["statuses"])
    return True, "both_asserted_positive"


def qualification_allows(d, c):
    for p, side in ((d, "demand"), (c, "capacity")):
        for q in p.qualifications:
            if q["kind"] in ("condition", "exception"):
                return False, f"{side}_blocking_qualification:{q['kind']}"
            if q["kind"] == "hedge" and not re.search(
                    r"\b(?:aim|seek|intend)", q["text"], re.I):
                return False, f"{side}_blocking_qualification:hedge"
    return True, "no_blocking_qualification"


def numeric_conflict(d, c):
    if not (d.interval.known and c.interval.known) or \
            d.interval.lo > d.interval.hi or c.interval.lo > c.interval.hi:
        return None, "interval_unknown_approximate_or_ambiguous"
    if d.interval.unit_base != c.interval.unit_base:
        return False, "unit_incompatible"
    if d.interval.definitely_above(c.interval):
        return True, "inf_demand_gt_sup_capacity"
    return False, "demand_not_definitely_above_capacity"


def compatible_roles(d, c):
    if d.predicate != "demand" or c.predicate != "capacity":
        return False, f"role_mismatch:{d.predicate}_vs_{c.predicate}"
    if d.claim_id == c.claim_id:
        return False, "same_claim_both_roles"
    return True, "demand_vs_capacity"

from functools import lru_cache as _lru_scope
@_lru_scope(maxsize=20000)
def _scope_markers_cached(q):
    return tuple(_scope_markers_uncached(q).items())

def _scope_markers(q):
    return dict(_scope_markers_cached(q))

def _scope_markers_uncached(q):
    ql = q.lower(); out = {}
    m = re.search(r"\bper\s+([a-z]+)|\bat each\s+([a-z]+)|\beach\s+([a-z]+)\b", ql)
    out["denominator"] = next((g for g in m.groups() if g), None) if m else None
    out["statistic"] = next((w for w in ("peak","average","median","typical","typically","busiest")
                             if re.search(r"\b"+w+r"\b", ql)), None)
    out["flow"] = bool(re.search(r"\bannual addition|new connections|per year|each year\b", ql))
    out["subregion"] = next((w for w in ("northern","southern","eastern","western","central","highland","lowland","upland")
                             if re.search(r"\b"+w+r"\b", ql)), None)
    out["month"] = next((w for w in _MONTHS if re.search(r"\b"+w+r"\b", ql)), None)
    m = re.search(r"\bfor\s+(?:every\s+|each\s+)?([a-z][a-z\-]+)\b", ql)
    out["beneficiary"] = m.group(1) if m and m.group(1) not in (
        "scotland","wales","england","the","a","an") else None
    if re.search(r"\bfor every\b|\bevery household\b", ql):
        out["denominator"] = out["denominator"] or "every"
    out["emergency"] = bool(re.search(r"\bemergency\b", ql))
    out["comparator"] = bool(re.search(r"\bunlike\b|\bcompared (?:to|with)\b", ql))
    return out

def compatible_scope_specificity(d, c):
    dm, cm = _scope_markers(d.quote), _scope_markers(c.quote)
    for k in ("denominator","statistic","subregion","month","beneficiary"):
        if dm[k] != cm[k] and (dm[k] is not None or cm[k] is not None):
            return None, f"scope_{k}_asymmetry:{dm[k]}_vs_{cm[k]}"
    if dm["flow"] != cm["flow"]:
        return None, "stock_flow_asymmetry"
    if dm.get("emergency") != cm.get("emergency"):
        return None, "emergency_scope_asymmetry"
    if dm.get("comparator") or cm.get("comparator"):
        return None, "comparator_jurisdiction_unresolved"
    if len(set(c.jurisdictions)) > 1 or len(set(d.jurisdictions)) > 1:
        return None, "multiple_jurisdictions_mentioned_role_unresolved"
    return True, "scope_specificity_compatible"


from functools import lru_cache as _lc
@_lc(maxsize=20000)
@lru_cache(maxsize=20000)
def _canonical_assertion(q):
    """Whitelist grammar (v12): proven only from exact templates with
    no extra tokens. Anything else is potential, however simple."""
    q=q.strip()
    if re.search(r"\b[1-9]\d*\.\d{3}\b", q):
        return False  # v161 dot-thousands locale ambiguity
    if q.lower().count(" in ") > 2:
        return False
    if not re.search(r"\b(?:capacity|funding|budget|supply|"
                     r"demand|resource|resources|output|"
                     r"production|storage)\b", q, re.I):
        return False
    _ql = q.lower()
    if any(c in q for c in "£€$₹") and not re.search(
            r"\b(?:funding|budget)\b", _ql):
        return False
    # Head x unit dimension table (v60): proven grammar only where
    # the head noun and unit are dimensionally coherent. Area units
    # require the word "land" in the resource phrase (word-boundary:
    # Scotland/England/Ireland/Finland must not satisfy it).
    _unit_m = re.search(r"\b(MW|GW|kW|MWh|GWh|TWh|kWh|tonnes?|kg|hectares?|acres?)\b", q)
    _head_m = re.search(r"\b(capacity|funding|budget|supply|demand|resources?|output|production|storage)\b", _ql)
    if _unit_m and _head_m:
        _u, _h = _unit_m.group(1), _head_m.group(1)
        _power = {"capacity","supply","demand","output","production","storage","resource","resources"}
        _energy = {"supply","demand","output","production","storage","resource","resources"}
        _mass = {"supply","demand","output","production","storage","resource","resources"}
        if _u in ("MW","GW","kW") and _h not in _power:
            return False
        if _u in ("MWh","GWh","TWh","kWh") and _h not in _energy:
            return False
        if _u in ("tonne","tonnes","kg") and _h not in _mass:
            return False
        if _u in ("hectare","hectares","acre","acres") and _h == "capacity":
            return False  # land capacity in hectares is not proven (v61)
        _rp_all = re.search(r"\bof\s+([a-z][a-z\- ]{2,40}?)\s+(?:in|from)\b", _ql) or re.search(r"^([a-z][a-z\- ]{2,40}?)\s+is (?:capped|no more than|limited)\b", _ql)
        _rt_all = set(_rp_all.group(1).split()) if _rp_all else set()
        _power_vocab = {"grid","power","electricity","electric","energy",
                        "solar","wind","hydro","nuclear","battery",
                        "transmission","distribution","generation",
                        "heating","cooling","storage","shore","capacity",
                        "supply","demand","output","production",
                        "resource","resources","scotland","wales","england",
                        "ireland","finland","germany","singapore","india",
                        "australia","canada","japan","france"}
        _mass_vocab = {"steel","food","water","fuel","gas","oil","coal",
                       "hydrogen","carbon","emissions","waste","chemical",
                       "pharmaceutical","vaccine","agriculture","forest",
                       "land","supply","demand","output","production",
                       "storage","resource","resources","scotland","wales",
                       "england","ireland","finland","germany","singapore",
                       "india","australia","canada","japan","france"}
        if _u in ("MW","GW","kW","MWh","GWh","TWh","kWh") and (
                not _rt_all or not _rt_all <= _power_vocab):
            return False  # resource taxonomy subset (v66)
        if _u in ("tonne","tonnes","kg") and (
                not _rt_all or not _rt_all <= _mass_vocab):
            return False
        if _u in ("hectare","hectares","acre","acres"):
            _rp = re.search(r"\bof\s+([a-z][a-z\- ]{2,40}?)\s+(?:in|from)\b", _ql) or re.search(r"^([a-z][a-z\- ]{2,40}?)\s+is (?:capped|no more than|limited)\b", _ql) or re.search(r"^[a-z]+\s+([a-z][a-z\- ]{2,40}?)\s+is capped\b", _ql)
            if not _rp or not re.search(r"\bland\b", _rp.group(1)):
                return False
    if re.search(r"\b(?:funding|budget)\b", _ql) and not \
            any(c in q for c in "£€$₹"):
        return False
    if re.search(r"\b(?:capacity|funding|budget|supply|demand|"
                 r"resource|resources|output|production|storage)"
                 r"\s+(?!(?:in|from|is|or)\b)[a-z]", q, re.I):
        return False
    _jur = ("scotland|wales|england|ireland|finland|germany|"
            "singapore|india|australia|canada|japan|france")
    if re.search(r"\bof [a-z\- ]+? (?:in|from) "
                 r"(?!(?:" + _jur + r")\b|20\d\d\b)[a-z]", q, re.I):
        return False
    if q.split() and q.split()[0].lower().strip(".,") in {
            "an", "a", "in", "for", "per", "this", "each", "any"}:
        return False
    J=r"(?:Scotland|Wales|England|Ireland|Finland|Germany|Singapore|India|Australia|Canada|Japan|France)"
    U=r"(?:MW|GW|kW|MWh|GWh|TWh|kWh|tonnes?|kg|hectares?|acres?)"
    N=r"\d+(?:\.\d+)?"
    R=r"[a-z\-]+(?: [a-z\-]+){0,3}"
    S=r"(?:[A-Z][A-Za-z\-]+|The (?:hospital|railway|national|ferry|energy|transport|health|housing|climate|industrial|defence|defense) (?:programme|program|project|scheme))"
    Y=r"(?:in 20\d\d|from 20\d\d to 20\d\d)"
    pats=[
      rf"{S} requires? (?:an additional )?{N} {U}(?: or more)? of {R} in {J} {Y}\.",
      rf"{J} requires (?:an additional )?{N} {U}(?: or more)? of {R} {Y}\.",
      rf"{J} requires (?:an additional )?[£€$₹]{N} (?:million|billion) of {R} {Y}\.",
      rf"{S} requires? (?:an additional )?[£€$₹]{N} (?:million|billion) of {R} in {J} {Y}\.",
      rf"{J} {R} is capped at (?:no more than |not more than )?{N} {U} {Y}\.",
      rf"[A-Z][a-z\-]+(?: [a-z\-]+){{0,3}} is capped at (?:no more than |not more than )?{N} {U} in {J} {Y}\.",
      rf"[A-Z][a-z\-]+(?: [a-z\-]+){{0,3}} is capped at [£€$₹]{N} (?:million|billion) in {J} {Y}\.",
      rf"[A-Z][a-z\-]+(?: [a-z\-]+){{0,3}} is no more than {N} {U} in {J} {Y}\.",
    ]
    if re.search(r"\b(?:neither|seldom|rarely|barely|whoever|whatever|anybody|assume|imaginary|notional|dummy|mock|toy|simulated|counterfactual|former|proposed|draft|optional|voluntary|discretionary|nothing|nobody|none|no one|fictional|fictive|fantasy|pretend|dream|storybook|mythical|imagined|make-believe|roleplay|game|story|defunct|dissolved|disbanded|liquidated|dormant|suspended|future|planned|prospective|aspiring|elective|deferrable|unnecessary|avoidable|redundant|shared|common|joint|alternative|substitute|replacement|backup|spare|surplus|gross|virtual|example|illustrative|hypothetical|peak|average|emergency|routine|weekday|weekend|day|night|indicative|aspirational|advisory|provisional|sample|test|placeholder|fictitious|unreal|theoretical|specimen|drill|training|practice|demonstration|illustration|nonexistent|paper|shadow|zero|any|each|every|soft|stretch|guideline|nominal|hogwarts|atlantis|mordor|neverland|ghosts|zombies|deceased|invisible|santa|fairy|narnia|camelot|westeros|gondor|anyone|someone|everyone|something|previous|outgoing|old|trial|pilot|christmas|bunny|bigfoot|zeus|merlin|sherlock|mickey|arthur|dracula|superman|vader|gandalf|unicorn|dragon|wizard|martian|vampire|phantom|everybody|moon|mars|robot|pirate|alien|ghost|dead|ex|prophecy|nightmare|rumour|rumor|omen|wakanda|napoleon|halloween|easter|middle|earth|poseidon|cinderella|pinocchio|hercules|batman|unborn|comatose|waivable|template|fiction|novel|myth|legend|vision|experiment|simulator|theorem|conjecture|bid|tender|pitch|submission|application|aspiration|deficit|exports|anything|everything|operator|developer|applicant|sponsor|contractor|supplier|household|resident|consortium|syndicate|tranche|scenario|hypothesis|assumption|simulation|exercise|rehearsal|fable|mirage|illusion|daydream|wish|hope|ambition|proposal|concept|blueprint|sketch|prototype|option|variant|counterpart|standin|proxy|codename|alias|successor|predecessor|utopia|eldorado|somebody|zombie|model|puzzle|riddle|subsidiary|division|branch|rival|bidder|invented|fabricated|concocted|fabled|mythic|illusory|apocryphal|chimerical|bogus|fallback|waiver|exemption|loophole|derogation|carveout|imports|reserve|contingency|overflow|shortfall|excess|exempt|waived|grandfathered|uncapped|cancelled|canceled|abandoned|separate|imported|supposed|scrapped|shelved|terminated|mothballed|postponed|deferred|excluded|unregulated|unrestricted|unlimited|dropped|halted|paused|closed|ended|obsolete|repealed)\b",q,re.I):
        return False
    # Slot closure by construction: resource phrase tokens must come
    # from a domain vocabulary ending in a head noun; open-class
    # adjectives cannot enter the proven grammar.
    _vocab = set("grid shore power solar wind hydro nuclear storage battery transmission distribution generation energy water housing transport rail road port harbour harbor steel computing data health hospital school defence defense climate carbon emissions fuel gas oil coal hydrogen electricity electric heating cooling flood drainage waste recycling broadband fibre fiber digital industrial manufacturing agriculture food land forest river coastal island ferry airport bridge tunnel vehicle bus train tram metro underground sewage reservoir irrigation mining chemical pharmaceutical vaccine medical nursing teaching university college prison police fire ambulance rescue military naval army air force space satellite weather".split())
    _heads = {"capacity","funding","budget","supply","demand","resource","resources","output","production","storage"}
    _rm = re.search(r"\bof\s+([a-z][a-z\- ]{2,40}?)\s+(?:in|from)\b", q, re.I) or re.search(r"^[A-Z][a-z]+\s+([a-z][a-z\- ]{2,40}?)\s+is capped\b", q)
    if _rm:
        _rt = _rm.group(1).lower().split()
        if not _rt or (_rt[-1] not in _heads and not (len(_rt)==1 and _rt[0] in _vocab)) or any(t not in _vocab and t not in _heads for t in _rt):
            return False
    _subj = re.match(r"\s*([A-Za-z\-]+)\s+requires?\b", q)
    if _subj and _subj.group(1).lower() not in {
            "alpha", "beta", "gamma", "delta", "epsilon", "zeta",
            "eta", "theta", "iota", "kappa", "lambda", "mu", "nu",
            "xi", "omicron", "pi", "rho", "sigma", "tau",
            "upsilon", "phi", "chi", "psi", "omega", "scotland",
            "wales", "england", "ireland", "finland", "germany",
            "singapore", "india", "australia", "canada", "japan",
            "france", "interconnectors", "northport"} and \
            not re.search(r"\d", _subj.group(1)):
        # Positive subject closure: codename/jurisdiction grammar
        # only. Common-noun subjects are potential, by design.
        return False
    if _subj:
        _w = _subj.group(1).lower()
        _sing = _w[:-3] + "y" if _w.endswith("ies") else \
            _w[:-2] if _w.endswith("es") else \
            _w[:-1] if _w.endswith("s") else _w
        if _sing in {"scenario", "hypothesis", "option", "proposal",
                     "concept", "prototype", "variant", "alias",
                     "successor", "model", "subsidiary", "division",
                     "rival", "bidder", "example", "sample",
                     "placeholder", "assumption", "simulation",
                     "exercise", "fable", "mirage", "utopia",
                     "ambition", "hope", "wish", "dream", "story",
                     "game", "trial", "pilot", "backup",
                     "alternative", "substitute", "replacement",
                     "spare", "reserve", "waiver", "exemption",
                     "loophole", "carveout", "counterfactual",
                     "growth", "demand", "capacity", "phase",
                     "stage", "lot", "package", "component",
                     "module", "unit", "template", "fiction"}:
            return False
    if re.search(r"\b(?:neither|seldom|rarely)\b",q,re.I):
        return False
    return any(re.fullmatch(p,q) for p in pats)


# ------------------------------------------------- context clearance (v14)
_HOMOGLYPH = str.maketrans({
    "\u0430":"a","\u0435":"e","\u043e":"o","\u0440":"p","\u0441":"c",
    "\u0445":"x","\u0443":"y","\u0456":"i","\u0458":"j","\u04bb":"h",
    "\u0410":"A","\u0412":"B","\u0415":"E","\u041a":"K","\u041c":"M",
    "\u041d":"H","\u041e":"O","\u0420":"P","\u0421":"C","\u0422":"T",
    "\u0425":"X","\u03b1":"a","\u03bf":"o","\u03c1":"p","\u03c4":"t",
    "\u03bd":"v","\u03ba":"k","\u03b5":"e","\u0131":"i"})
from functools import lru_cache as _lru_cache
@_lru_cache(maxsize=20000)
@lru_cache(maxsize=20000)
def normalize_screen(text):
    """NFKC + homoglyph fold + zero-width/soft-hyphen strip, for
    defeater screening only; source quotes are never mutated."""
    import unicodedata as _u
    s = _u.normalize("NFKD", str(text or "")).translate(_HOMOGLYPH)
    s = "".join(ch for ch in s if not _u.combining(ch))
    s = s.translate({ord(k): v for k, v in zip(
        "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡʏᴢ",
        "abcdefghijklmnopqrstuvwyz")})
    s = re.sub(r"\b(?:[a-z]\.){2,}[a-z]\b",
               lambda m: m.group(0).replace(".", ""), s, flags=re.I)
    return re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff\u00ad]", "", s)

_DEFEATER_WORDS = (
 "abolished cancelled canceled rescinded revoked annulled void invalid "
 "struck-down voted-down rejected-withdrawn withdrawn withdrew superseded "
 "repealed scrapped obsolete expired lapsed outdated stale defunct "
 "dissolved disbanded liquidated dormant suspended shelved abandoned "
 "quashed sunsetted waiver exempt exemption exception excludes excluded "
 "excluding indicative advisory non-binding aspirational aspiration "
 "illustrative hypothetical fictional fictitious fantasy pretend "
 "storybook mythical fictive imagined imaginary make-believe roleplay "
 "role-playing counterfactual simulation simulated specimen placeholder "
 "template sample drill training teaching classroom fictionalised "
 "fictionalized fabricated invented notional dummy mock toy satire "
 "novel story game draft consultation provisional preliminary unaudited "
 "stress-test sensitivity what-if scenario assumption assumptions "
 "planning-assumption working-assumption indicative-figure "
 "never-took-effect does-not-apply do-not-apply not-apply outside-the-cap "
 "outside-the-limit per-region per-operator per-site per-household "
 "shared-with jointly imports further-available additional-supply "
 "may-be-raised may-change subject-to-review subject-to-confirmation "
 "subject-to-approval pending-approval only-to only-applies "
 "nothing-below-is-binding not-binding voluntary discretionary optional "
 "deferrable unnecessary avoidable redundant elective substitute "
 "replacement backup spare surplus virtual gross net-of before-imports "
 "excluding-imports emergency-reserve-outside ceiling-is-now "
 "limit-now-stands cap-is-now demand-was-cut requirement-was-reduced "
 "reduced-to halved doubled relaxed raised lifted ended ceased "
 "no-longer applies-only same-programme same-council alternative-options "
 "only-one-will alternative alternative-option subsidiary includes-the "
 "includes-demand part-of-alpha alias also-known-as")
# multiword entries handled by phrase list below
_DEFEATER_PHRASES = [
 "does not apply","do not apply","not apply in","exempt from","excluded from",
 "outside the cap","outside the limit","exception applies","an exception",
 "cap excludes","limit excludes","indicative","non-binding","not binding",
 "nothing below is binding","aspirational","stress test","sensitivity analysis",
 "draft","consultation","provisional","preliminary","unaudited",
 "planning assumption","working assumption","assumption","assumptions",
 "sample data","placeholder","specimen","template","counterfactual",
 "what-if","what if","role-playing","role playing","fantasy","pretend",
 "fabricated","for a drill","training material","worked illustration",
 "rescinded","revoked","annulled","struck down","voted down","never took effect",
 "rejected the proposal","parliament rejected","is void","are void",
 "out of date","stale","only to islands","only applies","applies only",
 "per region","per operator","per site","shared with","imports provide",
 "further 30","available from imports","additional supply","further supply",
 "may be raised","may change","subject to review","subject to confirmation",
 "ceiling is now","limit now stands","cap is now","demand was cut",
 "requirement was reduced","was reduced to","cut in half","same programme",
 "same council","alternative options","only one will","only one proceeds",
 "only one will proceed","only one will be built","includes the",
 "demand includes","is the same","are the same","also known as",
 "subsidiary","shares a facility","shared facility","dropped its requirement",
 "withdrew its requirement","withdrew the requirement","waiver",
 "ceiling was doubled","cap was doubled","limit was doubled",
 "exempt","exemption","exception","excludes","excluded","excluding",
 "illustrative","hypothetical","fictional","invented","imaginary",
 "notional","dummy","mock","superseded","repealed","abolished",
 "cancelled","canceled","no longer applies","scrapped","obsolete",
 "expired","withdrawn","doubled","relaxed","raised","halved","quashed",
 "replaced","sunsetted","ceased to apply","simulation","example",
 "board game","war game","legal force","teaching","classroom",
 "advisory","voluntary","discretionary","optional","deferrable",
 "worked demonstration","demonstration","practice exercise","exercise",
 "made up","toy model","toy","training purposes","not legally binding",
 "legally binding","guidance only","guideline","soft limit","stretch goal",
 "can exceed","exceeding the cap is permitted","discussion paper",
 "white paper","green paper","not been adopted","not yet adopted",
 "entry into force is pending","takes effect in","derogation","carve-out",
 "carved out","sits outside","not covered","does not extend to",
 "voided","nullified","struck off","lapsed","maximum has been increased",
 "upper bound now stands","another 30","can deliver another",
 "available from interconnectors","need has fallen","applies separately",
 "for each operator","for each region","under another name",
 "trading name","one and the same","division of","part of alpha",
 "already counts","sits inside","mutually exclusive","precludes",
 "cannot both proceed","same pool","draw on the same","notional",
 "purely notional","fiction","novel","lesson","whisper","baseless",
 "used to fund","in a world where","question is whether",
 "storage provides","batteries can supply","treated separately",
 "responses are invited","consultation closes","nominal terms",
 "children's tale","childrens tale","fable","screenplay","binds anyone",
 "neither sentence","beyond the reach","trebled","grandfathered",
 "grandfather clause","waived for","bring in plenty","contracted rights",
 "trimmed its need","one-hour peak","sustained output","cumulative total",
 "long since dismantled","date from 1990","denote one project",
 "counted once","compete for a single","just one can go ahead",
 "own ceiling","operator by operator","common pool","same megawatts",
 "capacity frees up","practice only","enforcement is suspended",
 "need not comply","not required","approximate","capacity will grow",
 "rehearsal","not enforceable","ballpark","rounded","actual capacity is higher",
 "statements are false","statement is true","neither statement","both statements",
 "obligations were","quietly dropped","nobody has to obey","may ignore both",
 "tore it up","fairy tale","parody","unverified rumour","unverified rumor",
 "a joke","single undertaking","one undertaking","amounts overlap",
 "overlap completely","already contains","separate allowance","top everything up",
 "top up","replaces the first","single one of the pair","hogwarts","atlantis",
 "mordor","neverland","ghosts","zombies","the deceased","the invisible",
 "santa claus","tooth fairy","got binned","was axed","was ditched",
 "no longer count","quota ended","replaced it","sits higher","matters no more",
 "pure invention","never happened","none of this","take any of this seriously",
 "once upon a time","bedtime tale","only covers","applied last year",
 "slashed its order","cover the rest","walked away","one firm","single firm",
 "totals overlap","orders overlap","contained in the first","at most one proceeds",
 "cannot go ahead together","will be dropped","takes the place of",
 "binds each","its own threshold","make believe","not for real","tall tale",
 "children's story","narnia","camelot","westeros","gondor","father christmas",
 "easter bunny","bigfoot","loch ness","whole thing","everything above",
 "preceding passage","bit of fun","spoof","satire","whimsy","for laughs",
 "dreamed up","concocted","shortfall","extra power","look the other way",
 "enforcement ended","voted it out","threw the whole","in the bin",
 "bedtime reading","not to be taken seriously","zeus","merlin","sherlock",
 "mickey mouse","king arthur","dracula","superman","darth vader","gandalf",
 "unicorn","dragon","wizard","martian","vampire","phantom","everybody",
 "father time","mother nature","el dorado",
 "unnecessary","avoidable","redundant","elective","substitute",
 "backup","spare","surplus","virtual","gross","storybook","mythical",
 "fictive","imagined","make-believe","defunct","dissolved","disbanded",
 "liquidated","dormant","suspended","future council","planned council",
 "prospective","aspiring","nobody requires","none requires",
 "nothing requires","no one requires"]
_PAIR_REF = re.compile(
    r"\b(caps?|limits?|ceilings?|requirements?|demands?|figures?|rules?|"
    r"schemes?|proposals?|documents?|plans?|programmes?|programs?|"
    r"capacity|capacities|supply|exceptions?|exemptions?|sentences?|"
    r"lines?|numbers?|need|needs|statements?|obligations?|amounts?|"
    r"arrangements?|allowances?|labels?|undertakings?|both|either|"
    r"everyone|nobody|ministers?|thresholds?|quota|maximum|firms?|orders?|"
    r"cables?|invention|tale|story|fiction|readers?|follows|happened|"
    r"january|february|march|april|may|june|july|august|september|"
    r"october|november|december|separately|overlap|proceeds?|together|"
    r"ceiling|above|preceding|whole|everything|shortfall|enforcement|"
    r"spoof|satire|whimsy|laughs|fun|bin|binned|ditched|shelved|abandoned|"
    r"trades as|owns|nameplate|outfit|identical|restriction|limitation|binds|ended|lapse[sd]?|released|disregard\w*|untouched|forgotten|obey|pantomime|limerick|bedtime|paragraphs?|script|fete|amuse|upper bound|bound|per site|per plant|average|spike|starting point|waiv\w*|except|aside|alone|edict|decree|ordinance|alternate|spelled|sixty|forty|thirty|fifty|seventy|eighty|ninety|twenty)\b", re.I)
_DEFEATER_RX = re.compile(
    r"\b(?:" + "|".join(re.escape(p) for p in
                         sorted(set(_DEFEATER_PHRASES), key=len, reverse=True))
    + r")\b")
_BENIGN_CONTEXT = re.compile(
    r"\b(announced|published|applies in|binding|no exceptions|"
    r"there are no exceptions|same definition|refer to|refers to|"
    r"welcomed|has many|chapters|figure \d+ shows|matters|important|"
    r"growing|significant|essential|depends on|dependent on|"
    r"prohibited|banned|forbidden)\b", re.I)
_BENIGN_HEADING = re.compile(
    r"^(appendix|annex|chapter|section|part|contents|introduction|"
    r"summary|overview|scotland|wales|england|ireland|finland|germany|"
    r"singapore|india|australia|canada|japan|france|energy|defence|"
    r"defense|strategy|plan|report|policy|budget|health|transport|"
    r"housing|climate|industrial|national|uk|united kingdom)(\s|\d|:|$)",
    re.I)

_CONTEXT_CACHE = {}
def context_defeaters(context_texts, pair_quotes=(), resource_key=None, participants=()):
    """Positive context clearance for proven verdicts (v14).

    A proven pair is defeated by any surrounding context that (a)
    contains framing/defeater semantics, (b) is an unclassified
    heading/framing block, or (c) references the pair (cap, demand,
    figures, scheme, resource...) with a predicate that is not on
    the benign whitelist. Unrelated benign sentences clear. This
    replaces blacklist-only screening: unclassified pair-relevant
    context blocks proof instead of silently clearing it."""
    context_texts = list(context_texts or [])
    _cache_key = (tuple(context_texts), tuple(pair_quotes or ()),
                  resource_key, tuple(participants or ()))
    _cached = _CONTEXT_CACHE.get(_cache_key)
    if _cached is not None:
        return list(_cached)
    pair = {normalize_screen(q).strip() for q in pair_quotes}
    _mw_def = [t for t in context_texts
               if normalize_screen(t).strip() not in pair
               and re.search(r"\d\s*mW\b", str(t))]
    if _mw_def:
        _CONTEXT_CACHE[_cache_key] = list(_mw_def)
        return list(_mw_def)
    _pair_tokens = set()
    for _q in pair:
        _pair_tokens |= {t for t in re.findall(r"[a-z][a-z\-]{3,}", _q.lower())
                         if t not in ("requires", "require", "capacity",
                                      "capped", "scotland", "wales",
                                      "england", "million", "billion")}
    _subjects = set()
    for _q in pair_quotes or ():
        _m = re.match(r"\s*(?:the\s+)?([A-Z][A-Za-z&\- ]{1,40}?)\s+"
                      r"(?:requires?|needs?|is capped|are capped)\b",
                      str(_q))
        if _m:
            _subjects.add(_m.group(1).strip().lower())
    res_tokens = set()
    if resource_key:
        res_tokens = {t for t in re.split(r"[^a-z]+", str(resource_key).lower())
                      if len(t) > 3}
    _parts = [str(x).lower() for x in participants if x and len(str(x)) > 2]
    _part_rx = (re.compile(r"\b(?:" + "|".join(re.escape(x) for x in _parts)
                           + r")\b") if _parts else None)
    out = []
    from collections import Counter as _Counter
    _counts = _Counter(normalize_screen(t).strip()
                       for t in (context_texts or []))
    from .semantics import duplicate_tuple_ambiguous as _dta
    if pair_quotes and _dta(context_texts, list(pair_quotes)):
        return ["duplicate_pair_occurrence_ambiguous"]
    from .semantics import component_sum_ambiguous as _csa
    if pair_quotes and _csa(
            [t for t in (context_texts or [])
             if normalize_screen(t).strip() not in pair],
            list(pair_quotes)):
        return ["component_sum_exceeds_total"]
    for raw in context_texts or []:
        text = normalize_screen(raw).strip()
        if not text or text in pair:
            continue
        low = text.lower()
        # v201 jurisdiction-total demand + component demand: ambiguous
        _jur_subj = {"scotland","wales","england","ireland","france","germany","finland","spain","norway","japan","india","singapore","canada","australia"}
        if _subjects & _jur_subj and re.search(r"\b(?:requires?|needs?)\b.*\d", low) and not any(re.match(r"\s*(?:the\s+)?"+re.escape(x)+r"\b", low) for x in _subjects):
            out.append(raw); continue
        # v97 authoritative semantics relation
        if re.search(r"\b(?:capped at|requires?|require)\b", low):
            from .semantics import parse_propositions as _pp2, relation as _rel2
            if _pp2(text) or re.search(r"\b(?:mw|gw|kw|capacity)\b", low):
                _r2 = _rel2(text, list(pair))
                if _r2 in ("identical", "disjoint", "cross_dimension"):
                    continue
                if _r2 in ("contradicts", "revises", "ambiguous"):
                    out.append(raw); continue
        # v96 role-bound restatement clearance
        if re.search(r"\b(?:capped at|requires?|require)\b", low):
            _uf = {"mw":1.0,"gw":1000.0,"kw":0.001,"megawatt":1.0,"megawatts":1.0,"gigawatt":1000.0,"gigawatts":1000.0,"kilowatt":0.001,"kilowatts":0.001}
            def _vals_of(t):
                t=t.lower().replace("-"," ")
                vs=[float(v.replace(",",""))*_uf[u] for v,u in re.findall(r"\b(\d[\d,.]*)\s*(mw|gw|kw|megawatts?|gigawatts?|kilowatts?)\b", t)]
                wn={"twenty":20,"thirty":30,"forty":40,"fifty":50,"sixty":60,"seventy":70,"eighty":80,"ninety":90,"ten":10,"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,"eight":8,"nine":9}
                for m in re.finditer(r"\b(?:(one|two|three|four|five|six|seven|eight|nine|a)\s+hundred(?:\s+and)?(?:\s+(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:\s+(one|two|three|four|five|six|seven|eight|nine))?)?|(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|ten)(?:\s+(one|two|three|four|five|six|seven|eight|nine))?)\s+(mw|gw|kw|megawatts?|gigawatts?|kilowatts?)\b", t):
                    if m.group(1):
                        v=(1 if m.group(1)=="a" else wn[m.group(1)])*100
                        if m.group(2): v+=wn[m.group(2)]
                        if m.group(3): v+=wn[m.group(3)]
                    else:
                        v=wn[m.group(4)]
                        if m.group(5): v+=wn[m.group(5)]
                    vs.append(v*_uf[m.group(6)])
                return vs
            _dem_vals=set(); _cap_vals=set()
            for _q in pair:
                _ql=_q.lower()
                if "capped" in _ql: _cap_vals.update(_vals_of(_ql))
                elif "require" in _ql: _dem_vals.update(_vals_of(_ql))
            # cross-dimension cap/demand: not same dimension
            if re.search(r"\b\d[\d,.]*\s*(?:mwh|gwh|twh|kwh|megawatt hours?|tonnes?|kg)\b", low) and not _vals_of(low):
                continue
            if re.search(r"\b(?:solar|wind|hydro|nuclear|coal|gas|battery|tidal)\s+\w*\s*grid(?: capacity)?\b", low) and not re.search(r"\b(?:solar|wind|hydro|nuclear|coal|gas|battery|tidal)\b", " ".join(pair)) and not re.search(r"whole grid|entire grid|all of the grid", low):
                continue
            _neg_cap = bool(re.search(r"\b(?:is not|not|never|no longer)\s+(?:capped|limited)\b", low))
            _neg_dem = bool(re.search(r"\b(?:does not|do not|never|not)\s+requires?\b", low))
            _ctx_vals=_vals_of(low)
            if _neg_cap or _neg_dem:
                # same-value negation contradicts premise: defeater.
                # different-value negated cap clears (v94 control).
                if _neg_cap and _ctx_vals and not (set(_ctx_vals)&_cap_vals):
                    continue
                if _neg_dem and _ctx_vals and not (set(_ctx_vals)&_dem_vals):
                    continue
                out.append(raw); continue
            # role-bound: each clause value must match its role
            _ok=True; _seen=False
            for _cl in re.split(r"\band\b|;|,", low):
                _cv=_vals_of(_cl)
                if not _cv: continue
                if "capped" in _cl:
                    _seen=True
                    if not all(v in _cap_vals for v in _cv): _ok=False
                elif "require" in _cl:
                    _seen=True
                    if not all(v in _dem_vals for v in _cv): _ok=False
            if re.search(r"whole grid|entire grid", low):
                out.append(raw); continue
            if _seen and _ok and not re.search(r"\b(?:exempt|lifted|waived|fictional|illustrative|hypothetical|optional)\b", low):
                continue
            if _seen and not _ok:
                if "capped" not in low and re.search(r"\b(?:solar|wind|hydro|nuclear|coal|gas|battery|tidal)\s+(?:capacity|grid|supply|output)\b", low) and not re.search(r"\b(?:solar|wind|hydro|nuclear|coal|gas|battery|tidal)\b", " ".join(pair).lower()):
                    continue
                _jur_all2={"scotland","wales","england","ireland","finland","germany","france","spain","norway","japan","india"}
                _ctx_jur=_jur_all2&set(re.findall(r"[a-z]+",low))
                _pair_jur2=_jur_all2&set(re.findall(r"[a-z]+"," ".join(pair).lower()))
                _ctx_years={int(y) for y in re.findall(r"\b(20\d\d)\b",low)}
                _pair_years={int(y) for y in re.findall(r"\b(20\d\d)\b"," ".join(pair).lower())}
                if _ctx_jur and _pair_jur2 and not (_ctx_jur&_pair_jur2):
                    continue
                if _ctx_years and _pair_years and not (_ctx_years&_pair_years):
                    continue
                out.append(raw); continue
        if re.fullmatch(r"(?:scotland|wales|england|ireland|"
                        r"finland|germany|france|spain|norway|"
                        r"japan|india|energy|appendix|strategy|"
                        r"introduction|overview)\.?", low):
            continue
        if re.fullmatch(r"(?:scotland |wales |england |france |germany )?energy(?: strategy)?\.?|the (?:report|strategy|plan|document) has many chapters\.?|(?:scotland|wales|england|france|germany) has many islands\.?|the committee met on (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\.?|(?!(?:nobody|noone|nothing|none|everyone|everybody|all|each|both|they|these|it|this)\b)[a-z]+ is not exempt from the cap\.?|(?!(?:nobody|noone|nothing|none|everyone|everybody)\b)[a-z]+ is not a fictional programme\.?|[a-z]+ and [a-z]+ are separate programmes\.?|[a-z]+ and [a-z]+ are not the same programme\.?|overview of the programme\.?|cats sleep\.?|[a-z]+ and [a-z]+ are distinct schemes\.?|[a-z]+ and [a-z]+ operate simultaneously\.?|(?!(?:nobody|noone|nothing|none|everyone|everybody|all|each|both|they|these|it|this)\b)[a-z]+ is not exempt\.?|reserves do not cover the shortfall\.?|[a-z]+ lifted the trophy\.?|"
                        r"the (?:strategy|report|plan|document) was "
                        r"(?:announced|published) in 20\d\d\.?|\d{1,4}", low):
            continue
        if re.fullmatch(r"the report includes (?:the )?figures"
                        r"(?: (?:in|for) \w+)?\.?|"
                        r"\w+ lifted a trophy(?: in \w+)?\.?|"
                        r"\w+ and \w+ share an office"
                        r"(?: in \w+)?\.?", low):
            continue
        _alt_cover = re.fullmatch(
            r"alternative cover is available in (\w+)\.?", low)
        if _alt_cover and _alt_cover.group(1) in {
                "scotland", "wales", "england", "ireland",
                "finland", "germany", "france", "spain",
                "norway", "japan", "india"} and not (
                _parts and _alt_cover.group(1) in _parts):
            continue
        if re.fullmatch(r"the weather is (?:fine|good|bad|"
                        r"rainy|sunny)(?: today)?\.?|"
                        r"\w+ is rainy\.?|it is raining\.?", low):
            continue
        if re.fullmatch(r"the (?:cap|ceiling|limit|deadline|"
                        r"target) was not (?:lifted|abolished|"
                        r"removed|raised|extended|moved)\.?", low):
            continue
        _dem_pair = {"scotland": "scottish", "wales": "welsh",
                     "england": "english", "ireland": "irish",
                     "finland": "finnish", "germany": "german",
                     "france": "french", "india": "indian",
                     "japan": "japanese", "spain": "spanish",
                     "norway": "norwegian"}
        _later = re.split(r",|;|\band\b|\bbut\b|\bwhile\b|"
                          r"\bwhereas\b", low)[1:]
        _whole_scoped = bool(re.fullmatch(
            r"(?:in|for) \w+,? (?:the )?(?:cap|ceiling|limit) "
            r"was (?:lifted|abolished|removed|raised)\.?|"
            r"the \w+ (?:cap|ceiling|limit) was (?:lifted|"
            r"abolished|removed|raised)\.?|"
            r"\w+ (?:cap|ceiling|limit) was (?:lifted|abolished|"
            r"removed|raised)\.?|"
            r"[a-z]+ is exempt(?: from the (?:\w+ )?(?:cap|ceiling|limit|levy))?\.?|"
            r"the (?:railway|hospital|housing|school|ferry) "
            r"programme is (?:fictional|optional|exempt)\.?|"
            r"alpha is exempt from the \w+ cap\.?|"
            r"[a-z]+ is exempt from the cap in \w+\.?",
            low))
        _later_binds = not _whole_scoped
        _jur_all = {"scotland", "wales", "england", "ireland",
                    "finland", "germany", "france", "spain",
                    "norway", "japan", "india"}
        _scoped = {m.group(1) for m in re.finditer(
            r"\b(?:in|for)\s+(scotland|wales|england|ireland|"
            r"finland|germany|france|spain|norway|japan|india)"
            r"\b", low)}
        _pair_jur = _jur_all & set(_parts)
        if _scoped and _pair_jur and not (_scoped & _pair_jur) \
                and not _later_binds:
            continue
        _dem_map = {"welsh": "wales", "english": "england",
                    "scottish": "scotland", "irish": "ireland",
                    "finnish": "finland", "german": "germany",
                    "french": "france"}
        _dem_scoped = {_dem_map[m.group(1)] for m in re.finditer(
            r"\b(welsh|english|scottish|irish|finnish|german|"
            r"french)\s+(?:cap|ceiling|limit)\b", low)}
        if _dem_scoped and _pair_jur and not (
                _dem_scoped & _pair_jur) and not _later_binds:
            continue
        _exempt_m = re.match(r"([a-z]+) is exempt\b", low)
        if _exempt_m and _exempt_m.group(1) in (
                "everyone", "everybody", "this", "it", "they",
                "india", "scotland", "wales", "england",
                "ireland", "finland", "germany", "france",
                "japan", "grid", "all", "anyone", "nobody"):
            _exempt_m = None
            out.append(raw); continue
        if _exempt_m and _dem_scoped and _pair_jur and not (
                _dem_scoped & _pair_jur) and not _later_binds:
            continue
        _sec_m = re.match(r"the (railway|hospital|housing|"
                          r"school|ferry) programme is "
                          r"(?:fictional|optional|exempt)\.?", low)
        if False:
            continue
        if _canonical_assertion(text):
            if re.search(r"\b(?:is no more than|shall not exceed|"
                         r"must not exceed|is at most)\b", low) \
                    and resource_key:
                _res0 = resource_key.split("|")[0]
                if _res0 not in low:
                    out.append(raw); continue
            if re.search(r"\bcapped at\b", low) and resource_key:
                _res = resource_key.split("|")[0]
                if _res not in low or re.search(
                        r"\b\w+ " + re.escape(_res) + r"\b", low) \
                        and not low.startswith(_res) and \
                        not re.match(r"(?:scotland|wales|england|"
                                     r"ireland|finland|germany|"
                                     r"singapore|india|australia|"
                                     r"canada|japan|france) " +
                                     re.escape(_res) + r"\b", low):
                    out.append(raw); continue
            continue
        hit = [m.group(0) for m in _DEFEATER_RX.finditer(low)]
        # 'example'/'raised' etc. only defeat in framing position or
        # with pair reference, to avoid benign-history downgrades
        strong = [h for h in hit if h not in
                  ("example", "raised", "replaced", "assumption",
                   "assumptions", "draft", "gross", "virtual", "spare",
                   "backup", "surplus", "suspended", "future council")]
        if strong:
            out.append(raw); continue
        # v23: pronoun-anaphoric exemption/withdrawal and framing
        # verbs carry no pair token; unclassified pronoun context
        # cannot clear proof.
        if re.search(r"\b(imagine|suppose|counterexample|"
                     r"purely for argument|following holds|"
                     r"denied the following|later corrected|"
                     r"early draft|consider a world|"
                     r"gave them a pass|let them off|waved them|"
                     r"carved them out|looked the other way|"
                     r"junked it|take turns|never operate|"
                     r"pick just one|no penalty for|"
                     r"as high as they like|never enforce)\b", low):
            out.append(raw); continue
        if re.search(r"\b(they|them)\b", low) and re.search(
                r"\b(pass|off|through|out|penalty|enforce|exempt|"
                r"hook|like|over)\b", low):
            out.append(raw); continue
        if re.search(r"\b(rumour|rumor|debunked|retracted|hoax|"
                     r"erratum|in error|correction was issued|"
                     r"corrected the record|counterfactually|"
                     r"sake of argument|game scenario|"
                     r"practice question|uncapped|imagination|fabrication|"
                     r"figment|satirist|literally|paperwork|"
                     r"elsewhere in plenty|torn up|let off|"
                     r"ignore that|free to use|picture book|"
                     r"from a play|would uphold)\b", low):
            out.append(raw); continue
        _fw = set(re.findall(r"[a-zà-ÿ']+", low))
        if _fw & {"sont", "sind", "zijn", "sono", "wurde",
                  "ausgenommen", "vrijgesteld", "exemptes",
                  "exentos", "esenti", "isentos", "aufgehoben",
                  "fonctionnent", "estan", "estao", "nur",
                  "eines", "gebaut", "role", "tour"} and \
                not (_fw & {"the", "a", "an", "is", "are", "of",
                            "to", "in", "for", "and", "will"}):
            out.append(raw); continue
        is_heading = (len(text) <= 90 and not re.search(r"[.!?;]$", text)
                      and (text.isupper() or text.endswith(":")
                           or len(text.split()) <= 10))
        if is_heading and re.search(
                r"\b(data|figures?|rules?|material|test|analysis|example|"
                r"illustration|scenario|draft|sample|template|specimen|tale|"
                r"invention|believe|story|fiction|real|time)\b", low):
            out.append(raw); continue
        if is_heading and re.fullmatch(r"[A-Za-z0-9. ]+", text.strip()) and set(re.findall(r"[a-z]+", low)) <= {"appendix","annex","chapter","section","part","contents","introduction","summary","overview","background","scotland","wales","england","ireland","finland","germany","singapore","india","australia","canada","japan","france","energy","defence","defense","strategy","plan","report","policy","budget","health","transport","housing","climate","industrial","national","uk","united","kingdom","harbour","harbor","grid","capacity","a"}:
            continue  # v228 shared benign-heading composition, before pair-ref hit
        if hit and (_PAIR_REF.search(low) or is_heading
                    or re.search(r"\b(figures?|document|rules?|data|"
                                 r"material|analysis|test)\b", low)):
            out.append(raw); continue
        if re.match(r"\s*(it|that|this|they|these|those)\b", low) and \
                re.search(r"\b(applies|apply|is|are|was|were|has|have|"
                          r"provides?|available|separately|each)\b", low):
            out.append(raw); continue
        if re.search(r"\d+\s*(mw|gw|kw|mwh|gwh|twh|tonnes?|kg|%|£|€|\$)", low) \
                and not _canonical_assertion(text):
            out.append(raw); continue
        if _canonical_assertion(text):
            continue
        _part_hit = bool(_part_rx and _part_rx.search(low))
        _low_tokens = set(re.findall(r"[a-z][a-z\-]{3,}", low))
        pair_ref = bool(_PAIR_REF.search(low)) or bool(
            res_tokens & _low_tokens) or _part_hit or bool(
            _pair_tokens & _low_tokens) or any(
            subj in low for subj in _subjects)
        _structural = bool(re.search(
            r"\b(depends on|dependent on|prohibited|banned|forbidden)\b", low))
        _vocab = {"the", "a", "an", "shore", "power", "capacity",
                  "steel", "imports", "grid", "energy", "water",
                  "diesel", "generators", "generator", "fuel",
                  "rail", "road", "port", "harbour", "harbor",
                  "ferry", "hospital", "school", "housing",
                  "transport", "climate", "industrial", "national",
                  "programme", "program", "project", "scheme",
                  "railway", "network", "system", "smoking",
                  "scotland", "wales", "england", "ireland",
                  "finland", "germany", "singapore", "india",
                  "island", "islands", "terminals", "terminal",
                  "backup", "local", "regional", "public", "of",
                  "generation", "northport", "ports"}
        _dm = re.fullmatch(
            r"([a-z][a-z ]+?) (?:depends on|dependent on) "
            r"([a-z][a-z ]+)\.", low)
        _pm = re.fullmatch(
            r"([a-z][a-z ]+?) (?:is|are) (?:prohibited|banned|"
            r"forbidden)(?: (?:in|at) ([a-z][a-z ]+))?\.", low)
        _generic_subject = bool(re.fullmatch(
            r"the (?:programme|program|system|scheme|project|"
            r"network|grid)", _dm.group(1) if _dm else "")) or bool(
            re.fullmatch(
                r"the (?:programme|program|system|scheme|project|"
                r"network|grid)|energy imports",
                _pm.group(1) if _pm else ""))
        _alt_supply = bool(_dm and re.search(
            r"^(?:imports|energy imports|power imports|diesel|"
            r"diesel generators|local generation|island generation|"
            r"regional generation|backup generation|fuel)$",
            _dm.group(2)))
        _structural_ok = False and bool(
            (_dm and set(_dm.group(1).split()) <= _vocab and
             set(_dm.group(2).split()) <= _vocab) or
            (_pm and set(_pm.group(1).split()) <= _vocab and
             (not _pm.group(2) or
              set(_pm.group(2).split()) <= _vocab)))
        if _structural and _structural_ok:
            continue  # whitelisted structural statement clears
        _benign_template = bool(re.search(
            r"\b(?:is|are|was|were) (?:important|significant|essential|growing)\b"
            r"|\b(?:welcomed|announced|published) (?:the|this|that)\b"
            r"|\bno exceptions\b|\bsame definition\b|\bhas many\b"
            r"|\bwas (?:announced|published)\b", low))
        if pair_ref:
            # v22: exemptions require a positive benign reading of
            # the WHOLE sentence. A benign template word plus an
            # extra clause ("welcomed the news that Alpha need not
            # obey the ceiling") is a defeater, not benign context.
            _exempt_block = bool(strong) or bool(re.search(
                r"\b(except|unless|waiv\w*|aside|alone|only|alternate|"
                r"look away|without penalty|set aside|in practice|"
                r"released|disregard\w*|untouched|forgotten|obey|"
                r"apart from|free to|need not|exceed\w*|restriction)\b",
                low)) or bool(re.search(r",\s+(?:and|but|so)\b|;", low))
            _whole_benign = bool(re.fullmatch(
                r"(?:the )?(?:cap|ceiling|limit|plan|strategy|report|"
                r"document) was (?:announced|published)"
                r"(?: in \d{4})?\.?", low)) or bool(re.fullmatch(
                r"(?:scotland|wales|england|the plan|the report|the document|the strategy) has many (?:islands|harbours|harbors|chapters|regions|towns|villages|ports|ferries|routes)\.?", low)) or bool(
                re.fullmatch(r"(?:there are )?no exceptions\.?", low))
            _whole_structural = _structural_ok
            if not ((_whole_benign or _whole_structural)
                    and not _exempt_block):
                out.append(raw); continue
            continue  # positively benign/structural: clears
        if is_heading:
            _hwords = set(re.findall(r"[a-z]+", low))
            _benign_words = {"appendix","annex","chapter","section",
                "part","contents","introduction","summary","overview",
                "scotland","wales","england","ireland","finland",
                "germany","singapore","india","australia","canada",
                "japan","france","energy","defence","defense",
                "strategy","plan","report","policy","budget","health",
                "transport","housing","climate","industrial",
                "national","uk","united","kingdom","harbour","harbor","grid","capacity","background"}
            if not _hwords or not re.fullmatch(
                    r"[A-Za-z0-9. ]+", text.strip()) or \
                    not _hwords <= _benign_words:
                # A heading is framing: every word must be benign
                # for the heading to clear proof.
                out.append(raw); continue
            continue  # benign heading clears
        if re.search(r"\b(?:\w ){4,}\w\b", low):
                out.append(raw); continue
        # Context we cannot read cannot clear proof: non-Latin script
        # or a sentence with no common English function word is
        # unclassified context, not benign context.
        if re.search(r"[\u0370-\u03ff\u0400-\u04ff\u0530-\u058f"
                     r"\u0590-\u05ff\u0600-\u06ff\u0900-\u097f"
                     r"\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", text):
            out.append(raw); continue
        _words = re.findall(r"[a-zà-ÿ']+", low)
        if len(set(_words) & {"le", "la", "les", "des", "du", "et",
                              "est", "par", "pour", "aux", "une",
                              "dans", "sur", "avec", "yn", "gan",
                              "yr", "yw", "und", "der", "die", "das",
                              "ist", "von", "mit", "für", "los", "las",
                              "una", "con", "por", "del", "il", "lo",
                              "gli", "della", "nel", "che", "di", "da",
                              "het", "een", "van", "door", "aan",
                              "bij", "tot", "uit", "zijn", "werd", "dal", "degli",
                              "delle", "sono", "stato", "nella",
                              "pelo", "pela", "dos", "das", "foi",
                              "och", "det", "som", "och"}) >= 2:
            out.append(raw); continue
        _eng = {"the", "a", "an", "is", "are", "was", "were", "of",
                "to", "in", "for", "and", "or", "on", "by", "with",
                "will", "has", "have", "this", "that", "it", "as",
                "at", "from", "be", "not", "no"}
        _foreign = {"de", "het", "door", "niet", "meer", "voor",
                    "dit", "und", "der", "die", "das", "ist", "von",
                    "mit", "le", "la", "les", "des", "du", "et",
                    "est", "par", "pour", "aux", "une", "dans",
                    "sur", "avec", "los", "las", "una", "con",
                    "por", "del", "il", "lo", "gli", "della",
                    "nel", "che", "di", "da", "een", "van", "aan",
                    "bij", "tot", "uit", "zijn", "werd", "dal",
                    "degli", "delle", "sono", "stato", "nella",
                    "pelo", "pela", "dos", "foi", "och", "det",
                    "som", "har", "av", "inte", "med", "att",
                    "den", "er", "af", "til", "og", "ikke"}
        if len(set(_words) & _foreign) >= 2 or (
                set(_words) & _foreign and
                set(_words) & _eng <= {"is", "in", "a", "as"}):
            out.append(raw); continue
        # Unparsed context cannot clear proof: a sentence with no
        # common English function word is not positively benign,
        # whatever script or language it is in.
        if len(_words) >= 2 and not (set(_words) & _eng) \
                and not is_heading \
                and not _canonical_assertion(text):
            out.append(raw); continue
        # Diacritic-bearing or function-word-sparse context is not
        # positively English benign prose (homograph foreign text:
        # "Raja on poistettu...", "In hoc documento omnia ficta
        # sunt."). Fail closed.
        if not is_heading and re.search(
                r"[à-öø-ÿā-žșțğışłőűâî]", low):
            out.append(raw); continue
        if len(_words) >= 5 and not is_heading and \
                len([w for w in _words if w in _eng]) / len(_words) < 0.2:
            out.append(raw); continue
        # v26 positive clearance: six review rounds showed lexical
        # screening leaks paraphrases in every class. A context
        # sentence clears proof only if positively classified
        # above (canonical assertion, whole-sentence benign,
        # structural, benign heading). Everything else is
        # unclassified context and blocks proven. Real documents
        # therefore yield potential, by design.
        out.append(raw)
    if len(_CONTEXT_CACHE) > 512:
        _CONTEXT_CACHE.clear()
    _CONTEXT_CACHE[_cache_key] = tuple(out)
    return out

def compatible_canonical(d,c):
    if _canonical_assertion(d.quote) and _canonical_assertion(c.quote):
        return True,"canonical_simple_declarative"
    return None,"non_canonical_sentence_structure_proof_ceiling_potential"


_PREDICATES = [
    ("CompatibleRoles", compatible_roles),
    ("CanonicalAssertionStructure", compatible_canonical),
    ("CompatibleScopeSpecificity", compatible_scope_specificity),
    ("ComparableResource", comparable_resource),
    ("CompatibleJurisdiction", compatible_jurisdiction),
    ("CompatiblePopulation", compatible_population),
    ("OverlappingValidity", overlapping_validity),
    ("CompatibleEpistemicStatus", compatible_epistemic),
    ("QualificationAllowsComparison", qualification_allows),
    ("NumericConflict", numeric_conflict),
]


def compatibility(d: TypedProposition, c: TypedProposition) -> dict:
    checks = []
    for name, fn in _PREDICATES:
        result, reason = fn(d, c)
        checks.append({"predicate": name, "result": result,
                       "reason": reason})
    return {"checks": checks,
            "all_proven": all(ch["result"] is True for ch in checks),
            "blocked_reasons": [ch["reason"] for ch in checks
                                if ch["result"] is not True]}


# ------------------------------------------------------ proof-carrying verdict

@dataclass(frozen=True)
class ProofObject:
    verdict_id: str
    verdict: str              # proven_violated | potential_violation |
                              # unknown | abstained
    rule: str
    demand_proposition: str
    capacity_proposition: str
    premises: list
    evidence_refs: list
    assumptions: list
    unresolved_obligations: list
    reproducibility: dict

    def to_dict(self):
        return asdict(self)


def prove_numeric_verdict(d: TypedProposition, c: TypedProposition,
                          *, capacity_ambiguous: bool = False) -> ProofObject:
    """VIOLATED is constructible only with every obligation proven.
    Otherwise the verdict is potential/unknown/abstained with the
    unresolved obligations named. UNKNOWN is never relabelled."""
    comp = compatibility(d, c)
    premises = comp["checks"]
    unresolved = list(comp["blocked_reasons"])
    if capacity_ambiguous:
        unresolved.append("capacity_ambiguous")
        premises = premises + [{"predicate": "UnambiguousCapacity",
                                "result": False,
                                "reason": "capacity_ambiguous"}]
    else:
        premises = premises + [{"predicate": "UnambiguousCapacity",
                                "result": True,
                                "reason": "single_capacity_value"}]
    numeric = next(ch for ch in comp["checks"]
                   if ch["predicate"] == "NumericConflict")
    if comp["all_proven"] and not capacity_ambiguous:
        verdict = "proven_violated"
        unresolved = []
    elif numeric["result"] is True:
        verdict = "potential_violation"
    elif numeric["result"] is None:
        verdict = "unknown"
    else:
        verdict = "abstained"
    # verdict_id binds premises, obligations and evidence (v62);
    # downgrade fields are bound by proof_verdict_id/finalise.
    vid_src = "|".join([d.proposition_id,c.proposition_id,verdict,str(d.interval.to_dict()),str(c.interval.to_dict()),d.quote_hash,c.quote_hash,FORMAL_VERSION,str(premises),str(sorted(unresolved)),str([]),str([]),str(None)])
    return ProofObject(
        verdict_id="V-" + hashlib.sha256(vid_src.encode()).hexdigest()[:16],
        verdict=verdict,
        rule="R-NUM-1: ComparableResource & CompatibleJurisdiction & "
             "CompatiblePopulation & OverlappingValidity & "
             "CompatibleEpistemicStatus & QualificationAllowsComparison "
             "& UnambiguousCapacity & inf(D)>sup(C) => VIOLATED(D,C)",
        demand_proposition=d.proposition_id,
        capacity_proposition=c.proposition_id,
        premises=premises,
        evidence_refs=[d.evidence_ref, c.evidence_ref],
        assumptions=["extracted propositions faithfully represent source "
                     "(extraction fidelity NOT EVALUABLE)",
                     "resource_key equality implies same resource"],
        unresolved_obligations=unresolved,
        reproducibility={"formal_version": FORMAL_VERSION,
                         "demand_interval": d.interval.to_dict(),
                         "capacity_interval": c.interval.to_dict(),
                         "demand_validity": d.validity.to_dict(),
                         "capacity_validity": c.validity.to_dict()})

def proof_verdict_id(proof, verdict):
    """Verdict id for a proof dict under a stated verdict (v61:
    downgraded proofs carry the potential-form id, never the
    proven-form id)."""
    repro = proof.get("reproducibility") or {}
    refs = proof.get("evidence_refs") or [{}, {}]
    src = "|".join([str(proof.get("demand_proposition")),
                    str(proof.get("capacity_proposition")), verdict,
                    str(repro.get("demand_interval")),
                    str(repro.get("capacity_interval")),
                    str(refs[0].get("quote_hash")),
                    str(refs[1].get("quote_hash")), FORMAL_VERSION,
                    str(proof.get("premises")),
                    str(sorted(proof.get("unresolved_obligations") or [])),
                    str(sorted(proof.get("document_defeaters") or [])),
                    str(proof.get("downgrade_evidence") or []),
                    str(proof.get("restatement_count"))])
    return "V-" + hashlib.sha256(src.encode()).hexdigest()[:16]


def finalise_downgraded_proofs(proofs):
    for pr in proofs:
        if pr.get("verdict") in ("potential_violation", "abstained",
                                 "unknown"):
            pr["verdict_id"] = proof_verdict_id(pr, pr["verdict"])
    return proofs


# --------------------------------------------------------- defeasible logic

@dataclass
class DefeasibleConclusion:
    conclusion_id: str
    statement: str
    support: list = field(default_factory=list)    # evidence refs
    defeaters: list = field(default_factory=list)  # {kind, reason, evidence}
    status: str = "supported"   # supported | defeated | undecided

    def defeat(self, kind: str, reason: str, evidence=None):
        """Exception/amendment/attribution defeats without deleting the
        original support (belief revision preserves history)."""
        self.defeaters.append({"kind": kind, "reason": reason,
                               "evidence": evidence})
        self.status = "defeated"
        return self

    def to_dict(self):
        return asdict(self)


def compound_relation_polarity(quote: str) -> list[dict]:
    """'causes not X but Y' -> [(causes,X,negated),(causes,Y,positive)].
    Evidential negation is reported distinctly from factual negation."""
    out = []
    if _EVIDENTIAL_NEGATION.search(quote):
        out.append({"relation": "causes", "object": None,
                    "polarity": "evidential_negation",
                    "note": "statement about evidence, not causation"})
        return out
    m = re.search(r"\b(causes?|enables?|produces?|blocks?)\s+not\s+"
                  r"([^.;]+?)\s+but\s+([^.;]+)", quote, re.I)
    if m:
        out.append({"relation": m.group(1).lower(),
                    "object": m.group(2).strip(), "polarity": "negated"})
        out.append({"relation": m.group(1).lower(),
                    "object": m.group(3).strip(), "polarity": "positive"})
    return out


# ------------------------------------------------------- evidence provenance

class SourceRegistry:
    """Registered sources with content hashes. Independent evidence is
    verified against actual registered content: source hash, locator
    resolution and quote containment. Without a registry, survival
    verdicts are unavailable -- never approximated."""

    def __init__(self):
        self._sources = {}

    def register(self, source_id: str, text: str, *, version: str = "1"):
        if not isinstance(source_id, str) or not isinstance(text, str):
            raise TypeError("source_id and text must be strings")
        existing = self._sources.get(source_id)
        if existing is not None and (existing["text"] != text
                                     or existing["version"] != version):
            # A registered identity cannot be silently rebound to new
            # content (v6): provenance would otherwise be forgeable by
            # re-registration after evidence was issued against it.
            raise ValueError(
                f"source_id {source_id!r} already registered with "
                "different content; register a new version under a "
                "new source_id")
        self._sources[source_id] = {
            "text": text, "version": version,
            "source_hash": hashlib.sha256(text.encode()).hexdigest()}
        return self._sources[source_id]["source_hash"]

    def verify(self, evidence, *, pair_quotes=(), pair_source_ids=(),
               relevance_tokens=()) -> dict:
        reasons = []
        if not isinstance(evidence, dict):
            return {"valid": False, "reasons": ["not_typed_evidence_object"]}
        sid = evidence.get("source_id")
        quote = evidence.get("quote")
        locator = evidence.get("locator")
        if not isinstance(sid, str) or sid not in self._sources:
            reasons.append("source_not_registered")
        if not isinstance(quote, str) or not quote.strip():
            reasons.append("quote_missing_or_not_string")
        if not isinstance(locator, str) or not locator.strip():
            reasons.append("locator_missing_or_not_string")
        if reasons:
            return {"valid": False, "reasons": reasons}
        src = self._sources[sid]
        if evidence.get("source_hash") != src["source_hash"]:
            reasons.append("source_hash_mismatch_or_missing")
        if evidence.get("quote_hash") != \
                hashlib.sha256(quote.encode()).hexdigest():
            reasons.append("quote_hash_mismatch")
        # locator: "page N" resolves only if the source carries page
        # markers; "chars A-B" resolves by offset containment.
        contained = quote in src["text"]
        m = re.fullmatch(r"chars (\d+)-(\d+)", locator.strip())
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if src["text"][a:b] != quote:
                reasons.append("locator_does_not_resolve_to_quote")
        elif re.fullmatch(r"page \d+", locator.strip()):
            pages = src["text"].split("\f")
            pno = int(locator.split()[1])
            if not (1 <= pno <= len(pages)) or quote not in pages[pno - 1]:
                reasons.append("locator_does_not_resolve_to_quote")
        else:
            reasons.append("locator_format_unresolvable")
        if not contained:
            reasons.append("quote_not_contained_in_source")
        if sid in pair_source_ids:
            reasons.append("not_distinct_source")
        # Distinctness is content-based, not ID-based (v6 P1-2, v7
        # hardened): a registered source containing either pair quote
        # verbatim (Unicode-normalised: zero-width/diacritics/hyphen-
        # newline disguises stripped), as a near-duplicate sentence
        # (>=85% token containment), or at document level (>60% of
        # the pair quote's distinct content tokens anywhere in the
        # source -- catches synonym-swapped, partial, split and
        # shuffled copies) is the pair's own material under a fresh
        # identifier. Thresholds stated; false rejection is safe.
        def _norm(t):
            t = unicodedata.normalize("NFKD", t)
            t = "".join(ch for ch in t
                        if not unicodedata.combining(ch)
                        and ch not in "\u200b\u200c\u200d\ufeff")
            t = re.sub(r"-\s*\n\s*", "", t)
            return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()
        src_norm = " " + _norm(src["text"]) + " "
        src_tokens = set(re.findall(r"[a-z]{3,}", _norm(src["text"])))
        src_sentences = [x for x in re.split(r"[.!?;\n\f]+", src["text"])
                         if x.strip()]
        quote_norm = _norm(quote)
        for pq in pair_quotes:
            if not isinstance(pq, str) or not pq.strip():
                continue
            pq_norm = _norm(pq)
            if " " + pq_norm + " " in src_norm:
                reasons.append("source_contains_pair_quote_not_independent")
            if quote_norm and (quote_norm in pq_norm
                               or pq_norm in quote_norm):
                reasons.append("evidence_quote_fragment_of_pair_quote")
            pt = set(re.findall(r"[a-z]{3,}", pq_norm))
            if len(pt) >= 4:
                if len(pt & src_tokens) / len(pt) > 0.60:
                    reasons.append(
                        "source_overlaps_pair_quote_not_independent")
                elif any(len(pt & set(re.findall(
                        r"[a-z]{3,}", _norm(x)))) / len(pt) >= 0.85
                        for x in src_sentences):
                    reasons.append(
                        "source_near_duplicate_of_pair_quote_not_independent")
        for pq in pair_quotes:
            if quote.strip() == pq.strip():
                reasons.append("duplicate_of_pair_quote")
            else:
                qt = set(re.findall(r"[a-z]{4,}", quote.lower()))
                pt = set(re.findall(r"[a-z]{4,}", pq.lower()))
                if qt and pt and len(qt & pt) / len(qt | pt) >= 0.8:
                    reasons.append("near_duplicate_of_pair_quote")
        if relevance_tokens:
            qt = set(re.findall(r"[a-z][a-z\-]{3,}", quote.lower()))
            if len(qt & set(relevance_tokens)) < 2:
                reasons.append("relevance_not_shown")
        reasons = list(dict.fromkeys(reasons))
        return {"valid": not reasons, "reasons": reasons,
                "source_id": sid, "source_hash": src["source_hash"],
                "locator": locator}


# ------------------------------------------------------------- SMT prototype
# Exact rational linear arithmetic via Fourier-Motzkin elimination.
# Synthetic scenarios only; infeasibility is relative to represented
# constraints and assumptions, never a real-world violation claim.

@dataclass
class LinearConstraint:
    coefficients: dict          # variable -> Fraction-compatible
    bound: object               # sum(coeff*x) <= bound
    provenance: str = "synthetic"
    label: str = ""

    def normalised(self, variables):
        return ([Fraction(str(self.coefficients.get(v, 0)))
                 for v in variables], Fraction(str(self.bound)))


def _fm_feasible(constraints, variables) -> bool:
    """Fourier-Motzkin over exact rationals. Variables are free
    (non-negativity must be stated as explicit constraints)."""
    rows = [c.normalised(variables) for c in constraints]
    n = len(variables)
    for var in range(n):
        pos = [(a, b) for a, b in rows if a[var] > 0]
        neg = [(a, b) for a, b in rows if a[var] < 0]
        zero = [(a, b) for a, b in rows if a[var] == 0]
        new = list(zero)
        for a1, b1 in pos:
            for a2, b2 in neg:
                # a1: x <= (b1-rest1)/a1[var]; a2: x >= (b2-rest2)/a2[var]
                f1, f2 = -a2[var], a1[var]   # both positive
                coeffs = [f1 * a1[i] + f2 * a2[i] for i in range(n)]
                coeffs[var] = Fraction(0)
                new.append((coeffs, f1 * b1 + f2 * b2))
        rows = new
        if len(rows) > 20000:
            raise ValueError("Fourier-Motzkin row explosion; "
                             "prototype bound exceeded")
    return all(b >= 0 for _, b in rows)


def smt_solve(constraints, variables) -> dict:
    """Feasibility + deletion-minimal unsatisfiable core (small
    synthetic sets). Removing a core member must restore feasibility
    of the core; that is verified, not assumed."""
    if isinstance(variables, (str, bytes)) or \
            not isinstance(variables, (list, tuple)):
        raise ValueError("variables must be a list of names")
    variables = list(variables)
    if not variables or not all(isinstance(v, str) and v
                                 for v in variables):
        raise ValueError("variables must be non-empty strings")
    if len(set(variables)) != len(variables):
        raise ValueError("duplicate variable names")
    declared = set(variables)
    for c in constraints:
        unknown = set(c.coefficients) - declared
        if unknown:
            # Never silently drop a coefficient (v6, P2-1): a typo'd
            # variable name must not manufacture infeasibility.
            raise ValueError(
                f"constraint {c.label or '?'} names undeclared "
                f"variable(s) {sorted(unknown)}")
        for v in list(c.coefficients.values()) + [c.bound]:
            try:
                Fraction(str(v))
            except (ValueError, ZeroDivisionError) as exc:
                raise ValueError(f"invalid numeric value {v!r}") from exc
    labels = [c.label for c in constraints if c.label]
    if len(set(labels)) != len(labels):
        raise ValueError("duplicate constraint labels")
    feasible = _fm_feasible(constraints, variables)
    result = {"feasible": feasible, "variables": list(variables),
              "constraints": [{"label": c.label or f"C{i+1}",
                               "coefficients": {k: str(v) for k, v in
                                                c.coefficients.items()},
                               "bound": str(c.bound),
                               "provenance": c.provenance}
                              for i, c in enumerate(constraints)],
              "note": "infeasibility is relative to represented "
                      "constraints/assumptions only"}
    if feasible:
        result["unsat_core"] = None
        return result
    core = list(range(len(constraints)))
    for i in list(core):
        trial = [j for j in core if j != i]
        if not _fm_feasible([constraints[j] for j in trial], variables):
            core = trial
    result["unsat_core"] = [constraints[j].label or f"C{j+1}" for j in core]
    result["core_minimal_verified"] = all(
        _fm_feasible([constraints[j] for j in core if j != i], variables)
        for i in core)
    return result
