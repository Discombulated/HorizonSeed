"""Syntactic numeric roles shared by discovery and typed claim adapters.

Offsets are half-open character offsets into ``text``. They may include a
currency prefix or magnitude suffix. No corpus, model, or third-party imports
are needed. Only ``quantity`` is comparable; unknown spans fail closed.
"""
from __future__ import annotations

import re

__all__ = ["classify_numeric_role", "is_comparable_numeric_role"]

_MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
          r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|"
          r"Nov(?:ember)?|Dec(?:ember)?)\.?")
_DATE = re.compile(
    rf"\b(?:\d{{4}}[-/]\d{{1,2}}(?:[-/]\d{{1,2}})?|"
    rf"\d{{1,2}}[-/]\d{{1,2}}[-/]\d{{2,4}}|"
    rf"\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH}(?:\s+\d{{4}})?|"
    rf"{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+\d{{4}})?|"
    rf"{_MONTH}\s+\d{{4}})\b", re.IGNORECASE,
)
_VERSION = re.compile(
    r"\b(?:(?:versions?|ver|releases?|revisions?|rev)\.?\s*[:#-]?\s*v?\d+(?:\.\d+)*|"
    r"v\d+(?:\.\d+)*|\d+(?:\.\d+){2,})\b", re.IGNORECASE,
)
_NUMBER_LIST = r"\d+(?:\.\d+)*(?:\s*(?:,|&|and|or|to|[-–])\s*\d+(?:\.\d+)*)*"


def _label_pattern(labels: str) -> re.Pattern:
    return re.compile(
        rf"\b(?:{labels})\.?\s*(?:(?:no|number)\.?\s*)?[:#-]?\s*{_NUMBER_LIST}",
        re.IGNORECASE,
    )


_LABELS = (
    ("section_reference", _label_pattern(
        r"sections?|secs?|chapters?|articles?|clauses?|appendi(?:x|ces)|"
        r"figures?|figs?|tables?|pages?|pp?|annex(?:es)?|lines?\s+of\s+effort")),
    ("paragraph_index", _label_pattern(r"paragraphs?|paras?")),
    ("bibliography_index", _label_pattern(r"bibliography|references?|refs?")),
    ("citation_index", _label_pattern(r"citations?")),
    ("footnote_index", _label_pattern(r"footnotes?|endnotes?|notes?")),
    ("categorical", _label_pattern(
        r"scopes?|tiers?|levels?|modules?|priorit(?:y|ies)|phases?|stages?|"
        r"types?|class(?:es)?|categor(?:y|ies)|grades?|bands?|groups?|"
        r"options?|scenarios?|cases?|pillars?|objectives?|goals?|focus\s+areas?|initiatives?|missions?|tasks?|workstreams?")),
    ("identifier", _label_pattern(
        r"ISO|IEC|ISBN|ISSN|RFC|IDs?|identifiers?|codes?|models?|routes?|"
        r"patents?|serials?|tickets?")),
)
_BRACKET_INDEX = re.compile(r"\[\s*\d+(?:\s*[,;–-]\s*\d+)*\s*\]")
_LINE_INDEX = re.compile(r"(?m)^\s*(?:\(\d+\)|\d+[.)])(?=\s+\S)")
_ORDINAL = re.compile(r"\b\d+(?:st|nd|rd|th)\b", re.IGNORECASE)
_IDENTIFIER = re.compile(r"\b[A-Za-z][A-Za-z0-9_]*(?:[-_]\d+[A-Za-z0-9_]*)+\b")
_EXPLICIT_QUANTITY = re.compile(
    r"[£€$₹¥%]|\b(?:USD|EUR|GBP|AUD|CAD|INR|JPY|BRL)\b|"
    r"\d\s*(?:percent|per\s+cent|million|billion|trillion|thousand|"
    r"crores?|lakhs?|bn|tn|[mbk])\b", re.IGNORECASE,
)
_UNITS = re.compile(
    r"\s*(?:%|percent\b|per\s+cent\b|kg\b|g\b|km\b|cm\b|mm\b|m\b|"
    r"(?:million|billion|trillion|thousand|crores?|lakhs?|bn|tn|k|b|yen)\b|"
    r"(?:[kmg]?w)(?:h)?\b|(?:x\b|ml|litres?|liters?|metres?|meters?|"
    r"hectares?|tonnes?|tons?|degrees?)\b)", re.IGNORECASE,
)


def _covers(pattern: re.Pattern, text: str, start: int, end: int) -> bool:
    return any(m.start() <= start and end <= m.end() for m in pattern.finditer(text))


def classify_numeric_role(text: str, start: int, end: int) -> str:
    """Classify a numeric source span by its local grammar, not its value alone.

    Returns quantity, date, identifier, version, section_reference, ordinal,
    categorical, paragraph_index, bibliography_index, citation_index,
    footnote_index, or unknown. A four-digit count followed by a counted noun
    remains a quantity, even when its value also resembles a calendar year.
    """
    if not (0 <= start < end <= len(text)):
        return "unknown"
    digit = re.search(r"\d+(?:,\d{3})*(?:\.\d+)?", text[start:end])
    if digit is None:
        return "unknown"
    number_start, number_end = start + digit.start(), start + digit.end()
    raw = text[start:end]
    left, right = text[:number_start], text[number_end:]

    for role, pattern in (("date", _DATE), ("version", _VERSION),
                          ("citation_index", _BRACKET_INDEX),
                          ("paragraph_index", _LINE_INDEX),
                          ("ordinal", _ORDINAL), ("identifier", _IDENTIFIER)):
        if _covers(pattern, text, number_start, number_end):
            return role

    # Explicit units distinguish "level 2.5%" and "scope 1900 hectares"
    # from category labels. Attached alphanumeric IDs are handled below.
    if (_EXPLICIT_QUANTITY.search(raw) or _UNITS.match(right)
            or re.search(r'(?:[£€$₹¥]|\b(?:USD|EUR|GBP|AUD|CAD|INR|JPY|BRL|R))\s*$',
                         left, re.IGNORECASE)):
        return "quantity"
    for role, pattern in _LABELS:
        if _covers(pattern, text, number_start, number_end):
            return role
    if re.search(r"(?:§|¶)\s*$", left):
        return "section_reference"

    if re.search(r"[A-Za-z.!?][*†‡]?\s*\^\s*$", left):
        return "footnote_index"
    if re.search(r"\b(?:Q[1-4]|FY)\s*$", left, re.IGNORECASE):
        return "date"
    if re.search(r"\b(?:Q|quarter)\s*$", left, re.IGNORECASE):
        return "date"
    if (number_start and text[number_start - 1].isalnum()) or (
        number_end < len(text) and text[number_end].isalpha()
    ):
        return "identifier"

    digits = digit.group()
    if re.fullmatch(r"\d{4}", digits) and 1900 <= int(digits) <= 2099:
        # A year modifying a policy milestone or structural noun is temporal,
        # even when it follows a temporal preposition ("by 2030 targets").
        if re.search(
            r"\b(?:targets?|pillars?|objectives?|goals?|focus\s+areas?|"
            r"initiatives?|missions?|tasks?|workstreams?|plans?|strategies?|"
            r"roadmaps?|agendas?|frameworks?|programmes?|programs?|"
            r"milestones?|commitments?|deadlines?)\b",
            (right.splitlines() or [""])[0].split(".", 1)[0].split("!", 1)[0].split("?", 1)[0].split(";", 1)[0][:48], re.IGNORECASE,
        ):
            return "date"
        # Counts may follow temporal prepositions: "in 1900 households".
        noun = re.match(r"[ \t]+([A-Za-z]+)\b", right)
        counted = noun and (
            noun.group(1).lower().endswith("s")
            and noun.group(1).lower() not in {"is", "was", "has", "as", "versus", "this", "thus"}
            or noun.group(1).lower() in {"people", "staff", "personnel", "head", "sheep", "fish"}
        )
        if counted:
            return "quantity"
        return "date"
    return "quantity"


def is_comparable_numeric_role(role: str) -> bool:
    """Only measured magnitudes and counts can form numeric contradictions."""
    return role == "quantity"
