"""Reference validator for HS v3 Stage 1 (protocol draft 0.4 + exact-registry patch, UNAPPROVED).

DRAFT / NOT AUTHORITATIVE: written to test whether the written protocol can be implemented
deterministically. No thresholds are set here; L_max is a parameter. Registry freeze not authorised.

Registries (literal membership; nothing depends on the Python runtime's whitespace or Unicode
category tables):
  IGNORABLE_CODE_POINTS : exactly U+0007, U+0008, U+200B.
  WHITESPACE_CODE_POINTS: the 25 Unicode White_Space code points, listed literally
                          (U+001C-U+001F are NOT whitespace; U+00AD and U+FEFF are NOT ignorable).
  FOLD_TABLE            : six one-to-one punctuation mappings.

ONE normaliser (normalise / normalised_length) serves L_max, quote validation, normalised identity
and fixture feasibility. Order: drop ignorables -> collapse registered whitespace to U+0020 ->
trim -> (identity only) punctuation fold. Source text is never mutated; matches return original
half-open [start, end) code-point offsets.

Matching: non-whitespace quote characters are literal (after the one-to-one fold); each quote
whitespace run matches a run of registered whitespace (with optional ignorables) in the source;
optional whitespace after a hyphen; hyphen provenance check; source ignorables are skipped only
BETWEEN matched characters.
All indices are Python str indices = Unicode code points.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field

FOLD_TABLE = {
    0x2018: "'", 0x2019: "'",      # single curly quotes -> U+0027
    0x201C: '"', 0x201D: '"',      # double curly quotes -> U+0022
    0x2013: "-", 0x2014: "-",      # en / em dash -> U+002D
}
assert all(len(v) == 1 for v in FOLD_TABLE.values())

IGNORABLE_CODE_POINTS = frozenset({"\u0007", "\u0008", "\u200b"})

# Unicode White_Space, 25 code points, literal membership (NOT str.isspace / re \s / str.strip).
WHITESPACE_CODE_POINTS = frozenset(chr(c) for c in (
    0x0009, 0x000A, 0x000B, 0x000C, 0x000D, 0x0020, 0x0085, 0x00A0, 0x1680,
    0x2000, 0x2001, 0x2002, 0x2003, 0x2004, 0x2005, 0x2006, 0x2007, 0x2008, 0x2009, 0x200A,
    0x2028, 0x2029, 0x202F, 0x205F, 0x3000,
))
assert len(WHITESPACE_CODE_POINTS) == 25 and not (WHITESPACE_CODE_POINTS & IGNORABLE_CODE_POINTS)

_ASCII_LOWER = {c: c + 32 for c in range(ord("A"), ord("Z") + 1)}
_WS_CLASS = "[" + "".join(re.escape(c) for c in sorted(WHITESPACE_CODE_POINTS)) + "]"
_OMITTED_MARKER = re.compile(r"\[" + _WS_CLASS + r"*omitted" + _WS_CLASS + r"*\]")


def is_ws(c: str) -> bool:
    return c in WHITESPACE_CODE_POINTS


def is_ignorable(c: str) -> bool:
    return c in IGNORABLE_CODE_POINTS


def drop_ignorables(s: str) -> str:
    return "".join(c for c in s if c not in IGNORABLE_CODE_POINTS)


def fold(s: str) -> str:
    out = s.translate(FOLD_TABLE)
    assert len(out) == len(s)          # one-to-one, so offsets are preserved
    return out


def _trim(s: str) -> str:
    i, j = 0, len(s)
    while i < j and s[i] in WHITESPACE_CODE_POINTS:
        i += 1
    while j > i and s[j - 1] in WHITESPACE_CODE_POINTS:
        j -= 1
    return s[i:j]


def collapse(s: str) -> str:
    """Collapse each run of registered whitespace to U+0020 and trim. Does NOT drop ignorables
    (use normalise / normalised_length, the shared entry points)."""
    out, in_ws = [], False
    for c in s:
        if c in WHITESPACE_CODE_POINTS:
            in_ws = True
        else:
            if in_ws:
                out.append(" ")
                in_ws = False
            out.append(c)
    if in_ws:
        out.append(" ")
    return _trim("".join(out))


def normalised_length(s: str) -> int:
    """Length in code points of trim(collapse(drop_ignorables(s))) -- L_max and feasibility."""
    return len(collapse(drop_ignorables(s)))


def normalise(s: str) -> str:
    """Shared normaliser (identity form): drop ignorables, collapse, trim, then fold."""
    return fold(collapse(drop_ignorables(s)))


def normalized_quote_text(s: str) -> str:
    """Global identity. Correct when called directly on a raw quote."""
    return normalise(s)


def probable_splice_label(quote: str) -> bool:
    """Reporting label only (never affects validity or any gate). Operates on the ignorable-free
    quote, whitespace per the registry, ASCII-only case folding, no runtime Unicode tables."""
    q = drop_ignorables(quote).translate(_ASCII_LOWER)
    return "..." in q or "\u2026" in q or bool(_OMITTED_MARKER.search(q))


@dataclass
class Match:
    start: int
    end: int
    used_fold: bool
    used_ws: bool
    used_ign: bool = False


@dataclass
class Result:
    chunk_id: str
    raw_quote: str
    failures: list = field(default_factory=list)   # subset of: unsupported, ambiguous, over_length
    valid: bool = False
    cls: str | None = None                          # exact | whitespace_only | punctuation_fold
    start: int | None = None                        # fixture offsets (code points)
    end: int | None = None
    match_count: int = 0
    probable_splice: bool = False                   # reporting label only
    non_contiguous: bool = False                    # independent G4 failure flag
    norm_len: int = 0
    normalized: str = ""


def _items(dq: str):
    """Ignorable-free RAW quote -> list of ('W', ws_text) | ('C', raw_char)."""
    items, i = [], 0
    while i < len(dq):
        ch = dq[i]
        if is_ws(ch):
            j = i
            while j < len(dq) and is_ws(dq[j]):
                j += 1
            items.append(("W", dq[i:j]))
            i = j
        else:
            items.append(("C", ch))
            i += 1
    return items


def _try_match(orig: str, folded: str, items, pos: int):
    """Hand-written deterministic matcher, no backtracking: every quote item that follows a
    skippable run is a non-whitespace, non-ignorable literal (or end of quote).
    Source may carry ignorable code points between any two matched characters (never before the
    first or after the last matched character, so spans do not absorb boundary ignorables)."""
    n, L = len(items), len(folded)
    j = pos
    last = None                      # index of last consumed NON-ignorable source char
    used_fold = used_ws = used_ign = False
    for k, (kind, val) in enumerate(items):
        if kind == "C":
            if k > 0:                # skip ignorables between items
                while j < L and is_ignorable(orig[j]):
                    used_ign = True
                    j += 1
            if j >= L or folded[j] != fold(val):
                return None
            if orig[j] != val:
                used_fold = True
            last = j
            j += 1
            if val_is_hyphen(val) and k + 1 < n and items[k + 1][0] == "C":
                # optional whitespace (and ignorables) after a hyphen
                ws_seen, p = False, j
                while p < L and (is_ws(orig[p]) or is_ignorable(orig[p])):
                    ws_seen = ws_seen or is_ws(orig[p])
                    p += 1
                if ws_seen:
                    # provenance: the hyphen in the source must be a literal U+002D
                    if orig[last] != "-":
                        return None
                    used_ws = True
                for c in orig[j:p]:
                    if is_ignorable(c):
                        used_ign = True
                j = p
        else:
            run_start = j
            while j < L and (is_ws(orig[j]) or is_ignorable(orig[j])):
                j += 1
            run = orig[run_start:j]
            if not any(is_ws(c) for c in run):
                return None
            if any(is_ignorable(c) for c in run):
                used_ign = True
            if "".join(c for c in run if not is_ignorable(c)) != val:
                used_ws = True
    return Match(pos, j, used_fold, used_ws, used_ign)


def val_is_hyphen(ch: str) -> bool:
    # the quote's hyphen after folding (U+002D, U+2013, U+2014 all fold to U+002D)
    return fold(ch) == "-"


def find_matches(chunk_text: str, quote: str):
    """All matches of `quote` in `chunk_text` (ignorables dropped from quote first)."""
    dq = _trim(drop_ignorables(quote))
    if not dq:
        return []
    items = _items(dq)
    folded = fold(chunk_text)
    first = fold(items[0][1])
    out = []
    for pos in range(len(folded)):
        if folded[pos] != first:
            continue
        m = _try_match(chunk_text, folded, items, pos)
        if m is not None:
            out.append(m)
    return out


def has_ordered_disjoint_fragments(chunk_text: str, quote: str) -> bool:
    """Detect two ordered, non-overlapping source fragments; classification only."""
    q = normalise(quote)
    source = normalise(chunk_text)
    if len(q) < 6:
        return False

    # For multi-word quotations, require every substantive word fragment to occur
    # in order; at least one source gap must contain omitted material, not just a space.
    tokens = [part for part in q.split(" ") if len(part) >= 3]
    if len(tokens) >= 2:
        cursor = 0
        omitted_gap = False
        all_found = True
        for token in tokens:
            pos = source.find(token, cursor)
            if pos < 0:
                all_found = False
                break
            if cursor and source[cursor:pos] != " ":
                omitted_gap = True
            cursor = pos + len(token)
        if all_found and omitted_gap:
            return True

    boundaries = []
    i = 0
    while i < len(q):
        if is_ws(q[i]):
            j = i
            while j < len(q) and is_ws(q[j]):
                j += 1
            if i > 0 and j < len(q):
                boundaries.append((i, j))
            i = j
        else:
            i += 1
    if not boundaries:
        boundaries = [(i, i) for i in range(3, len(q) - 2)]
    for left_end, right_start in boundaries:
        left, right = q[:left_end].rstrip(" "), q[right_start:].lstrip(" ")
        if len(left) < 3 or len(right) < 3:
            continue
        pos = source.find(left)
        while pos >= 0:
            if source.find(right, pos + len(left) + 1) >= 0:
                return True
            pos = source.find(left, pos + 1)
    return False


def validate_occurrence(chunk_id, chunk_text, chunk_start, quote, l_max):
    """Validate one raw quote occurrence returned for one chunk.
    chunk_start = offset of chunk_text[0] in the fixture text."""
    r = Result(chunk_id=chunk_id, raw_quote=quote)
    dq = drop_ignorables(quote)          # shared normaliser: ignorables dropped first
    r.norm_len = normalised_length(quote)
    r.normalized = normalise(quote)
    if r.norm_len > l_max:
        r.failures.append("over_length")
    matches = find_matches(chunk_text, quote)
    # distinct spans only
    spans = sorted({(m.start, m.end): m for m in matches}.items())
    r.match_count = len(spans)
    if r.match_count == 0:
        r.failures.append("unsupported")
        r.probable_splice = probable_splice_label(quote)
        r.non_contiguous = has_ordered_disjoint_fragments(chunk_text, quote)
    elif r.match_count > 1:
        r.failures.append("ambiguous")
    else:
        (s, e), m = spans[0]
        r.start, r.end = chunk_start + s, chunk_start + e
        if m.used_fold:
            r.cls = "punctuation_fold"
        elif m.used_ign:
            r.cls = "ignorable_code_point"       # Draft 0.4: ordering vs other classes unspecified
        elif m.used_ws or chunk_text[s:e] != _trim(dq):
            r.cls = "whitespace_only"
        else:
            r.cls = "exact"
    r.valid = not r.failures
    if not r.valid:
        r.cls = r.cls if r.cls else None
    return r


# ---- accounting -------------------------------------------------------------

def accounting(results):
    raw = len(results)
    uniq = {}
    for r in results:
        uniq.setdefault(r.normalized, []).append(r)
    valid_unique = sum(1 for rs in uniq.values() if any(x.valid for x in rs))
    return {
        "raw_outputs": raw,
        "unique_normalized_quotations": len(uniq),
        "valid_unique_quotations": valid_unique,
        "raw_valid": sum(1 for r in results if r.valid),
        "raw_validity_rate": (sum(1 for r in results if r.valid) / raw) if raw else None,
        "unique_validity_rate": (valid_unique / len(uniq)) if uniq else None,
        "unique_detail": {k: [(x.chunk_id, x.valid, tuple(x.failures)) for x in v] for k, v in uniq.items()},
    }


# ---- plants, recovery, coverage ---------------------------------------------

def locate_unique(fixture_text, sentence):
    """Plant uniqueness check uses the SAME matching/folding rules as extraction validation."""
    ms = {(m.start, m.end) for m in find_matches(fixture_text, sentence)}
    if len(ms) != 1:
        raise ValueError(f"plant sentence matches {len(ms)} times, need exactly 1")
    return next(iter(ms))


def fixture_feasible(plant_sentence, l_max):
    return normalised_length(plant_sentence) <= l_max


def plant_recovered(plant_span, chunks, results):
    """chunks: {chunk_id: (start, end)} in fixture offsets. A plant is recovered (once) if at
    least one VALID occurrence returned for a chunk containing the complete plant span covers it."""
    ps, pe = plant_span
    for r in results:
        if not r.valid:
            continue
        cs, ce = chunks[r.chunk_id]
        if cs <= ps and pe <= ce and r.start <= ps and r.end >= pe:
            return True
    return False


def coverage_fraction(chunk_span, results, chunk_id):
    cs, ce = chunk_span
    spans = sorted((r.start, r.end) for r in results if r.valid and r.chunk_id == chunk_id)
    covered, cur_s, cur_e = 0, None, None
    for s, e in spans:
        if cur_e is None or s > cur_e:
            if cur_e is not None:
                covered += cur_e - cur_s
            cur_s, cur_e = s, e
        else:
            cur_e = max(cur_e, e)
    if cur_e is not None:
        covered += cur_e - cur_s
    return covered / (ce - cs)
