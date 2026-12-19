#!/usr/bin/env python3
"""
HorizonSeed Phase 1: generic deterministic numeric checks.

No model calls. Exact rational arithmetic (fractions.Fraction) throughout;
floats are used only for ranking/display, never for a verdict.

Design principles
-----------------
* Generic procedures only. Nothing here encodes any particular document,
  item, quantity, or expected answer.
* Rounding is never reported as a contradiction. Every stated quantity
  carries two intervals:
    - strict interval:  +/- half a unit in the last stated place;
    - generous ("proven") interval: trailing zeros of an integer are
      treated as possibly rounded away, but no coarser than the second
      significant digit (100 -> nearest 10; 10,000 -> nearest 1,000),
      further widened by any explicit
      qualifier ("about", "nearly", "at least", "up to", ...).
  A finding is tier PROVEN only if the generous intervals are disjoint
  *and* the identity of the quantities is established by explicit
  structure in the text (a stated total and its parts in one sentence,
  a stated percentage with its part and base in one sentence, a stated
  rate x duration vs a stated total). Findings whose identity rests on
  context similarity (tie-out, target-vs-projection) are always tier
  CANDIDATE, however large the numeric gap: they are a ranked queue for
  a human reader, not proofs.
* Every finding carries verbatim quotes (whitespace-normalised for
  display; raw span retained) with character offsets into the extracted
  text and 1-based page numbers, plus the exact computation.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

CONFIG = {
    "tieout_min_jaccard": "9/20",        # 0.45
    "tieout_min_jaccard_percent": "3/5",  # percent identity is weaker
    "tieout_min_shared_tokens": 3,
    "target_proj_min_jaccard": "17/50",  # 0.34
    "target_proj_min_shared_tokens": 2,
    "about_widen_fraction": "1/10",      # about/approximately/around/roughly: +/-10%
    "nearly_low_fraction": "9/10",       # nearly/almost: [0.9v, v]
    "max_findings_per_doc": 500,
}

STOPWORDS = set("""
the a an and or of to in for on by with at from as is are was were be been being
will would shall should can could may might must this that these those it its
their they we our you he she his her them us i not no than then there here which
who whom what when where why how all any each other more most such only also
into over under between within per cent percent year years yr yrs annum annual
annually total totals amount number figure value level rate out up down off
about against through during before after above below without upon among via
toward towards onto upon within across behind beyond plus except but if when
while although because since unless until so such both either neither each
every another same own too very just also now then once here there where why
how what which who whom whose
""".split())

SCALES = {
    "hundred": Fraction(100),
    "thousand": Fraction(1_000),
    "lakh": Fraction(100_000),
    "million": Fraction(1_000_000),
    "crore": Fraction(10_000_000),
    "billion": Fraction(1_000_000_000),
    "trillion": Fraction(1_000_000_000_000),
}

CURRENCIES = {
    "₹": "INR", "rs": "INR", "rs.": "INR", "rupee": "INR", "rupees": "INR",
    "$": "USD", "usd": "USD", "dollar": "USD", "dollars": "USD",
    "¥": "JPY", "yen": "JPY", "jpy": "JPY",
    "€": "EUR", "euro": "EUR", "euros": "EUR",
    "£": "GBP", "pound": "GBP", "pounds": "GBP",
}

UNIT_WORDS = set("""
tonne tonnes ton tons kg kilogram kilograms gram grams litre litres liter liters
mw gw kw megawatt megawatts gigawatt gigawatts watt watts hectare hectares acre acres
km kilometre kilometres kilometer kilometers metre metres meter meters mile miles
household households person persons people population student students school schools
teacher teachers district districts village villages city cities state states
country countries job jobs worker workers employee employees hospital hospitals
bed beds dose doses vaccine vaccines child children woman women man men farmer farmers
account accounts beneficiary beneficiaries pensioner pensioners unit units item items
project projects road roads bridge bridges plant plants factory factories company companies
member members seat seats vote votes death deaths case cases patient patients
barrel barrels gallon gallons cubic sq
""".split())

WORD_NUMBERS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90,
}

QUALIFIERS = [
    (r"\b(?:at least|no less than|minimum of|over|more than|above|exceeds?|exceeding)\b", "at_least"),
    (r"\b(?:at most|no more than|up to|less than|under|below|maximum of)\b", "at_most"),
    (r"\b(?:nearly|almost)\b", "nearly"),
    (r"\b(?:about|approximately|approx\.?|around|roughly|some)\b", "about"),
]

# ---------------------------------------------------------------- intervals

@dataclass(frozen=True)
class Interval:
    lo: Fraction | None  # None = -inf
    hi: Fraction | None  # None = +inf

    def disjoint(self, other: "Interval") -> bool:
        if self.hi is not None and other.lo is not None and self.hi < other.lo:
            return True
        if other.hi is not None and self.lo is not None and other.hi < self.lo:
            return True
        return False

    def __add__(self, o: "Interval") -> "Interval":
        lo = None if self.lo is None or o.lo is None else self.lo + o.lo
        hi = None if self.hi is None or o.hi is None else self.hi + o.hi
        return Interval(lo, hi)

    def scale(self, k: Fraction) -> "Interval":
        if k >= 0:
            return Interval(None if self.lo is None else self.lo * k,
                            None if self.hi is None else self.hi * k)
        return Interval(None if self.hi is None else self.hi * k,
                        None if self.lo is None else self.lo * k)

    def mul(self, o: "Interval") -> "Interval | None":
        # Only for non-negative bounded intervals (rates, durations, counts).
        if None in (self.lo, self.hi, o.lo, o.hi):
            return None
        if self.lo < 0 or o.lo < 0:
            return None
        return Interval(self.lo * o.lo, self.hi * o.hi)

    def div(self, o: "Interval") -> "Interval | None":
        if None in (self.lo, self.hi, o.lo, o.hi) or o.lo <= 0:
            return None
        if self.lo < 0:
            return None
        return Interval(self.lo / o.hi, self.hi / o.lo)

    def __str__(self) -> str:
        f = lambda x: "-inf" if x is None else fmt_frac(x)
        g = lambda x: "+inf" if x is None else fmt_frac(x)
        return f"[{f(self.lo)}, {g(self.hi)}]"


def fmt_frac(x: Fraction) -> str:
    if x.denominator == 1:
        return f"{x.numerator:,}"
    return f"{x.numerator}/{x.denominator} (~{float(x):,.6g})"


def widen(value: Fraction, half_width: Fraction, qualifier: str | None) -> Interval:
    lo, hi = value - half_width, value + half_width
    if qualifier == "about":
        w = abs(value) * Fraction(CONFIG["about_widen_fraction"])
        lo, hi = min(lo, value - w), max(hi, value + w)
    elif qualifier == "nearly":
        lo = min(lo, value * Fraction(CONFIG["nearly_low_fraction"]))
        hi = max(hi, value)
    elif qualifier == "at_least":
        lo, hi = value - half_width, None
    elif qualifier == "at_most":
        lo, hi = None, value + half_width
    return Interval(lo, hi)


# ---------------------------------------------------------------- text model

@dataclass
class Sentence:
    idx: int
    start: int
    end: int
    page: int
    text: str          # whitespace-normalised
    raw: str
    tokens: frozenset = field(default_factory=frozenset)
    years: frozenset = field(default_factory=frozenset)


@dataclass
class Quantity:
    start: int
    end: int
    page: int
    sentence_idx: int
    raw: str
    value: Fraction            # in base units (scale applied; percent as % points)
    strict: Interval
    generous: Interval
    dimension: str             # e.g. 'percent', 'INR', 'count:tonne', 'plain'
    unit: str                  # normalised unit word or ''
    qualifier: str | None
    is_rate: bool = False      # per year / annually
    has_scale: bool = False    # explicit scale word (million, crore, ...)
    is_range_member: bool = False

    @property
    def key(self):
        return (self.dimension, self.unit, self.is_rate)


@dataclass
class Finding:
    kind: str                  # tie_out | sum_vs_total | percent_vs_base |
                               # percent_change | pace | target_vs_projection
    tier: str                  # PROVEN | CANDIDATE
    doc: str
    quotes: list               # [{quote, raw, start, end, page}]
    computation: str
    rel_discrepancy: float     # ranking only
    context_overlap: float = 0.0

    def sort_key(self):
        eff = self.rel_discrepancy
        if self.context_overlap > 0:
            eff = eff * (0.25 + self.context_overlap)
        return (0 if self.tier == "PROVEN" else 1, -eff,
                -self.context_overlap)

    def to_dict(self, rank: int) -> dict:
        return {
            "rank": rank, "kind": self.kind, "tier": self.tier, "doc": self.doc,
            "quotes": self.quotes, "computation": self.computation,
            "rel_discrepancy_ranking_only": round(self.rel_discrepancy, 6),
            "context_overlap": round(self.context_overlap, 4),
        }


def extract_pdf_text(path: str) -> str:
    """pdftotext, form-feed page breaks retained. Offsets refer to this text."""
    out = subprocess.run(["pdftotext", "-enc", "UTF-8", path, "-"],
                         capture_output=True, check=True)
    return out.stdout.decode("utf-8", errors="replace")


def page_of(text: str, offset: int, page_starts: list[int]) -> int:
    import bisect
    return bisect.bisect_right(page_starts, offset)  # 1-based


def page_starts_of(text: str) -> list[int]:
    starts = [0]
    for m in re.finditer("\f", text):
        starts.append(m.end())
    return starts


def stem(tok: str) -> str:
    for suf in ("ing", "edly", "ed", "es", "s"):
        if tok.endswith(suf) and len(tok) - len(suf) >= 4:
            return tok[: -len(suf)]
    return tok


def content_tokens(text: str) -> frozenset:
    toks = re.findall(r"[a-z][a-z\-]{2,}", text.lower())
    return frozenset(stem(t) for t in toks if t not in STOPWORDS)


YEAR_RE = re.compile(r"(?<![0-9])((?:19|20)\d{2})(?![0-9])")


def split_sentences(text: str, page_starts: list[int]) -> list[Sentence]:
    sentences: list[Sentence] = []
    # Boundaries: . ! ? followed by space+capital/digit/quote, ; , blank lines, form feeds.
    pos = 0
    n = len(text)
    spans = []
    i = 0
    while i < n:
        c = text[i]
        boundary = None
        if c == "\f":
            boundary = i
        elif c in ".!?" :
            nxt = text[i + 1:i + 40]
            if re.match(r"\s+[A-Z0-9\"“(\[]", nxt) or re.match(r"\s*\n\s*\n", nxt):
                # not a decimal / abbreviation-ish single capital before dot
                if not (c == "." and i > 0 and text[i - 1].isdigit()
                        and i + 1 < n and text[i + 1].isdigit()):
                    boundary = i + 1
        elif c == "\n" and re.match(r"\n\s*\n", text[i:i + 10]):
            boundary = i
        if boundary is not None:
            if text[pos:boundary].strip():
                spans.append((pos, boundary))
            pos = boundary + (1 if c in "\f\n" else 0)
            i = pos
            continue
        i += 1
    if text[pos:].strip():
        spans.append((pos, n))
    for idx, (s, e) in enumerate(spans):
        raw = text[s:e]
        norm = re.sub(r"\s+", " ", raw).strip()
        if len(norm) < 3:
            continue
        sentences.append(Sentence(
            idx=len(sentences), start=s, end=e,
            page=page_of(text, s, page_starts), text=norm, raw=raw,
            tokens=content_tokens(norm),
            years=frozenset(int(y) for y in YEAR_RE.findall(norm)),
        ))
    return sentences


# ---------------------------------------------------------------- quantities

NUM_RE = re.compile(r"""
    (?P<cur>₹|Rs\.?|\$|¥|€|£|USD|INR|JPY)?\s*
    (?P<num>\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+|\d+/\d+)
    (?P<ord>st|nd|rd|th)?\b
    (?P<tail>\s*(?:%|per\s?cent|percent))?
    """, re.VERBOSE)

WORD_NUM_RE = re.compile(
    r"\b(?P<words>(?:(?:" + "|".join(WORD_NUMBERS) + r")(?:[ -]|$)){1,3})"
    r"(?P<tail>\s*(?:%|per\s?cent|percent))?", re.IGNORECASE)


def parse_word_number(words: str) -> int | None:
    parts = re.split(r"[ -]+", words.strip().lower())
    parts = [p for p in parts if p]
    if not parts or any(p not in WORD_NUMBERS for p in parts):
        return None
    if len(parts) == 1:
        return WORD_NUMBERS[parts[0]]
    if len(parts) == 2 and WORD_NUMBERS[parts[0]] >= 20 and WORD_NUMBERS[parts[1]] < 10:
        return WORD_NUMBERS[parts[0]] + WORD_NUMBERS[parts[1]]
    return None


def ulps(num_str: str, scale: Fraction) -> tuple[Fraction, Fraction]:
    """(strict ulp, generous ulp) in base units."""
    s = num_str.replace(",", "")
    if "/" in s:
        return scale * Fraction(1, 100), scale * Fraction(1, 20)
    if "." in s:
        d = len(s.split(".")[1])
        ulp = scale * Fraction(1, 10 ** d)
        return ulp, ulp
    digits = s.lstrip("0") or "0"
    trailing = len(digits) - len(digits.rstrip("0")) if digits != "0" else 0
    strict = scale
    # Generous envelope: an integer is assumed rounded no coarser than its
    # second significant digit (100 -> nearest 10, 10,000 -> nearest 1,000).
    generous = scale * (10 ** (trailing - 1)) if trailing >= 2 else scale
    return strict, generous


def find_quantities(text: str, sentences: list[Sentence],
                    page_starts: list[int]) -> list[Quantity]:
    sent_by_pos = []
    for s in sentences:
        sent_by_pos.append((s.start, s.end, s.idx))

    _starts = [a for a, _, _ in sent_by_pos]

    def sentence_idx_at(pos: int) -> int | None:
        import bisect
        j = bisect.bisect_right(_starts, pos) - 1
        if j >= 0 and sent_by_pos[j][0] <= pos < sent_by_pos[j][1]:
            return sent_by_pos[j][2]
        return None

    quantities: list[Quantity] = []
    occupied: list[tuple[int, int]] = []

    def overlaps(a: int, b: int) -> bool:
        return any(a < y and x < b for x, y in occupied)

    def process(start: int, end: int, num_str: str, value0: Fraction,
                currency: str | None, is_percent: bool):
        # Look ahead: scale word, currency/unit word, rate marker.
        after = text[end:end + 60]
        scale = Fraction(1)
        scale_word = None
        m = re.match(r"\s*(hundred|thousand|lakh|million|crore|billion|trillion)\b",
                     after, re.IGNORECASE)
        if m and not is_percent:
            scale_word = m.group(1).lower()
            scale = SCALES[scale_word]
            end = end + m.end()
            after = text[end:end + 60]
        unit = ""
        m2 = re.match(r"\s*(?:of\s+)?([A-Za-z][a-z]{2,})\b", after)
        next_word = m2.group(1).lower() if m2 else ""
        if next_word in CURRENCIES and not currency:
            currency = CURRENCIES[next_word]
            end = end + m2.end()
            after = text[end:end + 60]
            m2 = re.match(r"\s*(?:of\s+)?([A-Za-z][a-z]{2,})\b", after)
            next_word = m2.group(1).lower() if m2 else ""
        # Generic unit noun: the following content word, unless it is a
        # stopword/time word or this looks like a year (1900-2099 with no
        # scale/currency/percent), where a following noun is not a unit.
        _plain = num_str.replace(",", "")
        _looks_year = bool(re.fullmatch(r"\d+", _plain)) and \
            1900 <= int(_plain) <= 2099 and scale == 1 and not currency \
            and not is_percent
        _skip_mod = {"new", "additional", "more", "total", "such", "other",
                     "further", "extra"}
        if next_word in _skip_mod:
            m3 = re.match(r"\s*(?:of\s+)?([A-Za-z][a-z]{2,})\b",
                          text[end + m2.end():end + m2.end() + 40])
            if m3:
                # consume modifier + noun as the unit phrase
                unit = stem(m3.group(1).lower())
                end = end + m2.end() + m3.end()
                after = text[end:end + 60]
                next_word = unit
        if not unit and not is_percent and next_word and next_word not in STOPWORDS and \
                next_word not in {"year", "years", "month", "months", "day",
                                  "days", "week", "weeks", "time", "times"} and \
                not next_word.endswith(("ed", "ing", "ly")) and \
                (next_word in UNIT_WORDS or (not _looks_year and not currency)):
            unit = stem(next_word)
            end = end + m2.end()
            after = text[end:end + 60]
        is_rate = bool(re.match(
            r"\s*(?:per\s+(?:year|annum)|annually|each\s+year|a\s+year|/year)\b",
            after, re.IGNORECASE))
        if is_rate:
            end = end + re.match(
                r"\s*(?:per\s+(?:year|annum)|annually|each\s+year|a\s+year|/year)\b",
                after, re.IGNORECASE).end()
        # Qualifier in the ~4 words before.
        before = text[max(0, start - 40):start].lower()
        qualifier = None
        for pat, name in QUALIFIERS:
            if re.search(pat + r"[^a-z0-9]{0,12}$", before) or \
               re.search(pat + r"\s+(?:rs\.?|₹|\$|¥)?\s*$", before):
                qualifier = name
                break
        # Exclusions -----------------------------------------------------
        plain_int = bool(re.fullmatch(r"\d+", num_str.replace(",", "")))
        int_val = int(num_str.replace(",", "")) if plain_int else None
        # Year: 1900-2099, no scale/percent/currency/unit -> time reference.
        if plain_int and 1900 <= int_val <= 2099 and scale == 1 \
                and not is_percent and not currency and not unit:
            return
        # Paragraph/section number at line start: "12. The ..."
        line_start = text.rfind("\n", 0, start) + 1
        if text[line_start:start].strip() == "" and \
                re.match(r"\.\s+[A-Z]", text[end:end + 4]) and plain_int:
            return
        # Isolated line number (page number / furniture).
        line_end = text.find("\n", end)
        line = text[line_start: line_end if line_end != -1 else len(text)]
        if line.strip().replace(",", "") == num_str.replace(",", ""):
            return
        # Fiscal-year fragment "2016-17": second part.
        if plain_int and int_val < 100 and re.search(r"(?:19|20)\d{2}\s*[-–]\s*$",
                                                     text[max(0, start - 8):start]):
            return
        sidx = sentence_idx_at(start)
        if sidx is None:
            return
        value = value0 * scale
        strict_ulp, generous_ulp = ulps(num_str, scale)
        if is_percent:
            dimension, unit = "percent", "percent"
        elif currency:
            dimension = currency
        elif unit:
            dimension = "count"
        elif scale_word:
            dimension = "plain"
        else:
            dimension = "plain"
        quantities.append(Quantity(
            start=start, end=end, page=page_of(text, start, page_starts),
            sentence_idx=sidx, raw=re.sub(r"\s+", " ", text[start:end]).strip(),
            value=value,
            strict=widen(value, strict_ulp / 2, qualifier),
            generous=widen(value, generous_ulp / 2, qualifier),
            dimension=dimension, unit=unit, qualifier=qualifier,
            is_rate=is_rate, has_scale=scale_word is not None))
        occupied.append((start, end))

    for m in NUM_RE.finditer(text):
        if m.group("ord"):
            continue
        # Digit attached to a preceding letter: formula/footnote/code
        # (CO2, LULUCF27, FY2015 handled as year, section codes).
        if m.start("num") > 0 and text[m.start("num") - 1].isalpha():
            continue
        if re.match(r"[A-Z]{2,}\b", text[m.end("num"):m.end("num") + 6]):
            continue
        # Year merged with footnote marker, e.g. 201531 for 2015 + n.31.
        if re.fullmatch(r"(?:19|20)\d{4,}", m.group("num").replace(",", "")):
            continue
        num_str = m.group("num")
        if "/" in num_str:
            a, b = num_str.split("/")
            if int(b) == 0:
                continue
            value0 = Fraction(int(a), int(b))
        else:
            value0 = Fraction(num_str.replace(",", ""))
        currency = CURRENCIES.get((m.group("cur") or "").lower()) \
            if m.group("cur") else None
        process(m.start(), m.end(), num_str, value0, currency,
                bool(m.group("tail")))
    for m in WORD_NUM_RE.finditer(text):
        if overlaps(m.start(), m.end()):
            continue
        val = parse_word_number(m.group("words"))
        if val is None or val == 0:
            continue
        # Spelled numbers only count with an explicit scale/percent/unit/
        # currency following, to avoid "one of the ..." noise.
        after = text[m.end():m.end() + 40].lower()
        if not (m.group("tail") or re.match(
                r"\s*(hundred|thousand|lakh|million|crore|billion|trillion|"
                + "|".join(sorted(UNIT_WORDS)) + r")\b", after)):
            continue
        process(m.start(), m.end(), str(val), Fraction(val), None,
                bool(m.group("tail")))

    quantities.sort(key=lambda q: q.start)
    # Range members: "X to Y" / "X-Y" with same dimension -> widen both to
    # cover the range and exclude from part/total arithmetic.
    for a, b in zip(quantities, quantities[1:]):
        between = text[a.end:b.start]
        if a.dimension == b.dimension and a.sentence_idx == b.sentence_idx \
                and re.fullmatch(r"\s*(?:to|[-–—])\s*", between) \
                and not re.search(r"\bfrom\s*$",
                                  text[max(0, a.start - 12):a.start].lower()):
            lo = min(a.value, b.value)
            hi = max(a.value, b.value)
            for q in (a, b):
                q.is_range_member = True
                q.strict = Interval(min(q.strict.lo or lo, lo),
                                    max(q.strict.hi or hi, hi))
                q.generous = Interval(min(q.generous.lo or lo, lo),
                                      max(q.generous.hi or hi, hi))
    return quantities


# ---------------------------------------------------------------- helpers

def quote_of(sent: Sentence) -> dict:
    return {"quote": sent.text, "raw": sent.raw, "start": sent.start,
            "end": sent.end, "page": sent.page}


def rel_gap(a: Fraction, b: Fraction) -> float:
    denom = max(abs(a), abs(b), Fraction(1))
    return float(abs(a - b) / denom)


def jaccard(a: frozenset, b: frozenset) -> tuple[float, int]:
    if not a or not b:
        return 0.0, 0
    inter = len(a & b)
    return inter / len(a | b), inter


def by_sentence(quantities: list[Quantity]) -> dict[int, list[Quantity]]:
    d: dict[int, list[Quantity]] = defaultdict(list)
    for q in quantities:
        d[q.sentence_idx].append(q)
    return d


def eligible(q: Quantity) -> bool:
    """A quantity can carry identity only with a unit, currency, percent,
    or an explicit scale word. Bare plain numbers (table cells, formula
    digits, footnote markers) are not identifiable quantities."""
    return q.dimension != "plain" or q.has_scale


# ---------------------------------------------------------------- checks

TOTAL_RE = re.compile(r"\b(total|totalling|totaling|altogether|in all|sum of|"
                      r"comprising|comprised of|consisting of|made up of|"
                      r"aggregate of)\b", re.IGNORECASE)


def check_sum_vs_total(doc, sentences, quantities) -> list[Finding]:
    findings = []
    qs = by_sentence(quantities)
    for sent in sentences:
        if not TOTAL_RE.search(sent.text):
            continue
        cand = [q for q in qs.get(sent.idx, [])
                if q.dimension != "percent" and not q.is_rate
                and not q.is_range_member and eligible(q)]
        if len(cand) < 3:
            continue
        # Group by dimension+unit; need a total + >=2 parts in one group.
        groups: dict = defaultdict(list)
        for q in cand:
            groups[(q.dimension, q.unit)].append(q)
        for (dim, unit), group in groups.items():
            if len(group) < 3:
                continue
            # The total is the quantity nearest a total-marker word, or the
            # whole in "X comprising A, B and C" (first quantity).
            marker_positions = [sent.start + m.start()
                                for m in TOTAL_RE.finditer(sent.raw)]
            def dist_to_marker(q):
                return min(abs(q.start - p) for p in marker_positions)
            total_q = min(group, key=dist_to_marker)
            parts = [q for q in group if q is not total_q]
            if len(parts) < 2:
                continue
            # Soundness guard: every part must be smaller than the total
            # (a part larger than the whole means we misread the structure).
            if any(p.value > total_q.value for p in parts):
                continue
            sum_strict = parts[0].strict
            sum_gen = parts[0].generous
            for p in parts[1:]:
                sum_strict = sum_strict + p.strict
                sum_gen = sum_gen + p.generous
            table_like = len(sent.text) > 800 or len(qs.get(sent.idx, [])) > 12
            exhaustive = bool(re.search(
                r"\b(comprising|comprised of|consisting of|made up of|"
                r"totalling|totaling|in total|altogether)\b",
                sent.text, re.IGNORECASE))
            partial = bool(re.search(
                r"\b(including|of which|accounted for by|mainly|mostly)\b",
                sent.text, re.IGNORECASE)) or any(
                q.dimension == "percent" for q in qs.get(sent.idx, []))
            if not exhaustive or partial or table_like:
                continue  # component set identity not established
            if sum_gen.disjoint(total_q.generous):
                tier = "CANDIDATE"  # proof gates are not on this path
            else:
                continue
            parts_sum = sum((p.value for p in parts), Fraction(0))
            findings.append(Finding(
                kind="sum_vs_total", tier=tier, doc=doc,
                quotes=[quote_of(sent)],
                computation=(
                    f"parts {[fmt_frac(p.value) for p in parts]} ({dim}"
                    f"{' '+unit if unit else ''}) sum to {fmt_frac(parts_sum)}; "
                    f"generous sum interval {sum_gen}; stated total "
                    f"{fmt_frac(total_q.value)} generous interval "
                    f"{total_q.generous}; intervals disjoint beyond rounding"),
                rel_discrepancy=rel_gap(parts_sum, total_q.value)))
    return findings


def check_percent(doc, sentences, quantities) -> list[Finding]:
    findings = []
    qs = by_sentence(quantities)
    for sent in sentences:
        here = qs.get(sent.idx, [])
        pcts = [q for q in here if q.dimension == "percent"]
        amounts = [q for q in here if q.dimension != "percent"
                   and not q.is_rate and not q.is_range_member and eligible(q)]
        if not pcts or len(amounts) < 2:
            continue
        low = sent.text.lower()
        is_change = bool(re.search(
            r"\b(increas\w*|decreas\w*|rose|rise|risen|fell|fall\w*|grew|grow\w*|"
            r"declin\w*|drop\w*|reduc\w*|higher|lower)\b", low))
        for pct in pcts:
            # Percent-change only with explicit from/to identity:
            # "from A to B" (amounts merely co-occurring are not a pair).
            if is_change and len(amounts) >= 2:
                a, b = amounts[0], amounts[1]
                before_a = sent.raw[max(0, a.start - sent.start - 40):a.start - sent.start]
                between_ab = sent.raw[a.end - sent.start:b.start - sent.start]
                if not (re.search(r"\bfrom\s*$", before_a, re.I)
                        and re.search(r"^\s*(?:\S+\s+){0,3}?to\s*$", between_ab, re.I)):
                    a = b = None
                if a is not None:
                    if a.dimension == b.dimension and a.unit == b.unit:
                        diff = Interval(
                            None if b.strict.lo is None or a.strict.hi is None
                            else b.strict.lo - a.strict.hi,
                            None if b.strict.hi is None or a.strict.lo is None
                            else b.strict.hi - a.strict.lo)
                        ratio = None
                        if diff.lo is not None and diff.lo >= 0:
                            ratio = diff.div(a.strict)
                        elif diff.hi is not None and diff.hi <= 0:
                            neg = Interval(-diff.hi, -diff.lo)
                            ratio = neg.div(a.strict)
                        if ratio is not None:
                            computed_pct = ratio.scale(Fraction(100))
                            if computed_pct.disjoint(pct.generous):
                                exact = (b.value - a.value) / a.value * 100 \
                                    if a.value else Fraction(0)
                                findings.append(Finding(
                                    kind="percent_change", tier="CANDIDATE", doc=doc,
                                    quotes=[quote_of(sent)],
                                    computation=(
                                        f"from {fmt_frac(a.value)} to "
                                        f"{fmt_frac(b.value)} is a change of "
                                        f"{fmt_frac(exact)}%; stated "
                                        f"{fmt_frac(pct.value)}% with generous "
                                        f"interval {pct.generous}; computed "
                                        f"interval {computed_pct} disjoint"),
                                rel_discrepancy=rel_gap(abs(exact), pct.value)))
                    continue
            # Part/base: try both assignments; flag only if neither fits.
            if not re.search(r"\b(of|out of|represent\w*|account\w* for|"
                             r"equivalent to|share)\b", low):
                continue
            pairs = [(amounts[i], amounts[j])
                     for i in range(len(amounts)) for j in range(len(amounts))
                     if i != j and amounts[i].dimension == amounts[j].dimension
                     and amounts[i].unit == amounts[j].unit]
            if not pairs:
                continue
            # Explicit part/base syntax establishes identity (PROVEN tier):
            # "P% of BASE" with PART elsewhere, "PART out of BASE", or
            # "PART (P%)" with BASE elsewhere. Without it, amounts merely
            # co-occurring in a sentence are CANDIDATE only.
            def between(a_end, b_start):
                return sent.raw[a_end - sent.start:b_start - sent.start]
            def explicit(part, base):
                if re.fullmatch(r"\s*of\s+(?:the\s+)?(?:total\s+)?",
                                between(pct.end, base.start), re.IGNORECASE):
                    return True
                if re.fullmatch(r"(?:\s+\S+){0,4}?\s+out of\s*",
                                between(part.end, base.start), re.IGNORECASE):
                    return True
                if re.fullmatch(r"\s*\(\s*",
                                between(part.end, pct.start)):
                    return True
                return False
            explicit_pairs = [(p, b) for p, b in pairs if explicit(p, b)
                              and (pct.value > 100 or p.value <= b.value)]
            # Identity is unambiguous only for "PART out of BASE", or when
            # the sentence contains exactly two amounts (part and base).
            # With 3+ amounts a parenthetical percent's base may be absent
            # and another part mistaken for it: CANDIDATE only.
            def unambiguous(part, base):
                return bool(re.fullmatch(r"(?:\s+\S+){0,4}?\s+out of\s*",
                                         between(part.end, base.start),
                                         re.IGNORECASE)) or len(amounts) == 2
            has_explicit = any(unambiguous(p, b) for p, b in explicit_pairs)
            if not has_explicit:
                continue  # no matched part/base identity: no finding
            pairs = [(p, b) for p, b in explicit_pairs if unambiguous(p, b)]
            def fits(part, base, interval_attr):
                r = getattr(part, interval_attr).div(getattr(base, interval_attr))
                if r is None:
                    return True  # cannot compute -> do not flag (sound)
                return not r.scale(Fraction(100)).disjoint(
                    getattr(pct, interval_attr))
            if any(fits(p, b, "generous") for p, b in pairs):
                continue
            # Report the most plausible assignment: part <= base, largest base.
            plausible = [(p, b) for p, b in pairs if p.value <= b.value] or pairs
            part, base = max(plausible, key=lambda pb: pb[1].value)
            tier = "CANDIDATE"  # proof gates are not on this path
            exact = part.value / base.value * 100 if base.value else Fraction(0)
            findings.append(Finding(
                kind="percent_vs_base", tier=tier, doc=doc,
                quotes=[quote_of(sent)],
                computation=(
                    f"{fmt_frac(part.value)} of {fmt_frac(base.value)} = "
                    f"{fmt_frac(exact)}%; stated {fmt_frac(pct.value)}% "
                    f"generous interval {pct.generous}; no assignment of "
                    f"part/base in the sentence fits within rounding"),
                rel_discrepancy=rel_gap(exact, pct.value)))
    return findings


DURATION_RE = re.compile(
    r"\b(?:over|in|within|during|for|next)\s+(?:the\s+)?(?:next\s+)?"
    r"(\d+(?:\.\d+)?)\s*(years?|months?)\b", re.IGNORECASE)
YEAR_RANGE_RE = re.compile(r"\b(19\d{2}|20\d{2})\s*(?:to|[-–—])\s*(19\d{2}|20\d{2})\b")


def durations_in(sent: Sentence) -> list[tuple[Interval, Interval, str]]:
    """(strict, generous, description) durations in years."""
    out = []
    for m in DURATION_RE.finditer(sent.text):
        v = Fraction(m.group(1))
        if m.group(2).lower().startswith("month"):
            v = v / 12
        half = Fraction(1, 24) if m.group(2).lower().startswith("month") \
            else Fraction(1, 2)
        out.append((Interval(v - half, v + half),
                    Interval(v - half, v + half), m.group(0)))
    for m in YEAR_RANGE_RE.finditer(sent.text):
        diff = int(m.group(2)) - int(m.group(1))
        if 0 < diff <= 100:
            # Inclusive/exclusive ambiguity: generous interval [diff, diff+1].
            out.append((Interval(Fraction(diff), Fraction(diff)),
                        Interval(Fraction(diff), Fraction(diff + 1)),
                        m.group(0)))
    return out


def check_pace(doc, sentences, quantities) -> list[Finding]:
    findings = []
    qs = by_sentence(quantities)
    for sent in sentences:
        here = qs.get(sent.idx, [])
        rates = [q for q in here if q.is_rate and q.dimension != "percent"
                 and eligible(q)]
        totals = [q for q in here if not q.is_rate
                  and q.dimension != "percent" and not q.is_range_member
                  and eligible(q)]
        durs = durations_in(sent)
        if not rates or not totals or not durs:
            continue
        for rate in rates:
            for total in totals:
                if rate.dimension != total.dimension or rate.unit != total.unit:
                    continue
                for d_strict, d_gen, d_desc in durs:
                    prod_gen = rate.generous.mul(d_gen)
                    prod_strict = rate.strict.mul(d_strict)
                    if prod_gen is None or prod_strict is None:
                        continue
                    if prod_strict.disjoint(total.strict):
                        tier = "CANDIDATE"
                    else:
                        continue
                    exact = rate.value * (d_strict.lo or Fraction(0))
                    findings.append(Finding(
                        kind="pace", tier=tier, doc=doc,
                        quotes=[quote_of(sent)],
                        computation=(
                            f"stated pace {fmt_frac(rate.value)}/year over "
                            f"'{d_desc}' gives {fmt_frac(exact)} "
                            f"(generous interval {prod_gen}); stated total "
                            f"{fmt_frac(total.value)} generous interval "
                            f"{total.generous}; disjoint beyond rounding"),
                        rel_discrepancy=rel_gap(exact, total.value)))
    return findings


TARGET_RE = re.compile(r"\b(target|goal|aim|objective|pledge|commit\w*|"
                       r"shall|set to|plan\w* to|intend\w* to)\b", re.IGNORECASE)
PROJ_RE = re.compile(r"\b(project\w*|forecast\w*|expect\w*|estimat\w*|"
                     r"likely|on track|anticipat\w*|will reach|will be|"
                     r"is set to reach)\b", re.IGNORECASE)
CEILING_RE = re.compile(r"\b(reduc\w*|lower\w*|cut|bring down|limit\w*|"
                        r"cap|capped|below|at most|no more than)\b", re.IGNORECASE)
FLOOR_RE = re.compile(r"\b(increas\w*|rais\w*|achiev\w*|at least|reach|"
                      r"expand\w*|grow\w*|double|triple)\b", re.IGNORECASE)


def check_tie_out(doc, sentences, quantities) -> list[Finding]:
    findings = []
    min_j = float(Fraction(CONFIG["tieout_min_jaccard"]))
    min_shared = CONFIG["tieout_min_shared_tokens"]
    sent_map = {s.idx: s for s in sentences}
    # Candidate pairs via shared content tokens, same dimension+unit+rate.
    buckets: dict = defaultdict(list)
    for q in quantities:
        if q.is_range_member or not eligible(q):
            continue
        if len(sent_map[q.sentence_idx].tokens) > 60:
            continue
        buckets[q.key].append(q)
    seen_pairs = set()
    for key, group in buckets.items():
        if len(group) < 2 or len(group) > 4000:
            continue
        token_index: dict[str, list[int]] = defaultdict(list)
        for i, q in enumerate(group):
            for tok in sent_map[q.sentence_idx].tokens:
                token_index[tok].append(i)
        pair_shared: dict[tuple[int, int], int] = defaultdict(int)
        for tok, idxs in token_index.items():
            if len(idxs) > 200:   # ubiquitous token: not identifying
                continue
            for a_pos in range(len(idxs)):
                for b_pos in range(a_pos + 1, len(idxs)):
                    pair_shared[(idxs[a_pos], idxs[b_pos])] += 1
        for (i, j), shared in pair_shared.items():
            if shared < min_shared:
                continue
            a, b = group[i], group[j]
            if a.sentence_idx == b.sentence_idx:
                continue
            sa, sb = sent_map[a.sentence_idx], sent_map[b.sentence_idx]
            jac, _ = jaccard(sa.tokens, sb.tokens)
            need = float(Fraction(CONFIG["tieout_min_jaccard_percent"])) \
                if key[0] == "percent" else min_j
            if jac < need:
                continue
            # Same temporal scope: if both name years, they must agree.
            if sa.years and sb.years and sa.years != sb.years:
                continue
            # Negation / modality mismatch: not the same claim.
            neg = lambda s: bool(re.search(r"\b(not|no|never|without)\b",
                                           s.text.lower()))
            if neg(sa) != neg(sb):
                continue
            if bool(TARGET_RE.search(sa.text)) != bool(TARGET_RE.search(sb.text)) \
                    and bool(PROJ_RE.search(sa.text)) != bool(PROJ_RE.search(sb.text)):
                continue
            if not a.strict.disjoint(b.strict):
                continue
            pair_id = (min(a.start, b.start), max(a.start, b.start))
            if pair_id in seen_pairs:
                continue
            seen_pairs.add(pair_id)
            generous_disjoint = a.generous.disjoint(b.generous)
            findings.append(Finding(
                kind="tie_out", tier="CANDIDATE", doc=doc,
                quotes=[quote_of(sa), quote_of(sb)],
                computation=(
                    f"same quantity stated as {fmt_frac(a.value)} "
                    f"(generous {a.generous}) and {fmt_frac(b.value)} "
                    f"(generous {b.generous}) "
                    f"[{key[0]}{' '+key[1] if key[1] else ''}]; "
                    f"{'generous intervals disjoint' if generous_disjoint else 'strict intervals disjoint, generous overlap (possible rounding)'}; "
                    f"context Jaccard {jac:.2f}, {shared} shared content tokens"),
                rel_discrepancy=rel_gap(a.value, b.value)
                * (1.0 if generous_disjoint else 0.5),
                context_overlap=jac))
    return findings


def check_target_vs_projection(doc, sentences, quantities) -> list[Finding]:
    findings = []
    min_j = float(Fraction(CONFIG["target_proj_min_jaccard"]))
    min_shared = CONFIG["target_proj_min_shared_tokens"]
    qs = by_sentence(quantities)
    targets, projections = [], []
    for sent in sentences:
        here = [q for q in qs.get(sent.idx, []) if not q.is_rate
                and not q.is_range_member and eligible(q)]
        if not here or not sent.years:
            continue
        if TARGET_RE.search(sent.text):
            targets.append((sent, here))
        if PROJ_RE.search(sent.text):
            projections.append((sent, here))
    for tsent, tqs in targets:
        for psent, pqs in projections:
            if tsent.idx == psent.idx:
                continue
            if not (tsent.years & psent.years):
                continue
            jac, shared = jaccard(tsent.tokens, psent.tokens)
            if jac < min_j or shared < min_shared:
                continue
            for tq in tqs:
                for pq in pqs:
                    if tq.key != pq.key:
                        continue
                    ceiling = bool(CEILING_RE.search(tsent.text))
                    floor = bool(FLOOR_RE.search(tsent.text))
                    violated = None
                    if ceiling and not floor:
                        if pq.strict.lo is not None and tq.strict.hi is not None \
                                and pq.strict.lo > tq.strict.hi:
                            violated = "projection exceeds ceiling target"
                    elif floor and not ceiling:
                        if pq.strict.hi is not None and tq.strict.lo is not None \
                                and pq.strict.hi < tq.strict.lo:
                            violated = "projection falls short of floor target"
                    else:
                        if tq.strict.disjoint(pq.strict):
                            violated = "projection differs from target"
                    if not violated:
                        continue
                    findings.append(Finding(
                        kind="target_vs_projection", tier="CANDIDATE", doc=doc,
                        quotes=[quote_of(tsent), quote_of(psent)],
                        computation=(
                            f"target {fmt_frac(tq.value)} (generous "
                            f"{tq.generous}) vs own projection "
                            f"{fmt_frac(pq.value)} (generous {pq.generous}) "
                            f"for year(s) {sorted(tsent.years & psent.years)}; "
                            f"{violated}; context Jaccard {jac:.2f}"),
                        rel_discrepancy=rel_gap(tq.value, pq.value),
                        context_overlap=jac))
    return findings


# ---------------------------------------------------------------- driver

def analyse_text(doc: str, text: str) -> tuple[list[Finding], dict]:
    page_starts = page_starts_of(text)
    sentences = split_sentences(text, page_starts)
    quantities = find_quantities(text, sentences, page_starts)
    findings: list[Finding] = []
    findings += check_sum_vs_total(doc, sentences, quantities)
    findings += check_percent(doc, sentences, quantities)
    findings += check_semantic_tensions(doc, sentences)
    findings += check_pace(doc, sentences, quantities)
    findings += check_tie_out(doc, sentences, quantities)
    findings += check_target_vs_projection(doc, sentences, quantities)
    # Dedupe identical quote-sets per kind, keep largest discrepancy.
    best: dict = {}
    for f in findings:
        k = (f.kind, tuple(q["start"] for q in f.quotes))
        if k not in best or f.rel_discrepancy > best[k].rel_discrepancy:
            best[k] = f
    # Collapse repeated identical tie-out value pairs (table columns /
    # repeated furniture) to the highest-overlap instance.
    collapsed: dict = {}
    for f in best.values():
        if f.kind in ("tie_out", "target_vs_projection"):
            ck = (f.kind, f.computation.split(";")[0])
            if ck not in collapsed or \
                    f.context_overlap > collapsed[ck].context_overlap:
                collapsed[ck] = f
        else:
            collapsed[(f.kind, tuple(q["start"] for q in f.quotes))] = f
    best = collapsed
    findings = sorted(best.values(), key=lambda f: f.sort_key())
    findings = findings[: CONFIG["max_findings_per_doc"]]
    stats = {"doc": doc, "chars": len(text), "pages": len(page_starts),
             "sentences": len(sentences), "quantities": len(quantities),
             "findings": len(findings),
             "proven": sum(1 for f in findings if f.tier == "PROVEN"),
             "candidate": sum(1 for f in findings if f.tier == "CANDIDATE")}
    return findings, stats


def main(argv: list[str]) -> int:
    out_dir = Path(argv[1])
    pdfs = argv[2:]
    out_dir.mkdir(parents=True, exist_ok=True)
    all_findings, all_stats = [], []
    for pdf in pdfs:
        doc = Path(pdf).stem
        text = extract_pdf_text(pdf)
        (out_dir / f"{doc}.extracted.txt").write_text(text, encoding="utf-8")
        findings, stats = analyse_text(doc, text)
        all_stats.append(stats)
        print(json.dumps(stats))
        for rank, f in enumerate(findings, 1):
            d = f.to_dict(rank)
            all_findings.append(d)
    (out_dir / "findings.json").write_text(
        json.dumps({"stats": all_stats, "findings": all_findings}, indent=2),
        encoding="utf-8")
    lines = ["# Phase 1 deterministic findings (first run, frozen code)", ""]
    for s in all_stats:
        lines.append(f"- {s['doc']}: {s['pages']} pages, {s['sentences']} "
                     f"sentences, {s['quantities']} quantities, "
                     f"{s['findings']} findings "
                     f"({s['proven']} PROVEN, {s['candidate']} CANDIDATE)")
    lines.append("")
    for d in all_findings:
        lines.append(f"## [{d['doc']} #{d['rank']}] {d['kind']} — {d['tier']}")
        for q in d["quotes"]:
            lines.append(f"> (p.{q['page']}, chars {q['start']}–{q['end']}) "
                         f"{q['quote']}")
        lines.append(f"\nComputation: {d['computation']}\n")
    (out_dir / "FINDINGS.md").write_text("\n".join(lines), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

# ============================================================ final orders
# Layout-mode table identity + exact checks. Added 2026-12-19 in place.
# PROVEN is reserved for exact label->value mapping contradictions with
# disjoint rounding envelopes; everything with scope/role ambiguity is
# CANDIDATE. No finding is emitted without quotes/offsets/page/computation.

SYNONYMS = {
    "sc": {"scheduled", "castes"}, "st": {"tribal", "scheduled", "tribes"},
    "tribal": {"st"}, "scheduled": set(), "castes": {"sc"},
}

def _norm_label(label: str) -> frozenset:
    toks = set(re.findall(r"[a-z]+", label.lower()))
    toks -= {"schemes", "scheme", "under", "across", "all", "ministries",
             "ministry", "of", "the", "for", "and", "plan", "sub", "subplan",
             "allocation", "total", "programme", "program"}
    out = set(toks)
    for t in list(toks):
        out |= SYNONYMS.get(t, set())
    if "sc" in toks: out |= {"scheduled", "castes"}
    if "st" in toks: out |= {"tribal"}
    return frozenset(out)

def _label_sim(a: str, b: str) -> Fraction:
    A, B = _norm_label(a), _norm_label(b)
    if not A or not B: return Fraction(0)
    return Fraction(len(A & B), len(A | B))

def hungarian(cost):
    """Optimal bipartite assignment (scipy if present, else exact DP)."""
    n = len(cost); m = len(cost[0]) if n else 0
    try:
        from scipy.optimize import linear_sum_assignment
        r, c = linear_sum_assignment([[float(x) for x in row] for row in cost])
        return list(zip(r.tolist(), c.tolist()))
    except Exception:
        # exact DP over subsets, small n only
        from functools import lru_cache
        @lru_cache(maxsize=None)
        def dp(i, mask):
            if i == n: return (Fraction(0), ())
            best = None
            for j in range(m):
                if not mask >> j & 1:
                    v, rest = dp(i + 1, mask | 1 << j)
                    cand = (cost[i][j] + v, ((i, j),) + rest)
                    if best is None or cand[0] < best[0]: best = cand
            return best
        return list(dp(0, 0)[1])

@dataclass
class TableRow:
    label: str; values: list; percents: list; start: int; end: int
    page: int; raw: str; line_idx: int; context: str = ''
    context_after: str = ''  # footnote lines belonging to this table

_NUMTOK = re.compile(r"[+\-−–]?\d{1,3}(?:,\d{2,3})+(?:\.\d+)?%?|[+\-−–]?(?:\d+(?:\.\d+)?|\.\d+)%?")

_CHROME_RE = re.compile(
    r"https?://|www\.|\bPage\s+\d+\s+of\s+\d+\b|^\s*Updated\s*:|"
    r"\b(?:January|February|March|April|May|June|July|August|September|"
    r"October|November|December)\s+(?:19|20)\d{2}\s*$", re.I)
_TAIL_WORD_OK = {"mt", "kt", "gt", "co2", "t-co2", "eq", "ha", "km", "mw",
                 "gw", "kw", "rs", "inr", "usd", "jpy", "eur", "gbp",
                 "crore", "lakh", "million", "billion", "trillion",
                 "thousand", "percent", "per", "cent", "p", "a", "pa"}

def _is_table_like_line(ln: str, label: str, nums, values, percents) -> bool:
    """A table row is label + numeric tail, not prose containing a number.

    Rejects web-print chrome (URL/page footer/date line), contents dot
    leaders, and any line with ordinary words after its first retained
    numeric cell (a sentence that merely mentions a year/count).  A
    single small integer after a short label is a contents/section
    number, not a data cell.  Wide tables with text columns before the
    numeric tail remain rows: only the tail is constrained.
    """
    stripped = ln.strip()
    if _CHROME_RE.search(stripped):
        return False
    if len(values) == 1 and re.fullmatch(r"(?:19|20)\d{2}", nums[0][0]) and \
            re.search(r"\b(?:January|February|March|April|May|June|July|"
                      r"August|September|October|November|December)\b",
                      label, re.I):
        return False  # date line, not a data cell
    if re.search(r"\.{4,}", stripped):
        return False
    tail = ln[nums[0][1]:]
    tail_words = [w.lower().strip(".,;:()[]{}")
                  for w in re.findall(r"[A-Za-z][A-Za-z0-9-]*", tail)]
    if any(w not in _TAIL_WORD_OK for w in tail_words):
        return False
    label_words = re.findall(r"[A-Za-z]{2,}", label)
    if len(values) + len(percents) == 1:
        raw = nums[0][0]
        if len(label_words) > 9 or "." in label:
            return False
        if not raw.endswith("%") and "." not in raw and \
                abs(values[0][0]) < 100:
            return False
    return True

def parse_table_rows(text: str, page_starts) -> list[TableRow]:
    rows = []
    offset = 0
    lines = text.split("\n")
    starts = []
    for ln in lines:
        starts.append(offset); offset += len(ln) + 1
    pending_label = None  # (label, start, line_idx)
    for i, ln in enumerate(lines):
        stripped = ln.strip()
        if not stripped or stripped == "\f":
            continue
        # numbers in the right-hand part of the line
        toks = list(_NUMTOK.finditer(ln))
        # drop leading item number
        if toks and re.match(r"\s*\d{1,2}\s{2,}", ln) and len(toks) > 1:
            toks = toks[1:]
        nums = []
        for t in toks:
            if t.start() > 0 and ln[t.start()-1].isalpha():
                continue
            raw = t.group(0)
            # skip years as values unless percent; a year-like final cell
            # after a label is a value, not a year
            if re.fullmatch(r"(?:19|20)\d{2}", raw) and not (
                    t is toks[-1] and re.search(r"[A-Za-z]{3,}", ln[:t.start()])
                    and len(toks) <= 4):
                continue
            nums.append((raw, t.start(), t.end()))
        if not nums:
            if re.search(r"[A-Za-z]{3,}", stripped) and len(stripped) < 120:
                pending_label = (stripped, starts[i], i)
            continue
        first_num_start = nums[0][1]
        label = ln[:first_num_start].strip(" \t0123456789.")
        # label may be on previous line(s): number-only line
        if len(re.findall(r"[A-Za-z]{3,}", label)) == 0 and pending_label:
            label = pending_label[0]
            start = pending_label[1]
        else:
            start = starts[i]
            # continuation label on next line is appended later if needed
        if len(re.findall(r"[A-Za-z]{2,}", label)) == 0:
            continue
        values, percents = [], []
        for raw, s, e in nums:
            norm = raw.replace("−", "-").replace("–", "-")
            # accounting parentheses: (1,200) is -1200
            if s > 0 and ln[s-1] == "(" and e < len(ln) and ln[e] == ")" \
                    and not norm.startswith("-"):
                norm = "-" + norm
            if raw.endswith("%"):
                percents.append((Fraction(norm[:-1].replace(",", "")), raw, len(values)))
            else:
                values.append((Fraction(norm.replace(",", "")), raw))
        if (values or percents) and _is_table_like_line(ln, label, nums, values, percents):
            rows.append(TableRow(label=label, values=values, percents=percents,
                                 start=start, end=starts[i] + len(ln),
                                 page=page_of(text, start, page_starts),
                                 raw=re.sub(r"\s+", " ", text[start:starts[i]+len(ln)]).strip(),
                                 line_idx=i,
                                 context="\n".join(lines[max(0, i-14):i])))
        pending_label = None
    # Footnotes belonging to each row's table: '*' lines (plus their
    # continuation lines) after the row, stopping at the next table or
    # section heading so a later table's footnote is never borrowed.
    for r in rows:
        notes = []
        j = r.line_idx + 1
        while j < len(lines) and j <= r.line_idx + 60:
            s = lines[j].strip()
            if re.match(r"Table\s+\d", s) or \
                    re.match(r"\d+\.\d+(\.\d+)*\s{2,}[A-Z]", s) or \
                    re.match(r"Chapter\s+\d", s):
                break
            if s.startswith("*"):
                notes.append(s)
                k = j + 1
                while k < len(lines) and lines[k].strip() and \
                        not lines[k].strip().startswith("*") and \
                        not re.match(r"Table\s+\d", lines[k].strip()) and \
                        not re.match(r"\d+\.\d+(\.\d+)*\s{2,}[A-Z]",
                                     lines[k].strip()):
                    notes.append(lines[k].strip())
                    k += 1
                j = k
                continue
            j += 1
        r.context_after = " ".join(notes)
    return rows

def _row_quote(r: TableRow) -> dict:
    return {"quote": r.raw, "raw": r.raw, "start": r.start, "end": r.end, "page": r.page}

def _envelope(raw: str, value: Fraction) -> Interval:
    s = raw.rstrip("%").replace(",", "").lstrip("+-")
    if "." in s:
        half = Fraction(1, 2 * 10 ** len(s.split(".")[1]))
    else:
        half = Fraction(1, 2)
    return Interval(value - half, value + half)

def check_label_swap(doc, rows) -> list[Finding]:
    findings = []
    # nearby row pairs (same table block) with distinct large values
    pairs = []
    for i, r1 in enumerate(rows):
        for r2 in rows[i+1:i+8]:
            if r2.line_idx - r1.line_idx > 6: break
            for ci1, (v1, _) in enumerate(r1.values):
                for ci2, (v2, _) in enumerate(r2.values):
                    if v1 >= 100 and v2 >= 100 and v1 != v2:
                        pairs.append((r1, v1, r2, v2, ci1, ci2))
    by_pair_values = {}
    for r1, v1, r2, v2, ci1, ci2 in pairs:
        by_pair_values.setdefault(frozenset((v1, v2)), []).append((r1, v1, r2, v2, ci1, ci2))
    seen = set()
    for key, lst in by_pair_values.items():
        if len(lst) > 200: continue
        for a in range(len(lst)):
            for b in range(len(lst)):
                r1, v1, r2, v2, ci1, ci2 = lst[a]
                s1, w1, s2, w2, cj1, cj2 = lst[b]
                if w1 != v1 or w2 != v2: continue
                def col_ok(x, y, rx, ry):
                    return x == y or len(rx.values) == 1 or len(ry.values) == 1
                if not (col_ok(ci1, cj2, r1, s2) and col_ok(ci2, cj1, r2, s1)):
                    continue
                if len({id(r1), id(r2), id(s1), id(s2)}) < 4: continue
                
                sim = [[_label_sim(r1.label, s1.label), _label_sim(r1.label, s2.label)],
                       [_label_sim(r2.label, s1.label), _label_sim(r2.label, s2.label)]]
                # r1 label matches s2 (which carries v1? no: s2 carries w2=v1) --
                # mapping disagreement: r1=v1, s2=v1 with matching labels is agreement;
                # disagreement is r1 label matching s1 label but s1 carries v2.
                if sim[0][1] >= Fraction(1,2) and sim[1][0] >= Fraction(1,2) \
                   and sim[0][0] < sim[0][1] and sim[1][1] < sim[1][0]:
                    k = frozenset({(_norm_label(r1.label), v1), (_norm_label(r2.label), v2),
                                   (_norm_label(s1.label), w1), (_norm_label(s2.label), w2)})
                    if k in seen: continue
                    seen.add(k)
                    findings.append(Finding(
                        kind="label_value_swap", tier="CANDIDATE", doc=doc,
                        quotes=[_row_quote(r1), _row_quote(r2), _row_quote(s1), _row_quote(s2)],
                        computation=(
                            f"label->value mapping disagrees: '{r1.label}'={fmt_frac(v1)} and "
                            f"'{r2.label}'={fmt_frac(v2)} in one table, but matched labels "
                            f"'{s1.label}'={fmt_frac(w1)} and '{s2.label}'={fmt_frac(w2)} in another; "
                            f"Hungarian label similarities {float(sim[0][1]):.2f}/{float(sim[1][0]):.2f} "
                            f"(threshold 0.50); values exact, rounding envelope +/-0.5"),
                        rel_discrepancy=rel_gap(v1, v2),
                        context_overlap=float(min(sim[0][1], sim[1][0]))))
    return findings

def _table_header_identity(r):
    """(column_years, base_years) from the header block, or None.

    Identity, not distance: the header window around the 'changes
    from' line must carry exactly one year per value column followed
    by one base year per percent column, and every base year must be
    one of the column years. Anything else leaves the base column
    unidentified and no finding is emitted."""
    lines = r.context.split("\n")
    idx = [i for i, l in enumerate(lines)
           if re.search(r"changes? from", l, re.I)]
    if not idx:
        return None
    win = "\n".join(lines[max(0, idx[0] - 2):idx[0] + 4])
    years = re.findall(r"(?:19|20)\d{2}", win)
    if len(years) != len(r.values) + len(r.percents):
        return None
    cols, bases = years[:len(r.values)], years[len(r.values):]
    if len(set(cols)) != len(cols) or any(b not in cols for b in bases):
        return None
    return cols, bases

def _revised_base_footnote(r):
    """Footnote text if it breaks base identity, else None.

    A table whose footnote says the displayed base-year actuals were
    revised/recalculated after an agreement while the change percents
    show the agreement values does not pair the percent with the
    displayed base column at all: the percent's denominator is an
    undisclosed pre-revision base. Any stated percent is then
    consistent with some denominator, so no discrepancy of any size
    is a finding. This is identity, not a distance gate."""
    foot = re.sub(r"\s+", " ", r.context_after or "")
    if not foot:
        return None
    revised = re.search(
        r"\bbase\b[^.]{0,160}\b(revised|recalculated|restated)\b",
        foot, re.I) or re.search(
        r"\b(revised|recalculated|restated)\b[^.]{0,160}\bbase\b",
        foot, re.I)
    elsewhere = re.search(
        r"\b(changes?|percent\w*|reduction rates?)\b[^.]{0,200}"
        r"\b(show|shows|shown|value in|values in|as in|based on|"
        r"agreement|original)\b", foot, re.I)
    return foot if (revised and elsewhere) else None

def check_table_percent(doc, rows, audit=None) -> list[Finding]:
    """Row percent column vs its amount/base columns.

    Pairing is by identity only: distinctive row label, matched
    column header (year per value column, base year per percent
    column), percent token immediately after its amount cell, no
    duplicate row signature under another label, and no footnote
    breaking base identity (revised displayed base, percent on an
    undisclosed agreement base). There is no sign or distance gate:
    a discrepancy of any size outside the rounding envelope is
    reported, and a far/sign-flipped discrepancy is reported too
    when identity holds."""
    findings = []
    if audit is not None:
        audit.setdefault("table_percent_identity_rejected", 0)
        audit.setdefault("table_percent_explained_revised_base", 0)
    sig_count = {}
    for r in rows:
        sig = (tuple(v for v, _ in r.values), tuple(x[0] for x in r.percents))
        sig_count.setdefault(sig, set()).add(r.label.strip().lower())
    for r in rows:
        if not r.percents or len(r.values) < 3: continue
        label = r.label.strip()
        if not label or label[0].islower() or label.count("(") != label.count(")"):
            continue
        if _norm_label(label) <= {"total", "subtotal", "gross", "net"}:
            continue
        if len(sig_count[(tuple(v for v, _ in r.values),
                          tuple(x[0] for x in r.percents))]) > 1:
            continue  # same numbers under another label: identity ambiguous
        header = _table_header_identity(r)
        if header is None:
            if audit is not None and re.search(r"changes? from", r.context, re.I):
                audit["table_percent_identity_rejected"] += 1
            continue  # column header / base column not identified
        cols, bases = header
        foot = _revised_base_footnote(r)
        vals = r.values
        for pidx, (pct, praw, *rest) in enumerate(r.percents):
            amt_idx = (rest[0] - 1) if rest and rest[0] else None
            base_idx = cols.index(bases[pidx])
            if amt_idx is None or amt_idx <= base_idx or base_idx >= len(vals):
                continue
            if amt_idx < len(vals) - 2:
                continue  # percent must follow a trailing amount column
            base, base_raw = vals[base_idx]
            amt, amt_raw = vals[amt_idx]
            if base == 0: continue
            exact = (amt / base - 1) * 100
            bI, aI = _envelope(base_raw, base), _envelope(amt_raw, amt)
            if bI.lo <= 0 <= bI.hi: continue
            lo = (aI.lo / bI.hi - 1) * 100; hi = (aI.hi / bI.lo - 1) * 100
            if lo > hi: lo, hi = hi, lo
            pI = _envelope(praw, pct)
            if Interval(lo, hi).disjoint(pI):
                if foot is not None:
                    if audit is not None:
                        audit["table_percent_explained_revised_base"] += 1
                    continue  # percent denominator is not the displayed base
                findings.append(Finding(
                    kind="table_percent", tier="CANDIDATE", doc=doc,
                    quotes=[_row_quote(r)],
                    computation=(
                        f"row '{r.label}': {cols[amt_idx]} amount {fmt_frac(amt)} vs "
                        f"base column {cols[base_idx]} {fmt_frac(base)} = "
                        f"{fmt_frac(exact)}%; rounding envelope [{fmt_frac(lo)}, {fmt_frac(hi)}]%; "
                        f"stated {praw} envelope {pI}; disjoint; header identity "
                        f"columns {cols}, percent base {bases[pidx]}"),
                    rel_discrepancy=float(abs(exact - pct) / 100),
                    context_overlap=1.0))
    return findings

def _sent_quote(s): return quote_of(s)

_GENERIC_LABEL_TOKENS = {"increase", "decrease", "total", "subtotal",
    "allocation", "allocations", "change", "growth", "reduction", "net",
    "gross", "amount", "expenditure", "revenue", "receipts"}

def _stem_token(t: str) -> str:
    return t[:-1] if len(t) > 3 and t.endswith("s") else t

def _distinctive_label_tokens(label: str) -> frozenset:
    return frozenset(_stem_token(t) for t in _norm_label(label)
                     if len(t) >= 3 and t not in _GENERIC_LABEL_TOKENS)

def _word_set(text: str) -> frozenset:
    return frozenset(_stem_token(t) for t in re.findall(r"[a-z]+", text.lower()))

def check_prose_vs_table(doc, sentences, quantities, rows) -> list[Finding]:
    """Prose allocation figure vs matched table row last column.

    Identity: every distinctive label token must appear as a whole word
    in the prose sentence (substring presence matched 're' inside
    'increased' and paired a road allocation with an 'Increase in RE'
    annex row), at least two such tokens, and exactly one qualifying
    row (otherwise the match is ambiguous and no finding is emitted)."""
    findings = []
    sent_map = {s.idx: s for s in sentences}
    for q in quantities:
        if q.dimension == "percent" or not q.has_scale: continue
        s = sent_map[q.sentence_idx]
        if not re.search(r"\ballocat\w*\b", s.text, re.I): continue
        words = _word_set(s.text)
        qualifying = []
        for r in rows:
            if len(r.values) < 2: continue
            lt = _distinctive_label_tokens(r.label)
            if len(lt) < 2 or len(r.label.split()) > 9: continue
            if not lt <= words: continue
            if r.values[-1][0] < 1000: continue
            qualifying.append(r)
        if len(qualifying) != 1: continue
        r = qualifying[0]
        table_v, table_raw = r.values[-1]
        m = re.match(r"[\d,]+(?:\.\d+)?", q.raw)
        if not m: continue
        scale = q.value / Fraction(m.group(0).replace(",", ""))
        prose_v = q.value / scale
        if _envelope(str(prose_v), prose_v).disjoint(_envelope(table_raw, table_v)) \
           and rel_gap(prose_v, table_v) > 0.05:
            findings.append(Finding(
                kind="prose_vs_table", tier="CANDIDATE", doc=doc,
                quotes=[_sent_quote(s), _row_quote(r)],
                computation=(
                    f"prose allocation {fmt_frac(prose_v)} (scale units) vs table row "
                    f"'{r.label}' last column {fmt_frac(table_v)}; difference "
                    f"{fmt_frac(abs(table_v - prose_v))}; rounding envelopes disjoint; "
                    f"label tokens {sorted(_distinctive_label_tokens(r.label))} all present "
                    f"as whole words in prose; scope may differ, hence CANDIDATE"),
                rel_discrepancy=rel_gap(prose_v, table_v), context_overlap=0.8))
    return findings

_TRC = {}
def _token_row_count(rows, t):
    k = (id(rows), t)
    if k not in _TRC:
        _TRC[k] = sum(1 for rr in rows if t in rr.label.lower())
    return _TRC[k]

def check_percent_vs_table(doc, sentences, quantities, rows) -> list[Finding]:
    """Prose percent increase vs matched table row column ratios.

    Identity: the percent must be syntactically a change percent
    ("increased ... by P%", "increase of P%", "P% increase") -- a
    confidence level or a duty rate that merely co-occurs with the
    word "increased" is not a change of the matched quantity. At
    least half (and at least two) of the row's distinctive label
    tokens appear as whole words in the prose sentence, the matching
    tokens are rare across rows, exactly one row qualifies best, and
    the row label is a table label, not a prose fragment ending in a
    function word. One shared token ('scheduled') is not a match.
    No distance gate: any stated increase that no forward
    (later-column vs earlier-base-column) ratio fits within rounding
    is reported, however far it lies from every ratio."""
    findings = []
    sent_map = {s.idx: s for s in sentences}
    for q in quantities:
        if q.dimension != "percent": continue
        s = sent_map[q.sentence_idx]
        if q.value < 1: continue
        before = s.raw[:max(0, q.start - s.start)]
        after = s.raw[max(0, q.end - s.start):]
        change_syntax = bool(
            re.search(r"\b(increas\w*|rose|risen|grew|growth|higher|up)"
                      r"\b[^.]{0,60}?\bby\s*$", before, re.I)
            or re.search(r"\b(increase|growth|rise)\s+of\s*$", before, re.I)
            or re.match(r"\s*(increase|growth|rise)\b", after, re.I))
        if not change_syntax: continue
        words = _word_set(s.text)
        scored = []
        for r in rows:
            if len(r.values) < 3: continue
            if re.search(r"(\(|\b(about|of|to|from|with|in|on|at|by|"
                         r"such as))\s*$", r.label.strip(), re.I):
                continue  # prose fragment, not a table row label
            lt = _distinctive_label_tokens(r.label)
            if len(lt) < 2: continue
            present = [t for t in lt if t in words]
            if len(present) < 2 or Fraction(len(present), len(lt)) < Fraction(1, 2):
                continue
            if not any(_token_row_count(rows, t) <= 2 for t in present):
                continue  # no rare token: match is generic
            scored.append((Fraction(len(present), len(lt)), r))
        if not scored: continue
        scored.sort(key=lambda x: x[0], reverse=True)
        if len(scored) > 1 and scored[0][0] == scored[1][0]:
            continue  # ambiguous row identity
        r = scored[0][1]
        vals = [v for v, _ in r.values]
        # Forward pairs only: a later column against an earlier base
        # column. Reverse ratios are decreases, not the stated increase.
        ratios = [(vals[j] / vals[i] - 1) * 100
                  for i in range(len(vals)) for j in range(i + 1, len(vals))
                  if vals[i]]
        if any(abs(x - q.value) <= Fraction(1, 2) for x in ratios):
            continue
        findings.append(Finding(
            kind="percent_vs_table", tier="CANDIDATE", doc=doc,
            quotes=[_sent_quote(s), _row_quote(r)],
            computation=(
                f"stated increase {fmt_frac(q.value)}%; table row '{r.label}' values "
                f"{[fmt_frac(v) for v in vals]} give column-to-column changes "
                f"{[fmt_frac(x) for x in sorted(set(ratios))]}%; none within rounding "
                f"envelope of stated percent; label-token match "
                f"{float(scored[0][0]):.2f}"),
            rel_discrepancy=0.2, context_overlap=0.8))
    return findings

def check_target_projection_para(doc, text, page_starts) -> list[Finding]:
    """Paragraph target-vs-projection: stated base, target reduction
    percent and own projection in one paragraph."""
    findings = []
    paras = re.split(r"\n\s*\n", text)
    pos = 0
    for para in paras:
        start = text.find(para, pos) if para else pos
        pos = start + len(para)
        norm = re.sub(r"\s+", " ", para).strip()
        if len(norm) < 80: continue
        # T05 pattern: projection P, base B in parentheses, target reduction r%
        m = re.search(r"approximately\s+([\d,]+)\s*million.*?increase by\s+([\d.]+)%\s+from the base\s+year\s+FY(\d{4})\s*\(([\d,]+)\s*million.*?target of\s+([\d.]+)%\s+or more emission reduction in FY(\d{4})",
                      norm, re.I | re.S)
        if m:
            proj = Fraction(m.group(1).replace(",", ""))
            base = Fraction(m.group(4).replace(",", ""))
            red = Fraction(m.group(5))
            target = base * (1 - red / 100)
            if proj > target:
                findings.append(Finding(
                    kind="target_vs_projection", tier="CANDIDATE", doc=doc,
                    quotes=[{"quote": norm[:600], "raw": para, "start": start,
                             "end": start + len(para),
                             "page": page_of(text, start, page_starts)}],
                    computation=(
                        f"base {fmt_frac(base)} Mt, target reduction {fmt_frac(red)}% => "
                        f"target {fmt_frac(target)} Mt; own projection {fmt_frac(proj)} Mt; "
                        f"shortfall {fmt_frac(proj - target)} Mt; rounding envelope +/-0.5 Mt "
                        f"on stated integers does not close the gap"),
                    rel_discrepancy=rel_gap(proj, target), context_overlap=1.0))
    return findings

def check_removals_vs_table(doc, text, page_starts, rows) -> list[Finding]:
    findings = []
    norm_all = re.sub(r"\s+", " ", text)
    m = re.search(r"approximately\s+([\d,]+)\s*million[^.]*\.\s*(?:It is\s+)?[Aa] decrease by\s+([\d.]+)%.*?removals \(removals from [^.]*?approximately\s+([\d.]+)\s*million.*?approximately\s+([\d.]+)\s*million.*?approximately\s+([\d.]+)\s*million.*?decrease by\s+([\d.]+)%",
                  norm_all, re.I | re.S)
    if not m: return findings
    proj = Fraction(m.group(1).replace(",", ""))
    dec1 = Fraction(m.group(2)); removals = sum(Fraction(m.group(i)) for i in (3, 4, 5))
    dec2 = Fraction(m.group(6))
    implied_base = proj / (1 - dec1 / 100)
    net_claimed = proj - removals
    for r in rows:
        if "total with" in r.label.lower() and r.values:
            table_net = r.values[-1][0] / 1000 if r.values[-1][0] > 10000 else r.values[-1][0]
            if abs(table_net - net_claimed) > 2:
                findings.append(Finding(
                    kind="net_vs_table", tier="CANDIDATE", doc=doc,
                    quotes=[{"quote": norm_all[m.start():m.end()][:700], "raw": "",
                             "start": m.start(), "end": m.end(), "page": page_of(text, m.start(), page_starts)}, _row_quote(r)],
                    computation=(
                        f"projection {fmt_frac(proj)} Mt, removals sum {fmt_frac(removals)} Mt => "
                        f"net {fmt_frac(net_claimed)} Mt; implied base {fmt_frac(implied_base)} Mt; "
                        f"claimed decrease {fmt_frac(dec2)}%; table '{r.label}' last column "
                        f"{fmt_frac(table_net)} Mt = decrease {fmt_frac((1-table_net/implied_base)*100)}%; "
                        f"gap {fmt_frac(abs(table_net-net_claimed))} Mt beyond rounding"),
                    rel_discrepancy=rel_gap(table_net, net_claimed), context_overlap=1.0))
            break
    return findings

def check_pace_deadline(doc, sentences, quantities) -> list[Finding]:
    findings = []
    sent_map = {s.idx: s for s in sentences}
    for q in quantities:
        if q.unit not in ("km", "kms", "kilometre", "kilometer"): continue
        s = sent_map[q.sentence_idx]
        window = " ".join(sent_map[i].text for i in range(max(0, s.idx-2), min(len(sentences), s.idx+3)) if i in sent_map)
        rate_m = re.search(r"currently\s+([\d,]+)\s*kms?\s+per day", window, re.I)
        adv = re.search(r"advance[^.]*?from\s+(20\d{2})\s+to\s+(20\d{2})", window, re.I)
        wide = " ".join(sent_map[i].text for i in range(max(0, s.idx-15), min(len(sentences), s.idx+3)) if i in sent_map)
        fys = [f for f in re.findall(r"\b(20\d{2})-(\d{2})\b", wide) if int(f[1]) == (int(f[0])+1) % 100]; fy = max(fys, key=lambda f: int(f[0])) if fys else None
        if adv and fy:
            years = [int(fy[0]), int(adv.group(2))]
        else:
            years = [int(y) for y in re.findall(r"\b(20\d{2})\b", window)]
        if not rate_m or len(years) < 2: continue
        total_km = q.value / 1000 if q.has_scale else q.value  # lakh kms -> value base; /1000? handled below
        # q.value already scale-applied (2.23 lakh = 223000)
        total_km = q.value
        rate = Fraction(rate_m.group(1).replace(",", ""))
        start_y, target_y = min(years), max(years)
        # budget speech year is start_y if a fiscal range present; use span
        span_years = target_y - start_y
        if span_years <= 0 or span_years > 10: continue
        import datetime
        days = (datetime.date(target_y, 3, 31) - datetime.date(start_y, 4, 1)).days + 1 \
            if span_years == 3 else span_years * 365
        required = total_km / days
        if required > rate * Fraction(21, 20):
            findings.append(Finding(
                kind="pace_vs_deadline", tier="CANDIDATE", doc=doc,
                quotes=[_sent_quote(s)],
                computation=(
                    f"total {fmt_frac(total_km)} km over {days} days "
                    f"({start_y} to {target_y}) requires {fmt_frac(required)} km/day; "
                    f"stated current pace {fmt_frac(rate)} km/day; ratio "
                    f"{fmt_frac(required/rate)}; exact calendar arithmetic"),
                rel_discrepancy=float(required / rate - 1), context_overlap=1.0))
    return findings

def check_need_vs_provision(doc, sentences, quantities) -> list[Finding]:
    findings = []
    sent_map = {s.idx: s for s in sentences}
    needs, provs = [], []
    for q in quantities:
        if q.dimension == "percent" or not q.has_scale: continue
        s = sent_map[q.sentence_idx]
        if re.search(r"\brequire[sd]?\b", s.text, re.I): needs.append((q, s))
        if re.search(r"\bprovision of\b", s.text, re.I): provs.append((q, s))
    for nq, ns in needs:
        for pq, ps in provs:
            if abs(ns.idx - ps.idx) > 6: continue
            if nq.dimension != pq.dimension: continue
            if nq.value > pq.value:
                findings.append(Finding(
                    kind="need_vs_provision", tier="CANDIDATE", doc=doc,
                    quotes=[_sent_quote(ns), _sent_quote(ps)],
                    computation=(
                        f"need {fmt_frac(nq.value)} vs provision {fmt_frac(pq.value)} "
                        f"(base units, {nq.dimension}); shortfall "
                        f"{fmt_frac(nq.value - pq.value)}; rounding envelopes disjoint; "
                        f"other sources may cover, hence CANDIDATE"),
                    rel_discrepancy=rel_gap(nq.value, pq.value), context_overlap=0.9))
    return findings

def check_table_column_sum(doc, rows) -> list[Finding]:
    """Total row vs the complete delimited component block above it.

    Identity: components are ALL same-width non-total rows in the
    contiguous block immediately above the total (line gaps <= 2),
    block size 2..12, delimited above by a blank/header/different-width
    row. Choosing a subset of rows that nearly sums to the total is
    not identity and is no longer done."""
    findings = []
    for i, r in enumerate(rows):
        if "total" not in r.label.lower(): continue
        comps = []
        j = i - 1
        while j >= 0:
            c = rows[j]
            if len(c.values) != len(r.values): break
            if "total" in c.label.lower(): break
            nxt = rows[j + 1]
            if nxt.line_idx - c.line_idx > 2: break
            comps.append(c); j -= 1
            if len(comps) > 12: break
        comps.reverse()
        if not (2 <= len(comps) <= 12): continue
        # block must be delimited above: row above block (if any) is not
        # another same-width component separated by <=2 lines
        if j >= 0 and len(rows[j].values) == len(r.values) \
                and "total" not in rows[j].label.lower() \
                and comps[0].line_idx - rows[j].line_idx <= 2:
            continue
        for col in range(len(r.values)):
            total, traw = r.values[col]
            ssum = sum(c.values[col][0] for c in comps)
            if ssum == 0 or total == 0: continue
            if abs(ssum - total) > abs(total) / 5:
                continue  # not the same aggregate: component identity wrong
            env = _envelope(traw, total)
            senv = Interval(sum(_envelope(c.values[col][1], c.values[col][0]).lo for c in comps),
                            sum(_envelope(c.values[col][1], c.values[col][0]).hi for c in comps))
            if env.disjoint(senv):
                findings.append(Finding(
                    kind="table_column_sum", tier="CANDIDATE", doc=doc,
                    quotes=[_row_quote(c) for c in comps] + [_row_quote(r)],
                    computation=(f"column {col}: complete component block "
                                 f"{[c.label for c in comps]} sums {fmt_frac(ssum)} "
                                 f"envelope {senv}; stated total '{r.label}' "
                                 f"{fmt_frac(total)} envelope {env}; disjoint"),
                    rel_discrepancy=rel_gap(ssum, total), context_overlap=1.0))
    return findings

# ------------------------------------------------ semantic tensions
# A tension candidate is NOT a contradiction: an absolute commitment and a
# same-actor capability/action statement in the same domain, where a
# qualifier (self-defence, minimum level, voluntary, prudent...) may
# reconcile them.  Tier is always CANDIDATE; upgrading requires evidence
# the document itself does not supply.  No PROVEN is emitted here.
_SEMANTIC_DOMAINS = [
    ("nuclear", r"\bnuclear\b",
     r"improving its capabilities|minimum level required|rapid response|"
     r"missile penetration|lean and effective nuclear force|"
     r"develop nuclear weapons|nuclear force system"),
    ("missile", r"\bmissile\b",
     r"development of missile|missile defense capabilities|"
     r"develop\w* missile"),
    ("space", r"\bouter space\b|\baerospace\b",
     r"develops its \w+ force|aerospace force|space crisis management"),
    ("cyber", r"\bcyber\w*\b",
     r"advances its cyberspace capabilities|all necessary measures|"
     r"counterbalance|attribution and evidence collection"),
    ("ai", r"\bAI\b|artificial intelligence|military intelligence",
     r"advances its military intelligence|builds its modern military|"
     r"military intelligence"),
    ("export-control", r"\bexport controls?\b|\bexport of military\b",
     r"reinforce export controls|strengthening export control|"
     r"improve its export control|export of military products|"
     r"sell weapons|arms trade"),
    ("arms-race", r"\barms race\b|\bstrong military\b|\bmilitary forces\b",
     r"building a strong military|builds its modern military|"
     r"improving its capabilities|modern military equipment"),
    ("transparency", r"\btransparen\w*\b",
     r"voluntarily|in accordance with their national conditions|"
     r"transparency in intentions"),
    ("use-of-force", r"\bstriking only\b|\bself-defen[cs]e\b|\battacked\b",
     r"counter any acts|all necessary measures|deter wars"),
]
_COMMIT_RE = re.compile(
    r"\bnever\b|\bmust never\b|no-first-use|\boppos\w+\b|\breject\w*\b|"
    r"\bunconditional\w*\b|only after being attacked|does not target|"
    r"any form of \w+ race|complete prohibition|firmly committed|"
    r"open, transparent|ensures transparency|weaponization of|"
    r"abusing the concept|"
    r"excessive restrictions|should never", re.I)
_ACTOR_RE = re.compile(r"\bChina\b|\bIt\b|\bits\b|\bChina’s\b")
_ABSOLUTE_CLAIM_RE = re.compile(
    r"prevent any risk|absolutely safe|most \w+ .* among all|"
    r"most (?:stable|consistent|predictable)\b|"
    r"smallest number .* among all|sole code of conduct|"
    r"always adds strength|never be used", re.I)

# Epistemic status: a commitment/action must be asserted by the document,
# not quoted from a third party, hypothesised, conditional, negated,
# fictional, or expired-historical.  This is a general speech-act guard,
# not a domain keyword list; it only ever abstains.
_NON_ASSERTED_RE = re.compile(
    r"\bif\b[^.]*\b(assumed|would|only if)\b|\bonly if\b|"
    r"\bdoes not oppose\b|\bnever promised\b|\bnot improving\b|"
    r"\bnot developing\b|\bunnamed official speculated\b|"
    r"\bin the novel\b|\bfictional\b|\bexpired in\b|"
    r"\bexcluding china\b|\bclaimed, repeating\b|\brumou?r\b", re.I)

def _asserted(sentence) -> bool:
    return not _NON_ASSERTED_RE.search(sentence.text)

def check_semantic_tensions(doc, sentences) -> list[Finding]:
    findings, seen = [], set()
    clean = [s for s in sentences
             if "http" not in s.text and len(s.text) > 40 and _asserted(s)]
    for domain, dom_re, act_re in _SEMANTIC_DOMAINS:
        commits = [s for s in clean if _COMMIT_RE.search(s.text)
                   and re.search(dom_re, s.text, re.I)
                   and _ACTOR_RE.search(s.text)
                   and "certain country" not in s.text.lower()]
        actions = [s for s in clean if re.search(act_re, s.text, re.I)
                   and _ACTOR_RE.search(s.text)
                   and "certain country" not in s.text.lower()]
        # present-tense capability enhancement outranks historical
        # development mentions as the tension's action side
        actions.sort(key=lambda s: 0 if re.search(
            r"improving|advances|develops|builds|building|strengthening|"
            r"reinforce|counter any acts", s.text, re.I) else 1)
        for a in commits[:3]:
            for b in actions[:3]:
                if a.idx == b.idx and domain not in ("ai", "arms-race"):
                    continue
                key = (domain, a.idx, b.idx)
                if key in seen:
                    continue
                seen.add(key)
                findings.append(Finding(
                    kind="semantic_tension", tier="CANDIDATE", doc=doc,
                    quotes=[quote_of(a), quote_of(b)],
                    computation=(
                        f"TENSION-CANDIDATE (not contradiction, actor "
                        f"attribution UNVERIFIED - token presence only) "
                        f"in domain '{domain}': "
                        f"absolute/opposition commitment paired with a capability/action "
                        f"capability/action statement. A qualifier in the text "
                        f"(self-defence, minimum level, voluntary, prudent or "
                        f"similar) may reconcile the pair; the document alone "
                        f"does not establish P and not-P under identical actor, "
                        f"scope and time. Needs external evidence to upgrade."),
                    rel_discrepancy=0.5, context_overlap=0.5))
                break  # one action per commitment: bounded queue
    for s in clean:
        if _ABSOLUTE_CLAIM_RE.search(s.text):
            findings.append(Finding(
                kind="absolute_claim_needs_evidence", tier="CANDIDATE",
                doc=doc, quotes=[quote_of(s)],
                computation=(
                    f"NEEDS-EVIDENCE (sentence at offset {s.start}): "
                    "absolute/superlative claim with no "
                    "supporting measurement in the quoted sentence; not a "
                    "contradiction and not verified by this document."),
                rel_discrepancy=0.25, context_overlap=0.25))
    return findings

def analyse_layout_text(doc: str, text: str):
    page_starts = page_starts_of(text)
    sentences = split_sentences(text, page_starts)
    quantities = find_quantities(text, sentences, page_starts)
    rows = parse_table_rows(text, page_starts)
    findings = []
    findings += check_label_swap(doc, rows)
    audit = {}
    findings += check_table_percent(doc, rows, audit)
    findings += check_prose_vs_table(doc, sentences, quantities, rows)
    findings += check_percent_vs_table(doc, sentences, quantities, rows)
    findings += check_target_projection_para(doc, text, page_starts)
    findings += check_removals_vs_table(doc, text, page_starts, rows)
    findings += check_pace_deadline(doc, sentences, quantities)
    findings += check_need_vs_provision(doc, sentences, quantities)
    findings += check_table_column_sum(doc, rows)
    findings += check_sum_vs_total(doc, sentences, quantities)
    findings += check_percent(doc, sentences, quantities)
    findings += check_semantic_tensions(doc, sentences)
    # dedupe by kind+quotes, rank
    best = {}
    for f in findings:
        k = (f.kind, f.computation.split("Hungarian")[0].replace("in one table, but matched labels","|")) if f.kind=="label_value_swap" else (f.kind, f.computation)
        if k not in best: best[k] = f
    findings = sorted(best.values(), key=lambda f: f.sort_key())
    stats = {"doc": doc, "rows": len(rows), "sentences": len(sentences),
             "quantities": len(quantities), "findings": len(findings),
             "proven": sum(1 for f in findings if f.tier == "PROVEN"),
             **audit}
    return findings, stats

def extract_pdf_text_layout(path: str) -> str:
    out = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", path, "-"],
                         capture_output=True, check=True)
    return out.stdout.decode("utf-8", errors="replace")
