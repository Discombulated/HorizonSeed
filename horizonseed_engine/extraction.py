"""Claim extraction for the offline demo.

The deterministic offline sentence selector is the default. The
optional local/open-model path (model_client.py + model_extraction.py)
is disabled by default behind two opt-ins and runs only for an
authenticated model-scope request naming options.extraction="model",
identity-checked per call. Stage 1 pilot calls remain a separate
approved gate (workflow execute step / PR #38 track), never implicit
from this demo engine.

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

Claim-typing redesign (swarm team A): selection is now speech-act
first. Each candidate sentence is typed by claims.type_claim();
unknown sentences (headings, table pointers, numeric rows,
fragments, unattributed reported speech) score 0 and are not
selected, however many cue words or numbers they contain.
Observation / explanation sentences are selectable only at flat
lowest rank: typed honestly, non-pairable, and never crowding a
pair-eligible claim out of the cap. Cue strength only ranks
sentences within the pair-eligible kinds.
This trades recall of untyped sentences for fail-closed precision;
it is a heuristic change, not a measured accuracy improvement.
"""
import re

from .claims import NON_PAIRABLE_KINDS, type_claim
from .validator import (assess_evidence, is_backward_qualifier,
                        is_forward_qualifier, non_substantive_line_kind,
                        strip_glued_heading_prefix)

# Inflections included throughout: aims, pledges, grants, limits,
# shortages, guarantees, backlogs. The % alternative sits outside the
# \b(...)\b group: "% " has no word boundary after it.
# Morphology matters: bare stems over-fire on nouns that are not speech
# acts -- establish\w* matched "establishment", priorit\w* matched
# "priorities", depend\w* matched a negated historical "dependencies".
# Cues therefore carry verb inflections, and dependency needs its
# preposition ("depends on", not any depend- word).
CLAIM_CUES = re.compile(
    r"(?:\b(?:will|must|shall|aims?|aiming|targets?|targeting|goals?|"
    r"ambitions?|commits?|committed|commitment|pledges?|pledged|promises?|"
    r"guarantee[sd]?|guaranteeing|upholds?|upholding|intends?|intention|"
    r"invest\w*|build(?:s|ing)?|built|establish(?:es|ed|ing)?|"
    r"procure[sd]?|subsid\w*|grants?|"
    r"allocat\w*|increase\w*|reduce\w*|achieve\w*|deliver\w*|require(?:s|ing)?|"
    r"depend(?:s|ed|ing)? on|dependent on|dependency on|reliant|reliance|"
    r"relies|rely|unavoidable|waiting lists?|self-reliance|objective|"
    r"limits?|limited|restricts?|capped|"
    r"ceiling|maximum|shortages?|shortfall|backlogs?|cannot|unable|"
    r"insufficient|unavailable|imported|bottleneck|"
    r"halt\w*|disrupt\w*|overstretched|understaffed|unfilled|vacancies|"
    r"below (?:the )?(?:required|standard|target|needed|agreed|published)|"
    r"(?:falls|falling|fell|fall) below|(?:beyond|out of) reach|"
    r"framework agreements?|contracts? (?:will|shall|to) (?:expand|"
    r"increase|deliver|provide|add|create|supply)|"
    r"by 20\d\d|percent|billion|million|capacity|workforce|supply|"
    r"prioriti[sz](?:e|es|ed|ing)|priority is to|stands? ready|"
    r"laser-focused|direct(?:s|ing) [^.]{0,40}? to|"
    r"(?:does|do) not (?:neglect|demand|require|seek|intend)|nor does|"
    r"can only|opportunity (?:now )?to|"
    r"(?:is|are) (?:leading|focused|taking)|"
    r"(?:smaller|decreasing|declining|growing) share|"
    r"expects?|expected to|forecast\w*|projects?|anticipates?|assumes?|"
    r"remains? (?:important|vital|essential)|"
    r"(?:we|the department) can (?:set|ensure|provide|maintain|deliver)|"
    r"prudent [^.]{0,80}?prepared|"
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
    r"\b(?:invest\w*|funds|funded|funding|build(?:s|ing)?|built|"
    r"establish(?:es|ed|ing)?|"
    r"procure[sd]?|subsid\w*|grants?|allocat\w*|appropriat\w*|"
    r"(?:new |additional |further )?(?:contracts?|framework agreements?|"
    r"agreements?) (?:will |shall |to )?(?:expand|increase|deliver|"
    r"provide|fund|support|add|create|build|supply|extend)|"
    r"(?:expand\w*|increas\w*|deliver\w*|provid\w*|add\w*|creat\w*|"
    r"build\w*|suppl\w*|fund\w*|extend\w*) [^.]{0,60}?\b(?:under|"
    r"through|via) (?:a |the |new )?(?:framework )?(?:agreement|"
    r"contract)s?)\b", re.I)
_COMMITMENT_CUE = re.compile(
    r"\b(?:(?<!the )will|must|shall|ensures?|guarantee[sd]?|guaranteeing|"
    r"upholds?|upholding|pledges?|vows?|prioriti[sz](?:e|es|ed|ing)|"
    r"stands? ready|laser-focused|direct(?:s|ing) [^.]{0,40}? to|"
    r"(?:does|do) not (?:neglect|demand|require)|taking the lead)\b", re.I)
# Sentences that carry a cue word but no present speech act: photo
# captions interleaved into the text layer, historical-only statements
# (past subsidising/spending/neglect with no future modal or aim), and
# "has the will to" (will as a noun). These scored as claims on the
# real-doc eval and classified context; suppressing them at selection
# is extraction precision, not a classification change. A future modal
# or aim in the same sentence rescues it (a pledge about the past
# problem is still a claim).
_CAPTION = re.compile(
    r"\b(?:render\w* honors|pictured|salutes? during|"
    r"wreath-laying ceremony|shown (?:above|below)|"
    r"photo(?:graph)? (?:shows|depicts))\b", re.I)
_HISTORICAL_ONLY = re.compile(
    r"\b(?:for decades|decades of|has already \w+(?:ed|en)|"
    r"past leaders|previous administrations?|last administration|"
    r"in recent years)\b", re.I)
_SPEAKER_MODAL = re.compile(
    r"\b(?:we|the department|the united states|dow|america) "
    r"(?:will|shall|must)\b", re.I)
_FUTURE_OR_AIM = re.compile(
    r"\b(?:will|shall|must|targets?|goals?|aims?|pledges?|commits?|"
    r"by 20\d\d)\b", re.I)
_WILL_NOUN_ONLY = re.compile(r"\b(?:has|have|had) the will to\b", re.I)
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

# Base score by detailed kind. Assumptions rank below the pair-
# eligible kinds (they pair only in the expansive-scope case);
# observation/explanation get flat 1 with no cue bonuses, so they
# fill leftover cap slots only; unknown never scores.
_KIND_SCORE = {"constraint": 5, "target": 4, "instrument": 4,
               "commitment": 3, "assumption": 2,
               "observation": 1, "explanation": 1}

def _sentence_score(sentence):
    """Speech-act-first ranking for cap slots; 0 means not selected."""
    numeric = bool(_NUMERIC_UNIT.search(sentence))
    if not numeric and not CLAIM_CUES.search(sentence):
        return 0
    # Suppression gates first: captions, historical-only statements
    # and will-as-noun are not selected even as observations.
    if _CAPTION.search(sentence) and not _SPEAKER_MODAL.search(sentence):
        return 0
    if _HISTORICAL_ONLY.search(sentence) \
            and not _FUTURE_OR_AIM.search(sentence):
        return 0
    if _WILL_NOUN_ONLY.search(sentence) \
            and not _SPEAKER_MODAL.search(sentence) \
            and not re.search(r"\b(?:must|shall|targets?|goals?)\b",
                              sentence, re.I):
        return 0
    kind = type_claim(sentence).kind
    if kind == "unknown":
        return 0
    if kind in NON_PAIRABLE_KINDS:
        return _KIND_SCORE[kind]
    # Kind is the primary evidence; sub-cues only rank within it.
    # (Previously a matched claim cue alone scored 1, so observations
    # and explanations containing cue words competed for cap slots
    # with genuine commitments/constraints.)
    score = _KIND_SCORE.get(kind, 0)
    if score == 0:
        return 0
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

def _drop_junk_lines(text):
    """Remove TOC/heading/page-furniture lines before sentence
    selection, leaving a paragraph boundary in their place.

    Without this, newline-joining glues a heading or running footer
    onto the next sentence ("STRATEGIC PRIORITIES The department
    will ...") and the glued quote is selected as a claim; page
    furniture interrupting a sentence likewise splices its halves.
    A boundary instead of a join means neither artefact is selected:
    the substantive sentence stands alone or not at all. Heading
    lines are dropped only when standalone (previous line blank /
    sentence-final, or next line opens a new sentence), so a wrapped
    title-case fragment mid-sentence is left for the validator.
    Qualifier lines are never dropped: they condition the claim."""
    lines = text.splitlines()
    out = []
    for i, line in enumerate(lines):
        stripped = line.strip()
        kind = non_substantive_line_kind(stripped) if stripped else None
        if kind and not is_forward_qualifier(stripped) \
                and not is_backward_qualifier(stripped):
            if kind == "heading_only":
                prev = lines[i - 1].strip() if i else ""
                nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
                standalone = (not prev or prev[-1:] in ".!?:"
                              or (nxt[:1].isupper()
                                  and not prev[-1:].islower()))
                if not standalone:
                    out.append(line); continue
            out.append("")
            continue
        out.append(line)
    return "\n".join(out)

def split_sentences(text):
    # Original semantics, unchanged: fixture generation uses this as
    # its sentence-boundary eligibility oracle, so junk-line dropping
    # lives in extract_offline's private path below, not here.
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"\u201c])", text.replace("\n", " "))
    # Short pledges ("We will not retreat.") are claims; the cue score
    # in extract_offline, not length alone, rejects headings/TOC lines.
    return [p.strip() for p in parts if len(p.strip()) > 12]

def _split_clean_sentences(text):
    """split_sentences over junk-dropped text, with paragraph
    boundaries as sentence boundaries so text either side of a
    dropped heading/furniture line cannot splice together."""
    parts = []
    for para in re.split(r"\n\s*\n", _drop_junk_lines(text)):
        parts += re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"\u201c])",
                          para.replace("\n", " "))
    return [p.strip() for p in parts if len(p.strip()) > 12]

def _qualifier_units(sentences):
    """Attach standalone qualifier sentences to the claim they
    condition, so selection preserves the qualification instead of
    emitting the bare claim (which the evidence guard then rejects).
    Forward qualifiers attach to the next sentence, backward
    qualifiers to the previous unit."""
    units = []
    pending = None
    for s in sentences:
        if is_forward_qualifier(s):
            pending = s if pending is None else pending + " " + s
            continue
        if is_backward_qualifier(s) and units and pending is None:
            units[-1] = units[-1] + " " + s
            continue
        if pending is not None:
            s = pending + " " + s
            pending = None
        units.append(s)
    if pending is not None and units:
        units[-1] = units[-1] + " " + pending
    return units

def extract_offline(chunk_text, l_max=500, max_quotes=20):
    """Deterministic sentence selection, verbatim from the chunk.

    Sentences are copied from the source, so validator acceptance is expected
    by construction and is NOT a model result, a pilot result, or evidence
    about extraction recall. Ranked by cue strength (see module docstring);
    ties keep source order and the result is returned in source order.

    Extraction-junk guard: TOC/heading/page-furniture lines are
    dropped before selection (see _drop_junk_lines), a heading glued
    to a sentence on one line is stripped to the verbatim remainder,
    garbled/replacement-glyph sentences are never selected, and a
    standalone qualifier sentence is merged with its claim (or the
    claim is skipped when the merged quote would exceed l_max --
    an unqualified claim is never emitted in its place).
    """
    scored = []
    seen = set()
    for i, s in enumerate(_qualifier_units(_split_clean_sentences(chunk_text))):
        if "\u25ba" in s:
            s = s.split("\u25ba")[0].rstrip()
            if len(s) <= 12:
                continue
        remainder = strip_glued_heading_prefix(s)
        if remainder is not None:
            s = remainder
        if len(s) > l_max or s in seen:
            continue
        if assess_evidence(s)["failures"]:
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
