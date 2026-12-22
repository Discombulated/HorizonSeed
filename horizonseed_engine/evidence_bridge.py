"""Progress 48: evidence-to-structure bridge (new snapshot only).

Rebuilds the layer whose absence Progress 46/47 proved: layout-aware
text reconstruction, defensible claim typing with qualifications and
scope carried as structure, real numeric/temporal reconstruction, and
evidence-grounded claim-to-graph extraction, plus hypothesis control
and content-based adversarial verification.

Honesty boundaries (do not soften):
- Deterministic, offline, no model call, no network.
- Every graph edge is created only from an explicit intra-sentence
  syntactic relation or an explicit numeric/temporal incompatibility
  between two stated records. Cross-sentence lexical similarity never
  creates a graph edge; it can only propose a ranked hypothesis.
- Unknown stays unknown: unstated actor/scope/quantity/time is never
  defaulted. A quantity that cannot be parsed is reported in
  ``unparsed`` rather than silently dropped.
- This module was designed after reading the Progress 47 forensic
  diagnosis of the five P37 documents. It must therefore NOT be
  evaluated for accuracy on those documents and reported as an
  independent benchmark. Progress 46 remains the preserved baseline.
  Accuracy claims require documents not used to shape this code and
  independent labelling; until then precision/agreement/fidelity are
  NOT EVALUABLE.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from datetime import date

from .claims import type_claim
from .reasoning.graph import (Edge, EdgeKind, EvidenceRef, Modality, Node,
                              NodeKind, PolicyGraph, Scope)

BRIDGE_VERSION = "evidence-bridge/5.2.0-progress281-v235"

LIMITATIONS = [
    "Deterministic heuristic bridge; not independently validated. "
    "Precision, agreement and extraction fidelity are NOT EVALUABLE "
    "until labelled evaluation on documents not used to shape it.",
    "Designed after the Progress 47 diagnosis of the P37 corpus; "
    "running it on those five documents is a diagnostic, never an "
    "independent benchmark. Progress 46 is the preserved baseline.",
    "Graph edges require explicit intra-sentence syntax or explicit "
    "numeric/temporal incompatibility. Implicit policy machinery the "
    "text does not state is not inferred.",
    "Layout reconstruction works on pdftotext -layout text; it cannot "
    "recover reading order the extractor already destroyed, and table "
    "cells are flagged, not semantically reconstructed.",
]

# ---------------------------------------------------------------- layout

@dataclass
class Block:
    page: int
    column: int            # 0 single/left, 1 right
    text: str
    kind: str              # body | heading | table_row | furniture
    flags: list = field(default_factory=list)
    def to_dict(self): return asdict(self)


_FURNITURE = re.compile(
    r"^\s*(?:page\s+\d+|\d{1,3}|©.*|copyright\b.*|all rights reserved.*|"
    r"isbn\b.*|www\.\S+|https?://\S+)\s*$", re.I)
_TABLE_CELL = re.compile(r"\S+(?:\s{2,}\S+){2,}")


def _gutter(lines):
    """Find a vertical whitespace gutter splitting most lines into two
    columns. Returns column index or None. Conservative: requires a
    run of >=3 spaces at the same position in >=60% of long lines and
    text on both sides."""
    long_lines = [ln for ln in lines if len(ln) >= 50]
    if len(long_lines) < 4:
        return None
    width = max(len(ln) for ln in long_lines)
    best, best_hits = None, 0
    for col in range(15, min(width - 20, 400)):
        hits = 0
        for ln in long_lines:
            seg = ln[col:col + 3]
            if len(seg) == 3 and seg.strip() == "" \
                    and ln[:col].strip() and ln[col + 3:].strip():
                hits += 1
        if hits > best_hits:
            best, best_hits = col, hits
    if best is not None and best_hits >= 0.6 * len(long_lines):
        return best
    return None


def layout_blocks(text):
    """pdftotext -layout text -> ordered Blocks.

    Pages split on form feed. Two-column pages are de-interleaved:
    left column top-to-bottom, then right column. Table-like rows and
    page furniture are flagged, never silently merged into prose.
    """
    blocks = []
    pages = text.split("\f")
    for pno, page in enumerate(pages, start=1):
        lines = [ln.rstrip() for ln in page.split("\n")]
        gutter = _gutter(lines)
        columns = [[], []]
        for ln in lines:
            if not ln.strip():
                columns[0].append("")
                if gutter:
                    columns[1].append("")
                continue
            if gutter and len(ln) > gutter + 3 and ln[gutter:gutter + 3].strip() == "":
                columns[0].append(ln[:gutter].rstrip())
                columns[1].append(ln[gutter:].strip())
            elif gutter and len(ln) <= gutter:
                columns[0].append(ln)
                columns[1].append("")
            else:
                # Full-width line (heading/spanning): flush marker in col 0.
                columns[0].append(ln.strip())
                if gutter:
                    columns[1].append("")
        for ci in range(2 if gutter else 1):
            buf = []
            def flush():
                if buf:
                    joined = " ".join(s.strip() for s in buf if s.strip())
                    joined = joined.replace("\u00ad", "")
                    joined = re.sub(
                        r"([A-Za-z])-\s+(connected|wide|fired|based|"
                        r"driven|led|owned|run|term|year|month|day|"
                        r"scale|level|line|side|shore|grid)\b",
                        r"\1-\2", joined)
                    joined = re.sub(r"([A-Za-z])-\s+([a-z])", r"\1\2", joined)
                    joined = re.sub(r"\s+", " ", joined).strip()
                    if joined:
                        blocks.append(Block(pno, ci, joined, "body"))
                    buf.clear()
            for ln in columns[ci]:
                s = ln.strip()
                if not s:
                    flush(); continue
                if _FURNITURE.match(s):
                    flush()
                    blocks.append(Block(pno, ci, s, "furniture",
                                        ["page_furniture"]))
                    continue
                if len(s) > 4000 and " " not in s.strip():
                    flush(); blocks.append(Block(pno, ci, s[:200], "furniture", ["oversized_unbroken_token_truncated_for_layout"]))
                    continue
                bullet = re.match(r"^[•\-\*]\s+(.+)$", s)
                if bullet:
                    flush()
                    _bt = bullet.group(1).strip()
                    blocks.append(Block(
                        pno, ci, _bt,
                        "heading" if len(_bt) <= 90 and not
                        re.search(r"[.!?]$", _bt) else "body",
                        ["bullet_item"]))
                    continue
                md_heading = re.match(r"^#{1,6}\s+(.+)$", s)
                if md_heading:
                    flush(); blocks.append(Block(pno, ci, md_heading.group(1).strip(), "heading", ["markdown_heading"]))
                    continue
                numeric_cells = len(re.findall(r"(?<![\w.])\d[\d,.%]*", s))
                _grouped = s
                if s.count(",") >= 4 or re.search(
                        r"[£$€]\s*\d,\d{3}", s):
                    for _ in range(4):
                        _grouped = re.sub(
                            r"(\d),(\d{3})(?=\D|$)",
                            r"\1\2", _grouped)
                if '"' in s:
                    import csv as _csv, io as _io
                    try:
                        _grouped_cells = [c.strip() for c in
                                          next(_csv.reader(
                                              _io.StringIO(s)))]
                        _grouped = ",".join(_grouped_cells)
                    except Exception:
                        _grouped_cells = [c.strip() for c in
                                          _grouped.split(",")]
                else:
                    _grouped_cells = [c.strip() for c in
                                      _grouped.split(",")]
                pipe_cells = [c.strip() for c in s.strip("|").split("|")] if "|" in s else []
                tsv_cells = s.split("\t") if "\t" in ln else []
                # Comma-grouped numbers / comma lists in prose are
                # not CSV tables ("build 300,000 new homes ...").
                csv_cells = _grouped_cells if \
                    _grouped.count(",") >= 2 \
                    and numeric_cells >= 1 \
                    and all(re.fullmatch(
                        r"[£$€]?-?\d[\d,.%]*"
                        r"(?:\s*(?:MW|GW|kW|MWh|GWh|million|"
                        r"billion|%))?",
                        c.strip(), re.I)
                        or re.fullmatch(r"[A-Za-z][A-Za-z \-]*",
                                        c.strip())
                        for c in _grouped_cells[1:]) \
                    and not re.search(r"[.!?]\s", s) \
                    and len(s.split()) <= 14 else []
                if not csv_cells and s.count(",") == 1 and \
                        len(s.split()) <= 6 and \
                        not re.search(r"[.!?]$", s) and \
                        (numeric_cells >= 1 or re.search(
                            r"\b(MW|GW|kW|MWh|GWh|tonnes?|kg|%)\b",
                            s)):
                    csv_cells = s.split(",")
                if not csv_cells and ("," in s or ";" in s) and \
                        len(s.split()) <= 8 and \
                        not re.search(r"[.!?]$", s) and \
                        (re.search(r"\b(item|demand|capacity|"
                                  r"region|year|total|allocation|"
                                  r"budget|programme|amount|unit|"
                                  r"scenarios?|demands|capacities)\b",
                                  s, re.I)
                         or all(re.fullmatch(
                             r"[A-Za-z][A-Za-z \-]*\.?",
                             c.strip())
                             for c in re.split(r"[,;]", s))) and \
                        not re.search(r"\b(?:requires?|capped|"
                                      r"must|shall|will)\b",
                                      s, re.I):
                    csv_cells = re.split(r"[,;]", s)
                if not csv_cells and s.count(";") >= 1 and \
                        len(s.split()) <= 8 and \
                        not re.search(r"[.!?]$", s) and \
                        numeric_cells >= 1:
                    csv_cells = s.split(";")
                delimited = pipe_cells if len(pipe_cells) >= 2 else tsv_cells if len(tsv_cells) >= 2 else csv_cells
                if delimited and all(re.fullmatch(r"[-: ]+", c or "-") for c in delimited):
                    flush(); blocks.append(Block(pno, ci, s, "table_row", ["table_separator"])); continue
                justified_prose = bool(re.search(r"\b(?:requires?|capped|must|shall)\b[^.]*\.", s, re.I)) or bool(re.search(
                    r"\b(?:requires?|capped at|limited to|must|shall|will)\b", s, re.I)) and numeric_cells < 3
                if delimited and len(delimited) >= 2 and not justified_prose and ("|" in s or "\t" in ln or len(delimited) >= 3 or "," in s or ";" in s):
                    flush()
                    blocks.append(Block(pno, ci, " | ".join(c.strip() for c in delimited),
                                        "table_row", ["table_cells","delimited"]))
                    continue
                if len(ln) <= 500 and _TABLE_CELL.search(ln) and numeric_cells >= 2 and not justified_prose \
                        and len(s.split()) <= 14 \
                        and not re.search(r"[.!?]\s+[A-Z]", s):
                    flush()
                    blocks.append(Block(pno, ci, re.sub(r"\s{2,}", " | ", s),
                                        "table_row", ["table_cells"]))
                    continue
                if len(s) <= 90 and not re.search(r"[.!?;:]$", s) \
                        and not re.search(r"\b(?:must|shall|will|requires?|"
                                          r"capped|limited|provide|maintain|"
                                          r"report|deliver)\b", s, re.I) \
                        and not re.match(r"^\d+(?:\.\d+)*[.)]\s+\w", s) \
                        and not re.match(r"^\d", s) \
                        and (s.isupper() or re.match(
                            r"^(?:chapter|section|part|appendix|annex)\b", s, re.I)
                             or re.fullmatch(r"(?:[A-Z][a-z]+)(?: [A-Z][a-z]+){0,2}", s)):
                    flush()
                    blocks.append(Block(pno, ci, s, "heading"))
                    continue
                buf.append(s)
                if re.search(r"[.!?][\"')\]]?$", s):
                    # paragraph may continue; only flush on blank line
                    pass
            flush()
    return blocks


_ABBREV = re.compile(
    r"\b(?:e\.g|i\.e|etc|Dr|Mr|Mrs|Ms|Prof|Fig|No|St|U\.S|U\.K|approx|vs|[A-Z])\.$", re.I)

def split_sentences_v2(text):
    """Sentence split protecting abbreviations and decimals."""
    protected = re.sub(r"(\d)\.(\d)", r"\1<DEC>\2", text)
    # Footnote markers glued to sentence ends ("...2030.[1] Grid...")
    # are sentence boundaries; the marker stays with its sentence.
    protected = re.sub(r"([.!?]\[\d+\])\s+(?=[A-Z])", r"\1<SENT>", protected)
    protected = re.sub(r"\[page \d+\]\s*", " ", protected, flags=re.I)
    protected = re.sub(r"(\.)(\d)\s+(?=[A-Z])", r"\1<SENT>", protected)
    protected = re.sub(r";\s+(?=[A-Z])", ";<SENT>", protected)
    protected = protected.strip().strip("'\"")
    parts, buf = [], ""
    for piece in re.split(r"<SENT>|(?<=[.!?])\s+(?=[\"'(\[]?[A-Z0-9])", protected):
        buf = (buf + " " + piece).strip() if buf else piece
        if _ABBREV.search(buf.rstrip()):
            continue
        parts.append(buf); buf = ""
    if buf:
        parts.append(buf)
    return [p.replace("<DEC>", ".").strip() for p in parts if len(p.strip()) >= 3]


# ------------------------------------------------------- qualifications

_QUALIFIERS = [
    ("condition", r"\bif\b[^.;]{0,120}"),
    ("condition", r"\bsubject to\b[^.;]{0,100}"),
    ("condition", r"\bprovided that\b[^.;]{0,100}"),
    ("condition", r"\bdepending on\b[^.;]{0,80}"),
    ("exception", r"\bunless\b[^.;]{0,100}"),
    ("exception", r"\bexcept(?:ing)?\b[^.;]{0,100}"),
    ("exception", r"\bother than\b[^.;]{0,80}"),
    ("hedge", r"\bwhere (?:feasible|appropriate|possible|practicable)\b"),
    ("hedge", r"\bas far as (?:possible|practicable)\b"),
    ("hedge", r"\bwherever possible\b"),
    ("hedge", r"\b(?:aim|aims|seek|seeks|endeavou?r|intend|intends) to\b"),
    ("hedge", r"\b(?:may|might|could)\b"),
    ("bound", r"\bup to\b[^.;]{0,60}"),
    ("bound", r"\bat (?:least|most)\b[^.;]{0,60}"),
    ("bound", r"\bno (?:more|less) than\b[^.;]{0,60}"),
]
_QUAL_RES = [(k, re.compile(p, re.I)) for k, p in _QUALIFIERS]

def extract_qualifications(quote):
    out, seen = [], set()
    for kind, rx in _QUAL_RES:
        for m in rx.finditer(quote):
            txt = m.group(0).strip()
            if txt.lower() not in seen:
                seen.add(txt.lower())
                out.append({"kind": kind, "text": txt})
    return out


_JURISDICTIONS = ("united kingdom", "scotland", "wales", "england",
                  "northern ireland", "ireland", "finland", "germany",
                  "singapore", "india", "australia", "european union",
                  "united states", "canada", "japan", "france")
_POPULATIONS = ("households", "businesses", "firms", "operators",
                "providers", "students", "patients", "residents",
                "employers", "landlords", "tenants", "farmers",
                "manufacturers", "consumers", "workers", "children",
                "pensioners", "pupils", "libraries", "schools",
                "universities", "factories", "hospitals", "clinics",
                "communities", "villages", "towns")

_CONTAINS = {"united kingdom": {"scotland","wales","england","northern ireland"},
             "european union": {"ireland","finland","germany","france"}}
def jurisdictions_overlap(a,b):
    """True overlap/containment, False provably disjoint, None unknown."""
    A=set(a or []); B=set(b or [])
    if not A or not B: return None
    if A&B: return True
    for x in A:
        if _CONTAINS.get(x,set())&B: return True
    for y in B:
        if _CONTAINS.get(y,set())&A: return True
    return False
def extract_scope_v2(quote):
    low = quote.lower()
    # longest-first avoids ireland matching inside northern ireland
    found=[]
    for j in sorted(_JURISDICTIONS,key=len,reverse=True):
        if re.search(r"\b"+re.escape(j)+r"\b",low):
            if j=="ireland" and "northern ireland" in found and low.count("ireland")==low.count("northern ireland"):
                continue
            found.append(j)
    pops=[p for p in _POPULATIONS if re.search(r"\b"+p+r"\b",low)]
    # singular only when unambiguous; nested UK+Scotland -> Scotland
    jur=None
    if len(found)==1: jur=found[0]
    elif len(found)>1:
        contained=[j for j in found if any(j in _CONTAINS.get(o,set()) for o in found if o!=j)]
        jur=contained[0] if len(contained)==1 and len(found)==2 else None
    return {"jurisdiction": jur, "jurisdictions": found,
            "population": pops[0] if len(pops)==1 else None,
            "populations": pops}


# ------------------------------------------------------------- typing v2

_BOILERPLATE = re.compile(
    r"\b(?:copyright|all rights reserved|reproduction of|"
    r"may not be reproduced|printed on|published by .* press)\b", re.I)
_RAISE_CAP = re.compile(
    r"\b(?:raise|raising|increase|increasing|lift|lifting|expand\w*|"
    r"extend\w*)\b[^.;]{0,60}?\b(?:maximum|cap|limit|ceiling|grant|"
    r"support|allowance)\b", re.I)
_FREEDOM = re.compile(r"\bmaximum freedom of action\b", re.I)
_NEEDED_FORECAST = re.compile(
    r"\bwill be (?:needed|required)\b|\bwill need\b", re.I)
_CAP_STATEMENT = re.compile(
    r"\b(?:capped at|limited to|must not exceed|shall not exceed|"
    r"maximum of|ceiling of|no more than|not exceed)\b", re.I)

def type_claim_v2(quote):
    """type_claim plus corrections for cue-word artefacts Progress 47
    identified generically: raising a cap is an instrument, not a
    constraint; 'maximum freedom' is an objective; boilerplate is not
    a commitment; 'will be needed' is a forecast/assumption."""
    base = type_claim(quote)
    kind, basis = base.kind, base.basis
    if _BOILERPLATE.search(quote):
        kind, basis = "unknown", "bridge:boilerplate"
    elif _RAISE_CAP.search(quote):
        kind, basis = "instrument", "bridge:raise_cap_is_instrument"
    elif _FREEDOM.search(quote):
        kind, basis = "target", "bridge:maximum_freedom_objective"
    elif _NEEDED_FORECAST.search(quote) and kind in ("commitment", "target"):
        kind, basis = "assumption", "bridge:needed_forecast"
    elif kind == "constraint" and not _CAP_STATEMENT.search(quote) \
            and re.search(r"\bmaximum\b", quote, re.I) \
            and not re.search(r"\b(?:cannot|unable|insufficient|shortage|"
                              r"unavailable|limited|cap\w*)\b", quote, re.I):
        kind, basis = "observation", "bridge:bare_maximum_not_constraint"
    return {"kind": kind, "basis": basis, "actor": base.actor,
            "scope_terms": list(base.scope), "time_scope": dict(base.time_scope),
            "cues": list(base.cues)}


# --------------------------------------------------------------- numeric

_WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
             "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
             "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
             "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
             "nineteen": 19, "twenty": 20, "thirty": 30,
             "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
             "eighty": 80, "ninety": 90}
_SCALE = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12,
          "lakh": 1e5, "crore": 1e7, "bn": 1e9, "m": 1e6, "k": 1e3}
# unit -> (base unit, multiplier to base)
_UNIT_NORM = {"kw": ("mw", 0.001), "mw": ("mw", 1.0), "gw": ("mw", 1000.0),
              "kwh": ("mwh", 0.001), "mwh": ("mwh", 1.0),
              "gwh": ("mwh", 1000.0), "twh": ("mwh", 1e6),
              "kg": ("tonnes", 0.001), "tonne": ("tonnes", 1.0),
              "tonnes": ("tonnes", 1.0), "ton": ("tons_ambiguous", 1.0),
              "tons": ("tons_ambiguous", 1.0), "metre": ("metres", 1.0),
              "metres": ("metres", 1.0), "meter": ("metres", 1.0),
              "meters": ("metres", 1.0), "km": ("metres", 1000.0),
              "hectare": ("hectares", 1.0), "hectares": ("hectares", 1.0),
              "acre": ("hectares", 0.40468564224), "acres": ("hectares", 0.40468564224),
              "percent": ("percent", 1.0), "%": ("percent", 1.0),
              "percentagepoints": ("percentage_points", 1.0), "megawatt":("mw",1.0),"megawatts":("mw",1.0),"gigawatt":("mw",1000.0),"gigawatts":("mw",1000.0),"kilowatt":("mw",0.001),"kilowatts":("mw",0.001)}
_COUNT_UNITS = {"homes","home","households","household","people","jobs","job",
                "person-years","person-year","units","unit","vehicles",
                "vehicle","places","place","students","student","patients",
                "patient","beds","bed"}
_UNITS = ("twh", "gwh", "mwh", "kwh", "gw", "mw", "kw", "tonnes", "tons",
          "kg", "hectares", "acres", "homes", "households", "people",
          "jobs", "person-years", "units", "vehicles", "places",
          "students", "patients", "beds", "km", "metres", "meters")
_NUM_RX = re.compile(
    r"(?P<sign>-)?\s*(?P<cur>[£€$₹])?\s*"
    r"(?P<lo>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d+)?|"
    r"\d+,\d{1,2}(?!\d)|\d+(?:\.\d+)?)"
    r"(?:\s*(?:-|–|to)\s*(?P<hi>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?))?"
    r"\s*(?P<scale>thousand|million|billion|trillion|lakh|crore|bn|m|k)?"
    r"\s*(?P<unit>percentage\s+points?|per\s*cent|%|TWh|GWh|MWh|kWh|GW|MW|kW|"
    r"tonnes?|tons?|kg|hectares?|acres?|homes?|households?|people|jobs?|megawatts?|gigawatts?|kilowatts?|"
    r"person-years?|units?|vehicles?|places?|students?|patients?|beds?|km|"
    r"metres?|meters?)?"
    r"(?P<rate>\s*/\s*(?:hr|h|hour|yr|year|day|month)|\s+per\s+(?:hour|year|day|annum|month)|\s+(?:annually|each year))?"
    r"(?![\w])", re.I)
_CALENDAR_DATE = re.compile(
    r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|"
    r"Dec(?:ember)?)\.?\s+\d{1,2}(?:st|nd|rd|th)?[,]?\s+\d{4}\b|"
    r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:January|February|March|April|May|June|"
    r"July|August|September|October|November|December)\s+\d{4}\b", re.I)
_WORD_RX = re.compile(
    r"\b(?P<w>(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
    r"(?:[ -](?:one|two|three|four|five|six|seven|eight|nine))?|"
    r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen)"
    r"(?:\s+hundred(?:\s+and)?(?:\s+(?:twenty|thirty|forty|fifty|sixty|"
    r"seventy|eighty|ninety)(?:-(?:one|two|three|four|five|six|seven|"
    r"eight|nine))?|\s+(?:one|two|three|four|five|six|seven|eight|nine))?)?"
    r"\s+(?P<scale>thousand|million|billion|lakh|crore)?\s*"
    r"(?P<unit>per\s*cent|%|" + "|".join(_UNITS) + r")\b", re.I)
_DEMAND_CUE = re.compile(
    r"\b(?:requires?|required|needed|needs?|demand(?:s|ed)?|consume[sd]?|"
    r"must (?:provide|deliver|supply))\b", re.I)
_CAPACITY_CUE = re.compile(
    r"\b(?:capped at|limited to|maximum of|ceiling|"
    r"can (?:provide|supply|deliver)|supply of|must not exceed|"
    r"shall not exceed|no more than)\b", re.I)
_TARGET_CUE = re.compile(
    r"\b(?:target|goal|aim|reduce\w*|increase\w*|raise\w*|achieve\w*|"
    r"reach\w*|deliver\w*|build\w*|by 20\d\d)\b", re.I)
_RESOURCE_AFTER = re.compile(
    r"^\s*(?:of\s+)?([a-z][a-z\- ]{2,40}?)(?:\s+(?:in|by|for|to|per|from|"
    r"over|during|are|is|was|were|will)\b|[.,;]|$)", re.I)
_AMBIGUOUS_NUM = re.compile(
    r"\d{1,3}(?:,\d{3})+\d|\d+(?:\.\d{3}){2,}(?:\.\d+)?|"
    r"\d+\.\d+(?!(?:bn|m|k)\b)[a-z]{1,3}\b|"
    r"\d+\s*(?:(?:TWh|GWh|MWh|kWh)[a-z]+|MW[a-z]{2,}|GW(?!h\b)[a-z]+|kW(?!h\b)[a-z]+)|"
    r"\d+\.\d+\.\d+|\d+e\d+\s*(?:MW|GW|kW)\b", re.I)


def _f(s):
    # decimal comma only when single comma with 1-2 trailing digits and
    # not a thousands/Indian grouping
    if re.fullmatch(r"\d+,\d{1,2}", s):
        return float(s.replace(",", "."))
    return float(s.replace(",", ""))


def _word_value(text):
    text = text.lower().replace("-", " ")
    total, current = 0, 0
    for tok in text.split():
        if tok == "and":
            continue
        if tok == "hundred":
            current = max(current, 1) * 100
        elif tok in _WORD_NUM:
            current += _WORD_NUM[tok]
    return float(total + current)


def _resource_phrase(quote, m, unit):
    """Resource identity is the stated noun phrase, never the unit
    alone (P0-A). Count nouns are their own resource; physical units
    and currency require an explicit noun ('60 MW of grid capacity',
    'solar capacity is capped at 40 MW'); otherwise None = unknown,
    which blocks any demonstrated numeric conflict."""
    tail = quote[m.end():m.end() + 70]
    # "60 MW or more of grid capacity": the bound-after phrase is not
    # part of the resource noun phrase (v6, P2-4 safe-miss recovery).
    tail = re.sub(r"^\s*(?:or\s+(?:more|less|fewer|above|below|greater|"
                  r"higher|lower)|and above)\b", "", tail, flags=re.I)
    rm = _RESOURCE_AFTER.match(tail)
    after = None
    if rm and len(rm.group(1).split()) <= 5:
        cand = re.sub(r"^(?:in|for|to|the|a|an)\s+", "", rm.group(1).strip())
        if cand and cand not in ("the", "a", "an") and \
                cand.lower() not in _JURISDICTIONS and \
                not any(cand.lower() == j or
                        cand.lower().startswith(j + " ")
                        for j in _JURISDICTIONS) and \
                not re.search(r"\b(?:requires?|capped|limited|available)\b", cand):
            after = cand.lower()
    if after and after.lower() in ("pound","pounds","dollar","dollars","euro","euros","rupee","rupees"):
        _of = re.search(r"\bof\s+([a-z][a-z\- ]{2,40}?)(?:\s+(?:in|by|for|to|per|from)\b|[.,;]|$)", tail, re.I)
        after = _of.group(1).strip().lower() if _of else None
    if after:
        after = re.sub(r"\s+(?:annually|yearly|monthly|each year|every year|per annum)$", "", after.lower())
        after = re.sub(r"^per\s+(?:year|hour|day|month|annum)\s+of\s+", "", after.lower())
        after = re.sub(r"^(?:pounds?|dollars?|euros?|rupees?)\s+of\s+", "", after)
        after = re.split(r"\s+(?:each|every|per|during|in winter|in summer)\b", after)[0].strip()
    if unit in _COUNT_UNITS:
        return unit
    if after and (tail.lstrip().lower().startswith("of ") or not unit):
        return after
    before = quote[max(0, m.start() - 90):m.start()]
    bm = re.search(r"([a-z][a-z\- ]{2,80}?)\s+"
                   r"(capacity|demand|supply|budget|funding|ceiling|limit)\b"
                   r"[^.;]{0,50}$", before, re.I)
    if bm:
        _gap = before[bm.end(2):]
        if re.search(r"\b(?:for|within)\s+[a-z]|\bin\s+(?!(?:scotland|wales|england|ireland|finland|germany|singapore|india|australia|canada|japan|france)\b)[a-z]", _gap, re.I):
            return None
        phrase = re.sub(r"^(?:the|a|an|in|for)\s+", "", bm.group(1).strip().lower())
        for _j in sorted(_JURISDICTIONS, key=len, reverse=True):
            if phrase == _j or phrase.startswith(_j + " "):
                phrase = phrase[len(_j):].strip()
                break
        if len(phrase.split()) > 5:
            return None
        return f"{phrase} {bm.group(2).lower()}"
    # Subject of a capacity statement is the resource: "Steel is
    # capped at 40 tonnes", "Grid funding is capped at £40 million"
    # (v6, P2-4). Jurisdiction-only subjects are rejected above.
    sm = re.search(r"^[^.;]*?\b([a-z][a-z\- ]{1,80}?)\s+"
                   r"(?:is|are|was|were)\s+(?:capped|limited)\b",
                   before, re.I)
    if sm:
        phrase = re.sub(r"^(?:the|a|an|in|for)\s+", "",
                        sm.group(1).strip().lower())
        for _j in sorted(_JURISDICTIONS, key=len, reverse=True):
            if phrase == _j or phrase.startswith(_j + " "):
                phrase = phrase[len(_j):].strip()
                break
        if len(phrase.split()) > 5:
            return None
        if phrase and phrase not in _JURISDICTIONS and \
                phrase not in ("it", "this", "that", "they", "there"):
            return phrase
    if after:
        return after
    return None


def _normalise(value, value_high, unit, currency, rate):
    if rate:
        # Rates normalise like stocks (v60): convert to base unit,
        # canonicalise period synonyms, retain currency identity so
        # a £/year demand never pairs with a $/year cap.
        r = rate.strip().lstrip("/").strip().lower()
        r = re.sub(r"^per\s+", "", r)
        r = {"annum": "year", "yr": "year", "h": "hour", "hr": "hour", "annually": "year", "yearly": "year", "monthly": "month", "each year": "year", "every year": "year"}.get(r, r)
        if unit in _UNIT_NORM:
            base, mult = _UNIT_NORM[unit]
            return (value * mult,
                    value_high * mult if value_high is not None else None,
                    f"{base}_per_{r}", None)
        if currency:
            return value, value_high, f"{currency}_per_{r}", currency
        return value, value_high, (unit or "") + "_per_" + r, None
    if unit in _UNIT_NORM:
        base, mult = _UNIT_NORM[unit]
        return value * mult, (value_high * mult if value_high is not None else None), base, None
    if currency:
        return value, value_high, None, currency
    if unit in _COUNT_UNITS:
        return value, value_high, unit, None
    return value, value_high, unit, None


def parse_numeric_v2(quote, claim_kind=""):
    """All stated quantities with resource identity, normalised unit,
    range, sign and role preserved. Years and section numbers are not
    quantities. Ambiguous glued forms ($100,0002) are not parsed;
    numeric_unparsed reports them."""
    records, spans = [], []
    if len(quote) > 50000:
        quote = quote[:50000]
    ambiguous = [m.span() for m in _AMBIGUOUS_NUM.finditer(quote)][:1000]
    # slash fractions are one quantity (1/100 GW = 10 MW), never the
    # denominator alone (v9 P0).
    for m in re.finditer(r"\b(\d+)\s+(\d+)\s*/\s*(\d+)\s*(GW|MW|kW|TWh|GWh|MWh|tonnes?|kg|hectares?|acres?)\b", quote, re.I):
        if int(m.group(3)) == 0: continue
        unit=m.group(4).lower(); value=int(m.group(1))+int(m.group(2))/int(m.group(3))
        resource=_resource_phrase(quote,m,unit); nv,nh,bu,nc=_normalise(value,None,unit,None,None)
        window=quote[max(0,m.start()-80):m.end()+40]
        role=("demand" if _DEMAND_CUE.search(window) else "capacity" if _CAPACITY_CUE.search(window) else "observation")
        records.append({"value":value,"value_high":None,"value_normalised":nv,"value_high_normalised":None,"unit":unit,"unit_base":bu,"currency":nc,"scale_word":None,"resource":resource,"resource_key":(f"{resource}|{bu or nc or ''}" if resource else None),"role":role,"text":m.group(0),"span":[m.start(),m.end()]})
        spans.append((m.start(),m.end()))
    for m in re.finditer(r"\b(\d+)\s*/\s*(\d+)\s*(GW|MW|kW|TWh|GWh|MWh|tonnes?|kg|hectares?|acres?)\b", quote, re.I):
        if any(s<=m.start()<e for s,e in spans): continue
        if int(m.group(2)) == 0: continue
        unit=m.group(3).lower(); value=int(m.group(1))/int(m.group(2))
        resource=_resource_phrase(quote,m,unit)
        nv,nh,bu,nc=_normalise(value,None,unit,None,None)
        window=quote[max(0,m.start()-80):m.end()+40]
        role=("demand" if _DEMAND_CUE.search(window) else "capacity" if _CAPACITY_CUE.search(window) else "observation")
        records.append({"value":value,"value_high":None,"value_normalised":nv,
          "value_high_normalised":None,"unit":unit,"unit_base":bu,"currency":nc,
          "scale_word":None,"resource":resource,
          "resource_key":(f"{resource}|{bu or nc or ''}" if resource else None),
          "role":role,"text":m.group(0),"span":[m.start(),m.end()]})
        spans.append((m.start(),m.end()))
    # "between 30 and 70 MW" is one range record, never two exact
    # demands (v7): the upper endpoint alone must not prove.
    for m in re.finditer(
            r"\bbetween\s+(\d+(?:\.\d+)?)\s+and\s+(\d+(?:\.\d+)?)"
            r"\s*(percentage\s+points?|per\s*cent|%|TWh|GWh|MWh|kWh|"
            r"GW|MW|kW|tonnes?|tons?|kg|hectares?|acres?|homes?|"
            r"households?|people|jobs?|units?|vehicles?|places?|"
            r"students?|patients?|beds?|km|metres?|meters?)?(?![\w])",
            quote, re.I):
        unit = (m.group(3) or "").lower().replace(" ", "")
        lo_v, hi_v = float(m.group(1)), float(m.group(2))
        resource = _resource_phrase(quote, m, unit or None)
        nvalue, nhi, base_unit, ncur = _normalise(
            lo_v, hi_v, unit or None, None, None)
        window = quote[max(0, m.start() - 80):m.end() + 40]
        role = ("demand" if _DEMAND_CUE.search(window)
                and not re.search(r"\b(?:capped at|limited to|"
                                  r"must not exceed|ceiling)\b",
                                  window, re.I)
                else "capacity" if _CAPACITY_CUE.search(window)
                else "observation")
        records.append({
            "value": lo_v, "value_high": hi_v,
            "value_normalised": nvalue, "value_high_normalised": nhi,
            "unit": unit or None, "unit_base": base_unit,
            "currency": ncur, "scale_word": None,
            "resource": resource,
            "resource_key": (f"{resource}|{base_unit or ncur or ''}"
                             if resource else None),
            "role": role, "text": m.group(0).strip(),
            "span": [m.start(), m.end()]})
        spans.append((m.start(), m.end()))
    for m in _NUM_RX.finditer(quote):
        if len(records) >= 200:
            break  # per-claim numeric cap (v62); coverage flagged
        if any(m.start() < e_ and s_ < m.end() for s_, e_ in spans):
            continue
        if any(s <= m.start() < e or s < m.end() <= e for s, e in ambiguous):
            continue
        if len(re.sub(r"[^0-9]", "", m.group("lo"))) > 15:
            continue
        lo = _f(m.group("lo"))
        if lo != lo or lo in (float("inf"), float("-inf")):
            continue
        if m.group("sign"):
            lo = -lo
        unit = (m.group("unit") or "").lower().replace(" ", "")
        cur = m.group("cur")
        hi_raw = _f(m.group("hi")) if m.group("hi") else None
        if 1900 <= abs(lo) <= 2099 and not unit and not cur \
                and not m.group("scale"):
            continue  # a year or year range: temporal layer
        before = quote[max(0, m.start() - 30):m.start()]
        if re.search(r"\b(?:section|chapter|article|paragraph|figure|table|"
                     r"page|annex)\s*$", before, re.I):
            continue
        # Identifier numbers ("programme 7", "phase 2", "period 12")
        # are labels, not quantities: no unit/currency/scale and an
        # identifier noun immediately before the number.
        if not m.group("unit") and not cur and not m.group("scale") and \
                re.search(r"\b(?:programme|program|project|phase|stage|"
                          r"level|tier|grade|class|type|model|version|"
                          r"period|round|lot|route|line|item|step|part|"
                          r"appendix|annex|figure|table|page|section|"
                          r"chapter|article|paragraph)\s*$", before, re.I):
            continue
        scale = _SCALE.get((m.group("scale") or "").lower(), 1.0)
        if not cur and re.match(r"\s*(?:pounds?|dollars?|euros?|rupees?)\b",
                                quote[m.end():m.end()+20], re.I):
            cur = {"pound":"£","pounds":"£","dollar":"$","dollars":"$",
                   "euro":"€","euros":"€","rupee":"₹","rupees":"₹"}[
                re.match(r"\s*(pounds?|dollars?|euros?|rupees?)\b",
                         quote[m.end():m.end()+20], re.I).group(1).lower()]
        # compact suffix directly attached: 2.5bn handled by scale group;
        # £500m / $5k
        value, hi = lo * scale, (hi_raw * scale if hi_raw is not None else None)
        compact = re.match(r"(bn|m|k)\b", quote[m.end():m.end()+3], re.I)
        if cur and compact and scale == 1.0:
            value *= _SCALE[compact.group(1).lower()]
        resource = _resource_phrase(quote, m, unit or None)
        _rate = m.group("rate")
        if not _rate:
            _seg = re.split(r"[.;]", quote[m.end():m.end()+90])[0]
            _rm = re.search(r"\bper\s+(year|hour|day|annum|month)\b|\b(annually|yearly|monthly|each year|every year)\b",
                            _seg, re.I)
            if _rm: _rate = " per " + (_rm.group(1) or _rm.group(2))
        nvalue, nhi, base_unit, ncur = _normalise(
            value, hi, unit or None, cur, _rate)
        window = quote[max(0, m.start() - 80):m.end() + 40]
        clause = re.split(r"[;]", quote[:m.start()])[-1]
        if not unit and not cur and not m.group("scale") and any(
                x.start() <= m.start("lo") < x.end()
                for x in _CALENDAR_DATE.finditer(quote)):
            # Calendar components are not resource demands or capacities.
            role = "date"
        elif not unit and not cur and not m.group("scale") and re.search(
                r"\bline of effort\s*$", before, re.I):
            role = "identifier"
        elif not unit and not cur and not m.group("scale") and any(
                x.start() <= m.start("lo") < x.end()
                for x in re.finditer(r"\b\d{1,2}/\d{1,2}\b", quote)):
            # A slash expression without a unit may be a date or identifier.
            # Preserve the record without assigning a resource role.
            role = "unresolved"
        elif re.search(r"\b(?:reduction|savings?|release|freed|cut)\s+of\s*$", clause, re.I) or \
                re.search(r"\bstands at\s*$", clause, re.I) or re.search(r"\brequired to be (?:cut|reduced)\b", quote, re.I):
            role = "observation"
        elif _DEMAND_CUE.search(clause[-60:] + quote[m.start():m.end()+40]) \
                and not re.search(r"\b(?:capped at|limited to|must not exceed|ceiling)\b", window, re.I):
            role = "demand"
        elif _CAPACITY_CUE.search(window):
            role = "capacity"
        elif _TARGET_CUE.search(window) or claim_kind == "target":
            role = "target"
        else:
            role = "observation"
        records.append({
            "value": value, "value_high": hi,
            "value_normalised": nvalue, "value_high_normalised": nhi,
            "unit": unit or None, "unit_base": base_unit, "currency": ncur,
            "scale_word": m.group("scale"), "resource": resource,
            "resource_key": (f"{resource}|{base_unit or ncur or ''}"
                             if resource else None),
            "role": role, "text": m.group(0).strip(),
            "span": [m.start(), m.end()]})
        spans.append((m.start(), m.end()))
    for m in _WORD_RX.finditer(quote):
        if len(records) >= 200:
            break
        if any(s <= m.start() < e for s, e in spans):
            continue
        scale = _SCALE.get((m.group("scale") or "").lower(), 1.0)
        unit = m.group("unit").lower().replace(" ", "")
        value = _word_value(m.group(0)) * scale
        resource = _resource_phrase(quote, m, unit)
        _wrate = re.search(r"\bper\s+(year|hour|day|month|annum)\b|\b(annually|each year)\b",
                           quote[m.end():m.end()+40], re.I)
        nvalue, nhi, base_unit, ncur = _normalise(
            value, None, unit, None,
            (" per " + (_wrate.group(1) or _wrate.group(2))) if _wrate else None)
        records.append({
            "value": value, "value_high": None,
            "value_normalised": nvalue, "value_high_normalised": nhi,
            "unit": unit, "unit_base": base_unit, "currency": None,
            "scale_word": m.group("scale"), "resource": resource,
            "resource_key": (f"{resource}|{base_unit or ''}"
                             if resource else None),
            "role": ("demand" if _DEMAND_CUE.search(quote[max(0,m.start()-80):m.end()+40])
                     else "capacity" if _CAPACITY_CUE.search(quote[max(0,m.start()-80):m.end()+40])
                     else "observation"),
            "text": m.group(0).strip(),
            "span": [m.start(), m.end()]})
    records.sort(key=lambda r: r["span"][0])
    def _ident_digit(r):
        m = re.search(r"\d", r["text"])
        if not m:
            return False
        pos = r["span"][0] + (len(r["text"]) - len(r["text"].lstrip())) + m.start() if False else None
        # locate digit run in quote at/after span start
        dm = re.search(r"\d", quote[r["span"][0]:r["span"][1] + 1])
        if not dm:
            return False
        pos = r["span"][0] + dm.start()
        return pos > 0 and quote[pos - 1].isalpha()
    return [r for r in records if not _ident_digit(r)]


def numeric_unparsed(quote, records):
    """Digit-bearing fragments no record covers: reported, not hidden.
    Ambiguous glued numbers are reported whole with their reason."""
    if len(quote) > 50000:
        return [{"text": quote[:80], "span": [0, 80],
                 "reason": "numeric_scan_truncated_long_claim"}]
    covered = sorted(tuple(r["span"]) for r in records)
    out = []
    for m in _AMBIGUOUS_NUM.finditer(quote):
        if len(out) >= 200:
            break
        out.append({"text": m.group(0), "span": [m.start(), m.end()],
                    "reason": "ambiguous_glued_number_not_parsed"})
    _amb_spans = sorted((o["span"][0], o["span"][1]) for o in out)
    def _covered(pos, spans, ptr):
        while ptr[0] < len(spans) and spans[ptr[0]][1] <= pos:
            ptr[0] += 1
        return ptr[0] < len(spans) and spans[ptr[0]][0] <= pos < spans[ptr[0]][1]
    _p1, _p2 = [0], [0]
    for m in re.finditer(r"\d[\d,.]*", quote):
        if len(out) >= 200:
            break
        if _covered(m.start(), covered, _p1):
            continue
        if _covered(m.start(), _amb_spans, _p2):
            continue
        v = m.group(0).rstrip(".")
        try:
            fv = float(v.replace(",", ""))
        except ValueError:
            fv = None
        if fv is not None and 1900 <= fv <= 2099 and "." not in v:
            continue
        if re.search(r"\b(?:section|chapter|article|paragraph|figure|table|page|annex|programme|program|project|phase|stage|level|tier|grade|class|type|model|version|period|round|lot|route|line|item|step|part)\s*$",
                     quote[max(0, m.start() - 30):m.start()], re.I):
            continue
        out.append({"text": v, "span": [m.start(), m.start() + len(v)],
                    "reason": "no_quantity_pattern_matched"})
    for m in re.finditer(r"[\u00bd\u2153\u2154\u00bc\u00be]|\bhalf\s+(?:a|an)\s+\w+|\btwo-thirds\b|\b\w+\s+million\s+pounds?\b", quote, re.I):
        if not any(s <= m.start() < e for s, e in covered):
            out.append({"text": m.group(0), "span": [m.start(), m.end()],
                        "reason": "fraction_or_spelled_currency_not_parsed"})
    # spelled fractions are quantities we do not parse: report them
    for m in re.finditer(r"\b(?:one|two|three|four|five|six|seven|eight|"
                         r"nine)\s+(?:thirds?|quarters?|fifths?|sixths?|"
                         r"eighths?|tenths?|halves|half)\b", quote, re.I):
        out.append({"text": m.group(0), "span": [m.start(), m.end()],
                    "reason": "spelled_fraction_not_parsed"})
    return out


# -------------------------------------------------------------- temporal

_TEMPORAL_RX = [
    ("deadline", re.compile(r"\bby\s+(20\d\d)\b", re.I)),
    ("deadline", re.compile(r"\bbefore\s+(20\d\d)\b", re.I)),
    ("start", re.compile(r"\bfrom\s+(20\d\d)\b", re.I)),
    ("until", re.compile(r"\buntil\s+(20\d\d)\b", re.I)),
    ("availability", re.compile(
        r"\b(?:available|ready|operational|delivered|complete[d]?|"
        r"in service)\b[^.;]{0,40}?\b(?:in|by|from)\s+(20\d\d)\b", re.I)),
    ("unavailability", re.compile(
        r"\b(?:not available|unavailable|delayed|not ready|"
        r"not operational)\b[^.;]{0,40}?\buntil\s+(20\d\d)\b", re.I)),
    ("range", re.compile(r"\b(20\d\d)\s*(?:-|–|to)\s*(20\d\d)\b")),
    ("year", re.compile(r"\b(20\d\d)\b")),
]

def parse_temporal_v2(quote):
    """Every stated time reference, classified. A deadline needs no
    unavailable-until partner to be recorded."""
    records, used = [], []
    for kind, rx in _TEMPORAL_RX:
        for m in rx.finditer(quote):
            if any(s <= m.start() < e for s, e in used) and kind == "year":
                continue
            rec = {"kind": kind, "text": m.group(0),
                   "span": [m.start(), m.end()]}
            if kind == "range":
                rec["year"], rec["year_end"] = int(m.group(1)), int(m.group(2))
            else:
                rec["year"] = int(m.group(1))
            records.append(rec)
            used.append((m.start(), m.end()))
    records.sort(key=lambda r: r["span"][0])
    return records


# ------------------------------------------------------------ claim layer

@dataclass
class BridgeClaim:
    claim_id: str
    doc_id: str
    quote: str
    page: int
    column: int
    kind: str
    typing_basis: str
    actor: object = None
    qualifications: list = field(default_factory=list)
    scope: dict = field(default_factory=dict)
    numeric: list = field(default_factory=list)
    numeric_unparsed: list = field(default_factory=list)
    temporal: list = field(default_factory=list)
    flags: list = field(default_factory=list)
    def to_dict(self): return asdict(self)
    @property
    def quote_hash(self):
        return hashlib.sha256(self.quote.encode()).hexdigest()



def parse_table_records(blocks):
    """Table semantics candidate layer: header-aware cell records with
    provenance. Candidate-only: never proof-eligible until independently
    validated, because header/row semantics can be misread.

    Header rows (labels, years, units) are never data: a header cell
    "Demand 2030 (MW)" contributes year=2030, unit=mw, role=demand to
    the cells below it, and is not itself a value. Unit/scale/currency
    may also be inherited from a preceding title block such as
    "Budget (£ million)". Every record carries row/col indices so an
    analyst can locate the exact cell."""
    records = []
    header = None
    table_id = 1
    _seen_data = False
    context = ""          # preceding title/heading text
    row_index = 0
    _UNIT_RX = r"(MWh|GWh|TWh|kWh|MW|GW|kW|tonnes?|kg|%|per cent|homes?|households?|jobs?|units?|vehicles?|beds?|places?)"
    for b in blocks:
        if b.kind != "table_row":
            if _seen_data:
                table_id += 1
                header = None
                _seen_data = False
            if b.text and len(b.text) <= 160:
                context = b.text
            continue
        cells = [c.strip() for c in b.text.split("|")]
        if len(cells) < 2 or all(re.fullmatch(r"[-: ]+", c or "-")
                                 for c in cells):
            continue
        row_index += 1
        body = cells[1:]
        pure_numeric = [bool(re.fullmatch(
            r"[£€$₹]?\(?-?\d[\d,.]*\)?\s*(?:%|MWh|GWh|TWh|kWh|MW|GW|kW|"
            r"tonnes?|kg|million|billion|thousand|bn|m|k)?[*†]?",
            c, re.I)) for c in body if c]
        # Header: no pure-numeric body cells, or every body cell is a
        # year/label. A second header row of bare units merges in.
        _body_digits = [re.sub(r"\b20\d\d\b", "", c) for c in body]
        is_header = (not any(pure_numeric)
                     and not any(re.search(r"\d", c)
                                 for c in _body_digits)) or all(
            re.fullmatch(r"(?:20\d\d\s*)?[A-Za-z][A-Za-z ()%]*", c)
            or re.fullmatch(r"20\d\d", c) for c in body if c)
        if is_header:
            if _seen_data:
                table_id += 1
                header = None
                _seen_data = False
            if header and all(re.fullmatch(
                    r"\(?(?:MW|GW|kW|MWh|GWh|TWh|kWh|%|£m|\$m|€m|"
                    r"tonnes?|kg|homes?|jobs?)\)?", c, re.I)
                    for c in body if c):
                header = [header[0]] + [
                    f"{h} {c}" for h, c in zip(header[1:], body)]
            else:
                header = cells
            continue
        ctx_unit = re.search(r"\((?:£|€|\$|₹)?\s*(million|billion|"
                             r"thousand)?\s*\)", context, re.I)
        ctx_cur = re.search(r"[£€$₹]", context)
        ctx_scale = None
        _cs = re.search(r"\b(million|billion|thousand)\b", context, re.I)
        if _cs and ("(" in context or "£" in context or "$" in context
                    or "€" in context):
            ctx_scale = _cs.group(1).lower()
        for i, cell in enumerate(body, start=1):
            if re.search(r"\d[eE][+-]?\d|0[xX][0-9a-fA-F]",
                         cell):
                continue  # scientific/hex: never truncate-parse
            if re.fullmatch(r"20\d\d", cell.strip()):
                continue  # bare year cell is a label
            _cell_parse = cell.strip()
            while _cell_parse.startswith("(") and _cell_parse.endswith(")"):
                _cell_parse = _cell_parse[1:-1].strip()
            _cell_parse = re.sub(r"\((\d[\d,.]*)\)", r"\1", _cell_parse)
            _cell_parse = re.sub(r"(\d+),(\d{1,2})(?=\s*(?:MW|GW|kW|%|$))",
                                 r"\1.\2", _cell_parse)
            m = re.search(r"(-?\d[\d,.]*)\s*(?:[-–]\s*\d[\d,.]*\s*)?" + _UNIT_RX + r"?", _cell_parse, re.I)
            if not m:
                continue
            # A bare year cell in a data row is a label, not a value,
            # unless the header says it is a quantity.
            col = header[i] if header and i < len(header) else f"column_{i}"
            year_m = re.search(r"\b(20\d\d)\b", col)
            unit_m = re.search(r"\(" + _UNIT_RX + r"\)", col, re.I) or \
                re.search(r"\b" + _UNIT_RX + r"\b", col, re.I)
            unit = (m.group(2) or (unit_m.group(1) if unit_m else None))
            unit = unit.lower().replace(" ", "") if unit else None
            if unit == "percent":
                unit = "%"
            role_src = f"{cells[0]} {col}"
            role = ("capacity" if re.search(
                        r"\b(cap|capacity|limit|maximum|ceiling)\b",
                        role_src, re.I)
                    else "demand" if re.search(
                        r"\b(demand|require\w*|need)\b", role_src, re.I)
                    else "allocation" if re.search(
                        r"\b(allocat\w*|funding|spend\w*|budget)\b",
                        role_src, re.I)
                    else "observation")
            _neg = cell.strip().startswith("(") and \
                cell.strip().endswith(")")
            _range = re.search(r"(\d[\d,.]*)\s*[-–]\s*(\d[\d,.]*)", cell)
            _bound = ("upper" if re.search(r"up to|at most|<|≤|max",
                                           cell, re.I)
                      else "lower" if re.search(r"at least|>|≥|min",
                                                cell, re.I)
                      else "exact")
            _scale_m = re.search(r"\b(million|billion|thousand|bn|m|k)\b",
                                 cell, re.I)
            _hdr_scale = re.search(
                r"\b(billion|million|thousand|bn|m|k)\b|"
                r"\((?:£|€|\$|₹)\s*(billion|million|thousand|bn|m|k)\)|"
                r"\((billion|million|thousand)\s*[£€$₹]\)", col, re.I)
            _col_cur = re.search(r"[£€$₹]", col)
            _cell_cur = re.search(r"[£€$₹]", cell)
            # Context scale/currency inherit only into currency or
            # genuinely unitless columns; any stated non-currency
            # unit (homes/units/vehicles/...) blocks both (v77).
            _col_words = set(re.findall(r"[a-z]+", col.lower()))
            _ctx_ok = bool(ctx_cur) and not unit and not unit_m \
                and _col_words <= {
                    "amount", "value", "cost", "spending", "budget",
                    "funding", "total", "figure", "figures", "year",
                    "column", "allocation", "expenditure", "outlay",
                    "per", "annum", "annual"}
            scale_word = (_scale_m.group(1).lower() if _scale_m
                          else next(g for g in _hdr_scale.groups()
                                    if g).lower()
                          if _hdr_scale else
                          ctx_scale if (ctx_cur and (
                              _col_cur or _ctx_ok))
                          else None)
            _cur_m = _cell_cur or _col_cur or \
                (ctx_cur if _ctx_ok else None)
            _stat = next((w for w in ("peak", "average", "median")
                          if w in col.lower() or w in cells[0].lower()),
                         None)
            try:
                value = float(m.group(1).replace(",", ""))
            except ValueError:
                continue
            if _neg:
                value = -abs(value)
            value_high = (float(_range.group(2).replace(",", ""))
                          if _range else None)
            scale = _SCALE.get(scale_word, 1.0) if scale_word else 1.0
            nv, nh, base_unit, _nc = _normalise(
                value * scale,
                value_high * scale if value_high is not None else None,
                unit, _cur_m.group(0) if _cur_m else None, None)
            import math as _math
            if not _math.isfinite(value) or not _math.isfinite(nv) \
                    or (nh is not None and not _math.isfinite(nh)):
                continue  # non-finite cell: candidate layer rejects
            _seen_data = True
            records.append({
                "table_id": table_id,
                "row_label": cells[0], "column_label": col,
                "row_index": row_index, "col_index": i,
                "year": int(year_m.group(1)) if year_m else None,
                "bound": _bound, "scale_word": scale_word,
                "currency": _cur_m.group(0) if _cur_m else None,
                "statistic": _stat, "cell_text": cell,
                "value": value, "value_high": value_high,
                "value_normalised": nv, "value_high_normalised": nh,
                "unit": unit, "unit_base": base_unit,
                "footnote_marker": bool(re.search(
                    r"\d[^\d]*[*†‡§#¹²³⁴⁵⁶⁷⁸⁹⁰]|"
                    r"\d\s*(?:[A-Za-z%£€$₹]+\s*)?"
                    r"(?:\[[^\]]*\]|\{[^}]*\}|\([^)]*\))\s*$|"
                    r"\d\s*\*\s*\w+\s*$|"
                    r"\d.*-\s*see\b|\d[a-z]\s*$|"
                    r"\d[^\d]*[\^~?]\d*\s*$",
                    cell, re.I)),
                "table_context": context,
                "role_candidate": role, "page": b.page,
                "column": b.column, "source_text": b.text,
                "proof_eligible": False,
                "note": "table semantics candidate-only"})
    return records


def extract_claims_v2(doc_id, text, *, max_claims=10000):
    """Layout blocks -> sentences -> typed, qualified claims.
    Furniture/table rows are preserved as flagged non-claims in the
    returned diagnostics, not merged into prose claims."""
    blocks = layout_blocks(text)
    claims, diagnostics = [], {"blocks": len(blocks), "furniture": 0,
                               "table_rows": 0, "headings": 0,
                               "preserved_non_claim_blocks": [],
                               "table_records": parse_table_records(blocks),
                               "extraction_coverage_complete": True}
    if diagnostics["table_records"] or any(b.kind == "table_row" for b in blocks):
        diagnostics["extraction_coverage_complete"] = False
        diagnostics["coverage_note"] = "table records are candidate-only; not proof-eligible"
    heading_scope = []
    _truncated = False
    for b in blocks:
        if _truncated:
            break
        if b.kind in ("furniture", "table_row", "heading"):
            diagnostics[{"furniture": "furniture", "table_row": "table_rows",
                         "heading": "headings"}[b.kind]] += 1
            diagnostics["preserved_non_claim_blocks"].append(b.to_dict())
            if b.kind == "heading":
                _hl = b.text.lower()
                if re.search(r"\b(appendix|annex)\b", _hl):
                    heading_scope = []
                elif "scotland yard" in _hl or "new england" in _hl:
                    heading_scope = []
                else:
                    heading_scope = [j for j in _JURISDICTIONS
                                     if re.search(r"\b" + re.escape(j) + r"\b", _hl)]
                    if "northern ireland" in heading_scope and "ireland" in heading_scope:
                        heading_scope.remove("ireland")
            continue
        # bullet/list items are separate claims, not one mega-claim
        pieces = re.split(r"\s*[•\u2022]\s*|\s+-\s+(?=[A-Z])", b.text)
        sentences = []
        for piece in pieces:
            if len(piece.strip()) >= 15 or (
                    len(piece.strip()) >= 8 and re.search(
                        r"[.!?]$", piece.strip())
                    and not re.search(r"\d", piece)):
                sentences += split_sentences_v2(piece)
            elif piece.strip():
                # Short list/dash fragments are context, never dropped.
                diagnostics["preserved_non_claim_blocks"].append(
                    {"page": b.page, "column": b.column,
                     "text": piece.strip(), "kind": "short_fragment",
                     "flags": ["context_fragment"]})
        # Preserve short fragments (framing labels like SAMPLE DATA)
        # as context; dropping them would clear proof context silently.
        for _frag in re.split(r"(?<=[.!?])\s+", b.text):
            _frag = _frag.strip()
            if _frag and len(_frag) < 15 and _frag not in sentences:
                diagnostics["preserved_non_claim_blocks"].append(
                    {"page": b.page, "column": b.column, "text": _frag,
                     "kind": "short_fragment", "flags": ["context_fragment"]})
        for sent in sentences:
            if len(claims) >= max_claims:
                # v176: no early return; shared accounting below
                # must run so emitter schema == verifier schema.
                diagnostics["truncated_at_max_claims"] = True
                diagnostics["extraction_coverage_complete"] = False
                diagnostics["coverage_note"] = "truncated at max_claims"
                _truncated = True
                break
            t = type_claim_v2(sent)
            numeric = parse_numeric_v2(sent, t["kind"])
            scope = extract_scope_v2(sent)
            _demonym = {"welsh":"wales","scottish":"scotland","english":"england",
                        "irish":"ireland","finnish":"finland","german":"germany"}
            _dem = [_demonym[w] for w in _demonym if re.search(r"\b"+w+r"\b", sent.lower())]
            if _dem and not scope.get("jurisdictions"):
                scope = dict(scope); scope["jurisdictions"] = _dem
                scope["jurisdiction"] = _dem[0] if len(_dem)==1 else None
            if heading_scope and not scope.get("jurisdictions"):
                scope = dict(scope); scope["jurisdictions"] = list(heading_scope)
                scope["jurisdiction"] = heading_scope[0] if len(heading_scope)==1 else None
                scope["jurisdiction_inherited_from_heading"] = True
            flags = []
            if sent not in text and re.sub(r"\s+", " ", sent) not in re.sub(r"\s+", " ", text):
                flags.append("quote_reconstructed_not_verbatim_in_source")
            if any((q + sent) in text or (sent + q) in text
                   for q in ('"', "'", "\u201c", "\u201d", "\u2018", "\u2019")):
                flags.append("quoted_assertion")
            claims.append(BridgeClaim(
                claim_id=f"{doc_id}-C{len(claims)+1:04d}", doc_id=doc_id,
                quote=sent, page=b.page, column=b.column,
                kind=t["kind"], typing_basis=t["basis"], actor=t["actor"],
                qualifications=extract_qualifications(sent),
                scope=scope, numeric=numeric,
                numeric_unparsed=numeric_unparsed(sent, numeric),
                temporal=parse_temporal_v2(sent), flags=flags))
    # Preserved blocks (bullet/heading/furniture) carrying a numeric
    # assertion are not extracted claims: coverage must say so (v60),
    # never report complete while an assertion vanishes.
    def _preserved_assertion(text):
        # Any assertion in a preserved block is not extracted as
        # a claim (v62/v79): quantity or assertion cue.
        return bool(re.search(
            r"\d|\b(?:one|two|three|four|five|six|seven|eight|nine|"
            r"ten|eleven|twelve|twenty|thirty|forty|fifty|sixty|"
            r"seventy|eighty|ninety|hundred|thousand|million|billion|"
            r"megawatts?|gigawatts?|kilowatts?|requires?|needs?|"
            r"capped at|limited to|exempt\w*|prohibited|banned|"
            r"must|shall|will|waived|lifted|abolished|fictional|"
            r"fiction|draft|superseded|repealed|hypothetical|"
            r"void|withdrawn|excused|grandfathered|loophole|"
            r"guidance only|ignored|may exceed|illustrative|cancell?ed|cancelling|optional(?:ly)?|samples?|scenarios?|indicative|un-?capped|voluntary|voluntarily|backup|alternatives?|shared|joint|peak|average|emergency|templates?|placeholders?|simulations?|assumptions?|advisory|advisories|provisional|consultation|satire|hoax|rumours?|rumors?|debunked|retracted|imaginary|pretend|fantasy|story|novel|game|trial|pilot|reserve|spare|surplus|virtual|gross|imports|carve-?outs?|derogations?|unlimited|unrestricted|unregulated|mock|dummy|fabricated|invented|notional|counterfactual|what-if|dry run|rehearsal|shadow|roleplay|make-believe|fictionalis(?:ed|ation)|fictionaliz(?:ed|ation))\b",
            text, re.I))
    def _benign_heading_block(_txt):
        if re.search(r"\d", str(_txt)) and not re.match(r"\s*(?:Appendix|Annex|Chapter|Section|Part)\b", str(_txt)):
            return False
        return bool(re.fullmatch(r"[A-Za-z0-9. ]+", str(_txt).strip())) and set(re.findall(r"[a-z]+", str(_txt).lower())) <= {"appendix","annex","chapter","section","part","contents","introduction","summary","overview","background","scotland","wales","england","ireland","finland","germany","singapore","india","australia","canada","japan","france","energy","defence","defense","strategy","plan","report","policy","budget","health","transport","housing","climate","industrial","national","uk","united","kingdom","harbour","harbor","grid","capacity","a"}
    _pres_assert = [b for b in diagnostics["preserved_non_claim_blocks"]
                    if _preserved_assertion(b.get("text", "")) and not _benign_heading_block(b.get("text", ""))]
    if _pres_assert:
        diagnostics["extraction_coverage_complete"] = False
        diagnostics["coverage_note"] = ("preserved non-claim blocks contain "
                                        "assertions not extracted")
        diagnostics["preserved_assertion_blocks"] = len(_pres_assert)
    if any("oversized_unbroken_token" in str(b.get("flags", ""))
           for b in diagnostics["preserved_non_claim_blocks"]):
        diagnostics["extraction_coverage_complete"] = False
        diagnostics["coverage_note"] = "oversized token truncated for layout"
    _seen_pres, _dedup_pres = set(), []
    for _b in diagnostics["preserved_non_claim_blocks"]:
        _k = (_b.get("text"), _b.get("kind"))
        if _k in _seen_pres and _b.get("kind") not in (
                "table_row", "furniture"):
            continue
        _seen_pres.add(_k); _dedup_pres.append(_b)
    diagnostics["blocks"] = max(
        0, diagnostics["blocks"] - (
            len(diagnostics["preserved_non_claim_blocks"])
            - len(_dedup_pres)))
    diagnostics["preserved_non_claim_blocks"] = _dedup_pres
    diagnostics["preserved_assertion_blocks"] = sum(
        1 for b in _dedup_pres
        if _preserved_assertion(b.get("text", "")) and not _benign_heading_block(b.get("text", "")))
    # Counts bind to preserved identities (v78): deduped counts.
    diagnostics["headings"] = sum(
        1 for b in _dedup_pres if b.get("kind") == "heading")
    diagnostics["furniture"] = sum(
        1 for b in _dedup_pres if b.get("kind") == "furniture")
    diagnostics["table_rows"] = sum(
        1 for b in _dedup_pres if b.get("kind") == "table_row")
    diagnostics["reconstructed_claim_ids"] = [
        c.claim_id for c in claims
        if any("quote_reconstructed" in f for f in c.flags)]
    if diagnostics.get("truncated_at_max_claims"):
        diagnostics["extraction_coverage_complete"] = False
        diagnostics["coverage_note"] = "truncated at max_claims"
        _notes = list(diagnostics.get("coverage_notes", []))
        if "truncated at max_claims" not in _notes:
            _notes.append("truncated at max_claims")
        diagnostics["coverage_notes"] = _notes
    if any(len(c.numeric) >= 200 for c in claims):
        diagnostics["extraction_coverage_complete"] = False
        diagnostics["coverage_note"] = ("numeric records per claim capped "
                                        "at 200; see diagnostics")
    _unique_claims = len({c.quote for c in claims})
    diagnostics["blocks"] = max(
        _unique_claims, diagnostics["blocks"]
        - (len(claims) - _unique_claims))
    diagnostics["claims"] = _unique_claims
    if any(re.search(r"\b(?:hypothetical|illustrative|example|"
                     r"fictional|sample|scenario)\b[^.]*\b"
                     r"(?:requires?|capped at)\b", c.quote, re.I)
           for c in claims):
        diagnostics["extraction_coverage_complete"] = False
        diagnostics["coverage_note"] = (
            "framing header merged into claim; coverage incomplete")
    if any(c.numeric_unparsed for c in claims):
        diagnostics["extraction_coverage_complete"] = False
        diagnostics["coverage_note"] = "numeric fragments unparsed; see numeric_unparsed"
    if any("\u0370" <= ch <= "\u03ff" or "\u0400" <= ch <= "\u04ff" or "\u0530" <= ch <= "\u058f" or "\u0590" <= ch <= "\u05ff" or "\u0900" <= ch <= "\u097f" or "\u4e00" <= ch <= "\u9fff" or "\u0600" <= ch <= "\u06ff" or "\u3040" <= ch <= "\u30ff" or "\uac00" <= ch <= "\ud7af" for ch in text):
        diagnostics["extraction_coverage_complete"] = False
        diagnostics["coverage_note"] = "non-Latin script present; extraction not validated for it"
        diagnostics["non_latin_script_present"] = True
    return claims, diagnostics


# ------------------------------------------------------- graph extraction
# Edges only from explicit intra-sentence syntax. Each rule names the
# verb pattern that fired so an auditor can reject the edge.

_RELATION_RULES = [
    (EdgeKind.ENABLES, re.compile(r"\b(?:enables?|unlocks?)\b", re.I), "forward"),
    (EdgeKind.CAUSES, re.compile(
        r"\b(?:causes?|caused(?! by)|leads? to|led to|results? in|resulted in|drives?|drove)\b", re.I), "forward"),
    (EdgeKind.CAUSES, re.compile(
        r"\b(?:caused by|because of|due to|result of)\b", re.I), "reverse"),
    (EdgeKind.ENABLES, re.compile(r"\b(?:enabled by|made possible by)\b", re.I), "reverse"),
    (EdgeKind.SUPPORTS, re.compile(r"\b(?:funded by|financed by|backed by)\b", re.I), "reverse"),
    (EdgeKind.PRODUCES, re.compile(r"\b(?:provided by|delivered by|produced by)\b", re.I), "reverse"),
    (EdgeKind.CONSTRAINS, re.compile(r"\b(?:limited by|constrained by|restricted by)\b", re.I), "reverse"),
    (EdgeKind.PRODUCES, re.compile(
        r"\b(?:produces?|generates?|delivers?|creates?|provides?)\b", re.I), "forward"),
    (EdgeKind.USES, re.compile(r"\b(?:using|by means of)\b", re.I), "forward"),
    (EdgeKind.SUPPORTS, re.compile(
        r"\b(?:supports?|funds?|finances?|backs?)\b", re.I), "forward"),
    (EdgeKind.BLOCKS, re.compile(
        r"\b(?:blocks?|prevents?|stops?|barriers? to|obstacles? to)\b", re.I), "forward"),
    (EdgeKind.CONSTRAINS, re.compile(
        r"\b(?:constrains?|limits?|capped at|limited to|restricts?|"
        r"ceiling on)\b", re.I), "forward"),
]
_DEPENDENCY_RX = re.compile(
    r"\b(?:depends? on|dependent on|reliant on|relies on|requires?)\s+"
    r"(?:the\s+|a\s+|an\s+)?([a-z][a-z\- ]{2,50}?)(?:[.,;]|$|\s+to\b)", re.I)
_PURPOSE_RX = re.compile(
    r"^\s*(?:in order\s+)?to\s+([a-z][^,.;]{3,80}),", re.I)
_EXCEPTION_RX = re.compile(
    r"\b(?:unless|except(?:ing)?|other than)\b\s*([^.;]{3,100})", re.I)
_NEGATION = re.compile(
    r"\b(?:not|never|no longer|does not|do not|did not|will not|would not|"
    r"cannot|can not|could not|fails? to|failed to|without|no|none|nothing|"
    r"nobody|neither|refuses? to|refused to|declines? to|declined to|"
    r"unable to|ceased to|ceases to|stopped|rarely|hardly|scarcely|"
    r"no longer|not able to)\b|n't\b", re.I)
# Shared with formal.epistemic_status (v6, P0-2): any subject + report
# verb, all tenses, plus evidential adverbs. One pattern, no drift
# between the numeric gate and the relation gate.
from .formal import ATTRIBUTION_RX as _ATTRIBUTION
_NON_ASSERTED_RELATION = re.compile(
    r"\b(?:allegedly|reportedly|purportedly|supposedly|probably|"
    r"possibly|presumably)\b|\b(?:likely|unlikely)\s+to\b|"
    r"\b(?:plans?|planned|planning|proposes?|proposed)\s+to\b|"
    r"\b(?:is|are|was|were)\s+(?:set|due|scheduled|poised)\s+to\b|"
    r"\bshould\b", re.I)
_EVIDENTIAL_NEGATION = re.compile(
    r"\bno evidence (?:shows?|suggests?|indicates?|supports?)\b|"
    r"\bno (?:proof|indication) (?:that|of)\b|"
    r"\bnot (?:proven|established|demonstrated)\b", re.I)
_DENIAL = re.compile(
    r"\b(?:rejects?|rejected|denies|denied|disputes?|dismisses?|"
    r"not (?:true|correct|the case))\b", re.I)
_CONDITIONAL = re.compile(
    r"\b(?:if|would|could|might|may|subject to|provided that|depending on|"
    r"in the event|when funding|when .* arrives|in a drought|in an emergency|"
    r"is to|are to|was to|promised|in the minister's words|in .*'s words|"
    r"cancelled|canceled|was cancelled)\b", re.I)

_KIND_NODE = {"target": NodeKind.OBJECTIVE, "commitment": NodeKind.OBJECTIVE,
              "instrument": NodeKind.INSTRUMENT,
              "constraint": NodeKind.CONSTRAINT,
              "assumption": NodeKind.ASSUMPTION}


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def _scope_of(claim):
    # Graph scope validity comes from the formal validity layer only
    # (v6, P2-2): incidental/deadline/review years do not become a
    # validity window, and a stated range keeps both endpoints, so
    # the kernel surface cannot contradict the proof surface on
    # range validity.
    from .formal import validity_from_quote
    v = validity_from_quote(claim.quote)
    return Scope(
        actor_id=_slug(claim.actor) if claim.actor else None,
        jurisdiction=claim.scope.get("jurisdiction"),
        population=claim.scope.get("population"),
        valid_from=date(v.start, 1, 1).toordinal() if v.start else None,
        valid_to=date(v.end, 12, 31).toordinal() if v.end else None,
        tags=frozenset(q["kind"] for q in claim.qualifications))


def _blocking_qualification(claim):
    return any(q["kind"] in ("condition", "exception", "hedge")
               and not re.search(r"\b(?:aim|seek|intend)", q["text"], re.I)
               for q in claim.qualifications)


def _numeric_eligible(dc, dr, cc, cr, cap_values):
    """Progress 52: eligibility is the formal proof obligation set
    (typed propositions, interval semantics, epistemic status,
    temporal validity). Arithmetic alone never decides."""
    from .formal import prove_numeric_verdict, typed_propositions
    def _typed(claim):
        cache = _numeric_eligible._cache
        _k = (claim.claim_id, claim.quote_hash)
        if _k not in cache:
            if len(cache) > 20000:
                cache.clear()
            cache[_k] = typed_propositions(claim)
        return cache[_k]
    dprops = [p for p in _typed(dc)
              if p.resource_key == dr.get("resource_key")
              and p.predicate == "demand"]
    cprops = [p for p in _typed(cc)
              if p.resource_key == cr.get("resource_key")
              and p.predicate == "capacity"]
    if not dprops or not cprops:
        return False, ["typed_proposition_missing"]
    proof = prove_numeric_verdict(
        dprops[0], cprops[0],
        capacity_ambiguous=len(set(cap_values)) > 1)
    return proof.verdict == "proven_violated", list(proof.unresolved_obligations)

_numeric_eligible._cache = {}


def build_graph_v2(claims, context_texts=None):
    """Claims -> PolicyGraph. Edges only from explicit syntax that
    survives negation/attribution/conditionality gates (P0-B);
    blocked relations are preserved in the audit. Numeric capacity/
    consumes/conflict structure is emitted only for eligible pairs
    (P0-A), so the kernel cannot manufacture a VIOLATED verdict from
    mismatched resources, scopes, ranges or ambiguous caps."""
    if len({c.claim_id for c in claims}) != len(claims):
        raise ValueError("duplicate claim_id in bridge input")
    nodes, edges, audit = {}, [], []
    def add_node(node):
        old = nodes.get(node.id)
        if old is None:
            nodes[node.id] = node
        else:
            ev = tuple({e.evidence_id: e for e in old.evidence + node.evidence}.values())
            nodes[node.id] = Node(old.id, old.kind, old.label, old.scope,
                                  ev, dict(old.attributes))
        return node.id
    def ev(claim):
        return (EvidenceRef(claim.claim_id, claim.doc_id,
                            f"page {claim.page}", claim.quote_hash),)
    def add_edge(src, tgt, kind, claim, rule, polarity=0,
                 modality=Modality.UNKNOWN, attrs=None, extra_evidence=(),
                 extra_quote=None):
        eid = f"E{len(edges)+1:05d}-{kind.value}"
        edges.append(Edge(eid, src, tgt, kind, polarity=polarity,
                          modality=modality, scope=_scope_of(claim),
                          evidence=ev(claim) + tuple(extra_evidence),
                          attributes=attrs or {}))
        entry = {"edge_id": eid, "kind": kind.value, "source": src,
                 "target": tgt, "claim_id": claim.claim_id,
                 "rule": rule, "quote": claim.quote}
        if extra_quote:
            entry["counterpart_quote"] = extra_quote
        audit.append(entry)
        return eid
    def blocked(claim, kind, rule, reason):
        audit.append({"edge_id": None, "kind": kind.value,
                      "source": claim.claim_id, "target": None,
                      "claim_id": claim.claim_id, "rule": rule,
                      "quote": claim.quote, "blocked_reason": reason})

    # Precompute eligible numeric pairs and ambiguous capacities.
    by_key = {}
    for c in claims:
        for rec in c.numeric:
            if rec.get("resource_key") and rec["role"] in ("demand", "capacity"):
                by_key.setdefault(rec["resource_key"], []).append((c, rec))
    eligible = []          # (dc, dr, cc, cr)
    ambiguous_keys = set()
    for key, items in by_key.items():
        caps = [(c, r) for c, r in items if r["role"] == "capacity"]
        cap_vals = [r["value_normalised"] for _, r in caps]
        if len(set(cap_vals)) > 1:
            ambiguous_keys.add(key)
        _demands = sorted(
            [(c, r) for c, r in items if r["role"] == "demand"],
            key=lambda x: -x[1]["value_normalised"])[:50]
        _caps_sorted = sorted(
            caps, key=lambda x: x[1]["value_normalised"])[:50]
        if len(items) > len(_demands) + len(_caps_sorted):
            audit.append({"edge_id": None, "kind": "conflicts_with",
                          "source": key, "target": None,
                          "claim_id": None,
                          "rule": "numeric_pair_budget",
                          "quote": "",
                          "blocked_reason":
                          ["numeric_pairs_bounded_top50_each_side"]})
        # One conservative defeater scan per resource key (union of
        # pair quotes excluded); any defeater blocks the key's
        # eligible pairs. Fail-closed, and avoids O(pairs x context).
        from .formal import context_defeaters as _cd
        _ctx = context_texts if context_texts is not None else \
            [c.quote for c in claims]
        _key_defeaters = _cd(
            _ctx, [c.quote for c, _ in items], key,
            participants=[c.actor for c, _ in items if c.actor])
        for dc, dr in _demands:
            for cc, cr in _caps_sorted:
                if dc.claim_id == cc.claim_id:
                    continue
                _cr_hi = cr["value_high_normalised"] if cr["value_high_normalised"] is not None else cr["value_normalised"]
                if dr["value_normalised"] <= _cr_hi:
                    continue  # cannot prove; no blocked audit emitted
                ok, reasons = _numeric_eligible(dc, dr, cc, cr, cap_vals)
                if ok and _key_defeaters:
                    ok, reasons = False, ["document_level_defeater_present"]
                if ok:
                    eligible.append((dc, dr, cc, cr))
                elif dr["value_normalised"] > (cr["value_high_normalised"]
                                               if cr["value_high_normalised"] is not None
                                               else cr["value_normalised"]):
                    audit.append({"edge_id": None, "kind": "conflicts_with",
                                  "source": dc.claim_id, "target": cc.claim_id,
                                  "claim_id": dc.claim_id,
                                  "rule": "numeric_candidate_blocked",
                                  "quote": dc.quote,
                                  "counterpart_quote": cc.quote,
                                  "blocked_reason": reasons})
    eligible_demand_ids = {id(dr) for _, dr, _, _ in eligible}
    eligible_cap_ids = {id(cr) for _, _, _, cr in eligible}

    for c in claims:
        nid = add_node(Node(c.claim_id, _KIND_NODE.get(c.kind, NodeKind.CLAIM),
                            c.quote[:120], _scope_of(c), ev(c),
                            {"kind": c.kind, "basis": c.typing_basis,
                             "qualifications": [q["text"] for q in c.qualifications]}))
        _gate_blocked = bool(re.search(r"\b(in a fable|in the fable|fable|fairy tale|parody|minister's telling|in .* telling|were .* to arrive|once .* arrives|after .* arrives|unclear whether|in theory|better world|good day|in name only|will enable|will cause|will fund|fictional|depends on nothing|caused .* in (?:19|20)\d\d)\b", c.quote, re.I)
            or re.match(r"\s*(?:fund|support|enable|deliver)\b[^.]*\bplease\b", c.quote, re.I)
            or _ATTRIBUTION.search(c.quote) or _DENIAL.search(c.quote)
            or _EVIDENTIAL_NEGATION.search(c.quote)
            or re.search(r"\?\s*$|^\s*(?:suppose|imagine|consider)\b", c.quote, re.I)
            or re.search(r"\b(?:in the novel|in the fiction|fictional|no longer|stopped|ceased)\b", c.quote, re.I)
            or re.match(r"\s*(?:no|none|nothing|nobody|neither)\b", c.quote, re.I))
        if c.actor and not _gate_blocked:
            aid = add_node(Node("actor:" + _slug(c.actor), NodeKind.ACTOR,
                                c.actor, evidence=ev(c)))
            kind = (EdgeKind.PURSUES if c.kind in ("target", "commitment")
                    else EdgeKind.OWNS if c.kind == "instrument"
                    else EdgeKind.GOVERNS)
            add_edge(aid, nid, kind, c, "stated_actor")
        for rec in c.numeric:
            if not rec.get("resource"):
                continue
            rid = add_node(Node("resource:" + _slug(rec["resource_key"] or rec["resource"]),
                                NodeKind.RESOURCE, rec["resource"], _scope_of(c), ev(c),
                                {"unit": rec["unit"], "unit_base": rec["unit_base"],
                                 "currency": rec["currency"],
                                 "resource_key": rec["resource_key"]}))
            _num_blocked = _gate_blocked or bool(_NEGATION.search(c.quote)) or bool(re.search(r"\b(aims? to|will not|not capped|critics say)\b", c.quote, re.I))
            if rec["role"] == "demand" and id(rec) in eligible_demand_ids:
                # Eligible pairs have proven validity on both sides;
                # the kernel window is that validity, not incidental
                # years (v6, P2-2 reconciliation).
                from .formal import validity_from_quote
                _v = validity_from_quote(c.quote)
                attrs = {"amount": rec["value_normalised"],
                         "start": date(_v.start, 1, 1).toordinal(),
                         "end": date(_v.end, 12, 31).toordinal() + 1}
                add_edge(nid, rid, EdgeKind.CONSUMES, c, "numeric_demand_eligible",
                         attrs=attrs)
            elif rec["role"] == "capacity":
                if id(rec) in eligible_cap_ids:
                    old = nodes[rid]
                    cap_attrs = dict(old.attributes)
                    cap_attrs["capacity"] = rec["value_normalised"]
                    from .formal import validity_from_quote
                    _v = validity_from_quote(c.quote)
                    cap_attrs["capacity_start"] = date(_v.start, 1, 1).toordinal()
                    cap_attrs["capacity_end"] = date(_v.end, 12, 31).toordinal() + 1
                    nodes[rid] = Node(old.id, old.kind, old.label, old.scope,
                                      old.evidence, cap_attrs)
                elif rec.get("resource_key") in ambiguous_keys:
                    old = nodes[rid]
                    cap_attrs = dict(old.attributes)
                    cap_attrs["capacity_ambiguous"] = True
                    cap_attrs.pop("capacity", None)
                    nodes[rid] = Node(old.id, old.kind, old.label, old.scope,
                                      old.evidence, cap_attrs)
                if not _num_blocked:
                    add_edge(nid, rid, EdgeKind.CONSTRAINS, c, "numeric_capacity")
            elif rec["role"] == "target" and not _num_blocked:
                add_edge(nid, rid, EdgeKind.PRODUCES, c, "numeric_target", polarity=1)
        for t in c.temporal:
            if t["kind"] in ("deadline", "availability", "unavailability"):
                eid_node = add_node(Node(
                    f"event:{c.claim_id}:{t['kind']}:{t['year']}",
                    NodeKind.EVENT, t["text"], _scope_of(c), ev(c),
                    {"year": t["year"], "temporal_kind": t["kind"]}))
                add_edge(nid, eid_node, EdgeKind.PRECEDES, c, "stated_temporal")
        for m in ([] if _gate_blocked or re.match(r"\s*no\s+exemption\b", c.quote, re.I)
                  else _EXCEPTION_RX.finditer(c.quote)):
            xid = add_node(Node(f"exception:{c.claim_id}:{_slug(m.group(1))}",
                                NodeKind.EXCEPTION, m.group(0)[:120],
                                _scope_of(c), ev(c)))
            add_edge(xid, nid, EdgeKind.EXEMPTS, c, "exception_clause")
        from .formal import epistemic_status as _epi
        attributed = bool(re.search(r"\b(used to|will fund|will support|in a world where|whisper|in the story|question is whether|idea that|baseless|must fund|required to fund|funds no|funds nothing|depends on no|requires no)\b", c.quote, re.I)
                          or _ATTRIBUTION.search(c.quote)
                          or _NON_ASSERTED_RELATION.search(c.quote)
                          or re.search(r"\bneither\b[^.;]*\bnor\b", c.quote, re.I)
                          or re.search(r"\b(?:evidence|conclusion|claim|finding)\b[^.;]{0,40}\bthat\b", c.quote, re.I)
                          or not _epi(c.quote)["asserted"])
        denied = bool(_DENIAL.search(c.quote))
        conditional = bool(_CONDITIONAL.search(c.quote))
        for m in _DEPENDENCY_RX.finditer(c.quote):
            if _NEGATION.search(c.quote[max(0, m.start() - 40):m.start()]):
                blocked(c, EdgeKind.DEPENDS_ON, "explicit_dependency", "negated")
                continue
            if attributed or denied:
                blocked(c, EdgeKind.DEPENDS_ON, "explicit_dependency",
                        "attributed_or_denied")
                continue
            obj = m.group(1).strip()
            if obj.lower().startswith(("whether","if ","how ","when ")):
                blocked(c, EdgeKind.DEPENDS_ON, "explicit_dependency", "proposition_not_dependency"); continue
            if len(obj.split()) > 8:
                continue
            did = add_node(Node("dependency:" + _slug(obj),
                                NodeKind.MECHANISM, obj, _scope_of(c), ev(c)))
            add_edge(nid, did, EdgeKind.DEPENDS_ON, c, "explicit_dependency",
                     modality=Modality.OPTIONAL if conditional else Modality.REQUIRED)
        pm = _PURPOSE_RX.search(c.quote)
        if pm and c.kind in ("instrument", "commitment") and not conditional \
                and not attributed and not denied:
            oid = add_node(Node("objective:" + _slug(pm.group(1)),
                                NodeKind.OBJECTIVE, pm.group(1), _scope_of(c), ev(c)))
            add_edge(nid, oid, EdgeKind.ENABLES, c, "purpose_clause", polarity=1)
        # All explicit relations, in textual order (not rule order).
        matches = []
        for kind, rx, direction in _RELATION_RULES:
            for m in rx.finditer(c.quote):
                matches.append((m.start(), kind, m, direction))
        matches.sort(key=lambda x: x[0])
        seen_rel = set()
        for _extra in matches[12:]:
            blocked(c, _extra[1], "explicit_verb", "relation_cap_exceeded_audited")
        for _, kind, m, direction in matches[:12]:
            rule = f"explicit_verb:{m.group(0).lower()}"
            if _EVIDENTIAL_NEGATION.search(c.quote):
                blocked(c, kind, rule, "evidential_negation_not_factual")
                continue
            if conditional:
                blocked(c, kind, rule, "conditional_or_hypothetical"); continue
            if attributed or denied:
                blocked(c, kind, rule, "attributed_or_denied"); continue
            clause_before = c.quote[max(0, m.start() - 80):m.start()]
            # clause-local negation: split on sentence, semicolon and
            # contrastive 'but' so compound polarity keeps the true
            # second relation ("does not enable X but causes Y")
            clause_before = re.split(r"[.;]|\bbut\b", clause_before)[-1]
            if _NEGATION.search(clause_before):
                blocked(c, kind, rule, "negated"); continue
            if m.group(0).lower() in ("blocks","limits","prevents","funds","supports") and re.match(
                    r"\s+(?:prevent|prevents|are|is|were|was|discussed)\b", c.quote[m.end():], re.I):
                blocked(c, kind, rule, "noun_not_verb"); continue
            if re.search(r"\bthat\s+[^.;]{0,60}$", c.quote[max(0,m.start()-70):m.start()], re.I) and re.search(r"\b(?:cancelled|canceled|closed|ended)\b", c.quote, re.I):
                blocked(c, kind, rule, "relative_clause_dead_subject"); continue
            tail0 = c.quote[m.end():m.end() + 30]
            if re.match(r"\s+(?:not|no|nothing|none|nobody)\b", tail0, re.I):
                blocked(c, kind, rule, "negated_object"); continue
            if re.search(r"\b(?:are|is|was|were|be|been)\s+$",
                         c.quote[max(0, m.start() - 20):m.start()], re.I) \
                    and direction == "forward":
                blocked(c, kind, rule, "passive_voice_direction_unproven")
                continue
            tail = c.quote[m.end():].strip()
            om = re.match(r"(?:the\s+|a\s+|an\s+)?([a-z][a-z\- ]{2,50}?)"
                          r"(?:[.,;]|$|\s+(?:by|in|for|to|through|and|but|"
                          r"while|across|over)\b)", tail, re.I)
            if not om or len(om.group(1).split()) > 8:
                continue
            obj = om.group(1).strip()
            if obj.lower() in ("it", "this", "that", "them", "operators",
                               "people", "users"):
                continue
            if (kind, _slug(obj), direction) in seen_rel:
                continue
            seen_rel.add((kind, _slug(obj), direction))
            nkind = (NodeKind.OUTCOME if kind in (EdgeKind.CAUSES,
                     EdgeKind.PRODUCES, EdgeKind.ENABLES)
                     else NodeKind.MECHANISM)
            oid = add_node(Node(f"{nkind.value}:" + _slug(obj), nkind, obj,
                                _scope_of(c), ev(c)))
            if oid == nid:
                continue
            pol = -1 if kind in (EdgeKind.BLOCKS, EdgeKind.CONSTRAINS) else 1
            if direction == "reverse":
                add_edge(oid, nid, kind, c, rule + ":reverse", polarity=pol)
            else:
                add_edge(nid, oid, kind, c, rule, polarity=pol)

    for dc, dr, cc, cr in eligible:
        add_edge(dc.claim_id, cc.claim_id, EdgeKind.CONFLICTS_WITH, dc,
                 "numeric_demand_exceeds_capacity_eligible",
                 attrs={"demand_normalised": dr["value_normalised"],
                        "capacity_normalised": cr["value_normalised"],
                        "resource_key": dr["resource_key"]},
                 extra_evidence=ev(cc), extra_quote=cc.quote)
    graph = PolicyGraph(nodes.values(), edges)
    return graph, audit


# --------------------------------------------------- hypothesis control

_STOP = set("""the a an and or of to in for on with by from as at is are
was were be been will would shall should must can could may might this
that these those it its their they we our government department policy
programme program strategy plan plans support supports ensure ensuring
including include includes also which where when through under over
into within across new other more most such than then there here
identified where defence defense energy security national public
general overall key important major significant""".split())

def specific_tokens(quote):
    toks = re.findall(r"[a-z][a-z\-]{3,}", quote.lower())
    return {t for t in toks if t not in _STOP}

def _entities(quote):
    return {m.group(0).lower() for m in re.finditer(
        r"\b(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+|[A-Z]{2,6})\b", quote)}


def generate_hypotheses_v2(claims, *, per_claim_cap=5, max_returned=200,
                           max_suppression_audit=2_000_000):
    """Ranked, bounded tension candidates (P0-D). Linked pairs are
    generated from a token/entity inverted index, not by
    materialising all pairs. The audit preserves EVERY suppressed
    weak-link pair and every capped pair identity (full lists, not
    examples), plus the cap parameters. A pair needs >=2 shared
    specific tokens or a shared named entity plus >=1 specific token."""
    for _name, _val in (("per_claim_cap", per_claim_cap),
                        ("max_returned", max_returned),
                        ("max_suppression_audit", max_suppression_audit)):
        if not isinstance(_val, int) or isinstance(_val, bool) or _val < 0:
            raise ValueError(f"{_name} must be a non-negative integer")
    aims = [c for c in claims if c.kind in ("target", "commitment")]
    cons = [c for c in claims if c.kind == "constraint"]
    seen, dupes, uniq = {}, [], []
    for c in claims:
        key = re.sub(r"\W+", " ", c.quote.lower()).strip()
        if key in seen:
            dupes.append({"claim_id": c.claim_id, "duplicate_of": seen[key],
                          "page": c.page, "doc_id": c.doc_id})
        else:
            seen[key] = c.claim_id; uniq.append(c)
    aim_ids = {c.claim_id for c in aims}; con_ids = {c.claim_id for c in cons}
    pool = [c for c in uniq if c.claim_id in aim_ids | con_ids]
    by_id = {c.claim_id: c for c in pool}
    toks = {c.claim_id: specific_tokens(c.quote) for c in pool}
    ents = {c.claim_id: _entities(c.quote) for c in pool}
    # inverted index over constraint claims
    index = {}
    for c in pool:
        if c.kind != "constraint":
            continue
        for t in toks[c.claim_id]:
            index.setdefault(("tok", t), []).append(c.claim_id)
        for e in ents[c.claim_id]:
            index.setdefault(("ent", e), []).append(c.claim_id)
    candidate_pairs = set()
    for c in pool:
        if c.kind not in ("target", "commitment"):
            continue
        hits = {}
        for t in toks[c.claim_id]:
            for cid in index.get(("tok", t), ()):
                hits.setdefault(cid, [set(), set()])[0].add(t)
        for e in ents[c.claim_id]:
            for cid in index.get(("ent", e), ()):
                hits.setdefault(cid, [set(), set()])[1].add(e)
        for cid, (shared, shared_ent) in hits.items():
            if len(shared) >= 2 or (shared_ent and shared):
                candidate_pairs.add((c.claim_id, cid))
    raw = []
    for aid, cid in candidate_pairs:
        a, b = by_id[aid], by_id[cid]
        shared = toks[aid] & toks[cid]
        shared_ent = ents[aid] & ents[cid]
        score = len(shared) + 2 * len(shared_ent)
        if a.actor and b.actor and a.actor == b.actor:
            score += 1
        if jurisdictions_overlap(a.scope.get("jurisdictions"),
                                 b.scope.get("jurisdictions")) is True:
            score += 1
        raw.append({"pair": sorted([aid, cid]),
                    "shared_specific_tokens": sorted(shared),
                    "shared_entities": sorted(shared_ent), "score": score,
                    "quotes": {aid: a.quote, cid: b.quote}})
    raw.sort(key=lambda h: (-h["score"], h["pair"]))
    kept, degree, capped = [], {}, []
    for h in raw:
        if any(degree.get(cid, 0) >= per_claim_cap for cid in h["pair"]):
            capped.append({**h, "reason": "per_claim_hub_cap"}); continue
        if len(kept) >= max_returned:
            capped.append({**h, "reason": "max_returned_cap"}); continue
        kept.append(h)
        for cid in h["pair"]:
            degree[cid] = degree.get(cid, 0) + 1
    for i, h in enumerate(kept, 1):
        h["hypothesis_id"] = f"H{i:04d}"
        h["status"] = "candidate_only"
        h["competing_reading"] = ("compatible: constraint may bound a "
                                  "different scope, period or mechanism "
                                  "than the aim")
    # Full weak-link identity list: every aim/constraint cross pair not
    # linked. (Identity preservation is inherently O(cross pairs) in
    # output size; generation of linked pairs above is index-bounded.)
    linked = {tuple(h["pair"]) for h in raw}
    _cross = len([c for c in pool if c.kind in ("target", "commitment")]) * \
        len([c for c in pool if c.kind == "constraint"])
    if _cross > max_suppression_audit:
        raise ValueError(
            f"suppression audit contract exceeded: {_cross} cross pairs "
            f"> max_suppression_audit={max_suppression_audit}; refusing "
            "to silently truncate audit identities")
    suppressed = []
    uniq_aims = [c for c in pool if c.kind in ("target", "commitment")]
    uniq_cons = [c for c in pool if c.kind == "constraint"]
    for a in uniq_aims:
        for b in uniq_cons:
            pair = sorted([a.claim_id, b.claim_id])
            if tuple(pair) not in linked:
                suppressed.append({"pair": pair,
                                   "reason": "insufficient_specific_link",
                                   "shared": sorted(toks[a.claim_id] &
                                                    toks[b.claim_id])})
    audit = {"parameters": {"per_claim_cap": per_claim_cap,
                            "max_returned": max_returned},
             "raw_pairs_considered": len(raw) + len(suppressed),
             "linked_pairs": len(raw), "returned": len(kept),
             "suppressed_weak_link": len(suppressed),
             "suppressed_by_cap": len(capped),
             "near_duplicates": dupes,
             "suppressed_pairs": suppressed,
             "capped_pairs": capped}
    return kept, audit


# ------------------------------------------------ adversarial verification

def _valid_independent_evidence(evidence, hypothesis, a, b,
                                source_registry=None):
    """Progress 52: survival requires a source registry verifying
    source hash, locator resolution and quote containment. Without a
    registry independent-evidence verification is unavailable and no
    object -- however well-formed -- counts."""
    valid, invalid = [], []
    pair_tokens = specific_tokens(a.quote) | specific_tokens(b.quote)
    for e in evidence:
        if source_registry is None:
            invalid.append({
                "evidence_id": e.get("evidence_id") if isinstance(e, dict) else None,
                "reasons": ["source_registry_unavailable_verification_disabled"]})
            continue
        res = source_registry.verify(
            e, pair_quotes=(a.quote, b.quote),
            pair_source_ids=(a.doc_id, b.doc_id),
            relevance_tokens=pair_tokens)
        if res["valid"]:
            valid.append({"evidence_id": e.get("evidence_id"),
                          "source_id": res["source_id"],
                          "source_hash": res["source_hash"],
                          "locator": res["locator"],
                          "quote_hash": e.get("quote_hash")})
        else:
            invalid.append({
                "evidence_id": e.get("evidence_id") if isinstance(e, dict) else None,
                "reasons": res["reasons"]})
    return valid, invalid

def verify_hypothesis_v2(hypothesis, claims_by_id, *,
                         independent_evidence=(), source_registry=None):
    """Content-based challenges. Source count alone decides nothing.
    Survival requires typed provenance-verified independent evidence
    and no major challenge."""
    a = claims_by_id[hypothesis["pair"][0]]
    b = claims_by_id[hypothesis["pair"][1]]
    challenges = []
    jo = jurisdictions_overlap(a.scope.get("jurisdictions"),
                               b.scope.get("jurisdictions"))
    if jo is False:
        challenges.append({"code": "jurisdiction_disjoint", "severity": "fatal",
                           "detail": f"{a.scope.get('jurisdictions')} vs "
                                     f"{b.scope.get('jurisdictions')}"})
    ya = {t["year"] for t in a.temporal}; yb = {t["year"] for t in b.temporal}
    if ya and yb and (max(ya) < min(yb) - 5 or max(yb) < min(ya) - 5):
        challenges.append({"code": "temporal_disjoint", "severity": "major",
                           "detail": f"{sorted(ya)} vs {sorted(yb)}"})
    for c in (a, b):
        for q in c.qualifications:
            if q["kind"] in ("condition", "exception", "bound"):
                challenges.append({
                    "code": "qualification_present", "severity": "major",
                    "detail": f"{c.claim_id}: {q['text']}"})
            elif q["kind"] == "hedge" and not re.search(
                    r"\b(?:aim|seek|intend)", q["text"], re.I):
                challenges.append({
                    "code": "qualification_present", "severity": "major",
                    "detail": f"{c.claim_id}: {q['text']}"})
    # numeric compatibility, order-independent, same resource identity,
    # proven jurisdiction/year overlap, demand high within capacity low
    for demand_claim, cap_claim in ((a, b), (b, a)):
        for rd in demand_claim.numeric:
            for rc in cap_claim.numeric:
                if rd["role"] != "demand" or rc["role"] != "capacity":
                    continue
                if not rd.get("resource_key") or \
                        rd["resource_key"] != rc.get("resource_key"):
                    continue
                if jo is not True:
                    continue
                yd = {t["year"] for t in demand_claim.temporal}
                yc = {t["year"] for t in cap_claim.temporal}
                if not yd or not yc or not (yd & yc):
                    continue
                dhi = rd["value_high_normalised"]
                if dhi is None:
                    dhi = rd["value_normalised"]
                if dhi <= rc["value_normalised"]:
                    challenges.append({"code": "numeric_compatible",
                                       "severity": "fatal",
                                       "detail": "demand within stated capacity"})
    shared = set(hypothesis.get("shared_specific_tokens", []))
    if len(shared) < 2 and not hypothesis.get("shared_entities"):
        challenges.append({"code": "weak_link", "severity": "major",
                           "detail": "fewer than two specific shared tokens"})
    valid, invalid = _valid_independent_evidence(
        independent_evidence, hypothesis, a, b, source_registry)
    if any(ch["severity"] == "fatal" for ch in challenges):
        verdict = "refuted_as_stated"
    elif challenges:
        verdict = "weakened"
    elif valid:
        verdict = "survives_with_independent_evidence"
    else:
        verdict = "undecidable_no_independent_evidence"
    return {"hypothesis_id": hypothesis.get("hypothesis_id"),
            "verdict": verdict, "challenges": challenges,
            "independent_evidence": valid,
            "invalid_independent_evidence": invalid,
            "quotes": {a.claim_id: a.quote, b.claim_id: b.quote},
            "note": "source cardinality alone was not used"}


# ---------------------------------------------------------------- pipeline

def run_bridge(doc_id, text, *, max_input_chars=5_000_000,
               per_claim_cap=5, max_returned=200,
               max_suppression_audit=2_000_000, source_registry=None,
               source_manifest=None, document_version=None, quality_review=None):
    """Full bridge on one document's extracted text. Kernel verdicts
    are relative to recorded structure only. Scored entrypoint for a
    future evaluation must be frozen by signed record naming this
    function, BRIDGE_VERSION and hypothesis cap parameters."""
    from .reasoning.kernel import ReasoningKernel
    if not doc_id or not isinstance(doc_id, str):
        raise ValueError("doc_id required")
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    if not isinstance(max_input_chars, int) \
            or isinstance(max_input_chars, bool) or max_input_chars < 0:
        raise ValueError("max_input_chars must be a non-negative integer")
    if len(text) > max_input_chars:
        raise ValueError(f"input exceeds size cap {max_input_chars}")
    if any(0xD800 <= ord(ch) <= 0xDFFF for ch in text + doc_id):
        raise ValueError("lone surrogates not accepted")
    for _n, _v, _max in (("per_claim_cap", per_claim_cap, 1000),
                         ("max_returned", max_returned, 10000),
                         ("max_suppression_audit", max_suppression_audit, 2000000),
                         ("max_input_chars", max_input_chars, 20000000)):
        if not isinstance(_v, int) or isinstance(_v, bool) or _v < 0 or _v > _max:
            raise ValueError(f"{_n} out of supported range 0..{_max}")
    # Keep the supplied text before the legacy token-budget transformations.
    # Evidence coordinates must refer to these exact bytes after UTF-8 encoding.
    source_text = text
    # v163 token budget: overlong digit runs / tokens fail closed
    # before regex-heavy parsing (quadratic DoS guard).
    text = re.sub(r"\d{19,}", "x", text)
    text = re.sub(r"\S{2001,}", lambda m: m.group(0)[:2000], text)
    claims, diagnostics = extract_claims_v2(doc_id, text)
    _ctx_texts = [c.quote for c in claims] + [b.get("text","") for b in diagnostics.get("preserved_non_claim_blocks",[])]
    graph, edge_audit = build_graph_v2(claims, context_texts=_ctx_texts)
    report = ReasoningKernel(graph).run()
    hypotheses, hyp_audit = generate_hypotheses_v2(
        claims, per_claim_cap=per_claim_cap, max_returned=max_returned,
        max_suppression_audit=max_suppression_audit)
    by_id = {c.claim_id: c for c in claims}
    verifications = [verify_hypothesis_v2(h, by_id,
                     source_registry=source_registry) for h in hypotheses]
    from .formal import (FORMAL_VERSION, prove_numeric_verdict,
                         typed_propositions)
    typed = [p for c in claims for p in typed_propositions(c)]
    proofs = []
    _proof_suppressed = []
    _proof_suppressed_total = 0
    _caps = {}
    for p in typed:
        if p.predicate == 'capacity' and p.resource_key:
            _caps.setdefault(p.resource_key, []).append(p)
    _seen_demand_sig=set()
    _pair_budget = 500
    def _norm_subj0(p):
        x = (p.subject or re.split(r" requires?\b", p.quote)[0])
        x = x.lower().replace("programme", "program").replace(
            "project", "program").replace("scheme", "program")
        x = x.replace("defence", "defense")
        return " ".join(x.split())
    _dem_groups = {}
    for _p in typed:
        if _p.predicate == 'demand' and _p.resource_key:
            _dem_groups.setdefault(
                (_norm_subj0(_p), _p.resource_key), []).append(_p)
    for d in sorted(typed, key=lambda p: -(p.interval.lo or 0)
                    if p.predicate == 'demand' else 0):
        if d.predicate != 'demand' or not d.resource_key:
            continue
        _dsig=(d.resource_key,d.interval.lo,d.interval.hi,tuple(d.jurisdictions),d.validity.start,d.validity.end,d.quote)
        if _dsig in _seen_demand_sig:
            continue
        _seen_demand_sig.add(_dsig)
        caps = _caps.get(d.resource_key, [])
        _seen_cap_sig=set(); _uniq_caps=[]
        for _cp in caps:
            _csig=(_cp.interval.lo,_cp.interval.hi,tuple(_cp.jurisdictions),_cp.validity.start)
            if _csig not in _seen_cap_sig:
                _seen_cap_sig.add(_csig); _uniq_caps.append(_cp)
        caps=_uniq_caps
        def _scoped_ambiguous(cp):
            # One scoped definition shared with the verifier (v62):
            # another capacity, different bound, overlapping
            # jurisdiction and validity.
            for o in [t for t in typed
                      if t.predicate == "capacity"]:
                if o.proposition_id == cp.proposition_id:
                    continue
                _syn = {"capacity", "supply", "resource",
                        "power", "electricity", "grid",
                        "energy", "output", "transmission",
                        "production", "funding", "budget"}
                _unit = {"mw", "gw", "kw", "mwh", "gwh",
                         "percent"}
                _distinct = {"solar", "wind", "hydro",
                             "nuclear", "coal", "gas", "tidal",
                             "geothermal", "battery"}
                _ta = {t[:-1] if t.endswith("s") and len(t) > 3 else t for t in
                       re.split(r"[^a-z]+",
                                str(o.resource_key).lower())} - _unit
                _tb = {t[:-1] if t.endswith("s") and len(t) > 3 else t for t in
                       re.split(r"[^a-z]+",
                                str(cp.resource_key).lower())} - _unit
                if ((_ta & _distinct) or (_tb & _distinct)) \
                        and (_ta & _distinct) != (_tb & _distinct):
                    continue
                if not ((_ta & _tb) or ((_ta & _syn)
                                        and (_tb & _syn))):
                    continue
                if (o.interval.lo, o.interval.hi) == (cp.interval.lo, cp.interval.hi):
                    continue
                if o.polarity != "positive" or not o.epistemic.get("asserted"):
                    continue
                if o.jurisdictions and cp.jurisdictions and not (set(o.jurisdictions) & set(cp.jurisdictions)):
                    continue
                if None not in (o.validity.start, o.validity.end, cp.validity.start, cp.validity.end) and (o.validity.end < cp.validity.start or cp.validity.end < o.validity.start):
                    continue
                return True
            return False
        def _norm_subj(p):
            x = (p.subject or re.split(r" requires?\b", p.quote)[0])
            x = x.lower().replace("programme", "program").replace("project", "program").replace("scheme", "program")
            x = x.replace("defence", "defense")
            return " ".join(x.split())
        def _res_rel(a, b):
            _syn = {"capacity", "supply", "resource", "power",
                    "electricity", "grid", "energy", "output",
                    "transmission", "production", "funding",
                    "budget"}
            _unit = {"mw", "gw", "kw", "mwh", "gwh", "percent"}
            _distinct = {"solar", "wind", "hydro", "nuclear",
                         "coal", "gas", "tidal", "geothermal",
                         "battery"}
            _ta = set(re.split(r"[^a-z]+", str(a).lower())) \
                - {""} - _unit
            _tb = set(re.split(r"[^a-z]+", str(b).lower())) \
                - {""} - _unit
            if ((_ta & _distinct) or (_tb & _distinct)) and \
                    (_ta & _distinct) != (_tb & _distinct):
                return False
            return bool(_ta & _tb) or bool(
                (_ta & _syn) and (_tb & _syn))
        _dem_vals = {(p.interval.lo, p.interval.hi)
                     for p in typed
                     if p.predicate == "demand"
                     and _norm_subj(p) == _norm_subj(d)
                     and _res_rel(p.resource_key, d.resource_key)
                     and p.interval.unit_base == d.interval.unit_base
                     and set(p.jurisdictions) & set(d.jurisdictions)
                     and (None in (p.validity.start, p.validity.end,
                                   d.validity.start, d.validity.end)
                          or (p.validity.start <= d.validity.end
                              and d.validity.start <= p.validity.end))}
        _dem_ambiguous = len(_dem_vals) > 1
        for cp in caps:
            if _pair_budget <= 0:
                _proof_suppressed_total += 1
                if len(_proof_suppressed) < 1000:
                    _proof_suppressed.append({"verdict_id": None, "verdict": "not_generated",
                                              "reason": "proof_pair_budget_500_before_expansion",
                                              "demand_proposition": d.proposition_id,
                                              "capacity_proposition": cp.proposition_id})
                continue
            if cp.claim_id != d.claim_id:
                _pair_budget -= 1
                _pr = prove_numeric_verdict(
                    d, cp, capacity_ambiguous=_scoped_ambiguous(cp)).to_dict()
                _recon = any("quote_reconstructed" in f for cl in claims
                             if cl.claim_id in (d.claim_id, cp.claim_id)
                             for f in cl.flags)
                if _recon and _pr["verdict"] == "proven_violated":
                    _pr["verdict"] = "potential_violation"
                    _pr["unresolved_obligations"] = list(_pr["unresolved_obligations"]) + ["quote_reconstructed_not_verbatim"]
                    _pr["downgrade_evidence"] = [{"obligation": "quote_reconstructed_not_verbatim", "basis": "premise quote reconstructed during extraction"}]
                if _dem_ambiguous and _pr["verdict"] == "proven_violated":
                    _pr["verdict"] = "potential_violation"
                    _pr["unresolved_obligations"] = list(
                        _pr["unresolved_obligations"]) + ["demand_value_ambiguous_or_revised"]
                proofs.append(_pr)
    # Document-level defeaters: a later withdrawal / cap raise /
    # exemption in the same document defeats pair-local proof.
    from .formal import context_defeaters as _ctx_def
    _ctx = [c.quote for c in claims] + [b.get("text","") for b in diagnostics.get("preserved_non_claim_blocks",[])]
    _typed_by_id = {p.proposition_id: p for p in typed}
    for pr in proofs:
        if pr["verdict"] != "proven_violated":
            continue
        _d = _typed_by_id.get(pr["demand_proposition"])
        _c = _typed_by_id.get(pr["capacity_proposition"])
        _pair_q = [_d.quote if _d else "", _c.quote if _c else ""]
        defeaters = _ctx_def(_ctx, _pair_q,
                             _d.resource_key if _d else None,
                             participants=[_d.subject if _d else None,
                                           _c.subject if _c else None] +
                             list(_d.jurisdictions if _d else []))
        if defeaters:
            pr["verdict"] = "potential_violation"
            pr["unresolved_obligations"] = list(pr["unresolved_obligations"]) + ["document_level_defeater_present"]
            pr["document_defeaters"] = defeaters
    _preserved = [b.get("text", "") for b in
                  diagnostics.get("preserved_non_claim_blocks", [])]
    _heading_assert = any(
        re.search(r"\b(?:requires?|needs?|capped at|limited to|same programme|same program|simultaneously|subsidiary|also known as|alternative options?|sequential|take turns|only one|exempt|abolished|fictional)\b",
                  b, re.I)
        for b in _preserved)
    diagnostics["heading_assertion_present"] = bool(_heading_assert)
    diagnostics["heading_assertion_texts"] = [
        b for b in _preserved
        if re.search(r"\b(?:requires?|needs?|capped at|limited to|same programme|same program|simultaneously|subsidiary|also known as|alternative options?|sequential|take turns|only one|exempt|abolished|fictional)\b",
                     b, re.I)]
    import unicodedata as _ud
    _quoted = any(_ud.category(ch) in ("Pi", "Pf") or ch in "『』【】〔〕〈〉⟦⟧⌈⌉⌊⌋ʼ´" for ch in text) or bool(re.search(
        r'["\u201c\u201d\u2018\u2019\u00ab\u00bb\u2039\u203a\u300c\u300d\u2032\u300a\u300b\u201a\u201b\u275d\u275e\uff02'
        r'\u201e`]|(?<![A-Za-z])\'(?=[A-Z])|(?<![A-Za-z]s)\'\s|(?<![A-Za-z]s)\'\.|^>\s',
        text, re.M))
    if _quoted:
        diagnostics["extraction_coverage_complete"] = False
        diagnostics.setdefault("coverage_notes", []).append(
            "quoted assertion present; extraction may merge claims")
    def _merged_assertions(q):
        cues = len(re.findall(
            r"\b(?:requires?|needs?|demands?|capped at|limited to|"
            r"must not exceed|must have|calls for|consumes|draws|"
            r"uses|depends on|relies on|prohibited|banned|"
            r"forbidden|ceiling|maximum|quota|allowance|limit|"
            r"allocated|will build|can build at most)\b", q, re.I))
        cues += len(re.findall(r"\bdemand\s+\d", q, re.I))
        quantities = len(re.findall(r"\d", q))
        dep_pro = bool(re.search(r"\b(?:depends on|relies on)\b",
                                 q, re.I)) and bool(re.search(
            r"\b(?:prohibited|banned|forbidden)\b", q, re.I))
        return dep_pro or (cues >= 2 and quantities >= 2)
    if any(_merged_assertions(c.quote) for c in claims):
        diagnostics["extraction_coverage_complete"] = False
        diagnostics.setdefault("coverage_notes", []).append(
            "merged claim contains multiple assertions")
    diagnostics["quoted_assertion_present"] = _quoted
    if _heading_assert or _quoted:
        for pr in proofs:
            if pr["verdict"] == "proven_violated":
                pr["verdict"] = "potential_violation"
                pr["unresolved_obligations"] = list(
                    pr["unresolved_obligations"]) + [
                    "quoted_or_heading_assertion_unresolved"]
                pr["downgrade_evidence"] = list(
                    pr.get("downgrade_evidence", [])) + [{
                    "obligation":
                        "quoted_or_heading_assertion_unresolved",
                    "basis": "quoted or heading assertion present in supplied text"}]
    # Dedup restated proofs by semantic signature, keep count.
    seen_sig, deduped = {}, []
    for pr in proofs:
        sig = (pr["verdict"], str(pr["reproducibility"]["demand_interval"]),
               str(pr["reproducibility"]["capacity_interval"]),
               pr["demand_proposition"].rsplit("-P",1)[0][:0],
               str(pr["evidence_refs"]))
        if sig in seen_sig:
            pass  # restatements deduped; no count field (v63)
        else:
            seen_sig[sig]=pr; deduped.append(pr)
    proofs = deduped
    if not diagnostics.get("extraction_coverage_complete", True):
        for _pr in proofs:
            if _pr["verdict"] == "proven_violated":
                _pr["verdict"] = "potential_violation"
                _pr["unresolved_obligations"] = list(_pr["unresolved_obligations"]) + ["extraction_coverage_incomplete_context_not_closed"]
                _pr["downgrade_evidence"] = list(_pr.get("downgrade_evidence", [])) + [{"obligation": "extraction_coverage_incomplete_context_not_closed", "basis": "extraction coverage incomplete: " + str(diagnostics.get("coverage_note") or "context not closed")}]
    if len(proofs) > 500:
        _rank = {"proven_violated":0,"potential_violation":1,"unknown":2,"abstained":3}
        proofs.sort(key=lambda p: (_rank.get(p["verdict"],4), p["verdict_id"]))
        _proof_suppressed_total += len(proofs[500:])
        _proof_suppressed = ([{"verdict_id": p["verdict_id"], "verdict": p["verdict"],
                              "reason": "proof_object_cap_500"}
                             for p in proofs[500:]] + _proof_suppressed)[:1000]
        proofs = proofs[:500]
    if _proof_suppressed_total:
        for pr in proofs:
            if pr["verdict"] == "proven_violated":
                pr["verdict"] = "potential_violation"
                pr["unresolved_obligations"] = list(
                    pr["unresolved_obligations"]) + [
                    "proof_suppression_coverage_incomplete"]
                pr["downgrade_evidence"] = list(
                    pr.get("downgrade_evidence", [])) + [{
                    "obligation": "proof_suppression_coverage_incomplete",
                    "basis": f"proof_suppressed_count={_proof_suppressed_total}"}]
        diagnostics["extraction_coverage_complete"] = False
        diagnostics["coverage_note"] = "proof objects suppressed by cap; see proof_suppressed"
        diagnostics["proof_suppressed_count"] = _proof_suppressed_total
        diagnostics["proof_suppressed_records_truncated"] = _proof_suppressed_total > len(_proof_suppressed)
    # Any reconstructed claim downgrades proven (verifier contract).
    if diagnostics.get("reconstructed_claim_ids"):
        for _pr in proofs:
            if _pr["verdict"] == "proven_violated":
                _pr["verdict"] = "potential_violation"
                _pr["unresolved_obligations"] = list(
                    _pr["unresolved_obligations"]) + [
                    "extraction_coverage_incomplete"]
                _pr["downgrade_evidence"] = list(
                    _pr.get("downgrade_evidence", [])) + [{
                    "obligation": "extraction_coverage_incomplete",
                    "basis": "extraction coverage incomplete: "
                             "reconstructed claims in supplied "
                             "documents"}]
        diagnostics["extraction_coverage_complete"] = False
        _notes = list(diagnostics.get("coverage_notes", []))
        if "reconstructed claims in supplied documents" not in _notes:
            _notes.append("reconstructed claims in supplied documents")
        diagnostics["coverage_notes"] = _notes
        if not diagnostics.get("coverage_note"):
            diagnostics["coverage_note"] = _notes[0]
    from .formal import finalise_downgraded_proofs as _finalise
    proofs = _finalise(proofs)
    diagnostics.setdefault("proof_suppressed_count",
                           _proof_suppressed_total)
    # Exact wrapper schema defaults (v78): every field always
    # present so verifier can require/equality-check all of them.
    diagnostics["coverage_note"] = diagnostics.get(
        "coverage_note") or ""
    diagnostics["coverage_notes"] = list(
        diagnostics.get("coverage_notes", [])) if not diagnostics.get(
        "extraction_coverage_complete", True) else []
    diagnostics.setdefault("preserved_assertion_blocks", 0)
    diagnostics.setdefault("truncated_at_max_claims", False)
    diagnostics.setdefault("non_latin_script_present", False)
    diagnostics.setdefault("proof_suppressed_records_truncated",
                           False)
    diagnostics["verification_diagnostics"] = {
        "extraction_coverage_complete": bool(
            diagnostics.get("extraction_coverage_complete", True)),
        "proof_suppressed_count": int(
            diagnostics.get("proof_suppressed_count", 0)),
        "quoted_assertion_present": bool(
            diagnostics.get("quoted_assertion_present", False)),
        "heading_assertion_present": bool(
            diagnostics.get("heading_assertion_present", False)),
        "reconstructed_claim_ids": list(
            diagnostics.get("reconstructed_claim_ids", [])),
        "heading_assertion_texts": list(
            diagnostics.get("heading_assertion_texts", [])),
        "coverage_note": diagnostics.get("coverage_note") or "",
        "coverage_notes": list(diagnostics.get("coverage_notes", []))
        if not diagnostics.get("extraction_coverage_complete", True)
        else []}
    # Unified proof eligibility (v236): the fidelity gate is part of
    # the proof contract at this entrypoint too, not only discovery.
    from .fidelity_gate import assess_document as _assess_gate
    from .proof_eligibility import apply_to_proofs as _apply_elig
    from .source_provenance import bind_claims
    _source_provenance = bind_claims(doc_id, source_text,
                                    [c.to_dict() for c in claims],
                                    source_manifest=source_manifest,
                                    document_version=document_version)
    _source_provenance["analysis_text_changed"] = text != source_text
    _fidelity_gate = _assess_gate(text, {
        "claims": [c.to_dict() for c in claims],
        "diagnostics": diagnostics,
        "typed_propositions": [p.to_dict() for p in typed]})
    # A reconstructed quote or a transformed input cannot establish proof
    # eligibility until its source correspondence has been resolved.
    _fidelity_gate["source_binding_complete"] = _source_provenance["complete"]
    _fidelity_gate["analysis_text_changed"] = text != source_text
    if not _source_provenance["complete"] or text != source_text:
        _fidelity_gate["gate_pass"] = False
        _fidelity_gate["admissible_rank"] = "potential_only"
    # Span correspondence alone cannot establish PDF interpretation quality.
    # Plain supplied text retains the historical text-only diagnostic contract.
    if source_manifest is not None:
        from .document_quality import assess_pdf_quality
        _quality = assess_pdf_quality(doc_id, source_manifest, quality_review)
        _fidelity_gate["document_quality"] = _quality
        if not _quality["eligible"]:
            _fidelity_gate["gate_pass"] = False
            _fidelity_gate["admissible_rank"] = "potential_only"
    else:
        _fidelity_gate["document_quality"] = {
            "eligible": False, "review_complete": False,
            "review_independence_verified": False,
            "reasons": ["supplied_text_origin_and_interpretation_unassessed"],
        }
    # Historical text-only proof labels are relative to the supplied text.
    # They do not establish release eligibility for source interpretation.
    _fidelity_gate["source_interpretation_release_eligible"] = False
    _eligibility_audit = _apply_elig(proofs, {doc_id: _fidelity_gate})
    # Eligibility may demote a proof after the earlier finalisation.
    # Bind the final verdict and downgrade evidence into its identity.
    proofs = _finalise(proofs)
    _kernel_dict = report.to_dict()
    edge_kinds, node_kinds = {}, {}
    for e in graph.edges:
        edge_kinds[e.kind.value] = edge_kinds.get(e.kind.value, 0) + 1
    for n in graph.nodes:
        node_kinds[n.kind.value] = node_kinds.get(n.kind.value, 0) + 1
    return {
        "bridge_version": BRIDGE_VERSION,
        "doc_id": doc_id,
        "limitations": LIMITATIONS,
        "diagnostics": diagnostics,
        "claims": [c.to_dict() for c in claims],
        "graph": {"nodes": len(graph.nodes), "edges": len(graph.edges),
                  "node_kinds": node_kinds, "edge_kinds": edge_kinds,
                  "hash": graph.content_hash(),
                  "node_records": [n.to_dict() for n in graph.nodes],
                  "edge_records": [e.to_dict() for e in graph.edges]},
        "edge_audit": edge_audit,
        "kernel": _kernel_dict,
        "hypotheses": hypotheses,
        "hypothesis_audit": hyp_audit,
        "verifications": verifications,
        "typed_propositions": [p.to_dict() for p in typed],
        "proof_objects": proofs,
        "fidelity_gate": _fidelity_gate,
        "source_provenance": _source_provenance,
        "proof_eligibility": _eligibility_audit,
        "proof_suppressed": _proof_suppressed,
        # Scored verdict surface, declared in output (v6, P2-2):
        # demonstrated numeric verdicts are proof_objects only. The
        # kernel summary is a structure-relative diagnostic (gaps,
        # cycles, cumulative segments) and must not be scored as, or
        # substituted for, a demonstrated finding. Reconciliation
        # counts make any divergence visible rather than silent.
        "verdict_surface": {
            "scored": "proof_objects",
            "kernel_summary_role": "diagnostic_not_scored",
            "document_scope": "single_document_only",
            "cross_document_context": "not_considered_use_run_discovery",
            "proven_violated": sum(
                1 for p in proofs if p["verdict"] == "proven_violated"),
            "kernel_violated": _kernel_dict["summary"]["violated"],
            "note": "kernel findings are relative to recorded graph "
                    "structure; only proof_objects carry discharged "
                    "semantic proof obligations"},
        "parameters": {"per_claim_cap": per_claim_cap,
                       "max_returned": max_returned,
                       "max_suppression_audit": max_suppression_audit,
                       "max_input_chars": max_input_chars,
                       "source_registry": source_registry is not None},
        "reproducibility": {"bridge_version": BRIDGE_VERSION,
                            "formal_version": FORMAL_VERSION,
                            "entrypoint": "run_bridge",
                            "input_sha256": hashlib.sha256(
                                source_text.encode()).hexdigest(),
                            "analysis_text_sha256": hashlib.sha256(
                                text.encode()).hexdigest(),
                            "output_schema": "bridge/1.6"},
        "metrics_status": {
            "independent_precision": "NOT EVALUABLE",
            "independent_agreement": "NOT EVALUABLE",
            "extraction_fidelity": "NOT EVALUABLE"},
    }
