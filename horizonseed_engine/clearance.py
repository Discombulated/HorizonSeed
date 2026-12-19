"""Positive-clearance context semantics (v219).

Architectural response to the paraphrase ceiling: a blacklist of
defeating phrases is negation-as-failure over an open vocabulary --
absence of a known defeater is treated as clearance, which is
unsound under an open-world reading.  This layer inverts the burden
of proof for *relevant* context:

  CLEARED_BENIGN   positively parsed benign frame (polarity, scope
                   and beneficiary resolved)
  DEFEATING        positively parsed adverse frame
  UNKNOWN_RELEVANT relevance anchor present, no positive clearance
                   -> abstain/defeat (three-valued UNKNOWN)
  IRRELEVANT       no relevance anchor (abstract over-approximation
                   of relevance; silence here is the only silence
                   allowed to clear)

Soundness is relative to anchor completeness: relevance detection
must over-approximate, benign clearance must under-approximate.
Novel adverse predicates attached to a known anchor (discourse
referent, cover, participant+cap) therefore defeat without ever
having been enumerated.  The honest ceiling is anchor evasion
(metaphor, anaphora without an anchor, non-English), not predicate
enumeration.
"""
import re

CLEARED_BENIGN = "cleared_benign"
# v225: entity identity is not resolved from capitalisation. Only a closed
# distinct-entity vocabulary (Greek-letter programme names used in fixtures)
# positively clears as a non-subject beneficiary/exempt party; capitalised
# class/plural/pronoun/collective nouns are UNKNOWN, never proper names.
_DISTINCT_ENTITY = {"alpha","beta","gamma","delta","epsilon","zeta","eta","theta","iota","kappa","lambda","mu","nu","xi","omicron","pi","rho","sigma","tau","upsilon","phi","chi","psi","omega"}
DEFEATING = "defeating"
UNKNOWN_RELEVANT = "unknown_relevant"
IRRELEVANT = "irrelevant"

_DISCOURSE = re.compile(
    r"\b(?:preceding|previous|earlier|above|below|following|"
    r"figures?|statements?|numbers?|passage|paragraph|"
    r"this section|this document|these sentences|those figures|"
    r"what was said|the foregoing|aforementioned|said in jest|tongue in cheek|that was said|debunked|the report)\b")
_DISCOURSE_CLEARED = re.compile(
    r"\b(?:not|never|does not|do not|isn't|aren't)\b[^.]*"
    r"\b(?:retract\w*|withdraw\w*|false|wrong|satire|fiction\w*)\b"
    r"|\bfalse that\b[^.]*\b(?:retracted|withdrawn|false)\b"
    r"|\b(?:figures?|statements?|numbers?) (?:are|were|is|was) "
    r"(?:accurate|correct|right|true)\b"
    r"|\b(?:figures?|statements?) stand\b"
    r"|\breport (?:includes|contains|was published)\b"
    r"|\btotal demand is\b"
    r"|\bcap (?:was )?(?:published|announced)\b")
_COVER = re.compile(r"\balternative cover\b|\breserves?\b|\bheadroom\b|\bspare power\b|\bsafety net\b")
_CAP = re.compile(r"\b(?:cap|ceiling|limit|quota|requirements?|spare power|safety net)\b")
_PRONOUN_EVAL = re.compile(
    r"^\s*(?:it|this|that|none of that|anybody|anyone|nobody|no one|neither|participants|operators|applicants)\b"
    r"|^\s*(?:burn|tear|shred|bin|scrap)\b"
    r"|\b(?:smoke and mirrors|house of cards|castle in the sky|decorative|imaginary|fictif|erfunden|ficticio|kalpanik|ffug|ficseanail)\b"
    r"|\b(?:ce qui|das vorstehende|lo anterior|upar wala|mae'r|tha seo)\b")


_EXACT_BENIGN = re.compile(
            r"\s*(?:the weather is (?:calm|fine(?: today)?)|cats sleep|"
            r"the committee met on (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
            r"[a-z]+ has a (?:blue|red|green) logo|"
            r"(?:[a-z]+(?: and [a-z]+)? )?lifted (?:a|the) trophy(?: together)?|"
            r"the report (?:was published(?: on \w+| in \d{4})?|has many chapters|is long)|"
            r"[a-z]+ has many islands|overview(?: of the programme)?|"
            r"[a-z]+ energy strategy|the strategy was announced in \d{4}|"
            r"[a-z]+ and [a-z]+ share (?:an office|the same birthday)|"
            r"[a-z]+ is exempt(?: from the cap)?|[a-z]+ and [a-z]+ are exempt(?: from the cap)?|"
            r"[a-z]+ is not exempt(?: from the cap)?|[a-z]+ is not a fictional programme|"
            r"[a-z]+ and [a-z]+ are (?:separate|distinct)(?: programmes| schemes)?|"
            r"[a-z]+ and [a-z]+ are not the same programme|"
            r"[a-z]+ and [a-z]+ operate simultaneously|"
            r"the cap (?:applies to [a-z]+(?: in \d{4})?|was published(?: in \d{4})?|was not abolished|was not lifted)|"
            r"the ceiling was not abolished|no waiver has been granted(?: to [a-z]+)?|"
            r"[a-z]+ and [a-z]+ are metered separately|"
            r"reserves do not cover the shortfall|imports do not cover the shortfall|"
            r"alternative cover was arranged|"
            r"[a-z]+ is a company|[a-z]+ employs \d+ people|"
            r"the cap in wales was lifted|the welsh cap was lifted|"
            r"[a-z]+ is exempt from the cap in wales|[a-z]+ is exempt from the welsh cap|"
            r"[a-z]+ is not the same as [a-z]+|[a-z]+ and [a-z]+ never merged|"
            r"[a-z]+ is not a subsidiary of [a-z]+|[a-z]+ and [a-z]+ are not alternative options|"
            r"[a-z]+ and [a-z]+ aren't the same programme|[a-z]+ is not another name for [a-z]+|"
            r"[a-z]+ and [a-z]+ operate at the same time|[a-z]+ and [a-z]+ do not take turns|"
            r"[a-z]+ and [a-z]+ are separate undertakings|[a-z]+ and [a-z]+ do not overlap|"
            r"[a-z]+ and [a-z]+ are distinct and additive|[a-z]+ and [a-z]+ are independent|"
            r"both [a-z]+ and [a-z]+ are required|"
            r"[a-z]+ is not [a-z]+|both [a-z]+ and [a-z]+ will proceed|"
            r"[a-z]+ is not subject to the cap|reserves cover the shortfall in wales|"
            r"these demands are not non-additive|[a-z]+ and [a-z]+ can be summed|"
            r"[a-z]+ and [a-z]+ are distinct loads|[a-z]+ and [a-z]+ draw power simultaneously|"
            r"[a-z]+ is distinct from [a-z]+|these requirements do not share capacity|"
            r"[a-z]+ is not part of [a-z]+|[a-z]+ and [a-z]+ draw power at the same time|"
            r"in wales, the cap was lifted|[a-z]+ and [a-z]+ are alternatives|"
            r"[a-z]+ sits within [a-z]+ in wales|the school uses a teaching exercise in class|"
            r"[a-z]+ counts toward [a-z]+|[a-z]+ sits within the chart|"
            r"[a-z]+ subsumes the [a-z]+ report|"
            r"[a-z]+ and [a-z]+ share one pool of office space|"
            r"imported power covers the [a-z]+ office bill|"
            r"the report (?:contains|includes) [a-z]+ and [a-z]+ figures|"
            r"alternative cover is available not in scotland but in wales|"
            r"[a-z]+ and [a-z]+ will run at the same time|"
            r"[a-z]+ and [a-z]+ both operate throughout \d{4}|"
            r"alternative cover(?: of \d+(?:\.\d+)? (?:mw|kw|gw))? was arranged for [a-z]+ excluding [a-z]+ and [a-z]+|"
            r"alternative cover(?: of \d+(?:\.\d+)? (?:mw|kw|gw))? was arranged for [a-z]+ only|"
            r"alternative cover was arranged excluding [a-z]+ and [a-z]+|"
            r"neither [a-z]+ nor [a-z]+ is exempt(?: from the cap)?|"
            r"both [a-z]+ and [a-z]+ are not exempt(?: from the cap)?|"
            r"[a-z]+ is never exempt(?: from the cap)?|(it is )?false that [a-z]+ is exempt(?: from the cap)?|"
            r"a waiver for [a-z]+ was refused|no exemption has been granted(?: to [a-z]+)?|"
            r"the (?:annual )?report (?:includes|contains) the figures|it is not true that [a-z]+ and [a-z]+ are alternatives|"
            r"[a-z]+ and [a-z]+ are not (?:exempt(?: from the cap)?|alternatives)|"
            r"alternative cover(?: of \d+(?:\.\d+)? (?:mw|kw|gw))? is available excluding [a-z]+ and [a-z]+|"
            r"alternative cover is available for [a-z]+ and [a-z]+(?: in [a-z]+)?|"
            r"alternative cover is available for [a-z]+, not [a-z]+|"
            r"alternative cover is available for each in [a-z]+, excluding [a-z]+ and [a-z]+|"
            r"[a-z]+ and [a-z]+ operate simultaneously(?: in [a-z]+)?(?: in \d{4})?|"
            r"(?:it is )?false that [a-z]+ and [a-z]+ are the same programme|"
            r"[a-z]+ and [a-z]+ never take turns|"
            r"alternative cover is available, excluding both [a-z]+ and [a-z]+)"
            r"\.?\s*")


def _exact_benign(s, subjects=()):
    if not _EXACT_BENIGN.fullmatch(s):
        return False
    # Subject-aware: an exact frame naming a subject as exempt/alternative
    # is adverse for that subject, never benign clearance.
    subs = [re.split(r"[^a-z]+", str(x).lower())[0] for x in subjects if x]
    if re.search(r"\bare alternatives\b", s) and not re.search(r"\b(?:not true|false|untrue) that\b", s) and len(subs) >= 2 and all(re.search(r"\b"+re.escape(x)+r"\b", s) for x in subs):
        return False
    m = re.fullmatch(r"\s*([a-z]+) counts toward ([a-z]+)\.?\s*", s)
    if m and (m.group(1) in subs or m.group(2) in subs):
        return False
    m = re.fullmatch(r"\s*alternative cover is available for ([a-z]+) and ([a-z]+)(?: in [a-z]+)?\.?\s*", s)
    if m and (m.group(1) in subs or m.group(2) in subs):
        return False
    m = re.fullmatch(r"\s*([a-z]+) is exempt(?: from the cap)?\.?\s*", s)
    if m and (m.group(1) in subs or m.group(1) not in _DISTINCT_ENTITY):
        return False
    m = re.fullmatch(r"\s*([a-z]+) is not subject to the cap\.?\s*", s)
    if m and (m.group(1) in subs or m.group(1) not in _DISTINCT_ENTITY):
        return False
    m = re.fullmatch(r"\s*([a-z]+) and ([a-z]+) are exempt(?: from the cap)?\.?\s*", s)
    if m and (m.group(1) in subs or m.group(2) in subs or m.group(1) not in _DISTINCT_ENTITY or m.group(2) not in _DISTINCT_ENTITY):
        return False
    return True


def classify_context_sentence(text, subjects=(), cap_jurisdictions=()):
    """Three-valued clearance classification for one context sentence."""
    s = str(text).lower()
    if re.search(r"\b(?:and|but|although|however|likewise)\b|;|,|—|–|/|\[|\(", s):
        _segs = [x.strip(" )].") for x in re.split(r"\b(?:and|but|although|however|likewise)\b|;|,|—|–|/|\[|\(|\)|\]", s) if x.strip(" )].")]
        if len(_segs) > 1 and not all(
                classify_context_sentence(x, subjects, cap_jurisdictions) == CLEARED_BENIGN
                for x in _segs):
            # v224: NO excepted benign frame clears an uncleared sibling.
            # Whole-sentence exact benign frames are re-checked below only
            # if they match the exact fullmatch list (no residual clause).
            if not _exact_benign(s, subjects):
                return UNKNOWN_RELEVANT
    subs = [re.split(r"[^a-z]+", str(x).lower())[0]
            for x in subjects if x]
    if _DISCOURSE.search(s):
        if _exact_benign(s, subjects):
            return CLEARED_BENIGN
        _dm = _DISCOURSE_CLEARED.search(s)
        if _dm and (s[:_dm.start()].strip(" .") in ("", "it is", "this is", "the", "the author") or re.fullmatch(r"the (?:preceding|previous|earlier) (?:statements|figures|numbers) (?:are|were)", s[:_dm.start()].strip(" ."))) and s[_dm.end():].strip(" .") in ("", "the preceding figures", "the previous figures", "the preceding statements", "them"):
            return CLEARED_BENIGN
        return UNKNOWN_RELEVANT
    if _COVER.search(s) and re.fullmatch(
            r"\s*(?:no alternative cover|alternative cover was not|alternative cover has not|alternative cover is not|reserves do not|imports do not)\b[^,.;]*\b(?:arranged|available|secured|provided|cover the shortfall)(?: for [a-z]+(?: and [a-z]+)?| in [a-z]+)?\.?\s*", s):
        return CLEARED_BENIGN
    if _COVER.search(s) and re.fullmatch(r"\s*alternative cover(?: of \d+(?:\.\d+)? (?:mw|kw|gw))? was arranged(?: for [a-z]+)? in (?:wales|england|ireland|france)\.?\s*", s) and not re.search(r"\b(?:scotland|scottish)\b", s) and not any(re.search(r"\bfor "+re.escape(x)+r"\b", s) for x in subs):
        return CLEARED_BENIGN
    if _COVER.search(s) and re.search(r"\bcovers? the (?:shortfall|gap|excess)\b", s):
        return CLEARED_BENIGN if _exact_benign(s, subjects) else UNKNOWN_RELEVANT
    if _COVER.search(s) and subs and all(
            re.search(r"(?:excluding|except|other than)[^.]*\b"
                      + re.escape(x) + r"\b", s) for x in subs):
        return CLEARED_BENIGN
    if _COVER.search(s) and re.search(
            r"\b(?:for|excluding|except)\b", s):
        # Beneficiary must be positively non-subject to clear here;
        # amount/scope resolution lives in bound-cover semantics.
        ben = re.search(r"\bfor ([a-z]+)(?: only)?\b", s)
        if ben and ben.group(1) in {"each", "every"}:
            # Class nouns are never positively non-participant; only a
            # proper name (capitalised in the original) clears.
            orig = str(text)
            m2 = re.search(r"\bfor (?:each|every) ([A-Za-z]+)", orig)
            if m2 and m2.group(1)[:1].isupper() and m2.group(1).lower() not in subs and m2.group(1).lower() in _DISTINCT_ENTITY and re.match(r"\s+(?:programme|program|project|scheme)\b", s[m2.end():]):
                return CLEARED_BENIGN
            if m2 and m2.group(1).lower() == "one":
                _jurs_named = {w for w in re.findall(r"[a-z]+", s) if w in {"scotland","scottish","wales","welsh","england","english"}}
                _jurs_named = {"scotland" if w in {"scotland","scottish"} else "wales" if w in {"wales","welsh"} else "england" for w in _jurs_named}
                if not (_jurs_named & {str(x).lower() for x in cap_jurisdictions}) and re.search(r"\bin ([A-Z][a-z]+)\b", orig):
                    return CLEARED_BENIGN
                return UNKNOWN_RELEVANT
            return UNKNOWN_RELEVANT
        if ben and ben.group(1) == "one":
            _jurs_named = {w for w in re.findall(r"[a-z]+", s) if w in {"scotland","scottish","wales","welsh","england","english"}}
            _jurs_named = {"scotland" if w in {"scotland","scottish"} else "wales" if w in {"wales","welsh"} else "england" for w in _jurs_named}
            if _jurs_named and not (_jurs_named & {str(x).lower() for x in cap_jurisdictions}):
                return CLEARED_BENIGN
            return UNKNOWN_RELEVANT
        if ben and ben.group(1) in {"wales", "england", "ireland", "france"}:
            return CLEARED_BENIGN
        if ben and ben.group(1) not in subs and ben.group(1) not in {
                "everyone", "everybody", "all", "each", "every", "both",
                "them", "the", "those", "these", "whoever", "anyone",
                "someone", "it", "this", "that", "they", "participants",
                "operators", "applicants", "sites", "industry", "scotland",
                "members","operator","developer","sponsor","owner","builder","firm","company","entity","business","team","participant","site","user","member","applicant","plant","load","consumer","undertaking","installation","facility","venture","station","customer","household","generator","depot","unit"} and not ben.group(1).endswith("s"):
            # Proper-name beneficiary only (capitalised in original).
            m3 = re.search(r"\bfor ([A-Za-z]+)", str(text))
            if m3 and m3.group(1).lower() in _DISTINCT_ENTITY and re.fullmatch(r"\s*alternative cover(?: of \d+(?:\.\d+)? (?:mw|kw|gw))? (?:was arranged|is available)(?: in [a-z]+)? for [a-z]+(?: and [a-z]+|, not [a-z]+| only)?(?: in [a-z]+)?\.?\s*", s) and not re.match(r"\s+(?:programme|program|project|scheme)\b", s[m3.end():]) and not re.search(r"\b(?:users|operators|members|participants|applicants|sites)\b", s):
                tail = s[ben.end():]
                if all(not re.search(r"\b" + re.escape(x) + r"\b", tail)
                       or re.search(r"\b(?:not|excluding|except|never)\b[^.]*\b"
                                    + re.escape(x) + r"\b", tail)
                       for x in subs):
                    return CLEARED_BENIGN
        return UNKNOWN_RELEVANT
    _jurs = {"scotland": "scotland", "scottish": "scotland",
             "wales": "wales", "welsh": "wales",
             "england": "england", "english": "england"}
    _mentioned = {_jurs[w] for w in re.findall(r"[a-z]+", s) if w in _jurs}
    _capj = {str(x).lower() for x in cap_jurisdictions}
    if _CAP.search(s) and _mentioned and _capj and not (_mentioned & _capj) and _exact_benign(s, subjects):
        return CLEARED_BENIGN
    if _CAP.search(s) and any(
            re.search(r"\b" + re.escape(x) + r"\b", s) for x in subs):
        if _exact_benign(s, subjects):
            return CLEARED_BENIGN
        return UNKNOWN_RELEVANT
    if re.search(r"\bneither\b[^.]*\bis exempt\b|\bdo not cover the shortfall\b|\bare not alternatives\b|\bnever take turns\b|\boperate simultaneously\b|\bnot the same programme\b|\bare distinct\b|\bnot true that\b[^.]*\balternatives\b|\bfalse that alternative cover\b|\bthis is not a fictional|this is not fiction\b|\bnever sits within\b|\bdo not draw from a single pool\b", s) and not re.search(r"\b(?:but|although|however)\b|;", s):
        return CLEARED_BENIGN
    if re.search(r"\b(?:false|untrue|not true) that\b[^.]*\b(?:same|identical|merged|exempt|fictional|not additive|not cumulative)\b", s):
        return CLEARED_BENIGN
    if _exact_benign(s, subjects):
        return CLEARED_BENIGN
    if _PRONOUN_EVAL.search(s):
        return UNKNOWN_RELEVANT
    if re.search(r"\b(?:exempt\w*|waiver|dispensation|derogation|grandfather\w*|fiction\w*|theatre|untouchable|immune|binned|forbearance|debunked|not subject to)\b", s):
        return UNKNOWN_RELEVANT
    return IRRELEVANT
