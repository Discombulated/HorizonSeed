"""Deterministic verbatim-quote validator + evidence-substance guard.

Verbatim validity (``Validation.valid``) is unchanged in meaning: a quote
is verbatim-valid iff exactly one acceptable contiguous match exists in
the chunk and normalised length <= L_max. Failures are independent
flags: unsupported / ambiguous / over_length / non_contiguous.
non_contiguous (option B): no continuous match, but >=2 meaningful
fragments (>=3 normalised code points, provisional threshold) occur in
source in order separated by omitted text, or explicit splice markers
present. Offsets are original-text half-open [start,end).

Verbatim is not the same as evidence. A table-of-contents line, a
heading, running page furniture, or a garbled extraction artefact can
match the source exactly and still prove nothing; a clean sentence can
also mislead when the condition that qualifies it in the source
("subject to appropriation, ...", "..., provided suppliers deliver")
is cut off. Those are reported separately as ``evidence_failures`` so
verbatim measurement (M0/G3/G4-style recomputation) is not silently
redefined, while claim construction must gate on
``Validation.evidence_valid`` (= verbatim-valid AND no evidence
failure). The guard is conservative: it rejects only recognised junk
shapes and recognised omitted qualifiers, never a quote merely for
being short or a fragment.
"""
from dataclasses import dataclass, field, asdict
import re
from .registries import IGNORABLE, WHITESPACE, FOLD, normalise, normalised_length, drop_ignorables

SPLICE_MARKERS = ("...", "…", "[...]", "[omitted]", "[…]")

EVIDENCE_FAILURES = (
    "table_of_contents", "heading_only", "page_furniture",
    "glued_heading", "replacement_or_garbled_glyphs",
    "context_qualification_omitted", "truncated_word",
)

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
    # Evidence-substance guard (see module docstring). ``valid`` stays
    # the verbatim verdict; claims require ``evidence_valid``.
    evidence_failures: list = field(default_factory=list)
    evidence_reasons: dict = field(default_factory=dict)
    qualifications: list = field(default_factory=list)
    @property
    def verbatim_valid(self): return self.valid
    @property
    def substantive(self): return not self.evidence_failures
    @property
    def evidence_valid(self):
        return self.valid and not self.evidence_failures
    def to_dict(self):
        out = asdict(self)
        out["verbatim_valid"] = self.valid
        out["evidence_valid"] = self.evidence_valid
        return out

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

# --- Evidence-substance guard ---------------------------------------------
# Recognised junk shapes only. A substantive cue (modal, finite claim /
# constraint verb, or a stated numeric limit) rescues a line from the
# heading/TOC/furniture shapes: "WE WILL DELIVER 50 UNITS BY 2030" and
# "Capacity limited to 50 units per year" are evidence, however they are
# capitalised or punctuated. Gerunds do not rescue ("Delivering
# Strategic Priorities" is a heading).

_SUBSTANTIVE_CUE = re.compile(
    r"\b(?:will|shall|must|cannot|can not|can't|aims?|aiming|"
    r"targets? (?:is|of|for|to|\d)|targeting|"
    r"pledges?|pledged|commits?|committed|guarantee[sd]?|"
    r"delivers?|delivered|increases?|increased|reduces?|reduced|"
    r"builds|built|invests?|invested|funded|procures?|procured|"
    r"limited (?:to|at|by)|limits? (?:to|on)|capped|"
    r"ceiling (?:of|at)|maximum (?:of|is)|"
    r"shortages? of|shortfall of|"
    r"unable|insufficient|unavailable|depends?|dependent on|requires?|"
    r"achieves?|achieved|reaches?|reached|expands?|expanded|"
    r"provides?|maintains?|maintained|ensures?|ensured|"
    r"remains?|remained|falls?|fell|exceeds?|exceeded|"
    r"allocates?|allocated|appropriates?|appropriated|"
    r"prioriti[sz](?:e|es|ed|ing)|objective is|is to|are to)\b", re.I)
_SMALL_WORDS = {"of", "the", "and", "for", "to", "in", "on", "a", "an",
                "by", "with", "at", "from", "&"}
_BANNER = re.compile(
    r"^(?:official(?:[- ]sensitive)?|unclassified|confidential|secret|"
    r"top secret|for official use only|draft|embargoed|"
    r"commercial in confidence|protect|restricted)"
    r"(?:\s*(?:\||\u00b7|\u2022|-|--|\u2014)\s*(?:\d{1,4}|page \d{1,4}))?$",
    re.I)
_PAGE_ONLY = re.compile(
    r"^(?:page\s+)?\d{1,4}(?:\s*(?:of|/)\s*\d{1,4})?$|"
    r"^[-=\u2013\u2014]\s*\d{1,4}\s*[-=\u2013\u2014]$", re.I)
_TOC_LEADER = re.compile(r"(?:\.\s*){3,}|\u00b7{3,}|\u2026{2,}|_{4,}")
_TOC_TITLE = re.compile(
    r"^(?:table of contents|contents|list of (?:figures|tables|"
    r"illustrations|annexes|appendices)|index of contents)\b", re.I)
_FURNITURE_TAIL = re.compile(
    r"^(.{2,80}?)\s*(?:\||\u00b7|\u2022|\u2014|--)\s*"
    r"(?:page\s+)?\d{1,4}$", re.I)
_COPYRIGHT = re.compile(
    r"^(?:\u00a9|copyright\b|all rights reserved\b|printed (?:on|in)\b|"
    r"isbn\b|issn\b|doi\s*:|https?://\S+$|www\.\S+$)", re.I)
_NUMBERED_HEADING = re.compile(
    r"^(?:chapter|section|part|appendix|annex|figure|table)\s+"
    r"[0-9ivxlc]+(?:\.\d+)*\b[:.]?\s*(.*)$|"
    r"^\d+(?:\.\d+){1,3}\s+(.*)$", re.I)
# Mojibake: UTF-8 decoded as Latin-1/Windows-1252 leaves these bigrams.
_MOJIBAKE = re.compile(
    r"\u00c3[\u0080-\u00bf]|\u00e2\u20ac|\u00c2[\u00a3\u00a9\u00b7]|"
    r"\u00d0[\u0080-\u00bf]|\u00d1[\u0080-\u00bf]")
_GEOMETRIC = frozenset("\u25a0\u25a1\u25aa\u25ab\u25b6\u25ba\u25c6\u25cf"
                       "\u25cb\u2605\u2713\u2714\ufffd\ufffe\uffff")

def _words(text):
    return re.findall(r"[A-Za-z][A-Za-z'’-]*|\d[\d,]*(?:\.\d+)?", text)

def _titlelike(text):
    """Most content words capitalised/all-caps (heading typography)."""
    words = [w for w in _words(text)
             if w.lower() not in _SMALL_WORDS and not w[0].isdigit()]
    if not words:
        return False
    capped = sum(1 for w in words if w[0].isupper())
    return capped / len(words) >= 0.6

def _allcaps(text):
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 4 and \
        sum(1 for c in letters if c.isupper()) / len(letters) >= 0.8

def garbled_reason(text):
    """Replacement/private-use/control glyphs and mojibake, or None.

    Registered ignorables (U+0007/U+0008/U+200B) are acceptable by the
    verbatim registry and do not count; ordinary whitespace does not
    count. One replacement glyph is enough: the word it sits in is not
    the word the document printed, so the quote cannot carry a claim.
    """
    for c in text:
        o = ord(c)
        if c in _GEOMETRIC or 0xE000 <= o <= 0xF8FF:
            return f"replacement/private-use/geometric glyph U+{o:04X}"
        if (o < 0x20 and c not in "\t\n\r\f" and c not in IGNORABLE) \
                or 0x7F <= o <= 0x9F:
            return f"control character U+{o:04X}"
    if _MOJIBAKE.search(text):
        return "mojibake sequence (mis-decoded UTF-8)"
    # Symbol soup: long, almost no letters/digits. A numeric table row
    # keeps its digits and passes this test; it is not a claim, but it
    # is also not garbled, and other shapes decide its fate.
    non_space = [c for c in text if not c.isspace()]
    if len(non_space) >= 12:
        alnum = sum(1 for c in non_space if c.isalnum())
        if alnum / len(non_space) < 0.35:
            return "symbol-dense extraction artefact"
    # Vowel-less long tokens are extraction garble, not words. All-caps
    # acronyms and digit-bearing identifiers are exempt.
    for tok in re.findall(r"[A-Za-z]{8,}", text):
        if not tok.isupper() and not re.search(r"[aeiouyAEIOUY]", tok):
            return f"vowel-less garbled token {tok!r}"
    return None

def _is_toc_line(line):
    s = line.strip()
    if not s:
        return False
    if _TOC_TITLE.match(s) and len(_words(s)) <= 8 \
            and not _SUBSTANTIVE_CUE.search(s):
        return True
    if _TOC_LEADER.search(s):
        # Dotted leaders are a TOC signature even without a page number
        # surviving extraction; a substantive sentence does not carry
        # them (an ellipsis is one glyph or three spaced dots in prose,
        # but leaders run to the page number at line end).
        tail = s[_TOC_LEADER.search(s).end():].strip()
        if re.fullmatch(r"\d{1,4}", tail) or len(tail) <= 4:
            return True
    # "3.2 Force Development 42": numbered/title-like, trailing page
    # number, no claim cue. A year (19xx/20xx) is not a page number.
    m = re.match(r"^(.+?)\s+(\d{1,4})$", s)
    if m and not re.fullmatch(r"(?:19|20)\d\d", m.group(2)):
        head = m.group(1)
        if len(_words(s)) <= 14 and not _SUBSTANTIVE_CUE.search(s) \
                and (_titlelike(head) or _allcaps(head)
                     or _NUMBERED_HEADING.match(s)):
            return True
    return False

def _is_furniture_line(line):
    s = line.strip()
    if not s:
        return False
    if _BANNER.match(s) or _PAGE_ONLY.match(s) or _COPYRIGHT.match(s):
        return True
    if re.fullmatch(r"(?:version|v)\s*\d+(?:\.\d+)*"
                    r"(?:\s*(?:\||\u00b7|-)\s*.{0,30})?", s, re.I):
        return True
    # Running header/footer: title-like text, separator, page number.
    m = _FURNITURE_TAIL.match(s)
    if m and len(_words(s)) <= 14 and not _SUBSTANTIVE_CUE.search(s) \
            and (_titlelike(m.group(1)) or _allcaps(m.group(1))):
        return True
    return False

def _is_heading_line(line):
    s = line.strip().strip("#").strip()
    if not s or len(_words(s)) > 14:
        return False
    if _SUBSTANTIVE_CUE.search(s):
        return False
    if _TOC_TITLE.match(s):
        return True
    m = _NUMBERED_HEADING.match(s)
    if m:
        rest = m.group(1) or m.group(2) or ""
        # "3.2 the department's plan for 2030" in lowercase prose is a
        # fragment, not typography; numbered headings are title-like,
        # all-caps, or short.
        if _titlelike(rest) or _allcaps(rest) or len(_words(rest)) <= 6:
            return True
    if (_titlelike(s) or _allcaps(s)) and len(_words(s)) >= 1:
        # A single capitalised word ("Beta") is not rejected: it may be
        # a name fragment the caller asked to verify. Two or more
        # title-like words with no claim cue is heading typography.
        return len(_words(s)) >= 2
    return False

def non_substantive_line_kind(line):
    """'table_of_contents'|'page_furniture'|'heading_only'|None for one
    extracted line. Used by the offline extractor to drop junk lines
    before sentence selection, and by assess_evidence for quotes."""
    s = line.strip()
    if not s:
        return None
    if _TOC_TITLE.match(s) or _TOC_LEADER.search(s):
        if _is_toc_line(s):
            return "table_of_contents"
    if _is_furniture_line(s):
        return "page_furniture"
    if _is_toc_line(s):
        return "table_of_contents"
    if _is_heading_line(s):
        return "heading_only"
    return None

_SENTENCE_STARTER = r"(?:The|This|We|It|In|On|By|For|With|Under|Over)"

def strip_glued_heading_prefix(text):
    """Remainder after a heading/furniture prefix glued to a sentence
    on the same line, or None. Extraction may select the remainder
    (itself a verbatim substring); a quote presented whole, heading
    included, is rejected by assess_evidence instead of repaired."""
    s = text.strip()
    # Banner/furniture prefix: "OFFICIAL | 42 The department will ..."
    m = re.match(r"^(?:official(?:[- ]sensitive)?|unclassified|"
                 r"confidential|secret|top secret)\s*"
                 r"(?:\||\u00b7|\u2022|-|--|\u2014)\s*\d{1,4}\s+"
                 r"(?=" + _SENTENCE_STARTER + r"\b)", s, re.I)
    if m:
        return s[m.end():]
    # Camel-glued: "Strategic PrioritiesThe department will ..." /
    # "PRIORITIESThe department will ..."
    m = re.match(r"^(.{4,}?[a-z])(" + _SENTENCE_STARTER + r")\s", s)
    if m and (_titlelike(m.group(1)) or _allcaps(m.group(1))) \
            and not _SUBSTANTIVE_CUE.search(m.group(1)):
        return s[len(m.group(1)):]
    # All-caps heading, space-glued: "STRATEGIC PRIORITIES The ..."
    m = re.match(r"^([A-Z][A-Z&'’-]*(?:\s+[A-Z][A-Z&'’-]*)+)\s+"
                 r"(?=" + _SENTENCE_STARTER + r"\b)", s)
    if m and not _SUBSTANTIVE_CUE.search(m.group(1)):
        return s[m.end():]
    # Numbered/title heading, space-glued: "3.2 Force Development The
    # department will ..." Heading segment: title-like, no claim cue.
    m = re.match(r"^(\d+(?:\.\d+)*\s+(?:[A-Z][\w'’-]*\s+){1,6}?)"
                 r"(?=" + _SENTENCE_STARTER + r"\b)", s)
    if m and not _SUBSTANTIVE_CUE.search(m.group(1)):
        return s[m.end():]
    return None

# --- Context qualifications ------------------------------------------------
# A quote that drops its condition asserts more than the source. The
# patterns are deliberately narrow (explicit conditional/contingent
# language), so ordinary sentence excerpting is untouched.

_QUALIFIER = re.compile(
    r"\b(?:subject to|contingent (?:on|upon)|conditional on|"
    r"provided that|providing that|on condition that|only if|"
    r"unless|except (?:where|when|if|for)|assuming|"
    r"where possible|as far as possible|in principle|"
    r"pending (?:approval|appropriation|funding|confirmation)|"
    r"once (?:funding|approval|appropriation)[^.]{0,40}?"
    r"(?:approved|secured|confirmed)|"
    r"if (?:funding|approval|appropriation|parliament|the treasury|"
    r"suppliers?|industry)[^.]{0,60}?(?:approved|secured|available|"
    r"delivers?|agrees?|permits?)|"
    r"does not guarantee|no guarantee|not a guarantee|"
    r"only (?:in|for|at) (?:the )?(?:pilot|trial|initial|first))\b",
    re.I)
_NEGATION_TAIL = re.compile(
    r"\b(?:will not|shall not|must not|cannot|can not|never|"
    r"no longer|not|n't)\b[^.]{0,30}$", re.I)
_QUALIFIER_SENTENCE = re.compile(
    r"^(?:subject to|contingent on|conditional on|provided that|"
    r"only if|assuming)\b[^.]{0,120}[:.]?$|"
    r"^(?:this|these|that|the following)\b[^.]{0,80}?\b"
    r"(?:subject to|contingent on|conditional on|provided that|"
    r"only if|does not guarantee)\b", re.I)

def qualifications_in(text):
    """Explicit qualifier phrases present in ``text`` (preserved)."""
    return sorted({m.group(0).lower()
                   for m in _QUALIFIER.finditer(text or "")})

def is_qualifier_sentence(text):
    """A standalone sentence/fragment whose job is to qualify an
    adjacent claim ("This commitment is subject to appropriation.")."""
    s = (text or "").strip()
    if not s or len(s) > 240:
        return False
    if _QUALIFIER_SENTENCE.match(s):
        # "Subject to funding, the department will deliver ..." carries
        # its own claim and qualification together; it is not a
        # standalone qualifier to be merged into a neighbour.
        if re.match(r"^(?:subject to|contingent on|conditional on|"
                    r"provided that|only if|assuming)\b", s, re.I) \
                and re.search(r"\b(?:will|shall|must|pledges?|"
                              r"commits?|targets?|aims?)\b", s, re.I):
            return False
        return True
    return False

def is_forward_qualifier(text):
    s = (text or "").strip()
    return bool(re.match(
        r"^(?:subject to|contingent on|conditional on|provided that|"
        r"only if|assuming)\b", s, re.I)
        or re.match(r"^the following\b[^.]{0,80}?\b(?:subject to|"
                    r"contingent on|conditional on)\b", s, re.I)) \
        and is_qualifier_sentence(s)

def is_backward_qualifier(text):
    s = (text or "").strip()
    return bool(re.match(
        r"^(?:this|these|that)\b[^.]{0,80}?\b(?:subject to|"
        r"contingent on|conditional on|provided that|only if|"
        r"does not guarantee)\b", s, re.I)
        or re.match(r"^(?:subject to|contingent on|conditional on)\b"
                    r"[^.]{0,120}[.:]$", s, re.I)) \
        and is_qualifier_sentence(s)

def _sentence_bounds(chunk_text, start, end):
    lo = 0
    for m in re.finditer(r"[.!?][\"'”’)]?\s+|\n\s*\n", chunk_text[:start]):
        lo = m.end()
    hi = len(chunk_text)
    m = re.search(r"[.!?][\"'”’)]?(?=\s|$)|(?=\n\s*\n)",
                  chunk_text[end:])
    if m:
        hi = end + m.end()
    return lo, hi

def _adjacent_sentences(chunk_text, lo, hi):
    before = chunk_text[:lo].strip()
    prev = ""
    if before:
        parts = re.split(r"(?<=[.!?])\s+|\n\s*\n", before)
        prev = parts[-1].strip() if parts else ""
    after = chunk_text[hi:].strip()
    nxt = ""
    if after:
        nxt = re.split(r"(?<=[.!?])\s+|\n\s*\n", after)[0].strip()
    return prev, nxt

def assess_evidence(quote, chunk_text=None, start=None, end=None):
    """Substance assessment for one quote.

    ``start``/``end`` are the match offsets inside ``chunk_text`` when
    known (context-qualification and truncation checks need them);
    without them only the quote's own shape is assessed. Returns
    {"failures": [...], "reasons": {code: why},
     "qualifications": [qualifiers preserved inside the quote]}.
    """
    failures, reasons = [], {}
    def add(code, why):
        if code not in failures:
            failures.append(code); reasons[code] = why
    q = (quote or "").strip()
    quals = qualifications_in(q)
    if not q:
        add("heading_only", "empty quote carries no claim")
        return {"failures": failures, "reasons": reasons,
                "qualifications": quals}
    garbled = garbled_reason(q)
    if garbled:
        add("replacement_or_garbled_glyphs", garbled)
    lines = [ln.strip() for ln in q.splitlines() if ln.strip()]
    kinds = [non_substantive_line_kind(ln) for ln in lines]
    if len(lines) == 1:
        if kinds[0]:
            add(kinds[0], f"quote is a {kinds[0].replace('_', ' ')} "
                          "line, not a claim")
    elif lines:
        # Junk line(s) glued to substantive text contaminate the quote;
        # the substantive remainder must be re-extracted clean, not
        # silently repaired here. A wrapped sentence is not flagged
        # for a heading-like first fragment when the next line plainly
        # continues it (lowercase continuation).
        for i, (ln, kind) in enumerate(zip(lines, kinds)):
            if not kind:
                continue
            if kind == "heading_only" and i + 1 < len(lines) \
                    and lines[i + 1][:1].islower():
                continue
            if all(k for k in kinds):
                add(kind, "every line of the quote is non-substantive")
            elif kind == "heading_only":
                add("glued_heading",
                    "heading line glued to substantive text")
            else:
                add(kind, f"{kind.replace('_', ' ')} line glued to "
                          "substantive text")
    if strip_glued_heading_prefix(q) is not None \
            and "glued_heading" not in failures \
            and not (len(lines) == 1 and kinds[0]):
        add("glued_heading",
            "heading/furniture prefix glued to the sentence on one line")
    # Repeated standalone line in the chunk = running header/footer,
    # even when its wording alone looks like a title. Substantive
    # repeated sentences (slogans with a modal) are exempt.
    if chunk_text and len(lines) == 1 \
            and len(_words(q)) <= 10 \
            and not _SUBSTANTIVE_CUE.search(q):
        occurrences = sum(1 for ln in chunk_text.splitlines()
                          if ln.strip() == q)
        if occurrences >= 3:
            add("page_furniture",
                f"line repeats {occurrences} times as a standalone "
                "line (running header/footer)")
    # Context: omitted qualifier / negation / mid-word truncation.
    if chunk_text is not None and start is not None and end is not None \
            and 0 <= start < end <= len(chunk_text):
        if start > 0 and chunk_text[start - 1].isalnum() \
                and q[:1].isalnum():
            add("truncated_word", "quote starts mid-word in the source")
        if end < len(chunk_text) and chunk_text[end].isalnum() \
                and q[-1:].isalnum():
            add("truncated_word", "quote ends mid-word in the source")
        lo, hi = _sentence_bounds(chunk_text, start, end)
        omitted_before = chunk_text[lo:start]
        omitted_after = chunk_text[end:hi]
        for where, omitted in (("before", omitted_before),
                               ("after", omitted_after)):
            found = qualifications_in(omitted)
            if found:
                add("context_qualification_omitted",
                    f"qualifier {found[0]!r} in the source sentence "
                    f"{where} the quote is not preserved in the quote")
        if _NEGATION_TAIL.search(omitted_before.strip()):
            add("context_qualification_omitted",
                "negation immediately before the quote in the source "
                "sentence is not preserved in the quote")
        prev, nxt = _adjacent_sentences(chunk_text, lo, hi)
        # Direction matters: a forward qualifier ("Subject to
        # appropriation:" / "The following commitment is subject
        # to ...") qualifies the next claim; a backward qualifier
        # ("This commitment is subject to ...") qualifies the
        # previous one. Flagging both directions would cascade
        # rejections onto neighbouring unqualified claims.
        if prev and is_forward_qualifier(prev) and prev not in q:
            add("context_qualification_omitted",
                f"preceding qualifier {prev[:80]!r} is not preserved "
                "with the quote")
        if nxt and is_backward_qualifier(nxt) and nxt not in q:
            add("context_qualification_omitted",
                f"following qualifier {nxt[:80]!r} is not preserved "
                "with the quote")
    return {"failures": failures, "reasons": reasons,
            "qualifications": quals}

def evidence_failures(quote, chunk_text=None, start=None, end=None):
    return assess_evidence(quote, chunk_text, start, end)["failures"]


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
    # Evidence guard: assessed against the unique match span when there
    # is one (context checks), otherwise against the quote's own shape.
    # It never changes the verbatim verdict above.
    if len(matches)==1:
        s,e,_cls=matches[0]
        assessed=assess_evidence(quote, chunk_text, s, e)
    else:
        assessed=assess_evidence(quote, chunk_text)
    v.evidence_failures=assessed["failures"]
    v.evidence_reasons=assessed["reasons"]
    v.qualifications=assessed["qualifications"]
    return v

def g4_union(validations):
    """Union of ambiguous/over_length/non_contiguous over raw occurrences.
    Each occurrence counts once."""
    total=len(validations)
    num=sum(1 for v in validations
            if {"ambiguous","over_length","non_contiguous"} & set(v.failures))
    return {"numerator":num,"denominator":total,
            "rate":(num/total if total else 0.0)}
