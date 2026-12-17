"""Deterministic verbatim-quote validator.

A quote is valid iff: exactly one acceptable contiguous match in the chunk,
normalised length <= L_max. Failures are independent flags:
unsupported / ambiguous / over_length / non_contiguous.
non_contiguous (option B): no continuous match, but >=2 meaningful fragments
(>=3 normalised code points, provisional threshold) occur in source in order
separated by omitted text, or explicit splice markers present.
Offsets are original-text half-open [start,end).
"""
from dataclasses import dataclass, field, asdict
import re
from .registries import IGNORABLE, WHITESPACE, FOLD, normalise, normalised_length, drop_ignorables

SPLICE_MARKERS = ("...", "…", "[...]", "[omitted]", "[…]")

@dataclass
class Validation:
    quote: str
    valid: bool = False
    failures: list = field(default_factory=list)
    start: int | None = None
    end: int | None = None
    match_count: int = 0
    cls: str | None = None          # exact|whitespace_only|ignorable_code_point|punctuation_fold
    norm_len: int = 0
    probable_splice: bool = False
    def to_dict(self): return asdict(self)

def _normalise_with_map(text):
    """Return (normalised_text, index_map) where index_map[i]=original offset
    of normalised char i. Ignorables dropped, ws collapsed, fold applied."""
    out=[]; idx=[]; in_ws=False; ws_start=None
    for i,c in enumerate(text):
        if c in IGNORABLE: continue
        if c in WHITESPACE:
            if not in_ws:
                out.append(" "); idx.append(i)
            in_ws=True; continue
        in_ws=False
        out.append(FOLD.get(c,c)); idx.append(i)
    # trim
    while out and out[0]==" ": out.pop(0); idx.pop(0)
    while out and out[-1]==" ": out.pop(); idx.pop()
    return "".join(out), idx

def prepare_chunk(chunk_text):
    """Normalised chunk + offset map, computed once and reused for every
    quote validated against the same chunk (prepare_chunk/validate_
    occurrence(prepared=...)). Pure cache: results are identical."""
    return _normalise_with_map(chunk_text)

def find_matches(chunk_text, quote, prepared=None):
    """All contiguous matches under registered rules. Returns list of
    (start,end,cls) in original offsets."""
    nq = normalise(quote)
    if not nq: return []
    nc, idx = prepared if prepared is not None else _normalise_with_map(chunk_text)
    matches=[]; pos=0
    while True:
        j = nc.find(nq, pos)
        if j<0: break
        start = idx[j]; end = idx[j+len(nq)-1]+1
        raw = chunk_text[start:end]
        if raw == quote: cls="exact"
        elif any(c in IGNORABLE for c in raw) or any(c in IGNORABLE for c in quote):
            cls="ignorable_code_point"
        elif normalise(raw, fold_punct=False) == normalise(quote, fold_punct=False):
            cls="whitespace_only"
        else: cls="punctuation_fold"
        matches.append((start,end,cls)); pos=j+1
    return matches

def _fragments_in_order(chunk_text, quote, min_len=3, prepared=None):
    """Option B: split quote into word fragments; check >=2 meaningful
    fragments occur in normalised source in order with a gap."""
    nq = normalise(quote)
    for m in SPLICE_MARKERS:
        nq = nq.replace(m, " ")
    words=[w for w in nq.split(" ") if len(w)>=min_len]
    if len(words)<2: return False
    nc = prepared[0] if prepared is not None else _normalise_with_map(chunk_text)[0]
    pos=0; found=0; last_end=-1; gap=False
    for w in words:
        j=nc.find(w,pos)
        if j<0: continue
        if last_end>=0 and j>last_end: gap=True
        found+=1; last_end=j+len(w); pos=j+len(w)
    return found>=2 and gap

def validate_occurrence(chunk_text, quote, l_max=500, chunk_start=0,
                        prepared=None):
    v=Validation(quote=quote, norm_len=normalised_length(quote))
    if v.norm_len>l_max: v.failures.append("over_length")
    matches=find_matches(chunk_text, quote, prepared=prepared)
    v.match_count=len(matches)
    has_marker=any(m in quote for m in SPLICE_MARKERS)
    if len(matches)==1:
        s,e,cls=matches[0]
        v.start, v.end, v.cls = chunk_start+s, chunk_start+e, cls
    elif len(matches)>1:
        v.failures.append("ambiguous")
    else:
        v.failures.append("unsupported")
        if has_marker or _fragments_in_order(chunk_text, quote, prepared=prepared):
            v.failures.append("non_contiguous"); v.probable_splice=True
    v.valid = not v.failures
    return v

def g4_union(validations):
    """Union of ambiguous/over_length/non_contiguous over raw occurrences.
    Each occurrence counts once."""
    total=len(validations)
    num=sum(1 for v in validations
            if {"ambiguous","over_length","non_contiguous"} & set(v.failures))
    return {"numerator":num,"denominator":total,
            "rate":(num/total if total else 0.0)}
