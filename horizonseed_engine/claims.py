"""Structured claim layer: deterministic classification + attributes.

Demo heuristic only. Classification is deliberately conservative: historical
criticism and third-party capability statements are ``context``, not present
constraints on a commitment. Labelled validation: see validation/RESULTS.md
(pre-fix accuracy is the headline; post-fix is in-sample). The fresh-set
defects (pairing recall conditional 16/40, novel topics 3/21, classification
57/72) motivated the subject-overlap link and cue fixes here; those fixes are
heuristics and are NOT validated until a new held-out fresh set is run.

Subject overlap is the topic-agnostic link: content-word stems and bigrams
that remain after removing function words, claim-cue words, generic policy
vocabulary and the topic lexicon itself. A shared topic label (especially a
cross-cutting one such as workforce/procurement) is therefore not, on its
own, subject overlap; two claims about the same novel subject (desalination
membranes, tidal turbines) link through their shared subject terms even
though no fixed topic vocabulary covers them.

Validation v2 (13/14 thresholds, control docs 4/12 FAIL; headline frozen in
validation_v2/) then found: commitment-vs-constraint extraction 1/8
(guarantee/backlog/beyond-reach/falls-below phrasings and numeric
"places per year" limits missed), contracts-to-expand classified
commitment not instrument, historical-resolved controls verified, and
opposite-polarity different-subject controls linked through generic
keep/running stems. The fixes for those defects are in this module,
extraction.py, pairing.py and verification.py; they are heuristics and
remain UNVALIDATED until a v3 fresh held-out set is run.
"""
import re
from dataclasses import dataclass, field, asdict

# Order matters: an explicit present limitation is checked before target /
# commitment cues, so "cannot achieve X before 2031" is a constraint, while
# "target is capacity of 100" (no limitation cue) stays a target. Assumption
# is checked before commitment so a forecast containing "will" ("analysts
# project demand will rise") is an assumption, not a pledge. Cue patterns
# include regular inflections (aims, pledges, assumes, ...); validation
# found the bare-stem forms silently missed those (validation/RESULTS.md).
#
# Instrument requires a mechanism verb (invest, fund, build, grant, launch a
# programme, ...). The bare nouns policy/strategy/programme over-fired on
# real text (fresh instrument precision 7/13): mentioning a strategy is not
# deploying an instrument.
# Constraint decline phrasings are present/past tense only (falls/falling/
# fell below, is below the agreed level, beyond reach, overstretched,
# backlogs that delay/block): "will never fall below the agreed level" is a
# pledge, not a present limitation, and a pledge to clear a backlog is a
# commitment, so neither bare "fall below" nor bare "backlog" is a cue.
# "Beyond/out of reach" must be checked as constraint before the target
# cue "reach" fires on it (v2 classified it target).
# Instrument includes contracts/agreements as the mechanism that expands
# or delivers something ("new contracts will expand X under a framework
# agreement", v2's only classification errors): a contract subject, or
# expansion explicitly under/through/via a contract or agreement. Merely
# maintaining something under an existing agreement stays a commitment.
KINDS = {
 "constraint": r"\b(limited to|(?:is|are|remains?|stays?) limited|capped(?: at)?|cap of|unavoidable|waiting lists?|(?:drops|dropping|dropped) beneath|shortages?(?: of)?|insufficient|cannot|can not|unable to|constraint|bottleneck|ceiling|maximum|only \d|not enough|lack of|unavailable|not available|shortfall|scarce|scarcity|below (?:the )?(?:required|standard|target|needed)|delayed until|(?:beyond|out of) reach|overstretched|understaffed|short-staffed|unfilled (?:vacancies|posts|roles)|vacancies (?:remain|are|stay) unfilled|(?:falls|falling|fell|fallen|drops|dropping|dropped|is|are|was|were|remains?|stays?) below (?:the )?(?:agreed|published|promised|committed|expected|planned|required) (?:level|standard|target)|(?:growing|rising|persistent|severe) backlogs?|backlogs? (?:mean|means|delay|delays|prevent|prevents|block|blocks|leave|leaves|persist|persists|remain|remains|grow|grows|rise|rises))\b",
 "target": r"\b(targets? (?:is|for|of|to|by 20\d\d)|aims?|aiming|achieves?|(?<!beyond )(?<!out of )reach(?:es|ed)?|goals?|ambitions?|independence by|objective is|self-reliance|self-sufficiency|objective for|should (?:meet|reach) (?:the )?standard|full coverage|seeks? to|intends? to)\b",
 "instrument": r"\b(invest(?:s|ed|ing)?|funds|funded|funding|procure[sd]?|procuring|(?<!nation )(?:build|builds|building(?! on\b))|built|establish(?:es|ed|ing)?|subsid\w*|grants?(?: for| to)?|allocat\w*|appropriat\w*|financ\w*|(?:launch|introduc|establish)\w* (?:a |the |new )?(?:programme|program|policy|scheme|fund|initiative)|(?:new |additional |further )?(?:contracts?|framework agreements?|agreements?) (?:will |shall |to )?(?:expand|increase|deliver|provide|fund|support|add|create|build|supply|extend)|(?:expand\w*|increas\w*|deliver\w*|provid\w*|add\w*|creat\w*|build\w*|suppl\w*|fund\w*|extend\w*) [^.]{0,60}?\b(?:under|through|via) (?:a |the |new )?(?:framework )?(?:agreement|contract)s?|(?:sign\w*|award\w*|let|letting) (?:a |the |new )?(?:framework )?(?:contracts?|agreements?) to)\b",
 "assumption": r"\b(assumes?|assumed|expects?|forecasts?|projects?|projected|anticipates?|anticipated|predicts?|predicted|likely to)\b",
 "commitment": r"\b(will|must|shall|commits?|committed|pledges?|pledged|ensures?|delivers?|promises?|promised|vows?|undertakes?|guarantee[sd]?|guaranteeing|upholds?|upholding|assures?|never (?:fall|drop|dip) below)\b",
}
HISTORICAL = re.compile(
    r"\b(last administration|previous administration|prior administration|"
    r"effectively encouraged|free-ride|free ride|had previously|in the past|"
    r"formerly (?:limited|dependent|constrained)|previous administrations|"
    r"past leaders|for too long|decades of [^.]{0,60}?(?:subsid\w*|depend\w*)|"
    r"have been content to let|had spent [^.]{0,40}?invest\w*|"
    r"spent recent decades investing)\b", re.I)
# A limitation that the quote itself says has ended is not a present
# constraint: present-perfect resolution ("that shortfall has since
# closed", "the shortage has ended/eased", "has since recovered") counts
# wherever it sits in the quote. A future pledge to end a limitation
# ("will no longer depend on imports by 2028", "will resolve the
# shortage") is an aim, not a resolution -- but an unrelated "will"
# elsewhere in the quote does not undo a stated past resolution.
_LIMITATION_NOUN = (r"(?:shortages?|shortfalls?|constraints?|limitations?|"
                    r"bottlenecks?|dependency|dependence|cap|ceiling|"
                    r"backlogs?|gap|deficit)")
RESOLVED = re.compile(
    r"\b(" + _LIMITATION_NOUN + r" (?:has been|have been|was|were|is now|"
    r"are now) (?:resolved|lifted|removed|ended|overcome|eliminated|"
    r"closed|cleared)|"
    r"(?:resolved|lifted|removed|ended|overcame|closed|cleared) the " +
    _LIMITATION_NOUN + r"|"
    r"(?:shortages?|shortfalls?|backlogs?|gap|deficit) (?:has |have )?"
    r"(?:since )?(?:ended|closed|eased|cleared|narrowed)|"
    r"has since (?:closed|ended|recovered|eased|cleared|been resolved|"
    r"been lifted|been restored|been removed)|"
    r"have since (?:closed|ended|recovered|eased|cleared|been resolved|"
    r"been lifted|been restored|been removed)|"
    r"since (?:been )?(?:resolved|lifted|restored|recovered|closed)|"
    r"no longer (?:limited|constrained|dependent|short of)|"
    r"capacity (?:has been|was) (?:expanded|restored|increased) "
    r"(?:since|after)|previously (?:limited|constrained|short) "
    r"(?:but|now))\b", re.I)
# Past-time marker plus a resolution/recovery marker: a historical
# limitation the quote says is over ("five years ago a shortage left X
# unable to meet demand; that shortfall has since closed").
_PAST_MARKER = re.compile(
    r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|several|"
    r"many) years ago\b|\byears ago\b|\bformerly\b|\bpreviously\b|"
    r"\bin the past\b|\bused to be\b", re.I)
_RECOVERY_MARKER = re.compile(
    r"\b(?:has since|have since|since (?:closed|resolved|recovered|"
    r"restored|ended|eased)|now (?:resolved|restored|recovered|closed)|"
    r"recovered (?:level|capacity|standard)|restored to|back to (?:the )?"
    r"(?:agreed|published|required|normal) (?:level|standard))\b", re.I)
_LIMITATION_MARKER = re.compile(
    r"\b(?:shortages?|shortfalls?|constraints?|limitations?|bottlenecks?|"
    r"backlogs?|unable|insufficient|limited|unavailable|overstretched|"
    r"below (?:the )?(?:agreed|required|standard|target))\b", re.I)
_FUTURE_RESOLUTION = re.compile(
    r"\b(?:will|shall|pledges? to|commits? to|aims? to|targets? to|"
    r"plans? to|intends? to)\b[^.]{0,50}?\b(?:resolv\w*|lift\w*|end\w*|"
    r"clos\w*|eliminat\w*|remov\w*|restor\w*|clear\w*|no longer)\b", re.I)
CAPABILITY = re.compile(
    r"\b(is capable of|are capable of|capable of taking|powerful military|"
    r"supported by high .* spending|robust .* industry)\b", re.I)
# Dependency as a structural constraint: dependence on imported/foreign/
# external/single-source inputs, and imported inputs halting delivery.
# Fresh validation classified both phrasings as context.
DEPENDENCY_CONSTRAINT = re.compile(
    r"\b(?:depend\w*|reliant|reliance|rely|relies|relied) on "
    r"(?:\w+ ){0,4}?(?:imported|foreign|external|single|sole|overseas)\b|"
    r"\b(?:imported|foreign|external)\b[^.]{0,80}?\b(?:halt\w*|disrupt\w*|"
    r"suspend\w*|interrupt\w*|delay\w*)\b[^.]{0,40}?\b(?:deliver\w*|"
    r"production|supply|output)\b|"
    r"\b(?:halt\w*|disruption) (?:to|of) (?:deliver\w*|production|supply)\b"
    r"[^.]{0,60}?\b(?:imported|foreign|external)\b|"
    r"\b(?:inputs?|components?|parts|supplies) (?:are|is) imported\b|"
    r"\bimported\b[^.]{0,80}?\b(?:stop|halt|cut off|suspend)\w*\b[^.]{0,40}?\b(?:shipments?|deliver\w*|supply)\b|"
    r"\boverseas (?:suppliers?|vendors?)\b[^.]{0,60}?\b(?:stop|halt|interrupt|suspend)\w*\b|"
    r"\bvulnerable to\b[^.]{0,40}?\b(?:cutoff|cut-off|embargo|foreign|"
    r"imported|external)\b|"
    r"\b(?:depends?|dependent|reliant|reliance) on (?:the |a |an )?"
    r"(?:dib|defen[cs]e industrial base|industrial base|industry|"
    r"supply chain|single (?:supplier|source|plant|facility))\b|"
    r"\b(?:readiness|capability|options|forces?) [^.]{0,60}?linked to "
    r"(?:the )?\w+(?:'s|’s)? ability to\b", re.I)
# Timeline constraint: a shortfall that persists/remains, output below the
# required standard, or capability unavailable until a year. "Will remain
# below standard until 2031" and "specialist shortages will persist" were
# classified commitment (bare "will") on the fresh set.
TIMELINE_CONSTRAINT = re.compile(
    r"\b(?:remain\w*|stay\w*|persist\w*|continu\w*) (?:\w+ ){0,3}?"
    r"(?:below|short|insufficient|limited|unavailable|shortages?)\b|"
    r"\bshortages? (?:will |would )?(?:persist|remain|continue)\b|"
    r"\bbelow (?:the )?(?:required|standard|target|needed)\b|"
    r"\bnot (?:be )?(?:ready|available|operational|complete|achieved|met|"
    r"reached) (?:until|before) 20\d\d\b|"
    r"\b(?:unavailable|not available) until 20\d\d\b|"
    r"\b(?:cannot|unable to|will not) (?:reach|meet|achieve|deliver)\b"
    r"[^.]{0,60}?\b(?:until|before) 20\d\d\b|"
    r"\bonly (?:by|after) 20\d\d\b", re.I)
# Numeric limit as constraint: "Existing arrangements limit X to 50 MW",
# "the treaty restricts deployments to 50", "a ceiling of 50 MW". A future
# pledge to limit ("we will limit emissions to 50%") is not a present
# constraint; classify() checks the prefix for pledge markers.
LIMIT_NUMERIC = re.compile(
    r"\b(?:limits?|limited|restricts?|restricted|caps?|capped|ceiling|"
    r"maximum|upper (?:limit|bound)|no more than|at most)\b"
    r"[^.]{0,60}?\b(?:to|at|of) \d", re.I)
_PLEDGE_PREFIX = re.compile(
    r"\b(will|shall|pledge\w*|commit\w*|aim\w*|targets?|goals?|must)\b", re.I)
_LIMIT_SUBJECT = re.compile(
    r"\b(existing|current|present|arrangements?|agreements?|treaty|rules?|"
    r"regulations?|grid|capacity|infrastructure|licen[cs]e|quota)\b", re.I)
# Forecast/context "will": an expected/likely future, or a third-party /
# environment subject, is not the speaker's commitment.
FORECAST = re.compile(
    r"\b(analysts?|forecast\w*|projected to|is expected to|are expected to|"
    r"expected to|will likely|will probably|will possibly|likely to|"
    r"predict\w*|estimates? that|on (?:course|track) to)\b", re.I)
THIRD_PARTY_WILL = re.compile(
    r"^\W*(?:adversaries|enemies|rivals|competitors|opponents|the threat|"
    r"threats|demand|prices|costs|population|the market|technology|"
    r"climate|the environment)\b[^.]{0,60}?\bwill\b", re.I)
# Word-boundary topics. Energy must not match "powerful" or "balance of
# power": only energy-system senses of power count.
TOPICS = {
 "semiconductors": r"\b(semiconductors?|chips?|fabs?)\b",
 "energy": r"\b(energy|electricity|grid|power capacity|power generation|power supply|power systems?)\b",
 "workforce": r"\b(workforce|engineers?|skills|labour|labor|workers)\b",
 "supply_chain": r"\b(supply chain|suppliers?|imports?|exports?|dependency|dependent)\b",
 "defence": r"\b(defence|defense|military|armed forces|deterrence)\b",
 "procurement": r"\b(procure\w*|tender|contracts?|cheapest|foreign suppliers?)\b",
 "production": r"\b(production|produc\w*|manufactur\w*|output|capacity|units per year)\b",
 "timeline": r"\b(by 20\d\d|deadline|within \d+ years|timeline)\b",
 "funding": r"\b(budget|funding|billion|million|investment|spending)\b",
}
# Numeric unit: a known measure noun, optionally as a rate ("places per
# year"), or any noun-per-period rate ("crossings per month"). V2 numeric
# limits in "places per year" carried no unit, so same-unit tension could
# never fire. Group 2 is the unit phrase; structure() lowercases it.
_UNIT_NOUN = (r"(?:units?|places|seats|beds|homes|houses|tonnes?|tons?|"
              r"kg|km|GW|MW|kW|TW|hectares?|litres?|liters?|metres?|"
              r"meters?|people|staff|workers|jobs|vehicles|aircraft|"
              r"ships|turbines|panels|doses|appointments|inspections|"
              r"crossings|sailings|flights)")
NUM = re.compile(
    r"(\d[\d,]*(?:\.\d+)?)\s*"
    r"(%|percent|billion|million|thousand|"
    + _UNIT_NOUN + r"(?:\s+per\s+(?:year|month|week|day|annum))?|"
    r"[a-z]+\s+per\s+(?:year|month|week|day|annum)|"
    r"per\s+(?:year|month|week|day|annum))?", re.I)
YEAR = re.compile(r"\b(20\d\d)\b")
# "will not" / "shall not" are negative polarity just as "must not" is;
# validation found opposite-polarity commitment pairs missed without them.
# Dependency, numeric-limit and timeline-constraint phrasings are negative
# polarity too, or pairing's negative-constraint gate silently drops them.
NEG = re.compile(
    r"\b(cannot|unable|no longer|fails? to|shortages?|shortfall|insufficient|"
    r"lack of|must not|will not(?! only)|shall not(?! only)|won['\u2019]t|"
    r"limited|capped|dependent|unavailable|scarce|scarcity|bottleneck|"
    r"ceiling|maximum|halt\w*|suspend\w*|cancel\w*|terminat\w*|"
    r"below (?:the )?(?:required|standard|target|needed)|delayed|"
    r"(?:beyond|out of) reach|overstretched|understaffed|"
    r"unfilled (?:vacancies|posts|roles)|"
    r"(?:falls|falling|fell|fallen|is|are|remains?) below (?:the )?"
    r"(?:agreed|published|promised|expected|planned) (?:level|standard)|"
    r"(?:growing|rising|persistent) backlogs?|"
    r"backlogs? (?:mean|means|delay|delays|prevent|block))\b|"
    r"\b(?:depend\w*|reliant|reliance) on (?:\w+ ){0,4}?"
    r"(?:imported|foreign|external|single|sole|overseas)\b|"
    r"\b(?:depends?|dependent|reliant) on (?:the |a )?(?:dib|"
    r"defen[cs]e industrial base|industrial base|industry|supply chain)\b|"
    r"\b(?:imported|foreign|external)\b[^.]{0,80}?\b(?:halt\w*|disrupt\w*)\b|"
    r"\b(?:limits?|restricts?|caps?) [^.]{0,60}?\b(?:to|at) \d|"
    r"\b(?:unavoidable|waiting lists?|drops? beneath|are imported|is imported)\b", re.I)

# --- subject terms ---------------------------------------------------------
# Function words plus generic policy/claim vocabulary. Anything in these
# sets, or in the topic lexicon, cannot by itself link two claims: the link
# must be the subject matter beyond the label (membrane, desalination,
# tidal, turbine), not the label or the cue that classified the claim.
_STOP = frozenset("""
the a an and or of to in for on by with from at as is are was were be been
being will would shall should must can could may might do does did have has
had having this that these those it its their they them we our us you your
he she his her who whom which what when where while than then so such into
over under between within without through during before after until per via
not no nor but if also more most other some any each both all own same too
very just about above out up down off again further once here there
""".split())
_GENERIC = frozenset("""
government department ministry minister state national nation country
administration official authority agency service force ally partner adversary
enemy rival competitor threat security safety policy strategy programme
program plan planning initiative framework approach effort measure action
activity capability readiness performance quality work
target goal aim ambition objective pledge commitment ensure achieve reach
increase reduce expand expansion maintain support provide develop development
strengthen improve enhance build building built establish invest investment
fund funding launch introduce deliver delivers delivered promise seek seeks
new existing current future major key full complete additional planned
significant substantial critical essential important necessary capable robust
powerful high low greater overall total annual annually year period time
level rate number amount scale system
depend depends dependent dependency reliance reliant foreign external
domestic independent independence sovereign self sufficient insufficient
limited limit limiting shortage shortfall lack bottleneck
constraint capped cap ceiling maximum unavailable available halt halts
disrupt disruption delay delayed scarce scarcity below standard required
requirement requires require persist remain continue
semiconductor chip fab energy electricity grid power workforce engineer
skill labour labor worker supply chain supplier import export
defence defense military armed deterrence procurement procure
tender contract cheapest cheaper production manufacturing manufactured
output capacity unit timeline deadline budget billion million spending
percent percentage
therefore however thus hence moreover furthermore meanwhile instead rather
indeed only even still yet already now today every arrangement grant
subsidise subsidize imported importing analyst forecast expected predict
estimate rise fall grow growth decline demand cost price decade century
sharply rapidly significantly priority set resolved restored restore peace
strength prosperity freedom liberty leadership advantage responsibility
interest access influence presence posture position direction sight focus
role burden share
defend defending deter deterring protect protecting promote advance pursue
address respond prepare prepared lead leading take make making keep put
bring drive shape create counter confront engage engagement cooperate
cooperation contribute contribution assist help enable incentivize
incentivise prioritize prioritise emphasise emphasize recognize acknowledge
understand believe act acting step ensure ensuring delivering supporting
providing developing strengthening improving expanding increasing reducing
maintaining achieving reaching establishing investing
command directorate office board committee council bureau commission
regional district director ministerial officialdom
run running operate operation uphold guarantee assure intend intention
backlog overstretched understaffed unfilled vacancy agreed published
since ago formerly previously recovered uninterruptedly
one two three four five six seven eight nine ten several
close closed end ended meet leave left beyond abroad overseas
sustain sustaining withdraw withdrawing present indefinitely ensure
place seat bed tonne ton hectare litre liter metre meter dose
""".split())
# Note: "uninterrupted" is deliberately NOT generic -- "uninterrupted X"
# is a subject phrase. Generic verbs/adjectives that leaked as subject
# evidence on v2 (keep/running/full/strength/maintain/expand/level/
# standard) are all in the set above or caught by inflection stripping
# in _is_generic() below.

def _stem(word):
    """Conservative plural stemming only; no verb-form conflation."""
    if word.endswith("'s"):
        word = word[:-2]
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith(("sses", "xes", "zes", "ches", "shes")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word

def _is_generic(part, stem):
    """True if a token is generic vocabulary in any regular inflection.

    The stemmer only strips plurals, so verb forms of generic words
    (running, maintaining, expanding, guaranteeing) leaked into subject
    evidence and linked unrelated subjects on v2. Checking suffix-stripped
    variants against the generic set closes that class, not just the
    observed words.
    """
    if part in _GENERIC or stem in _GENERIC:
        return True
    for suffix in ("ing", "edly", "ed", "es", "s"):
        if part.endswith(suffix) and len(part) > len(suffix) + 2:
            base = part[:-len(suffix)]
            # running -> runn -> run; guaranteeing -> guarante -> guarantee
            if base in _GENERIC or base + "e" in _GENERIC or \
                    (len(base) > 3 and base[-1] == base[-2]
                     and base[:-1] in _GENERIC):
                return True
    return False

def subject_terms(quote):
    """(stems, bigrams) of subject matter in a quote.

    Bigrams are adjacent kept stems, so "desalination membrane" links even
    if each word alone is common in the corpus.
    """
    kept = []
    for tok in re.findall(r"[a-z][a-z'\-]*", quote.lower()):
        for part in tok.split("-"):
            part = part.strip("'")
            stem = _stem(part)
            # Check the raw part against _STOP too: _stem("this") is
            # "thi", which is in neither set and leaked as a stem.
            if len(stem) >= 3 and part not in _STOP and stem not in _STOP \
                    and not _is_generic(part, stem):
                kept.append(stem)
    stems = frozenset(kept)
    bigrams = frozenset(zip(kept, kept[1:]))
    return stems, bigrams

def subject_overlap(quote_a, quote_b):
    """Unweighted subject overlap between two quotes (no corpus DF).

    Link rule: a shared bigram, two shared subject stems, or one shared
    stem of length >= 6. Pairing applies the DF-aware version of this rule
    over the claim corpus and records the result in the pair dict.
    """
    stems_a, bigrams_a = subject_terms(quote_a)
    stems_b, bigrams_b = subject_terms(quote_b)
    stems = sorted(stems_a & stems_b)
    bigrams = sorted(" ".join(b) for b in bigrams_a & bigrams_b)
    link = bool(bigrams) or len(stems) >= 2 or \
        (len(stems) == 1 and len(stems[0]) >= 6)
    return {"stems": stems, "bigrams": bigrams, "link": link}

_NEGATOR = re.compile(
    r"\b(?:will not(?! only)|shall not(?! only)|must not|won['\u2019]t|"
    r"no longer|never|halt\w*|suspend\w*|cancel\w*|terminat\w*|not)\b", re.I)

def _content_tokens(quote):
    out = []
    for tok in re.findall(r"[a-z][a-z'\-]*", quote.lower()):
        for part in tok.split("-"):
            part = part.strip("'")
            stem = _stem(part)
            if len(stem) >= 3 and part not in _STOP and stem not in _STOP:
                out.append(stem)
    return out

def negation_scope_terms(quote):
    """Content stems in the scope of the first negator (next 2 tokens:
    the negated verb and its first object token).

    Opposite polarity alone is not opposition: a commitment not to lose
    sight of a slogan does not oppose a commitment to that slogan. The
    negated action/subject must be what the other claim asserts.
    """
    m = _NEGATOR.search(quote)
    if not m:
        return frozenset()
    return frozenset(_content_tokens(quote[m.end():])[:2])

def _negated_verb(quote):
    """First content token after the negator (the negated action)."""
    m = _NEGATOR.search(quote)
    if not m:
        return None
    tokens = _content_tokens(quote[m.end():])
    return tokens[0] if tokens else None

def opposite_polarity_link(quote_a, quote_b):
    """True if one quote negates an action/subject the other asserts.

    V2 false positives linked different subjects through generic scope
    words ("will keep X running" vs "will not keep Y running": shared
    keep/running) and a slogan pair through a shared beneficiary noun
    with different verbs (prioritize Americans' interests vs squander
    Americans' resources abroad). So: the negation scope must contain a
    *subject* stem (generic verbs/adjectives excluded) that the other
    quote asserts as subject matter, AND either the quotes share a
    subject phrase / at least two subject stems, or the negated verb is
    the verb the other quote asserts (single-noun subject: "will fund
    the observatory" vs "will not fund the observatory").
    """
    overlap = subject_overlap(quote_a, quote_b)
    phrase_link = bool(overlap["bigrams"]) or len(overlap["stems"]) >= 2
    shared_topics = set(topics_of(quote_a)) & set(topics_of(quote_b))
    for neg, pos in ((quote_a, quote_b), (quote_b, quote_a)):
        verb = _negated_verb(neg)
        verb_match = bool(verb) and verb in set(_content_tokens(pos))
        scope_subject = (negation_scope_terms(neg) & subject_terms(neg)[0]) - {verb}
        if scope_subject & subject_terms(pos)[0]:
            # Verb must match too: phrase overlap alone linked
            # "enemies never doubt our resolve" to "Operation ABSOLUTE
            # RESOLVE" and stewardship to not-squandering on the NDS
            # real-doc eval -- consistent statements, not opposition.
            if verb_match:
                return True
            continue
        # Subject made only of topic-lexicon words ("shall not maintain
        # domestic semiconductor production") leaves no subject stem in
        # scope. It still opposes the same assertion when the negated
        # verb matches, a topic domain is shared, and most of the
        # negated clause's content tokens appear in the other quote --
        # different subjects under one topic do not pass the overlap.
        if verb_match and shared_topics:
            m = _NEGATOR.search(neg)
            neg_tokens = set(_content_tokens(neg[m.end():])) if m else set()
            if neg_tokens and len(neg_tokens
                                  & set(_content_tokens(pos))) \
                    >= 0.6 * len(neg_tokens):
                return True
    return False

_PAST_RESOLUTION_STRONG = re.compile(
    r"\b(?:has since|have since|has been|have been|was|were)\b[^.]{0,30}?"
    r"\b(?:resolved|lifted|removed|ended|closed|cleared|restored|"
    r"recovered)\b|\b(?:shortages?|shortfalls?|backlogs?|gap|deficit) "
    r"(?:has|have) (?:since )?(?:ended|closed|eased|cleared)\b", re.I)

def is_resolved_constraint(quote):
    """True if the quote itself says the limitation has ended (past)."""
    if _PAST_RESOLUTION_STRONG.search(quote):
        return True
    if not RESOLVED.search(quote):
        return False
    # A future pledge to end a limitation is an aim, not a resolution;
    # an unrelated future clause does not undo a stated past resolution.
    return not _FUTURE_RESOLUTION.search(quote)

def is_historical_resolved_limitation(quote):
    """True if the quote states a limitation and that it is over.

    Covers both explicit resolution ("that shortfall has since closed")
    and past-time + recovery phrasing ("five years ago a shortage ...
    at the recovered level"). The limitation marker requirement means a
    bare "maintain X at the recovered level" commitment does not count:
    it states no limitation, so a present constraint against it can
    still be a genuine tension.
    """
    if not _LIMITATION_MARKER.search(quote):
        return False
    if is_resolved_constraint(quote):
        return True
    if _FUTURE_RESOLUTION.search(quote):
        return False
    return bool(_PAST_MARKER.search(quote)
                and _RECOVERY_MARKER.search(quote))

def constraint_lift_year(quote):
    """Year a stated limitation lifts / capability arrives, if stated."""
    m = re.search(r"\b(?:until|before|through) (20\d\d)\b", quote, re.I)
    if m:
        return int(m.group(1))
    m = re.search(r"\b(?:lifts?|lifted|resolved|ends?|available|ready|"
                  r"operational) (?:in|by|from) (20\d\d)\b", quote, re.I)
    if m:
        return int(m.group(1))
    m = re.search(r"\bfrom (20\d\d)\b", quote, re.I)
    return int(m.group(1)) if m else None

@dataclass
class Claim:
    claim_id: str; doc_id: str; chunk_id: int; quote: str
    start: int; end: int; page: int | None; kind: str
    topics: list = field(default_factory=list)
    numbers: list = field(default_factory=list)
    years: list = field(default_factory=list)
    polarity: str = "positive"
    actor: str | None = None
    def to_dict(self): return asdict(self)

# Hypothetical conditional limitation + fallback pledge ("if partners
# cannot do their part, then we will act on our own") is a conditional
# commitment, not a present constraint. NDS real-doc eval: this was the
# engine's only constraint and its only (false-positive) finding.
_HYPOTHETICAL = re.compile(
    r"\bif\b[^.]{0,80}?\b(?:cannot|can not|unable|do not|does not|fail\w*)\b"
    r"[^.]{0,80}?\b(?:then )?(?:we|the department|the united states|dow) "
    r"(?:will|shall|would)\b", re.I)
# "has the will to do so": will as a noun is not a pledge.
_WILL_NOUN = re.compile(r"\b(?:has|have|had) the will to\b", re.I)
# Stative/requirement forecasts about third parties or abstractions
# ("Russia will remain a threat", "contributions will be vital", "this
# will require mobilisation", "will make up half the economy") are
# assumptions, not speaker commitments. Action arrangements ("allies
# will take the lead") stay commitments.
_STATIVE_FORECAST = re.compile(
    r"\bwill (?:remain|persist|be (?:essential|vital|critical|able)|"
    r"require|entail|make up|try again|continue to (?:pose|threaten))\b|"
    r"\bwill soon make up\b|\bpossibility that they will\b", re.I)
_SPEAKER_WILL = re.compile(
    r"\b(?:we|the department|the united states|dow|america) "
    r"(?:will|shall)\b", re.I)

# Scope-vs-breadth tension (prioritisation/limitation vs expansive
# commitment over the same alliance/regional scope). Defined generically:
# a limiting-scope statement (limited support, prioritise/focus, primary
# responsibility elsewhere, resource-sustainable, will not make up
# shortfalls) against an expansive-scope statement (every/each region,
# simultaneous, anywhere, at scale, guarantee access, unilateral
# fallback), where both concern allies/partners/regions/forces.
LIMITING_SCOPE = re.compile(
    r"\b(?:critical but (?:more )?limited|limited (?:support|role|"
    r"resources|funding)|resource-sustainable|priorit\w+ [^.]{0,60}?"
    r"(?:homeland|indo-pacific|most (?:important|dangerous|consequential))|"
    r"take primary responsibility|primary responsibility for their own|"
    r"(?:not|nor will we|will not|won't) (?:make up for|compensate for) "
    r"[^.]{0,40}?shortfalls?|"
    r"focus(?:es|ed)? on [^.]{0,40}?(?:homeland|indo-pacific))\b", re.I)
EXPANSIVE_SCOPE = re.compile(
    r"\b(?:every (?:key )?region|each (?:key )?region|simultaneous\w*|"
    r"anywhere in the world|at scale,? rapidly|guarantee [^.]{0,40}?access|"
    r"act decisively on our own|prepared to act [^.]{0,30}?on our own|"
    r"balances? of power in each|field the forces required [^.]{0,60}?"
    r"every)\b", re.I)
SCOPE_DOMAIN = re.compile(
    r"\b(?:allies|allied|partners?|regions?|theatres?|theaters?|"
    r"hemisphere|homeland|alliance|forces)\b", re.I)

def scope_tension(quote_a, quote_b):
    """True if one quote limits scope and the other expands it, same domain."""
    if not (SCOPE_DOMAIN.search(quote_a) and SCOPE_DOMAIN.search(quote_b)):
        return False
    return bool((LIMITING_SCOPE.search(quote_a)
                 and EXPANSIVE_SCOPE.search(quote_b))
                or (LIMITING_SCOPE.search(quote_b)
                    and EXPANSIVE_SCOPE.search(quote_a)))


def classify(quote):
    if _HYPOTHETICAL.search(quote):
        return "commitment"
    if _WILL_NOUN.search(quote) and not _SPEAKER_WILL.search(quote):
        return "context"
    if HISTORICAL.search(quote) or is_resolved_constraint(quote) \
            or is_historical_resolved_limitation(quote):
        return "context"
    if CAPABILITY.search(quote) and not re.search(KINDS["constraint"], quote, re.I):
        return "context"
    if DEPENDENCY_CONSTRAINT.search(quote) or TIMELINE_CONSTRAINT.search(quote):
        return "constraint"
    m = LIMIT_NUMERIC.search(quote)
    if m:
        prefix = quote[:m.start()]
        # Present-tense/existing limit is a constraint; a pledged future
        # limit ("we will limit X to 50") falls through to commitment.
        if _LIMIT_SUBJECT.search(prefix) or not _PLEDGE_PREFIX.search(prefix):
            return "constraint"
    if FORECAST.search(quote) and not re.search(
            r"\b(we|government|department|ministry) (?:will|shall|pledge\w*|"
            r"commit\w*)\b", quote, re.I):
        return "assumption"
    if _STATIVE_FORECAST.search(quote) and not _SPEAKER_WILL.search(quote) \
            and not re.search(KINDS["target"], quote, re.I):
        return "assumption"
    for kind, pat in KINDS.items():
        if re.search(pat, quote, re.I):
            if kind == "commitment" and THIRD_PARTY_WILL.search(quote):
                return "context"
            return kind
    return "context"

def topics_of(quote):
    return [t for t, p in TOPICS.items() if re.search(p, quote, re.I)]

def structure(claim_id, doc, chunk, validation):
    q = validation.quote
    return Claim(claim_id, doc.doc_id, chunk["id"], q,
        validation.start, validation.end, doc.page_of(validation.start),
        classify(q), topics_of(q),
        [{"value": float(m.group(1).replace(",", "")),
          "unit": (m.group(2) or "").lower()}
         for m in NUM.finditer(q)],
        [int(y) for y in YEAR.findall(q)],
        "negative" if NEG.search(q) else "positive")
