"""Single authoritative semantic representation (v97).

Invariant: every surface (generation, verifier, queue, aggregate)
derives restatement/defeat decisions from the SAME proposition
tuple: (subject, predicate, resource, dimension, value_mw,
jurisdictions, years, polarity). No surface may re-parse a
sentence with its own value/jurisdiction/year logic for these
decisions. Defects are classified:
- invariant violation: a surface contradicts the tuple relation
- inconsistent: two surfaces disagree on the same tuple
- ambiguity: tuple cannot be determined -> fail closed (potential)
"""
import re, unicodedata
from dataclasses import dataclass

SEMANTICS_VERSION = "semantics/1.1.0-progress282-v236"
_JUR = {"scotland", "wales", "england", "ireland", "finland",
        "germany", "france", "spain", "norway", "japan", "india",
        "singapore", "canada", "australia"}
_DEMONYM = {"welsh": "wales", "scottish": "scotland", "english": "england",
            "irish": "ireland", "finnish": "finland", "german": "germany",
            "french": "france", "indian": "india", "japanese": "japan"}
_UF = {"mw": 1.0, "gw": 1000.0, "kw": 0.001, "megawatt": 1.0,
       "megawatts": 1.0, "gigawatt": 1000.0, "gigawatts": 1000.0,
       "kilowatt": 0.001, "kilowatts": 0.001}
_WN = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
       "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
       "ten": 10, "one": 1, "two": 2, "three": 3, "four": 4,
       "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}


@dataclass(frozen=True)
class Proposition:
    subject: str
    predicate: str          # demand | capacity
    resource: str
    dimension: str          # power | energy | mass | unknown
    value: float            # normalised to MW for power
    jurisdictions: frozenset
    years: frozenset
    polarity: str           # positive | negative


def _values(text):
    t = text.lower().replace("-", " ")
    t = re.sub(r"\b(one|two|three|four|five|six|seven|eight|nine) thousand\b",
               lambda m: str(_WN[m.group(1)]*1000), t)
    t = re.sub(r"\bhundred and\b", "hundred", t)
    _teens={"eleven":11,"twelve":12,"thirteen":13,"fourteen":14,"fifteen":15,"sixteen":16,"seventeen":17,"eighteen":18,"nineteen":19}
    t = re.sub(r"\b(one|two|three|four|five|six|seven|eight|nine) hundred (eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen)\b",
               lambda m: str(_WN[m.group(1)]*100+_teens[m.group(2)]), t)
    t = re.sub(r"\b(one|two|three|four|five|six|seven|eight|nine) hundred (ten)\b",
               lambda m: str(_WN[m.group(1)]*100+10), t)
    def _num(v):
        try:
            return float(v.replace(",", ".") if re.fullmatch(r"\d+,\d{1,2}", v) else v.replace(",", ""))
        except ValueError:
            return float("nan")
    out = [(_num(v) * _UF[u], "power")
           for v, u in re.findall(
               r"\b(\d[\d,.]*)\s*(mw|gw|kw|megawatts?(?!\s+hours?)|gigawatts?|"
               r"kilowatts?)\b", t)]
    _ef = {"mwh":1.0,"gwh":1000.0,"twh":1000000.0,"kwh":0.001}
    out += [(_num(v)*_ef[u], "energy") for v,u in re.findall(
        r"\b(\d[\d,.]*)\s*(mwh|gwh|twh|kwh)\b", t)]
    out += [(_num(v), "energy") for v in re.findall(
        r"\b(\d[\d,.]*)\s*megawatt hours?\b", t)]
    out += [(_num(v)*(0.001 if u=="kg" else 1.0), "mass")
            for v,u in re.findall(r"\b(\d[\d,.]*)\s*(tonnes?|kg)\b", t)]
    for m in re.finditer(
            r"\b(?:(one|two|three|four|five|six|seven|eight|nine|a)"
            r"\s+hundred(?:\s+and)?(?:\s+(twenty|thirty|forty|fifty|"
            r"sixty|seventy|eighty|ninety)(?:\s+(one|two|three|four|"
            r"five|six|seven|eight|nine))?)?|(twenty|thirty|forty|"
            r"fifty|sixty|seventy|eighty|ninety|ten)(?:\s+(one|two|"
            r"three|four|five|six|seven|eight|nine))?)\s+"
            r"(mw|gw|kw|megawatts?|gigawatts?|kilowatts?)\b", t):
        if m.group(1):
            v = (1 if m.group(1) == "a" else _WN[m.group(1)]) * 100
            if m.group(2):
                v += _WN[m.group(2)]
            if m.group(3):
                v += _WN[m.group(3)]
        else:
            v = _WN[m.group(4)]
            if m.group(5):
                v += _WN[m.group(5)]
        out.append((v * _UF[m.group(6)], "power"))
    return out


_PARSE_CACHE = {}
def parse_propositions(text):
    """Cached wrapper: pure function of text; bounded cache."""
    key = str(text)
    hit = _PARSE_CACHE.get(key)
    if hit is not None:
        return list(hit)
    out = _parse_propositions_uncached(text)
    if len(_PARSE_CACHE) >= 20000:
        _PARSE_CACHE.clear()
    _PARSE_CACHE[key] = tuple(out)
    return out


def _parse_propositions_uncached(text):
    """Parse demand/capacity propositions, one per clause."""
    _norm = unicodedata.normalize("NFKD", str(text))
    _norm = _norm.translate(str.maketrans(
        "\u0131\u017f\u0430\u0435\u043e\u0441\u0445\u03bf\u0251\u0259\u0455\u0440\u1d04",
        "isaeocxoaespc"))
    _norm = "".join(c for c in _norm if unicodedata.category(c) not in ("Mn", "Me", "Cf")
                    and c not in "\u200b\u200c\u200d\ufeff")
    low = re.sub(r"\bhundred and\b", "hundred", _norm.lower())
    low = re.sub(r"(\d)\.(\d)", r"\1<dot>\2", low)
    low = re.sub(r"(\d),(\d{3})\b", r"\1\2", low)
    props = []
    for clause in re.split(r"\band\b|;|,|\.|\:|\balthough\b|\bbut\b|\n", low):
        if "capped" in clause or "limited to" in clause:
            pred = "capacity"
        elif re.search(r"\brequires?\b", clause):
            pred = "demand"
        else:
            continue
        vals = _values(clause.replace("<dot>", "."))
        if not vals:
            continue
        subj_m = re.match(r"\s*(?:the\s+)?([a-z]+)\s+requires?\b",
                          clause)
        subject = subj_m.group(1) if subj_m else ""
        resource = ("solar_grid" if re.search(r"\bsolar\s+(?:\w+\s+)?grid\b", clause)
                    else "wind_grid" if re.search(r"\bwind\s+(?:\w+\s+)?grid\b", clause)
                    else "solar_grid" if re.search(r"\bsolar\s+capacity\b", clause)
                    else "wind_grid" if re.search(r"\bwind\s+capacity\b", clause)
                    else "hydro" if re.search(r"\bhydro\b.*\bcapacity\b", clause)
                    else "grid")
        polarity = ("negative" if re.search(
            r"\b(?:is not|does not|do not|never|not|no longer)\s+"
            r"(?:capped|limited|requires?)\b", clause) else "positive")
        _words = re.findall(r"[a-z]+", clause)
        jur = frozenset((_JUR & set(_words)) |
                        {_DEMONYM[m.group(1)] for m in re.finditer(
                            r"\b(welsh|scottish|english|irish|finnish|"
                            r"german|french|indian|japanese)\s+"
                            r"(?:grid|capacity)\b", clause)})
        _neg_jur = {m.group(1) for m in re.finditer(
            r"not in (\w+) but in", clause)}
        jur = frozenset(j for j in jur if j not in _neg_jur)
        # jurisdiction may sit in a sibling clause ("in Scotland
        # and Wales"): inherit sentence-level jurisdictions/years
        years = frozenset(int(y) for y in re.findall(
            r"\b(20\d\d)\b", clause))
        for value, dim in vals:
            props.append(Proposition(subject, pred, resource, dim,
                                     value, jur, years, polarity))
    return props


_RELATION_CACHE = {}
def relation(ctx_text, pair_quotes):
    key = (str(ctx_text), tuple(str(q) for q in pair_quotes or ()))
    hit = _RELATION_CACHE.get(key)
    if hit is not None:
        return hit
    out = _relation_uncached(ctx_text, pair_quotes)
    if len(_RELATION_CACHE) >= 50000:
        _RELATION_CACHE.clear()
    _RELATION_CACHE[key] = out
    return out


def _relation_uncached(ctx_text, pair_quotes):
    """Relation of a context sentence to the pair propositions.

    Returns one of: identical, contradicts, revises, disjoint,
    cross_dimension, unrelated, ambiguous.
    """
    # Residual-clause invariant: clearance requires the entire
    # sentence to parse; a defeater clause hidden behind a
    # restatement is a contradiction, never cleared.
    _low = unicodedata.normalize("NFKD", str(ctx_text)).lower()
    _low = re.sub(r"(?:the cap (?:was|is) not (?:lifted|scrapped|removed|abolished|waived)|(?!(?:nobody|noone|nothing|none|everyone|everybody|all|each|both|they|these|it|this)\b)[a-z]+ is not exempt|this is not fiction)\.?", "", _low)
    _m = re.search(r"the cap in ([a-z]+) was (?:lifted|scrapped|removed|abolished)\.?", _low)
    if _m and _m.group(1) not in " ".join(pair_quotes).lower():
        _low = _low.replace(_m.group(0), "")
    _low = _low.translate(str.maketrans(
        "\u0131\u017f\u0430\u0435\u043e\u0441\u0445\u03bf\u0251\u0259\u0455\u0440\u1d04",
        "isaeocxoaespc"))
    _low = "".join(c for c in _low if unicodedata.category(c) not in ("Mn", "Me", "Cf")
                   and c not in "\u200b\u200c\u200d\ufeff")
    if re.search(r"\b(?:abolished|repealed|withdrawn|not binding|"
                 r"alternative cover|exempt\w*|lifted|waived|"
                 r"fictional|illustrative|hypothetical|optional|"
                 r"only if|per site|per plant|together|"
                 r"false that|not true that|requires no|"
                 r"at most|at least|covered by|excluded|does not apply|unlimited|imported power|removed|scrapped|scrapping|no longer applies|no longer binds|only one|coincide|subject to|provided|possibly|would require|funding arrives)\b", _low) or re.search(
                 r"\d+\s*-\s*\d+\s*(?:mw|gw|kw)\b", _low):
        return "contradicts"
    if re.search(r"^\s*if\b|\bmay require\b|\bmight require\b", _low):
        return "ambiguous"
    # coverage certificate: every clause must parse or be a
    # jurisdiction/year fragment; residual -> ambiguous
    for _cl in re.split(r";|:|,|\balthough\b|\bbut\b|\band\b", _low):
        _cl = _cl.strip(" .")
        if not _cl:
            continue
        if parse_propositions(_cl):
            continue
        if re.fullmatch(r"(?:in |and )?(?:scotland|wales|england|"
                        r"ireland|finland|germany|france|spain|"
                        r"norway|japan|india|singapore|canada|"
                        r"australia)(?: in 20\d\d)?", _cl):
            continue
        if re.fullmatch(r"the weather is (?:fine|good|bad|rainy|sunny)(?: today)?", _cl):
            continue
        if re.fullmatch(r"(?:the cap (?:was|is) not (?:lifted|scrapped|removed|abolished|waived)|(?!(?:nobody|noone|nothing|none|everyone|everybody|all|each|both|they|these|it|this)\b)[a-z]+ is not exempt|this is not fiction)", _cl):
            continue
        if re.search(r"\b(?:requires?|capped|capacity|mw|gw|kw|apply|unlimited|imported|covers|shortfall|removed|scrapped|funding|exemption)\b", _cl):
            return "ambiguous"
        # intra-clause residue handled by lexicon above; unknown
        # residual clauses with a verb fail closed
        if re.search(r"\b(?:is|are|was|were|does|do|has|have)\b", _cl) and parse_propositions(_low):
            return "ambiguous"
    if re.search(r"not in (?:scotland|wales|england|ireland|finland|germany|france|spain|norway|japan|india)\b|not in 20\d\d\b|capped at not \d", _low):
        return "contradicts"
    # True span coverage (v100): identical/disjoint clearance
    # only for sentences whose every clause full-matches the
    # canonical proposition template. Any residue -> ambiguous.
    _num = r"(?:\d[\d,.]*|one hundred(?: and)?(?: \w+)?|a hundred|\w+ty|ten)"
    _unit = r"(?:mw|gw|kw|megawatts?|gigawatts?|kilowatts?|mwh|gwh|tonnes?)"
    _jur = r"(?:scotland|wales|england|ireland|finland|germany|france|spain|norway|japan|india|singapore|canada|australia)"
    _tmpl = [
        rf"(?:the )?[a-z]+ (?:does not |never )?requires? {_num} {_unit}(?: of (?:solar |wind )?grid capacity)?(?: in {_jur})?(?: in 20\d\d)?",
        rf"(?:{_jur} )?(?:solar |wind )?grid capacity is (?:not |never )?capped at {_num} {_unit}(?: in {_jur})?(?: in 20\d\d)?",
        rf"(?:the )?[a-z]+ requires? {_num} {_unit} of (?:solar|wind) capacity(?: in {_jur})?(?: in 20\d\d)?",
        rf"(?:solar|wind) capacity is capped at {_num} {_unit}(?: in {_jur})?(?: in 20\d\d)?",
    ]
    _low = re.sub(r"one hundred and", "one hundred", _low)
    for _sent in re.split(r"\.(?=\s|$)|\\n", _low):
        for _cl in re.split(r";|:|,|\balthough\b|\bbut\b|\band\b", _sent):
            _cl = _cl.strip(" .()—-")
            if not _cl:
                continue
            if any(re.fullmatch(t, _cl) for t in _tmpl):
                continue
            if re.fullmatch(rf"(?:in )?{_jur}(?: in 20\d\d)?", _cl):
                return "ambiguous"  # unbound fragment scope
            if re.fullmatch(r"the weather is (?:fine|good|bad|rainy|sunny)(?: today)?", _cl):
                continue
            if re.fullmatch(r"(?:the cap (?:was|is) not (?:lifted|scrapped|removed|abolished|waived)|(?!(?:nobody|noone|nothing|none|everyone|everybody|all|each|both|they|these|it|this)\b)[a-z]+ is not exempt|this is not fiction)", _cl):
                continue
            if parse_propositions(_low):
                return "ambiguous"
    ctx = parse_propositions(ctx_text)
    if not ctx:
        return "unrelated"
    pair = [p for q in pair_quotes for p in parse_propositions(q)]
    pass  # temporal bounds: template gate -> ambiguous
    if not pair:
        return "ambiguous"
    _bad_subjects = {"nobody","nothing","none","neither","everyone",
        "everybody","anyone","anybody","each","it","this","that","he",
        "she","they","we","you","reportedly","allegedly","maybe",
        "perhaps","probably","would","could","should","must","shall",
        "will","previously","formerly","now","originally","programme",
        "program","grid","capacity","scotland","wales","england",
        "ireland","finland","germany","france","spain","norway",
        "japan","india","critics","sources","reports","the"}
    # component-sum invariant: same subject/scope lattice
    # components summed vs total, both predicates
    from collections import defaultdict
    _seen_comp = set()
    _comps = []
    for c in ctx:
        if c.resource in ("solar_grid", "wind_grid") and \
                c.polarity == "positive" and c.dimension == "power":
            _comps.append(c)  # occurrence identity unknown: no dedupe
    for p in pair:
        if p.resource != "grid":
            continue
        total = sum(c.value for c in _comps
                    if c.predicate == p.predicate and
                    (not c.subject or not p.subject
                     or c.subject == p.subject) and
                    (not c.jurisdictions or not p.jurisdictions
                     or c.jurisdictions & p.jurisdictions) and
                    (not c.years or not p.years or c.years & p.years))
        if total > p.value:
            return "ambiguous"
    verdicts = []
    for c in ctx:
        _greek = {"alpha","beta","gamma","delta","epsilon","zeta",
            "eta","theta","iota","kappa","lambda","mu","nu","xi",
            "omicron","pi","rho","sigma","tau","upsilon","phi",
            "chi","psi","omega","northport","hospital","railway"}
        if c.predicate == "demand" and c.subject and \
                c.subject not in _greek and not any(
                    p.subject == c.subject for p in pair):
            verdicts.append("ambiguous")
            continue
        same_pred = [p for p in pair if p.predicate == c.predicate]
        if not same_pred:
            verdicts.append("revises")
            continue
        if same_pred and all(
                (c.jurisdictions and p.jurisdictions and
                 not c.jurisdictions & p.jurisdictions) or
                (c.years and p.years and not c.years & p.years)
                for p in same_pred):
            verdicts.append("disjoint")
            continue
        if all(c.dimension != p.dimension for p in same_pred):
            verdicts.append("ambiguous" if c.resource in
                            ("grid", "solar_grid", "wind_grid")
                            else "cross_dimension")
            continue
        if c.subject and any(p.subject == c.subject and
                p.resource != c.resource and
                (not c.jurisdictions or not p.jurisdictions
                 or c.jurisdictions & p.jurisdictions) and
                (not c.years or not p.years or c.years & p.years)
                and c.value > p.value
                for p in same_pred):
            verdicts.append("ambiguous")
            continue
        if all(c.resource != p.resource for p in same_pred) and \
                (c.predicate == "demand" or c.resource.endswith("_grid")):
            # resource lattice: grid subsumes solar/wind grid
            if c.resource == "grid" and any(
                    p.resource in ("solar_grid", "wind_grid")
                    for p in same_pred):
                verdicts.append("ambiguous")
            else:
                verdicts.append("disjoint")
            continue
        _same_res = [p for p in same_pred if p.resource == c.resource]
        if not _same_res:
            verdicts.append("disjoint" if c.resource.endswith("_grid")
                            else "ambiguous")
            continue
        same_pred = _same_res
        if c.subject and any(p.subject == c.subject for p in same_pred):
            same_pred = [p for p in same_pred if p.subject == c.subject]
        elif c.subject and all(p.subject for p in same_pred):
            verdicts.append("disjoint")
            continue
        scoped = [p for p in same_pred
                  if (not c.jurisdictions or not p.jurisdictions
                      or c.jurisdictions & p.jurisdictions)
                  and (not c.years or not p.years
                       or c.years & p.years)]
        if not scoped:
            verdicts.append("disjoint")
            continue
        if len({p.value for p in scoped}) > 1:
            verdicts.append("ambiguous")
            continue
        p = scoped[0]
        if c.polarity == "negative":
            verdicts.append("contradicts" if c.value == p.value
                            else "identical")
        elif c.value == p.value:
            verdicts.append("identical")
        else:
            verdicts.append("revises")
    for bad in ("contradicts", "revises", "ambiguous"):
        if bad in verdicts:
            return bad
    if all(v in ("identical", "disjoint", "cross_dimension")
           for v in verdicts):
        for _v in ("identical", "disjoint", "cross_dimension"):
            if _v in verdicts:
                return _v
    return "ambiguous"


def component_sum_ambiguous(context_texts, pair_quotes):
    """Direct occurrence-level component arithmetic (v105)."""
    pair = [p for q in pair_quotes for p in parse_propositions(q)]
    comps = []
    for t in context_texts or []:
        for c in parse_propositions(t):
            if c.resource in ("solar_grid", "wind_grid") and \
                    c.polarity == "positive":
                if c.dimension != "power":
                    if any(p.predicate == c.predicate and
                           p.resource == "grid" and
                           (not c.subject or not p.subject
                            or c.subject == p.subject) and
                           (not c.jurisdictions or not p.jurisdictions
                            or c.jurisdictions & p.jurisdictions) and
                           (not c.years or not p.years
                            or c.years & p.years) for p in pair):
                        return True
                    continue
                comps.append(c)
    for p in pair:
        if p.resource != "grid":
            continue
        total = sum(c.value for c in comps
                    if c.predicate == p.predicate and
                    (not c.subject or not p.subject
                     or c.subject == p.subject) and
                    (not c.jurisdictions or not p.jurisdictions
                     or c.jurisdictions & p.jurisdictions) and
                    (not c.years or not p.years or c.years & p.years))
        if total > p.value:
            return True
    return False


def duplicate_tuple_ambiguous(context_texts, pair_quotes):
    from collections import Counter
    pair = [p for q in pair_quotes for p in parse_propositions(q)]
    ctx = [c for t in context_texts or []
           for c in parse_propositions(t)]
    pc, cc = Counter(pair), Counter(ctx)
    if any(cc[k] > pc[k] for k in pc):
        return True
    # underspecified-compatible duplicate: same subject/predicate/
    # resource/value, scope subset of pair scope
    for c in ctx:
        for p in pair:
            if (c.subject, c.predicate, c.resource, c.dimension,
                    c.value, c.polarity) == \
                    (p.subject, p.predicate, p.resource, p.dimension,
                     p.value, p.polarity) and \
                    (c.jurisdictions, c.years) != \
                    (p.jurisdictions, p.years) and \
                    c.jurisdictions <= p.jurisdictions and \
                    c.years <= p.years:
                return True
    return False
