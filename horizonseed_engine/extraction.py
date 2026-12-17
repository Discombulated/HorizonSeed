"""Claim extraction for the offline demo.

Only the deterministic offline sentence selector is wired in here. The
optional local/open-model client (model_client.py) is disabled by default
and never invoked by the pipeline or server. Model calls, if ever
authorised, happen only through an approved gate (Stage 1 workflow
execute step, PR #38 track, or an owner-signed local-model decision),
never implicitly from this demo engine.

Selection is ranked by cue strength, not first-come: fresh validation found
goal/ambition/pledge/grant phrasings missed entirely (bare-stem cue list)
and strong claim sentences late in a chunk crowded out by the max_quotes
cap filled with earlier generic "will" sentences. The cap is therefore
higher and the slots go to the most claim-like sentences in the chunk,
returned in source order.

Validation v2 (commitment-vs-constraint both-extracted 1/8) found the
next cue gaps: guarantee/backlog/beyond-reach/falls-below-the-agreed-
level/overstretched phrasings scored zero, and numeric limit sentences
in units like "places per year" were missed -- partly a regex bug (a
trailing \\b after "to \\d" only matches one-digit limits) and partly a
unit list that knew "units per year" but not "places per year". Cues now
carry regular inflections throughout, numeric-unit/rate sentences are
claim-bearing on their own, and the boundary bug is fixed. These fixes
are heuristics, UNVALIDATED until a v3 fresh held-out set is run.
"""
import re

# Inflections included throughout: aims, pledges, grants, limits,
# shortages, guarantees, backlogs. The % alternative sits outside the
# \b(...)\b group: "% " has no word boundary after it.
CLAIM_CUES = re.compile(
    r"(?:\b(?:will|must|shall|aims?|aiming|targets?|targeting|goals?|"
    r"ambitions?|commits?|committed|commitment|pledges?|pledged|promises?|"
    r"guarantee[sd]?|guaranteeing|upholds?|upholding|intends?|intention|"
    r"invest\w*|build\w*|establish\w*|procure[sd]?|subsid\w*|grants?|"
    r"allocat\w*|increase\w*|reduce\w*|achieve\w*|deliver\w*|require\w*|"
    r"depend\w*|reliant|reliance|relies|rely|unavoidable|waiting lists?|self-reliance|objective|limits?|limited|restricts?|capped|"
    r"ceiling|maximum|shortages?|shortfall|backlogs?|cannot|unable|"
    r"insufficient|unavailable|imported|dependent|dependence|bottleneck|"
    r"halt\w*|disrupt\w*|overstretched|understaffed|unfilled|vacancies|"
    r"below (?:the )?(?:required|standard|target|needed|agreed|published)|"
    r"(?:falls|falling|fell|fall) below|(?:beyond|out of) reach|"
    r"framework agreements?|contracts? (?:will|shall|to) (?:expand|"
    r"increase|deliver|provide|add|create|supply)|"
    r"by 20\d\d|percent|billion|million|capacity|workforce|supply|"
    r"priorit\w*|stands? ready|laser-focused|directs? [^.]{0,40}? to|"
    r"does not (?:neglect|demand|require)|prudent [^.]{0,40}?prepared|"
    r"linked to [^.]{0,40}?ability|taking the lead|re-?shoring)\b|%)",
    re.I)

# No trailing \b on the group: "limit X to 35" must match, and \b after
# a single \d fails before the second digit of a multi-digit limit.
_CONSTRAINT_CUE = re.compile(
    r"\b(?:limited|limits? [^.]{0,60}?\bto \d|restricts? [^.]{0,60}?\bto \d|"
    r"capped|ceiling|maximum|shortages?|shortfall|cannot|unable|"
    r"insufficient|unavailable|unavoidable|waiting lists?|bottleneck|overstretched|understaffed|"
    r"unfilled (?:vacancies|posts|roles)|"
    r"(?:growing|rising|persistent|severe) backlogs?|"
    r"backlogs? (?:mean|means|delay|delays|prevent|block|persist|remain)|"
    r"(?:beyond|out of) reach|"
    r"(?:falls|falling|fell|is|are|remains?) below (?:the )?"
    r"(?:agreed|published|promised|expected|planned|required|standard|"
    r"target|needed)(?: (?:level|standard|target))?|"
    r"depend\w* on (?:\w+ ){0,4}?(?:imported|foreign|external|single|"
    r"sole)|imported [^.]{0,80}?(?:halt\w*|disrupt\w*)|"
    r"below (?:the )?(?:required|standard)|remain\w* below|"
    r"persist\w* until)(?:\b|(?<=\d))", re.I)
# Strong-pledge cues score with targets: a guarantee/uphold sentence is
# as claim-bearing as a pledge and must not lose cap slots to generic
# "will" sentences (v2 guarantee commitments scored zero, then one).
_TARGET_CUE = re.compile(
    r"\b(?:targets?|goals?|aims?|aiming|ambitions?|pledges?|pledged|"
    r"commits?|committed|promises?|achieve\w*|intends? to|"
    r"guarantee[sd]?|guaranteeing|upholds?|upholding|"
    r"(?<!beyond )(?<!out of )reach(?:es|ed)?|independence by|self-reliance|objective)\b", re.I)
_INSTRUMENT_CUE = re.compile(
    r"\b(?:invest\w*|funds|funded|funding|build\w*|establish\w*|"
    r"procure[sd]?|subsid\w*|grants?|allocat\w*|appropriat\w*|"
    r"(?:new |additional |further )?(?:contracts?|framework agreements?|"
    r"agreements?) (?:will |shall |to )?(?:expand|increase|deliver|"
    r"provide|fund|support|add|create|build|supply|extend)|"
    r"(?:expand\w*|increas\w*|deliver\w*|provid\w*|add\w*|creat\w*|"
    r"build\w*|suppl\w*|fund\w*|extend\w*) [^.]{0,60}?\b(?:under|"
    r"through|via) (?:a |the |new )?(?:framework )?(?:agreement|"
    r"contract)s?)\b", re.I)
_COMMITMENT_CUE = re.compile(
    r"\b(?:will|must|shall|ensures?|guarantee[sd]?|guaranteeing|"
    r"upholds?|upholding|pledges?|vows?|priorit\w*|stands? ready|"
    r"does not (?:neglect|demand))\b", re.I)
# A quantified unit or rate is claim-bearing generally: known measure
# nouns ("35 places", "50 MW", "10 billion") and any noun-per-period
# rate ("35 crossings per month"), not just "units per year".
_NUMERIC_UNIT = re.compile(
    r"\d[\d,]*(?:\.\d+)?\s*(?:%|percent|billion|million|thousand|"
    r"units?|places|seats|beds|homes|houses|tonnes?|tons?|kg|km|GW|MW|"
    r"kW|TW|hectares?|litres?|liters?|metres?|meters?|people|staff|"
    r"workers|jobs|vehicles|aircraft|ships|turbines|panels|doses)\b|"
    r"\d[\d,]*(?:\.\d+)?\s+[a-z]+\s+per\s+(?:year|month|week|day|"
    r"annum)\b|"
    r"\d[\d,]*(?:\.\d+)?\s+per\s+(?:year|month|week|day|annum)\b", re.I)
_YEAR = re.compile(r"\b20\d\d\b")
_DEPENDENCY_MARK = re.compile(
    r"\b(depend\w*|imports?|imported|foreign|external|independen\w*|domestic|"
    r"sovereign|self-sufficien\w*)\b", re.I)

def _sentence_score(sentence):
    """Cue-strength ranking for cap slots; 0 means not claim-like."""
    numeric = bool(_NUMERIC_UNIT.search(sentence))
    if not numeric and not CLAIM_CUES.search(sentence):
        return 0
    score = 0
    if _CONSTRAINT_CUE.search(sentence):
        score += 3
    if _TARGET_CUE.search(sentence):
        score += 2
    if _INSTRUMENT_CUE.search(sentence):
        score += 2
    if _COMMITMENT_CUE.search(sentence):
        score += 1
    if numeric:
        score += 2
    if _YEAR.search(sentence):
        score += 1
    if _DEPENDENCY_MARK.search(sentence):
        score += 1
    return score

def split_sentences(text):
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"\u201c])", text.replace("\n", " "))
    return [p.strip() for p in parts if len(p.strip()) > 25]

def extract_offline(chunk_text, l_max=500, max_quotes=20):
    """Deterministic sentence selection, verbatim from the chunk.

    Sentences are copied from the source, so validator acceptance is expected
    by construction and is NOT a model result, a pilot result, or evidence
    about extraction recall. Ranked by cue strength (see module docstring);
    ties keep source order and the result is returned in source order.
    """
    scored = []
    seen = set()
    for i, s in enumerate(split_sentences(chunk_text)):
        if "\u25ba" in s:
            s = s.split("\u25ba")[0].rstrip()
            if len(s) <= 25:
                continue
        if len(s) > l_max or s in seen:
            continue
        score = _sentence_score(s)
        if score > 0:
            seen.add(s)
            scored.append((i, score, s))
    scored.sort(key=lambda t: (-t[1], t[0]))
    chosen = sorted(scored[:max_quotes])
    return [s for _, _, s in chosen]

def extract_nvidia(*args, **kwargs):
    """Disabled by design. Kept only so any stale import fails loudly."""
    raise RuntimeError(
        "Live model extraction is disabled in the demo engine. Model calls "
        "require the approved Stage 1 workflow execute step; none is "
        "authorised from here.")
