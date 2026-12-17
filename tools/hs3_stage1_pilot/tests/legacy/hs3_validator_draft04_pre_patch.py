"""Reference validator for HS v3 Stage 1 (protocol draft 0.3, validator decisions).

DRAFT / NOT AUTHORITATIVE: written to test whether the written protocol can be
implemented deterministically. No thresholds are set here; L_max is a parameter.

Processing sequence (protocol section "Processing sequence and definitions"):
 1. keep raw quote + chunk;  2. length in code points after whitespace collapse+trim;
 3. fold source and quote (one code point -> one code point), keep original;
 0'. (Draft 0.4) drop ignorable code points (Cc/Cf, non-whitespace) from the quote;
 4. build match from folded quote (non-whitespace literal, whitespace runs flexible,
    optional whitespace after a hyphen);  5. find all matches in folded chunk text;
 6. hyphen provenance check;  7. offsets from match positions (== original offsets);
 8. class by most permissive feature.
All indices are Python str indices = Unicode code points.
"""
from __future__ import annotations
import re
import unicodedata
from dataclasses import dataclass, field

FOLD_TABLE = {
    0x2018: "'", 0x2019: "'",      # single curly quotes -> U+0027
    0x201C: '"', 0x201D: '"',      # double curly quotes -> U+0022
    0x2013: "-", 0x2014: "-",      # en / em dash -> U+002D
}
assert all(len(v) == 1 for v in FOLD_TABLE.values())

_WS = re.compile(r"\s+")
_SPLICE_MARKERS = re.compile(r"\.\.\.|…|\[\s*\.\.\.\s*\]|\[\s*…\s*\]|\[\s*omitted\s*\]", re.I)


def fold(s: str) -> str:
    out = s.translate(FOLD_TABLE)
    assert len(out) == len(s)          # one-to-one, so offsets are preserved
    return out


def collapse(s: str) -> str:
    return _WS.sub(" ", s).strip()


# NOTE: collapse()/normalized_quote_text() are applied to a quote AFTER ignorables are dropped
# (see validate_occurrence). is_ignorable/drop_ignorables are defined below.


def normalized_quote_text(s: str) -> str:
    """Global identity: whitespace collapsed + trimmed, then registered fold. Nothing else."""
    return fold(collapse(s))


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
    norm_len: int = 0
    normalized: str = ""


def is_ignorable(c: str) -> bool:
    """Draft 0.4: control (Cc) and format (Cf) code points that are not whitespace.
    Python str.isspace() treats \\t \\n \\r \\x0b \\x0c \\x1c-\\x1f \\x85 as whitespace, so those stay
    whitespace (see DISAGREEMENTS.md #3); BEL, backspace, ZWSP, soft hyphen, BOM etc. are ignorable."""
    return (not c.isspace()) and unicodedata.category(c) in ("Cc", "Cf")


def drop_ignorables(s: str) -> str:
    return "".join(c for c in s if not is_ignorable(c))


def _items(dq: str):
    """Ignorable-free RAW quote -> list of ('W', ws_text) | ('C', raw_char)."""
    items, i = [], 0
    while i < len(dq):
        ch = dq[i]
        if ch.isspace():
            j = i
            while j < len(dq) and dq[j].isspace():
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
                while p < L and (orig[p].isspace() or is_ignorable(orig[p])):
                    ws_seen = ws_seen or orig[p].isspace()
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
            while j < L and (orig[j].isspace() or is_ignorable(orig[j])):
                j += 1
            run = orig[run_start:j]
            if not any(c.isspace() for c in run):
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
    dq = drop_ignorables(quote).strip()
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


def validate_occurrence(chunk_id, chunk_text, chunk_start, quote, l_max):
    """Validate one raw quote occurrence returned for one chunk.
    chunk_start = offset of chunk_text[0] in the fixture text."""
    r = Result(chunk_id=chunk_id, raw_quote=quote)
    dq = drop_ignorables(quote)          # Draft 0.4: ignorables dropped from the quote first
    r.norm_len = len(collapse(dq))
    r.normalized = normalized_quote_text(dq)
    if r.norm_len > l_max:
        r.failures.append("over_length")
    matches = find_matches(chunk_text, quote)
    # distinct spans only
    spans = sorted({(m.start, m.end): m for m in matches}.items())
    r.match_count = len(spans)
    if r.match_count == 0:
        r.failures.append("unsupported")
        r.probable_splice = bool(_SPLICE_MARKERS.search(quote))
    elif r.match_count > 1:
        r.failures.append("ambiguous")
    else:
        (s, e), m = spans[0]
        r.start, r.end = chunk_start + s, chunk_start + e
        if m.used_fold:
            r.cls = "punctuation_fold"
        elif m.used_ign:
            r.cls = "ignorable_code_point"       # Draft 0.4: ordering vs other classes unspecified
        elif m.used_ws or chunk_text[s:e] != dq.strip():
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
    return len(collapse(plant_sentence)) <= l_max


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
