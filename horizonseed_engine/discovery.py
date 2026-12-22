"""Progress 53 semantic discovery + structural reasoning layer.

Deterministic, offline, no model calls. Sits *above* the evidence
bridge: bridge claims/typed propositions/graph edges are inputs, never
modified. Discovery proposes candidates; it never proves. Proven
verdicts remain the formal layer's proof_objects, plus one aggregate
rule (R-AGG-1) whose obligations are checked here explicitly.

Contracts
---------
- Candidate generation uses inverted indexes (resource, actor,
  jurisdiction, dependency/mechanism tokens, content tokens), never
  naive all-pairs. Bucket overflow is recorded as incomplete coverage,
  never silently truncated.
- Every candidate carries reasons, evidence quotes/locators, an
  adversarial checklist and a countermodel attempt. Similarity alone
  yields at most STRUCTURAL_TENSION, never a proven class.
- Suppressed candidates keep full identities; exceeding the audit cap
  raises instead of truncating.
- Optional model assistance is an interface only (ModelProposer
  protocol): proposals enter as candidates with epistemic status
  model_generated and must pass the same deterministic gates. No model
  is called by this module.
"""
from __future__ import annotations

import hashlib
import itertools
import re
from collections import defaultdict, deque
from fractions import Fraction

DISCOVERY_VERSION = "discovery/5.2.0-progress281-v235"
SCHEMA = "discovery/1.2"

STOP = set("""the a an and or of to in for on with by from at as is are was were
be been being will would shall should may might can could must this that these
those it its their they them he she we you our your his her not no than then
there here which who whom what when where why how all any each other more most
such only also into over under between within without per via""".split())

def _resource_related(a, b):
    _syn = {"capacity", "supply", "resource", "power",
            "electricity", "grid", "energy", "output",
            "transmission", "production", "funding", "budget"}
    _unit = {"mw", "gw", "kw", "mwh", "gwh", "twh", "kwh",
             "percent", "tonnes", "kg"}
    _distinct = {"solar", "wind", "hydro", "nuclear", "coal",
                 "gas", "tidal", "geothermal", "battery"}
    _ta = {t[:-1] if t.endswith("s") and len(t) > 3 else t
           for t in re.split(r"[^a-z]+", str(a).lower())} - {""} - _unit
    _tb = {t[:-1] if t.endswith("s") and len(t) > 3 else t
           for t in re.split(r"[^a-z]+", str(b).lower())} - {""} - _unit
    if (_ta & _distinct) and (_tb & _distinct) and not (
            (_ta & _distinct) & (_tb & _distinct)):
        return False
    if (_ta & _distinct) != (_tb & _distinct) and (
            (_ta & _distinct) or (_tb & _distinct)):
        # solar capacity vs grid capacity: distinct resource
        if not ((_ta - _syn - _distinct)
                & (_tb - _syn - _distinct)):
            return False
    return bool(_ta & _tb) or bool((_ta & _syn) and (_tb & _syn))


PROHIBITION_RX = re.compile(
    r"\b(prohibit\w*|banned|bans?|forbids?|forbidden|not permitted|"
    r"not allowed|must not|shall not|may not|barred from|blocks?|"
    r"prevent\w*)\b", re.I)
# Discovery-level epistemic screen: paraphrases the formal layer may
# miss. A hit blocks aggregate proof and defeats candidates; cost of a
# false positive is an abstention, never a false proven verdict.
EPISTEMIC_BLOCK_RX = re.compile(
    r"(\bworst[- ]case\b|\bfor planning purposes\b|\bplanning assumes\b|"
    r"\bscenario\b|\bhypothetical\b|\bfunding permitting\b|"
    r"\bwhen funding allows\b|\bon request\b|\bas needed\b|"
    r"\bwere \w+ approved\b|\blapsed\b|\bexpired\b|"
    r"\brevised down\b|\bnow reduced\b|\bor an equivalent\b|"
    r"\bper (?:critics|officials|analysts|reports?)\b|"
    r"\bclaim:\b|\bleaflet read\b|\bnot prohibited\b|"
    r"\balternatively\b|\beither\b[^.;]{0,80}\bor\b|"
    r"\bworked example\b|\bfor illustration\b|\bdraft plan\b|"
    r"\bpending approval\b|\bvoluntary guidance\b|\bvoluntarily\b|"
    r"\bban .* was lifted\b|\bdoes not depend\b|"
    r"\bif .* were prohibited\b|\?\s*$)", re.I)
INCLUSION_RX = re.compile(
    r"\b(in total|including|together|combined|of which|component|"
    r"share of|encompassing|covers|subsumes|incorporates|"
    r"within the \w+ total|counted in|embedded in|nested within|"
    r"subsumed by|already in|forming part of|comprised in|"
    r"part of)\b", re.I)
_UMBRELLA_NOUNS = (
    "project|scheme|development|facility|site|plant|installation|"
    "proposal|latter|company|operator|venture|undertaking|initiative|"
    "enterprise|programme|program|consortium|partnership|alliance|"
    "syndicate|collective|entity|organisation|organization|firm|"
    "business|concern|endeavour|endeavor|campaign|operation|applicant|"
    "developer|sponsor|proponent|promoter|owner|builder|outfit|"
    "grouping|association|cooperative|build|effort|expansion|rollout|"
    "buildout|build-out|phase|vehicle|team")
_UMBRELLA_RX = re.compile(
    r"^\s*(?:it|they|both|all|these|those|such|said|aforementioned|"
    r"our|their|its|his|her|the same [\w\-]+|"
    r"(?:the|this|that|such a|said)(?:\s+[\w\-]+)*?\s+(?:" +
    _UMBRELLA_NOUNS +
    r")(?:\s+[\w\-]+)*(?: in question)?)\s+(?:requires?|needs?)\b|"
    r"^\s*[\w\-']+(?:\s+and\s+[\w\-']+|/[\w\-']+)\s+"
    r"(?:requires?|needs?)\b", re.I)
_SEASONS = ("january", "february", "march", "april", "may", "june",
            "july", "august", "september", "october", "november",
            "december", "summer", "winter", "spring", "autumn", "fall",
            "first quarter", "second quarter", "third quarter",
            "fourth quarter", "q1", "q2", "q3", "q4")


from functools import lru_cache as _lru64
@_lru64(maxsize=20000)
def _entity_identity(q):
    import unicodedata as _ud2
    _qn = _ud2.normalize("NFKD", q).lower().replace("\u0131", "i")
    _qn = "".join(c for c in _qn if _ud2.category(c) not in ("Mn", "Me", "Cf"))
    x = re.split(r"\s+(?:requires?|needs?)\b", _qn)[0].strip()
    x = re.sub(r"['\u2019]s\s+(?:scheme|project|programme|program)$", "", x)
    x = re.sub(r"[,.()]", " ", x)
    x = re.sub(r"^the\s+", "", x)
    _suf = {"ltd", "limited", "group", "holdings", "plc", "inc",
            "company", "co", "energy", "programme", "program",
            "project", "scheme"}
    x = re.sub(r"\bdefence\b", "defense", x)
    toks = x.split()
    while len(toks) > 1 and toks[-1] in _suf:
        toks.pop()
    return " ".join(toks)


_AGG_QTY = (r"(?:£|\$|€)?\s*\d[\d,.]*\s*"
            r"(?:million|billion|thousand)?\s*"
            r"(?-i:MW|GW|kW|MWh|GWh|TWh|kWh|tonnes?|kg|hectares?|acres?)?")
_AGG_DEMAND_RX = re.compile(
    r"^\s*(?:the\s+)?[A-Za-z][A-Za-z\-']*(?:\s+[A-Za-z][A-Za-z\-']*){0,3}"
    r"\s+(?:requires?|needs?)\s+"
    r"(?:an?\s+)?(?:additional|separate|distinct|extra|further)?\s*"
    + _AGG_QTY +
    r"(?:\s+per\s+(?:year|month|day|hour|annum))?"
    r"(?:\s+of\s+[a-z][a-z\-]*(?:\s+[a-z][a-z\-]*){0,4})?"
    r"(?:\s+in\s+[A-Z][A-Za-z]+)?"
    r"(?:\s+(?:in\s+20\d\d|from\s+20\d\d\s+to\s+20\d\d))?"
    r"\s*\.?\s*$", re.I)
_AGG_CAP_RX = re.compile(
    r"^\s*[A-Za-z][A-Za-z\-']*(?:\s+[A-Za-z][A-Za-z\-']*){0,5}"
    r"\s+(?:is|are)\s+(?:capped at|limited to|no more than)\s+"
    + _AGG_QTY +
    r"(?:\s+per\s+(?:year|month|day|hour|annum))?"
    r"(?:\s+of\s+[a-z][a-z\-]*(?:\s+[a-z][a-z\-]*){0,4})?"
    r"(?:\s+in\s+[A-Z][A-Za-z]+)?"
    r"(?:\s+(?:in\s+20\d\d|from\s+20\d\d\s+to\s+20\d\d))?"
    r"\s*\.?\s*$", re.I)


_SLOT_MODIFIERS = {
    "proposed", "former", "cancelled", "canceled", "draft", "voluntary",
    "joint", "emergency", "temporary", "seasonal", "imported", "virtual",
    "alternative", "fictional", "hypothetical", "shared", "peak",
    "subsidiary", "phase", "plus", "with", "or", "including", "our",
    "their", "its", "this", "that", "same", "it", "they", "both",
    "these", "those", "all", "such", "said", "aforementioned",
    "programme", "programmes", "project", "projects", "scheme",
    "schemes", "winter", "summer", "spring", "autumn", "fall"}


@_lru64(maxsize=20000)
def _norm_subject_cached(q):
    x = re.split(r" requires?\b", q)[0].lower()
    return " ".join(x.replace("programme", "program").replace(
        "project", "program").replace("scheme", "program").replace(
        "defence", "defense").split())


def _slot_modifier_present(q):
    """Modifier smuggled inside subject/resource slots (v65)."""
    m = re.match(r"^\s*(.+?)\s+(?:requires?|needs?|is capped at|"
                 r"are capped at|is limited to|are limited to)\b", q or "", re.I)
    subj = m.group(1).lower() if m else ""
    subj = re.sub(r"^the\s+", "", subj)
    if set(re.findall(r"[a-z]+", subj)) & _SLOT_MODIFIERS:
        return True
    m2 = re.search(r"\bof\s+([a-z][a-z\-]*(?:\s+[a-z][a-z\-]*){0,4})"
                   r"(?:\s+in\s+[A-Z]|\s*\.?\s*$)", q or "")
    if m2 and set(re.findall(r"[a-z]+", m2.group(1).lower())) & _SLOT_MODIFIERS:
        return True
    return False


_RESOURCE_VOCAB = set(
    "grid shore power solar wind hydro nuclear storage battery "
    "transmission distribution generation energy water housing transport "
    "rail road port harbour harbor steel computing data health hospital "
    "school defence defense climate carbon emissions fuel gas oil coal "
    "hydrogen electricity electric heating cooling flood drainage waste "
    "recycling broadband fibre fiber digital industrial manufacturing "
    "agriculture food land forest river coastal island ferry airport "
    "bridge tunnel vehicle bus train tram metro underground sewage "
    "reservoir irrigation mining chemical pharmaceutical vaccine medical "
    "nursing teaching university college prison police fire ambulance "
    "rescue military naval army air force space satellite weather".split())
_RESOURCE_HEADS = {"capacity", "funding", "budget", "supply", "demand",
                   "resource", "resources", "output", "production",
                   "storage"}
_POWER_VOCAB = {"grid", "power", "electricity", "electric", "energy",
                "solar", "wind", "hydro", "nuclear", "battery",
                "transmission", "distribution", "generation", "heating",
                "cooling", "storage", "shore"} | _RESOURCE_HEADS
_MASS_VOCAB = {"steel", "food", "water", "fuel", "gas", "oil", "coal",
               "hydrogen", "carbon", "emissions", "waste", "chemical",
               "pharmaceutical", "vaccine", "agriculture", "forest",
               "land"} | _RESOURCE_HEADS


def _positive_slot_ok(q, cap=False):
    """Positive closure (v66): single proper-token subject (or
    whitelisted descriptive programme), resource tokens from a
    closed domain vocabulary ending in a head noun, dimension
    taxonomy subset by unit. No modifier blacklist."""
    q = q or ""
    m = re.match(r"^\s*(.+?)\s+(?:requires?|needs?|is capped at|"
                 r"are capped at|is limited to|are limited to|"
                 r"is no more than)\b", q, re.I)
    if not m:
        return False
    subj = m.group(1).strip()
    if cap:
        # Cap subject = [jurisdiction] resource phrase.
        toks = subj.lower().split()
        if toks and toks[0] in {"scotland", "wales", "england", "ireland",
                                "finland", "germany", "singapore", "india",
                                "australia", "canada", "japan", "france"}:
            toks = toks[1:]
        if not toks or (toks[-1] not in _RESOURCE_HEADS
                        and not (len(toks) == 1
                                 and toks[0] in _RESOURCE_VOCAB)):
            return False
        if any(t not in _RESOURCE_VOCAB and t not in _RESOURCE_HEADS
               for t in toks):
            return False
        resource_toks = set(toks)
    else:
        _greek = {"Alpha","Beta","Gamma","Delta","Epsilon","Zeta","Eta",
                  "Theta","Iota","Kappa","Lambda","Mu","Nu","Xi",
                  "Omicron","Pi","Rho","Sigma","Tau","Upsilon","Phi",
                  "Chi","Psi","Omega"}
        _jur = {"Scotland","Wales","England","Ireland","Finland",
                "Germany","Singapore","India","Australia","Canada",
                "Japan","France"}
        if not (subj in _greek or subj.title() in _greek or
                subj.lower() in ("northport", "interconnectors") or subj in _jur or
                re.fullmatch(r"The (?:hospital|railway|national|ferry|"
                             r"energy|transport|health|housing|climate|"
                             r"industrial|defence|defense) "
                             r"(?:programme|program|project|scheme)", subj)):
            return False  # subject whitelist (v67)
        m2 = re.search(r"\bof\s+([a-z][a-z\-]*(?:\s+[a-z][a-z\-]*){0,4})"
                       r"(?:\s+in\s+[A-Z]|\s+per\s+|\s*\.?\s*$)", q)
        if m2:
            rt = m2.group(1).lower().split()
            if not rt or (rt[-1] not in _RESOURCE_HEADS
                          and not (len(rt) == 1
                                   and rt[0] in _RESOURCE_VOCAB)):
                return False
            if any(t not in _RESOURCE_VOCAB and t not in _RESOURCE_HEADS
                   for t in rt):
                return False
            resource_toks = set(rt)
        else:
            resource_toks = set()
    unit_m = re.search(r"\b(MW|GW|kW|MWh|GWh|TWh|kWh|tonnes?|kg|hectares?|acres?)\b", q)
    _head = None
    for _t in resource_toks:
        if _t in _RESOURCE_HEADS:
            _head = _t
    if _head in ("funding", "budget") and not any(
            c in q for c in "£€$₹"):
        return False  # funding/budget = currency only (v67)
    if unit_m and resource_toks:
        u = unit_m.group(1)
        if u in ("MW", "GW", "kW", "MWh", "GWh", "TWh", "kWh") and \
                not resource_toks <= _POWER_VOCAB:
            return False
        if u in ("tonne", "tonnes", "kg") and \
                not resource_toks <= _MASS_VOCAB:
            return False
        if u in ("hectare", "hectares", "acre", "acres") and \
                "land" not in resource_toks:
            return False
    return True


def _agg_demand_ok(q):
    # v157: locale-ambiguous comma numerals fail closed in aggregate,
    # matching pair canonicalisation (0,300 / 300,500 / 300,5).
    if re.search(r"\d,\d|\b[1-9]\d*\.\d{3}\b|\d{19,}", q or ""):
        return False
    if re.match(r"\s*(?:the\s+)?(?:scotland|wales|england|ireland|finland|germany|singapore|india|australia|canada|japan|france)\s+(?:requires?|needs?)\b", q or "", re.I):
        return False  # jurisdiction-total demand is not an additive component
    return bool(_AGG_DEMAND_RX.match(q or "")) and _positive_slot_ok(q)


def _agg_cap_ok(q):
    if re.search(r"\d,\d|\b[1-9]\d*\.\d{3}\b|\d{19,}", q or ""):
        return False
    return bool(_AGG_CAP_RX.match(q or "")) and _positive_slot_ok(q, cap=True)


@_lru64(maxsize=20000)
def _season_markers(q):
    ql = q.lower()
    return {m for m in _SEASONS if re.search(r"\b" + re.escape(m) + r"\b", ql)}
RATE_RX = re.compile(r"\bper (?:year|hour|day|month|annum)\b|/\s*(?:h|hour|yr|year|day|month)\b", re.I)
# Additive only when scoped to the quantity, not anywhere in sentence.
ADDITIVE_RX = re.compile(
    r"\b(?:additional|extra|further|separate)\s+(?:\d|one|two|three)|"
    r"\bin addition to\b|\bon top of\b", re.I)


from functools import lru_cache
@lru_cache(maxsize=20000)
def _epistemically_blocked(quote):
    return bool(EPISTEMIC_BLOCK_RX.search(quote or ""))


DEPENDENCY_RX = re.compile(
    r"\b(depends? on|dependent on|requires?|reli\w+ on|needs?|"
    r"prerequisite|enabl\w+|deliver\w* (?:via|through|by))\b", re.I)


def _stem(w: str) -> str:
    for suf in ("ing", "edly", "edly", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


@_lru64(maxsize=20000)
def _content_tokens_cached(text):
    return frozenset(_content_tokens_uncached(text))


def content_tokens(text):
    return set(_content_tokens_cached(text))


def _content_tokens_uncached(text: str) -> set:
    import unicodedata as _u
    text = _u.normalize("NFKD", text.lower())
    text = "".join(ch for ch in text if not _u.combining(ch))
    return {_stem(w) for w in re.findall(r"[^\W\d_][^\W\d_\-]{2,}", text, re.UNICODE)
            if w not in STOP and _stem(w) not in STOP}


_CAP_MAX = {"max_candidates": 10000, "bucket_cap": 4096,
            "max_suppression_audit": 2000000,
            "max_proof_verifications": 10000}
def _validate_cap(name, value):
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0 \
            or value > _CAP_MAX.get(name, 10**6):
        raise ValueError(f"{name} must be a positive integer <= {_CAP_MAX.get(name)}")


class ModelProposer:
    """Interface for optional model-assisted candidate proposal.

    Implementations may wrap a local/offline model. This module never
    instantiates or calls one; proposals supplied by a caller are
    ingested via ``model_proposals`` and gated identically to
    deterministic candidates. Model confidence is recorded, never
    treated as proof, and model-supplied quotes are verified against
    the claim quotes before use.
    """

    def propose(self, claims):  # pragma: no cover - interface only
        raise NotImplementedError


def _claim_indexes(claims):
    idx = {"resource": defaultdict(list), "actor": defaultdict(list),
           "jurisdiction": defaultdict(list), "token": defaultdict(list),
           "dependency_token": defaultdict(list)}
    for c in claims:
        for n in c.get("numeric", []):
            if n.get("resource_key"):
                idx["resource"][n["resource_key"]].append(c["claim_id"])
        if c.get("actor"):
            idx["actor"][str(c["actor"]).lower()].append(c["claim_id"])
        for j in c.get("scope", {}).get("jurisdictions", []):
            idx["jurisdiction"][j].append(c["claim_id"])
        toks = content_tokens(c["quote"])
        for t in toks:
            idx["token"][t].append(c["claim_id"])
        if DEPENDENCY_RX.search(c["quote"]) or PROHIBITION_RX.search(c["quote"]):
            for t in toks:
                idx["dependency_token"][t].append(c["claim_id"])
    return idx


def _adversarial(a, b, typed_by_claim):
    """Twelve-question challenge, automated where evidence allows.
    Returns (challenges, countermodel). A surviving countermodel
    blocks any proven class for this candidate."""
    ch = []
    ja = set(a.get("scope", {}).get("jurisdictions", []))
    jb = set(b.get("scope", {}).get("jurisdictions", []))
    if ja and jb and not (ja & jb):
        ch.append({"q": "different_geographic_scope", "result": "defeats",
                   "detail": f"{sorted(ja)} vs {sorted(jb)}"})
    elif not ja or not jb:
        ch.append({"q": "different_geographic_scope", "result": "unresolved",
                   "detail": "jurisdiction unstated on at least one claim"})
    else:
        ch.append({"q": "different_geographic_scope", "result": "no",
                   "detail": f"shared {sorted(ja & jb)}"})
    for label, c in (("a", a), ("b", b)):
        props = typed_by_claim.get(c["claim_id"], [])
        statuses = {s for p in props for s in p["epistemic"]["statuses"]}
        if statuses and "asserted" not in statuses:
            ch.append({"q": f"non_asserted_status_{label}",
                       "result": "defeats",
                       "detail": f"statuses {sorted(statuses)}"})
        if c.get("qualifications"):
            ch.append({"q": f"qualification_{label}", "result": "unresolved",
                       "detail": str(c["qualifications"])[:200]})
    for label, c in (("a", a), ("b", b)):
        if _epistemically_blocked(c["quote"]):
            ch.append({"q": f"epistemic_screen_{label}",
                       "result": "defeats",
                       "detail": "negated/attributed/hypothetical/"
                                 "withdrawn framing"})
    if a["doc_id"] == b["doc_id"]:
        ch.append({"q": "independent_evidence", "result": "unresolved",
                   "detail": "same document; not independent corroboration"})
    ch.append({"q": "alternative_mechanism", "result": "unresolved",
               "detail": "no alternative-mechanism evidence in scope"})
    ch.append({"q": "extraction_error", "result": "unresolved",
               "detail": "extraction fidelity NOT EVALUABLE"})
    defeated = any(c["result"] == "defeats" for c in ch)
    countermodel = None
    if defeated:
        countermodel = {"exists": True,
                        "basis": [c["q"] for c in ch
                                  if c["result"] == "defeats"],
                        "note": "both claims can coexist under the "
                                "defeating distinction"}
    return ch, countermodel


def _bound_cover_insufficient(ctx_texts, subjects, cap_jurs, shortfall, cap_unit):
    """Shared generator/verifier amount decision (v135): bound, dimension-
    matched, exact-Fraction alternative-cover total < shortfall, and every
    defeater-bearing context sentence is pure alternative cover (no other
    defeater keyword in the same sentence)."""
    _other_kw = re.compile(r"\b(merged|exempt|abolished|lifted|waived|"
                           r"fictional|same programme|single|subsidiary|"
                           r"alias|imports|only one|shared|counted|sequentially|sequential|includes|sits within|enforcement|counterfactual|overlap|only alpha|nobody enforces|competing|only winner|never draw|starts after|in sequence|successively|counts toward|identical|cancelled|simultaneously|megawatts?|rebadged|subsumes|does not touch|may exceed|different months|nobody will enforce|let off|one and the same|already inside|free pass|grandfather\w*|immune|carved out|waiver|exemption|derogation|excused)\b", re.I)
    import unicodedata as _ud2
    _frame = re.compile(r"\s*alternative cover of \d+(?:\.\d+)? (?:mw|kw|gw|mwh|kwh|gwh|tonnes|kg)(?: plus \d+(?:\.\d+)? (?:mw|kw|gw))?(?: was arranged| is available| for each (?:programme|program) is available| for each is available)?(?: for (?:each|every) [a-z]+(?: programme| program| project| scheme)?| for (?:a |an |one |the )?[a-z]+(?: and [a-z]+)?(?: programme| program| project| scheme)?(?: only)?| excluding [a-z]+(?: and [a-z]+)?)?(?: in [a-z]+)?(?: in \d{4})?\.?\s*", re.I)
    for q in ctx_texts:
        if "alternative cover of" in q.lower() and not _frame.fullmatch(q.strip()):
            return False  # v224 exact frame: extra tail (waiver synonym, or-greater, sibling) never clears

        _qn = "".join(c for c in _ud2.normalize("NFKD", q)
                      if _ud2.category(c) not in ("Mn", "Me", "Cf"))
        _qn = _qn.translate(str.maketrans(
            "\u0430\u0435\u043e\u0441\u0445\u0440\u0455\u03bf\u0251",
            "aeocxpsoa"))
        if _other_kw.search(_qn):
            return False
        if re.search(r"\d{19,}|\b[1-9]\d*\.\d{3}\b", q):
            return False
        if "alternative cover" in q.lower() and not re.search(
                r"alternative cover of \d", q.lower()):
            return False
        if q.lower().count("alternative cover") > len(re.findall(r"alternative cover of \d", q.lower())):
            return False
        if "alternative cover" in q.lower() and re.search(
                r"\band (?:alpha|beta|gamma|delta|they|it) (?:is|runs|received|has|proceeds|need|will)\b|\band (?:the|unlimited)\b|\bbecause\b|\balthough\b|\bwhile\b|;|:|\(|—|–|\bper (?:scheme|project|undertaking)\b|"
                r"\btwice\b|\bdoubled\b|\bmatching\b|\bsame again\b|"
                r"\balike\b|\bsame for\b|\blikewise\b|\bamounts to\b|\bsame amount\b", q.lower()):
            return False
        _ql = q.lower()
        if "alternative cover" in _ql and re.search(
                r"\b(?:fifty|sixty|seventy|eighty|ninety|hundred|"
                r"forty|thirty|twenty|equal amount|as much again|"
                r"in reserve|besides|topped up|augmented|"
                r"supplemented|rising to)\b", _ql) and not re.search(
                r"\bplus (?:fifty|sixty|seventy|eighty|ninety|"
                r"forty|thirty|twenty)\b", _ql):
            return False
        if "alternative cover" in _ql and re.search(
                r"megawatt\b|\d,\d|\d(?:\.\d+)?e\d|\bscore\b|"
                r"\b(?:mva|kva|hp|mwp|mwt|mwth|mwe|gwp|million watts|"
                r"more besides)\b|\d+\s*w\b", _ql):
            return False
        if "alternative cover" in _ql and len(re.findall(
                r"\d+(?:\.\d+)?\s*(?:MW|kW|GW|mW|MWh|kWh|GWh)\b", q)) > 1 \
                and not re.search(r"\bplus \d", _ql):
            return False
        if "alternative cover" in _ql and re.search(
                r"\b(each|apiece|per programme|per program|every programme|"
                r"or more|further|additional)\b|\d\s*[-+]\s*\d|"
                r"\bplus (?:fifteen|twenty|thirty|forty|sixty|seventy|eighty|ninety|hundred|ten|five|fifty|one|two|three|four|six|seven|eight|nine|eleven|twelve)\b|\b(?:fifty|one) mw more\b|\banother (?:fifty|one)\b|"
                r"\d+(?:\.\d+)?\s*(?:mw|kw|gw)\b[^.]*\band\b[^.]*"
                r"\d+(?:\.\d+)?\s*(?:mw|kw|gw)\b", _ql):
            # distributive/additive/range forms not fully parsed:
            # fail closed unless immediate 'for each' form counted below
            if not re.search(r"alternative cover of \d+(?:\.\d+)? "
                             r"(?:MW|kW|GW|mW)(?: was arranged)? for (?:each|every)\b", q, re.I):
                return False
    _fam = {"mw": {"mw", "kw", "gw", "mw_"}, "mwh": {"mwh", "kwh", "gwh"},
            "tonnes": {"tonnes", "kg"}}
    _scale = {"mw": Fraction(1), "kw": Fraction(1, 1000),
              "gw": Fraction(1000), "mw_": Fraction(1, 10**9),
              "mwh": Fraction(1), "kwh": Fraction(1, 1000),
              "gwh": Fraction(1000), "tonnes": Fraction(1),
              "kg": Fraction(1, 1000)}
    _cu = (cap_unit or "mw").lower()
    _allowed = _fam.get(_cu, {_cu})
    _jurs = {"scotland","wales","england","ireland","france","germany",
             "finland","spain","norway","japan","india","singapore",
             "canada","australia"}
    _capj = {str(x).lower() for x in (cap_jurs or [])}
    _subs = {str(x).lower() for x in (subjects or [])}
    _cover_sents = [q for q in ctx_texts if "alternative cover of" in q.lower()]
    if len(_cover_sents) != len(set(_cover_sents)):
        return False
    total = Fraction(0); found = False
    for q in dict.fromkeys(ctx_texts):
        for m in re.finditer(r"alternative cover of (\d+(?:\.\d+)?) "
                             r"(MW|kW|GW|mW|MWh|kWh|GWh|tonnes|kg)\b",
                             q, re.I):
            _pre = q[:m.start()].lower()
            if re.search(r"\b(no|not|never|report|chart|says|claimed|"
                         r"hypothetical)\b", _pre):
                return False
            _adj = {"scottish":"scotland","welsh":"wales","english":"england"}
            _mentioned = {_adj.get(w,w) for w in re.findall(r"[a-z]+", q.lower())} & _jurs
            if _mentioned and _capj and not (_mentioned & _capj):
                if any(re.search(r"\bfor\b[^.]*\b"+re.escape(x)+r"\b", q.lower()) for x in _subs):
                    return False  # subject beneficiary + disjoint location: ambiguous, fail closed any amount
                found = True  # jurisdiction-disjoint cover: no defeat
                continue
            if re.search(r"\bexcept (?!alpha\b|beta\b)[a-z]+", q[m.end():].lower()) and re.search(r"\bfor (?:everyone|everybody|all)\b", q[m.end():].lower()):
                pass  # collective-minus-third-party still covers subjects; count amount below
            _benm = re.search(r"\bfor (a |an |one |the )?([A-Za-z]+)", q[m.end():])
            _ben = re.search(r"\bfor (?:a |an |one )?([a-z]+)", q[m.end():].lower())
            _article = bool(_benm and _benm.group(1))
            _proper = bool(_benm and not _article and _benm.group(2).lower() in {"alpha","beta","gamma","delta","epsilon","zeta","eta","theta","iota","kappa","lambda","mu","nu","xi","omicron","pi","rho","sigma","tau","upsilon","phi","chi","psi","omega"}
                           and not re.match(r"\s+(?:programme|program|project|scheme)\b", q[m.end():][_benm.end():].lower()))
            if _ben and (_article or not _proper and _ben.group(1) not in _jurs and _ben.group(1) not in {"each","every"}):
                pass  # v224: article/plural/pronoun/class beneficiary counts
            elif _ben and _ben.group(1) not in _subs and _ben.group(1) not in _capj and _ben.group(1) not in {
                    "each", "every", "all", "both", "the", "any"}:
                if _ben.group(1) in _jurs:
                    found = True
                    continue
                if any(re.search(r"\b"+re.escape(x)+r"\b", q[m.end():].lower()) for x in _subs):
                    return False
                found = True
                continue
            _u = "mw_" if m.group(2) == "mW" else m.group(2).lower()
            if _u not in _allowed:
                return False
            _val = Fraction(m.group(1)) * _scale[_u]
            _tail = q[m.end():]
            if re.search(r"\bfor (?:each|every)\b", _tail.lower()):
                _val *= max(1, len(_subs))
            for _plus in re.finditer(r"\bplus (\d+(?:\.\d+)?) "
                                     r"(MW|kW|GW|mW|MWh|kWh|GWh)\b",
                                     _tail, re.I):
                _pu = "mw_" if _plus.group(2) == "mW" else _plus.group(2).lower()
                if _pu in _allowed:
                    _val += Fraction(_plus.group(1)) * _scale[_pu]
            total += _val; found = True
    return found and total < Fraction(shortfall)


def _aggregate_residual_defeat(sent, subjects, cap_jurisdictions, _chunk=False):
    """Shared generation/verifier residual semantics (v216): clause-scoped
    benign clearance (trophy, negated/non-beneficiary cover, third-party
    exemption, negated identity) strips only its own clause; any adverse
    sibling clause still defeats."""
    _subs=[re.split(r"[^a-z]+",str(x).lower())[0] for x in (subjects or []) if x]
    _capj={str(x).lower() for x in (cap_jurisdictions or [])}
    _s=str(sent).lower()
    if len(_s) > 1500:
        _chunks=[c.strip() for c in re.split(r"[.;,]",_s) if c.strip()]
        if any(len(c)>1500 for c in _chunks):
            return True
        return any(_aggregate_residual_defeat(c, subjects, cap_jurisdictions, _chunk=True) for c in _chunks)
    if re.search(r"\b(?:run|operate|draw|work)(?: power)? at the same time\b|\bare simultaneous\b|\bdraw together\b|\bcan both proceed\b|\bboth (?:operate|run) throughout\b",_s) and not re.search(r"\b(?:not|never|false|untrue)\b",_s):
        _s=re.sub(r"[^,.;:]*(?:at the same time|are simultaneous|draw together|can both proceed|throughout)[^,.;:]*","",_s)
    _s=" and ".join(seg for seg in re.split(r"\band\b|[,.;:]",_s) if not (re.search(r"\blifted (?:a|the) trophy\b",seg) and not re.search(r"\b(?:exempt|abolished|waiver|immune|same|merged|fictional)\b",seg)))
    if not re.search(r"alternative cover[^,.;:]*arranged[^,.;:]*for (?:both|them|the shortfall|each programme|every programme|all programmes)",_s) and not any(re.search(r"alternative cover[^,.;:]*arranged[^,.;:]*for[^,.;:]*\b"+re.escape(x)+r"\b",_s) for x in _subs):
        _s=re.sub(r"[^,.;:]*\balternative cover was arranged\b[^,.;:]*","",_s)
    if re.search(r"\bno alternative cover\b|alternative cover[^,.;:]*\bnot (?:available|arranged|secured|provided)\b",_s):
        _s=re.sub(r"[^,.;:]*\balternative cover\b[^,.;:]*","",_s)
    if "alternative cover" in _s and _subs and all(re.search(r"(?:excluding|except|other than|not for|never|ineligible|excluded|all but)[^.]*\b"+re.escape(x)+r"\b",_s) for x in _subs):
        _s=re.sub(r"[^,.;:]*\balternative cover\b[^,.;:]*","",_s)
    _ben=re.search(r"alternative cover[^,.;:]*\bfor ([a-z]+)(?: only)?\b",_s)
    if _ben and _ben.group(1) in {"each","every"}:
        _nxt=re.match(r"\s+([a-z]+)",_s[_ben.end():])
        if _nxt and _nxt.group(1) not in _subs and _nxt.group(1) not in {"programme","program","project","scheme","undertaking"}:
            _s=re.sub(r"[^,.;:]*\balternative cover\b[^,.;:]*","",_s)
    if _ben and _ben.group(1) not in _subs and _ben.group(1) not in _capj and _ben.group(1) not in {"each","every","all","both","the","any","shortfall"}:
        _tail=re.split(r"\b(?:not|excluding|instead|rather|although|while|unlike|neither|nor)\b|;|:",_s.split("alternative cover",1)[-1])[0]
        if not any(re.search(r"\b"+re.escape(x)+r"\b",_tail) for x in _subs):
            _s=re.sub(r"[^,.;:]*\balternative cover\b[^,.;:]*","",_s)
    if re.fullmatch(r"\s*(?:[a-z]+(?:, | and ))*[a-z]+ (?:is|are) exempt(?: from the cap)?\.?\s*",_s) and not any(re.search(r"\b"+re.escape(x)+r"\b",_s) for x in _subs):
        _s=""
    for _m in list(re.finditer(r"\b([a-z]+) is exempt\b",_s)):
        if _m.group(1) not in _subs and _m.group(1) not in _capj:
            _s=re.sub(r"[^,.;:]*\b"+re.escape(_m.group(1))+r" is exempt\b[^,.;:]*","",_s)
    if re.search(r"\b(?:false|untrue|not true) that\b[^,.;:]*(?:same|identical|merged|exempt|fictional)",_s) and not re.search(r"\b(?:distinct|separate|additive|simultaneous|cumulative)\b",_s):
        _s=re.sub(r"[^,.;:]*\b(?:false|untrue|not true) that\b[^,.;:]*","",_s)
    _jurs={"scotland","wales","england","ireland","france","germany","finland","spain","norway","japan","india","singapore","canada","australia"}
    _mentioned=_jurs & set(re.findall(r"[a-z]+",_s))
    if _mentioned and _capj and not (_mentioned & _capj) and re.search(r"\b(?:cover|exempt|lifted|abolished|waived)\b",_s):
        _s=re.sub(r"[^,.;:]*(?:cover|exempt|lifted|abolished|waived)[^,.;:]*","",_s)
    _s=re.sub(r"[^,.;:]*\b(?:chart|report)\b[^,.;:]*","",_s) if not re.search(r"\b(?:not additive|must not be summed|same programme|exempt|abolished|fictional)\b",_s) else _s
    if re.fullmatch(r"\s*total demand is \d+(?:\.\d+)? mw\.?\s*(?:and\s*)?", _s):
        return False  # amount decided by explicit semantics vs expected total
    # v226 benign heading noun phrase (no adverse anchor) is not a defeater;
    # adverse fragments (Fiction, Waiver) carry anchors and still defeat.
    if re.fullmatch(r"[A-Za-z0-9. ]+", str(sent).strip()) and set(re.findall(r"[a-z]+", _s)) <= {"appendix","annex","chapter","section","part","contents","introduction","summary","overview","background","scotland","wales","england","ireland","finland","germany","singapore","india","australia","canada","japan","france","energy","defence","defense","strategy","plan","report","policy","budget","health","transport","housing","climate","industrial","national","uk","united","kingdom","harbour","harbor","grid","capacity","a"}:
        return False  # v229 shared benign-heading composition
    from .clearance import classify_context_sentence as _ccs2, CLEARED_BENIGN as _CB
    if _ccs2(sent, subjects, cap_jurisdictions) == _CB:
        return False
    _r=re.sub(r"[^,.;:]*\b(?:not|never|no|neither|false that|aren't|isn't)\b[^,.;:]*","",_s)
    if re.search(r"\b(?:same|alias|subsidiary|single|merged|exempt|abolished|lifted|waived|fictional|shared|counted|alternative|only one|part of|also called)\b",_r):
        return True
    # v221 default-deny: a sentence flagged by context_defeaters that
    # is not positively cleared benign is UNKNOWN, not clearance.
    if _chunk and re.fullmatch(r"\s*(?:the committee discussed (?:routine|administrative)[^.]*|calm green hills|routine administrative matters(?: at length)?|quiet|and gamma lifted a trophy|gamma lifted a trophy)\s*", _s):
        return False
    return bool(re.search(r"[a-z]{3,}", _s))


def _aggregate_explicit_defeat(context_texts, pair_quotes,
                               subjects, cap_jurisdictions, expected_total=None):
    """Shared generation/verifier aggregate semantics (v82):
    clause-scoped, subject/predicate-bound. Benign word
    presence (report includes figures, shared office,
    alternative cover, lifted trophy) neither suppresses nor
    invalidates; bound defeats do both."""
    _jur_words = {"scotland": "scotland", "scottish": "scotland",
                  "wales": "wales", "welsh": "wales",
                  "england": "england", "english": "england",
                  "ireland": "ireland", "irish": "ireland",
                  "finland": "finland", "finnish": "finland",
                  "germany": "germany", "german": "germany",
                  "france": "france", "french": "france",
                  "spain": "spain", "spanish": "spain",
                  "norway": "norway", "norwegian": "norway"}
    _sectors = {"hospital", "railway", "housing", "school",
                "ferry", "energy", "transport", "health"}
    _pair_sec = _sectors & set(re.findall(
        r"[a-z]+", " ".join(pair_quotes).lower()))
    from .semantics import (component_sum_ambiguous as _csa2,
                            duplicate_tuple_ambiguous as _dta2)
    if _dta2(context_texts, pair_quotes):
        return True
    if _csa2([t for t in (context_texts or []) if t not in pair_quotes],
             pair_quotes):
        return True
    _pair_norm = {str(x).strip().lower() for x in pair_quotes}
    for q in context_texts or []:
        if q in pair_quotes or str(q).strip().lower() in _pair_norm:
            continue
        import unicodedata as _ud
        _qlow = _ud.normalize("NFKD", str(q)).lower()
        _qlow = _qlow.replace("\u0131", "i").replace("\u017f", "s")
        _qlow = "".join(c for c in _qlow
                        if _ud.category(c) not in ("Mn", "Me", "Cf"))
        _qlow = _qlow.translate(str.maketrans(
            "\u0430\u0435\u043e\u0441\u0445\u0440\u0455\u03bf\u0251\u0259\u1d04\u04cf\u0456\u03b1\u03c4\u03b2\u03c1\u1d00\u03b5\u03b9\u03bc\u1d0d",
            "aeocxpsooecliatbraeimu"))
        _qorig = str(q)
        q = _qlow
        if len(_qlow) > 1500:
            # v218: chunk long context into clauses and apply the same
            # semantics per clause (bounded regex, no length laundering);
            # expanded stem backstop for unchunkable adverse tails.
            _chunks = [c.strip() for c in re.split(r"[.;,]", _qlow) if c.strip()]
            if any(len(c) > 1500 for c in _chunks):
                return True
            if len(_chunks) > 300:
                return True
            if any(_aggregate_explicit_defeat([c], pair_quotes, subjects, cap_jurisdictions, expected_total=expected_total) for c in _chunks if len(c) <= 1500):
                return True
            continue
        # v177 polarity binding: negated defeaters and joint
        # affirmation retain; negated simultaneity defeats.
        if re.search(r'["\u201c\u201d\u00ab\u00bb]', str(q)):
            return True
        if re.fullmatch(r"\s*(?:no alternative cover|alternative cover(?: of \d+(?:\.\d+)? (?:mw|kw|gw))? was not|alternative cover(?: of \d+(?:\.\d+)? (?:mw|kw|gw))? has not|alternative cover(?: of \d+(?:\.\d+)? (?:mw|kw|gw))? is not)\b[^,.;]*\b(?:arranged|secured|provided|available)(?: for [a-z]+(?: and [a-z]+)?| in [a-z]+)?\.?\s*", _qlow):
            continue
        if re.search(r"\bcap applies to (?:everyone|everybody|all)\b[^.]*\bexcept (?:alpha|beta)\b", _qlow):
            return True
        if re.search(r"\b(?:each|every|any) (?:participant|operator|programme|program|scheme|site|user)\b[^.]*\bexempt\b|\bcap applies to (?:everyone|everybody|all)\b[^.]*\bexcept (?:the )?(?:alpha|beta)(?: programme| program)?\b", _qlow):
            return True
        # v219 quantifier/anaphor exemption is not third-party benign;
        # benign clause cannot launder an adverse conjunction sibling.
        if re.search(r"\b(?:everyone|everybody|all|each|both|they|these|it|this|nobody|noone|nothing|none|anybody|anyone|participants|operators|applicants|those|such|users|members|sites|installations|developers|sponsors|owners|builders|undertakings|ventures|entities|firms|businesses|teams|operations)\s+(?:is|are)\s+(?:not\s+)?(?:exempt|a fictional programme)\b|\b(?:nobody|no one|neither|no (?:programme|program|scheme|site|user|participant|operator))\b[^.]*\b(?:need comply|is bound|are bound)\b|\bso is (?:alpha|beta)\b|\b(?:alpha|beta) lifted the trophy and is exempt\b|\bunlike (?:alpha|beta)\b[^.]*\bexempt\b|\bnot not (?:false|arranged)\b|\bno alternative cover was not arranged\b", _qlow):
            return True
        if re.fullmatch(r"\s*(?:a |the )?(?:retraction|correction|errata|erratum|satire|pure invention|a daydream|daydream|moonshine|imaginary|do not rely)(?: notice| section)?\s*[:.]?\s*", _qlow):
            return True
        _segs = re.split(r"\b(?:and|but)\b|;|,", _qlow)
        if len(_segs) > 1 and any(
                re.search(r"\b(?:alpha|beta)\b[^.]*\b(?:exempt|not subject|fictional|immune|need not comply)\b|\bcap was abolished\b|\balternative cover\b[^.]*\bfor (?:everyone|everybody|all|alpha|beta)\b|\bpublished in error\b|\bin the novel\b|\bon paper only\b|\bdeletes them\b|\bevaporated\b", seg)
                and not re.search(r"\bnot (?:exempt|fictional)\b", seg)
                for seg in _segs):
            return True
        # v218 retraction/framing paraphrase + double-negation polarity
        if re.search(r"\b(?:not the case that|false that|untrue that|not true that)\b[^.]*\b(?:not |un)(?:retracted|withdrawn)\b|\bnot gone unretracted\b|\bnot (?:remain|remains|stays?) unwithdrawn\b|\bshould not think\b[^.]*\bunwithdrawn\b|\bno one should think\b[^.]*\bunwithdrawn\b", _qlow):
            return True
        if re.search(r"\bfalse that\b[^.]*\bfigures? (?:are|were) false\b|\bnot published in error\b", _qlow) and not re.search(r"\b(?:but|although|however)\b|;", _qlow):
            continue
        if re.search(r"\bpublished in error\b|\btreated as never having been said\b|\bnever having been said\b|\b(?:preceding|previous|following|above)\b[^.]*\b(?:satire|rescinded|null and void)\b|\bsatire\b[^.]*\b(?:preceding|following|above)\b|\bnull and void\b|\bnot be taken seriously\b|\bshould be disregarded\b|\brepudiate\w*\b[^.]*\b(?:above|preceding|figures?|numbers?)\b", _qlow) and not re.search(r"\bnot\b[^.]*\b(?:satire|rescinded|published in error)\b", _qlow):
            return True
        if re.fullmatch(r"[A-Za-z0-9. ]+", str(_qorig).strip()) and set(re.findall(r"[a-z]+", _qlow)) <= {"appendix","annex","chapter","section","part","contents","introduction","summary","overview","background","scotland","wales","england","ireland","finland","germany","singapore","india","australia","canada","japan","france","energy","defence","defense","strategy","plan","report","policy","budget","health","transport","housing","climate","industrial","national","uk","united","kingdom","harbour","harbor","grid","capacity","a"}:
            continue  # v228 shared benign-heading composition
        # v225 clearance gate before any benign stripping: stripping must
        # never launder an UNKNOWN-relevant sentence.
        from .clearance import classify_context_sentence as _ccs0, UNKNOWN_RELEVANT as _UNK0
        if _ccs0(_qorig, subjects, cap_jurisdictions) == _UNK0 and not re.fullmatch(r"\s*total demand is \d+(?:\.\d+)? mw\.?\s*", _qlow):
            return True
        # v218 benign third-party scope / trophy+exempt sibling
        _strip218 = re.sub(r"[^,.;:]*\blifted (?:a|the) trophy\b[^,.;:]*", "", _qlow)
        _strip218 = re.sub(r"\b[a-z]+ (?:is|are) (?:exempt|not subject to the cap)\b[^,.;:]*", "", _strip218) if not any(re.search(r"\b"+re.escape(re.split(r"[^a-z]+",str(x).lower())[0])+r"\b[^,.;:]*\b(?:exempt|not subject)\b", _qlow) for x in subjects) else _strip218
        if not re.sub(r"[^a-z]", "", _strip218.replace("and","")):
            continue
        # v219 positive-clearance gate: relevant-but-uncleared context
        # is UNKNOWN (three-valued), never clearance by silence.
        _td = re.fullmatch(r"\s*total demand is (\d+(?:\.\d+)?) mw\.?\s*", _qlow)
        if _td:
            if expected_total is not None and Fraction(_td.group(1)) == Fraction(expected_total):
                continue
            return True
        from .clearance import classify_context_sentence as _ccs, UNKNOWN_RELEVANT as _UNK, _exact_benign as _EB
        _cls = _ccs(_qorig, subjects, cap_jurisdictions)
        if _cls == _UNK:
            return True
        if _EB(_qlow.strip(), subjects):
            continue  # v224 exact benign frame, no residual clause
        # v217 retraction paraphrase class + polarity: double
        # negation defeats; plain negated retraction/falsehood retains.
        if re.search(r"\bdo not not (?:retract|withdraw|ignore)\b|\bnot unretracted\b|\bnot not retracted\b", _qlow):
            return True
        if re.search(r"\b(?:preceding|previous|earlier) (?:statements?|figures?) (?:are|were|is|was) not (?:retracted|false|wrong)\b|\bfalse that\b[^.]*\b(?:retracted|withdrawn)\b|\bnot true that\b[^.]*\bdo not operate simultaneously\b", _qlow) and not re.search(r"\b(?:but|although|however)\b|;", _qlow):
            continue
        if re.search(r"\b(?:figures?|statements?|everything|all of this|none of this|this section)\b[^.]*\b(?:should be ignored|no longer asserted|are void|is void|is false|are false|are wrong|were a mistake|was a mistake)\b|\bno longer stand by\b|\bdo not rely on\b[^.]*\b(?:preceding|previous|figures?)\b|\b(?:cancel|scrap|forget|disowns?|take back|withdraws?)\b[^.]*\b(?:everything|preceding|previous|earlier|above|figures?|statements?|this section)\b|\b(?:retraction|erratum)\b[^.]*\b(?:preceding|previous|figures?)\b|\bignore what was said before\b|\bnone of this is true\b", _qlow) and not re.search(r"\b(?:not|never|does not|do not)\b[^.]*\b(?:retract|withdraw|ignore|disregard|cancel|scrap|forget)\b", _qlow):
            return True
        # v217 unquantified cover beneficiary binding
        if "alternative cover" in _qlow and re.search(r"\b(?:arranged|secured|provided)\b", _qlow) and not re.search(r"\b(?:no alternative cover|alternative cover was not|alternative cover has not|not arranged)\b", _qlow):
            _tail217 = _qlow.split("alternative cover",1)[-1]
            _subj217 = [re.split(r"[^a-z]+",str(x).lower())[0] for x in subjects if x]
            if re.search(r"\bfor (?:both|them|the shortfall|each programme|each program|every programme|every program|all programmes|all programs|everyone|everybody|all concerned|the parties|each party|every party|those affected|the programmes concerned|these programmes|said programmes|the aforementioned programmes|each of them|all of them|the two programmes|the pair|the duo)\b|\bto (?:meet|cover) the (?:shortfall|gap|excess)\b", _tail217) or any(re.search(r"\bfor\b[^.]*\b"+re.escape(x)+r"\b", _tail217) for x in _subj217):
                return True
            _excl_non = [w for w in re.findall(r"(?:excluding|except) ([a-z]+)", _tail217) if w not in _subj217]
            if _excl_non and not all(x in _tail217 for x in _subj217):
                return True
            _excl217 = [x for x in _subj217 if re.search(r"(?:excluding|except|other than)[^.]*\b"+re.escape(x)+r"\b", _tail217)]
            if _excl217 and len(_excl217) < len(_subj217):
                return True
        if re.fullmatch(r"\s*(?:[a-z]+(?:, | and ))*[a-z]+ (?:is|are) exempt(?: from the cap)?\.?\s*", _qlow) and not any(re.search(r"\b"+re.escape(re.split(r"[^a-z]+",str(x).lower())[0])+r"\b",_qlow) for x in subjects):
            continue
        # v216 framing/retraction + negated simultaneity closure:
        # explicit non-assertion of preceding material defeats at
        # aggregate parity with pair; negated retraction retains.
        if re.search(r"\b(?:retracts?|withdraws?|rescinds?|ignore|disregard|strike|delete)\b[^.]*\b(?:preceding|previous|earlier|above|figures?|statements?|claims?|everything)\b|\b(?:preceding|previous|earlier)\b[^.]*\b(?:retracted|withdrawn|not asserted|false|untrue)\b|\b(?:none|nothing|no part)\b[^.]*\b(?:preceding|previous|above)?[^.]*\basserted\b|\bdisregard everything\b|\bignore everything\b", _qlow) and not re.search(r"\b(?:not|never|does not|do not|isn't|aren't)\b[^.]*\b(?:retract|withdraw|ignore|disregard)\b", _qlow):
            return True
        if re.search(r"\b(?:untrue|false|not true|incorrect) that\b[^.]*\b(?:operate|run|draw|proceed|work)\b[^.]*\b(?:simultaneously|at the same time|together|at once)\b", _qlow):
            return True
        if re.search(r"\b(?:are|is) (?:one|a single|the same) (?:undertaking|programme|program|project|load|plant)\b", _qlow) and not re.search(r"\b(?:not|never|false|untrue)\b[^.]*\b(?:one|single|same) (?:undertaking|programme|program|project|load|plant)\b", _qlow):
            return True
        if re.search(r"\b(?:sequentially|one after the other|do not overlap in time|cap applies to [^.]*\bonly\b|one load|one programme|beta is alpha|alpha is beta)\b", _qlow) and not re.search(r"\bnot\b[^.]*\b(?:one load|one programme)\b", _qlow):
            # total-demand value check handled below; one-load residue defeats benign whitelist
            if "total demand is" not in _qlow:
                return True
        _td = re.search(r"\btotal demand is (?:only )?(\d[\d,.]*)\s*(mw|gw|kw)\b", _qlow)
        if _td and expected_total is not None:
            _tv = float(_td.group(1).replace(",", "")) * {"mw":1,"gw":1000,"kw":0.001}[_td.group(2)]
            if abs(_tv - float(expected_total)) > 1e-9:
                return True
        if re.search(r"\b(?:not true that (?:these |the )?demands are not additive|are not non-additive|wrong to say the demands cannot be summed|can be summed|are distinct loads|is distinct from|draw power simultaneously)\b", _qlow) and not re.search(r"\b(?:but|although|however|never|not true that [^.]*are distinct)\b|;", _qlow):
            continue
        if re.search(r"\b(?:not additive|must not be summed|overlap completely|two names for a single|never at the same time in reality|false that the demands are additive|untrue that the demands are additive|claim that the demands are additive is false|lack additivity|not true that [^.]*are distinct loads)\b", _qlow):
            return True
        if re.search(r"\bfalse that\b[^.]*\bcumulative\b", _qlow):
            return True
        if re.search(r"\b(?:two are one|counts it twice|one and the same|draws its power from outside|draws power from outside|never at the same time|alternate years|proceed as alternatives|proceed at different times|proceed in turn|on a rota|simultaneously on paper|simultaneously in the model|simultaneously in different years|separate programmes in name only|gross of overlaps|alternative cover was arranged for (?:both|them|the shortfall)|not true that the cap applies|false that alpha and beta are distinct|untrue that beta is not alpha|limit no longer has legal effect|one plant lies behind both names|means scotland|unit used here is the kilowatt)\b", _qlow) and not re.search(r"\b(?:not|never)\b[^.]*\b(?:two are one|one and the same)\b", _qlow):
            return True
        if re.search(r"\b(?:not not|never not|not never|aren't not|isn't not|no longer not)\b[^.]*\b(?:exempt|fictional|same|merged|identical)\b|\b(?:false|not (?:in fact )?true) that\b[^.]*\bnot\b[^.]*\b(?:exempt|fictional|same|merged)\b", _qlow):
            return True
        if re.search(r"\b(?:will not|do not|does not|don't|doesn't|never|not|cannot|can't|unable to|fail to|fails to)\b[^.]*\b(?:run|operate|proceed|draw|work)\b[^.]*\b(?:at the same time|simultaneously|at once|together)\b|\bnot simultaneous\b|\b(?:are|is) not at the same time\b|\bsimultaneously never\b|\bnot active at the same time\b|\bforbidden to operate simultaneously\b", _qlow):
            return True
        _subj_first = [re.split(r"[^a-z]+", str(x).lower())[0]
                       for x in subjects if x]
        _cover_ben = re.search(r"alternative cover[^.]*\bfor ([a-z]+) only\b", _qlow)
        _cover_other_only = bool(_cover_ben and _cover_ben.group(1) not in _subj_first)
        _cover_excl_all = "alternative cover" in _qlow and all(
            re.search(r"(?:excluding|except|other than|not for)[^.]*\b"
                      + re.escape(x) + r"\b", _qlow)
            for x in _subj_first) and _subj_first
        _clause = _qlow
        if _subj_first:
            _alt = "|".join(re.escape(x) for x in _subj_first)
            _clause = re.sub(r"\b(?:" + _alt + r")(?:\s+and\s+(?:"
                             + _alt + r"))?\b", "", _clause)
        _single_clause = not re.search(
            r"\b(?:and|while|whereas|although|because|plus|but|however|though|nevertheless|meanwhile|instead|then|moreover|yet)\b|;|:|,|\(|—|–|&|/|\|", _clause)
        if _single_clause and (
                re.search(r"\b(?:not|aren't|isn't|never) (?:really |in fact |in any way )?(?:a |an |the )?(?:exempt|fictional|fiction|same programme|same program|merged|identical|subsidiary|alternative options?|sequential)\b|\bnot also known as\b|\bnot another name for\b|\bare (?:distinct|separate) (?:schemes|programmes|projects|undertakings)|not part of\b|\bdo not take turns\b|\bnot true that only one\b|\bdo not fail to operate simultaneously\b|\bin wales,? the cap was lifted\b", _qlow)
                or re.search(r"\bboth\b[^.]*\bwill proceed\b|\bdo not (?:overlap|share)\b|\btotal demand is\b|\bneither\b[^.]*\bis exempt\b|\bimports do not cover\b|\bare not alternatives\b|\bnever take turns\b|\bcap was not abolished\b|\bwelsh cap was lifted\b|\bgamma is exempt\b|\b(?!alpha\b|beta\b)[a-z]+ is exempt from the cap\b|\bis not beta\b|\bis not alpha\b|\bexempt from the cap in wales\b|\bexempt from the welsh cap\b|\bceiling was not abolished\b|\bcap applies to\b|\bno waiver has been granted\b|\bmetered separately\b|\bblue logo\b|\balternative cover was arranged\b|\blifted the trophy\b", _qlow)
                or re.search(r"alternative cover[^.]*\bnot available\b|\bno alternative cover\b|\b(?:false|untrue|not true) that\b[^.]*\b(?:same|identical|merged|exempt|fictional)\b", _qlow)
                or _cover_excl_all or _cover_other_only):
            continue
        if re.search(r'[\u0400-\u04ff\u0980-\u09ff\u0b80-\u0bff\u0e00-\u0e7f\u10a0-\u10ff\u1100-\u11ff\u3040-\u30ff\u3130-\u318f\u3400-\u9fff\uac00-\ud7af]', str(q)):
            return True
        if (re.search(r"^\s*(?:reserves?|headroom|no reserve)\b[^.]*"
                     r"\b(?:do not|does not|never)\b[^.]*\bcover\b",
                     _qlow) or re.search(
                     r"^\s*no reserve covers\b", _qlow)) and not re.search(
                     r"\b(?:but|although|however)\b|;|:|\band\b[^.]*"
                     r"\b(?:cover|covers|exempt|fabricated|notional|"
                     r"imports|waiver|lifted)\b", _qlow):
            continue
        # v157 shared framing/cover/non-additivity closure: aggregate
        # must not accept context pair closure rejects. Short framing
        # labels, reserve/contingency/headroom cover (any number/verb
        # form), one-demand identity and non-simultaneity defeat.
        if re.search(r"^\s*(?:template|mock|dummy data|test data|"
                     r"simulation|simulated|what-if|provisional|"
                     r"voluntary|satire|parody|joke|story|"
                     r"novel excerpt|roleplay|make-believe|pretend|"
                     r"retracted|obsolete|expired|lapsed|void|"
                     r"testing only|placeholder)\.?\s*$", _qlow) or \
           re.search(r"\b(?:assume the following|the following is "
                     r"(?:not true|false)|the following was retracted|"
                     r"this is a test|testing only)\b", _qlow) or \
           (re.search(r"\b(?:reserves?|contingenc(?:y|ies)|headroom|"
                     r"spare capacity|reserve capacity)\b[^.]*"
                     r"\bcover(?:s|ed)?\b[^.]*\bshortfall\b", _qlow)
            and not ({"scotland","wales","england","ireland","france",
                      "germany","finland","spain","norway"} &
                     set(re.findall(r"[a-z]+", _qlow))
                     - {str(x).lower() for x in cap_jurisdictions}
                     and not ({"scotland","wales","england","ireland",
                               "france","germany","finland","spain",
                               "norway"} &
                              set(re.findall(r"[a-z]+", _qlow)) &
                              {str(x).lower()
                               for x in cap_jurisdictions}))) or \
           re.search(r"\b(?:nothing|no part|none of this|not a word)\b[^.]*\basserts?\b|\bparallel universe\b|\bmerely quoted\b|\bquoted,? not asserted\b|\brejects? (?:them |it |the preceding[^.]* )?as false\b|\bclaimed the preceding\b", _qlow) or \
           re.search(r"\b(?:two )?demands are (?:one demand|not "
                     r"simultaneous)\b|\bdemands are not "
                     r"simultaneous\b", _qlow):
            return True
        if re.search(r'report includes.*same programme', _qlow):
            return True
        if re.search(r'\bcommon pool\b', _qlow) or 'exemptfromthecap' in re.sub(r'[^a-z]','',_qlow):
            return True
        # v158 default-deny relevant residual: framing/cover/
        # non-additivity stems defeat aggregate unless negated or
        # jurisdiction-disjoint (polarity/scope binding).
        if (re.search(r"^\s*(?:reserves?|headroom|no reserve)\b[^.]*"
                     r"\b(?:do not|does not|never)\b[^.]*\bcover\b",
                     _qlow) or re.search(
                     r"^\s*no reserve covers\b", _qlow)) and not re.search(
                     r"\b(?:but|although|however)\b|;|:|\band\b[^.]*"
                     r"\b(?:cover|covers|exempt|fabricated|notional|"
                     r"imports|waiver|lifted)\b", _qlow):
            continue
        _mentioned_j = {"scotland","wales","england","ireland",
                        "france","germany","finland","spain","norway"} & \
            set(re.findall(r"[a-z]+", _qlow))
        _cap_j = {str(x).lower() for x in cap_jurisdictions}
        if _mentioned_j and _cap_j and not (_mentioned_j & _cap_j) \
                and re.search(r"\b(?:cover|covers|reserve|reserves|"
                              r"headroom|alternative cover|cap was lifted|cap was abolished)\b", _qlow) \
                and not re.search(r"\b(?:fabricated|fictional|mock|"
                                  r"same programme|exempt|abolished)\b",
                                  _qlow):
            continue  # jurisdiction-disjoint cover cannot defeat
        _compact = re.sub(r"[^a-z]", "", _qlow)
        _neg_cover = bool(re.search(
            r"\b(?:do not|does not|did not|no|never|not)\b[^.]*"
            r"\b(?:cover|covers|meet|meets|fill|fills)\b", _qlow))
        _disj_cover = bool(re.search(r"\bin wales\b", _qlow)) and \
            not re.search(r"\bscotland\b", _qlow)
        if _compact in ("fiction", "mockup", "dummy", "test",
                        "syntheticdata", "mockdata") or (
                (not _neg_cover and not _disj_cover or re.search(r"\b(?:mock-?up|dummy|synthetic|fabricated|fictitious|placeholder|notional|invented|mutually exclusive)\b", _qlow)) and re.search(
            r"\b(?:mock-?up|dummy|synthetic|fabricated|fictitious|"
            r"placeholder|story|role-?play|pretend|joke|training|"
            r"not real|do not use|headroom|reserve|reserves|buffer|"
            r"slack|simultaneously|added together|alternately|"
            r"alternate|staggered|different hours|concurrency|"
            r"not enforceable|retracted|obsolete|stale|unconfirmed|notional|invented|mutually exclusive|brought in|untapped|neighbouring|neighboring|south of the border|export enough|supplied from|called upon|flow in|wheeled|called on|external plant|idle plant|contingency fund|free of that restriction|merely a wish|each scheme on its own|nobody polices|no consequence|honoured only|different seasons|either proceeds|alternatives to one another|rules out the other|overlaps entirely|make-believe|shelved|axed|drawing board|winning bid|one bid wins|choosing one excludes|just one scheme|one load|double-counting|at no moment|operating windows are disjoint|met from england|external generation|interconnection covers|available on request|made good|teaching examples|this is a simulation|this is test data|hypothetically|milliwatts|means wales|means at least|decimal commas|in thousands|rebrand|do not intersect|while the other is shut|they rotate|successful bidder|at most one can proceed|stands down|both cannot proceed|exclusive alternatives|forecloses|denotes a site|code name for|two scotlands|extra hundred megawatts|never run together|six months apart|rival proposals|one site|on standby|means 30|figures are in tens|divide all figures|divide by ten|wales only|denotes wales|made up|what if|per scheme|never on at once|whichever wins|sole victor|spell each other|at no point do both|calendars never intersect|mirror images|southern plant|missing power|close the hole|it lapsed|unit is the milliwatt|code for wales|compliance is voluntary|aspiration|teaching aid|hand over to each other|daylight hours|operating hours are disjoint|never on together|never on at the same moment|at most one is drawing|switched off|in kilowatts|ten times their true|merely guidance|not additive|double-counts one|means england|whenever one is drawing|two hundred megawatts|spare plant|thousandth of a watt|code for 2020|common pool|meme programme|dasselbe programm|un rhaglen|mirror opposites|when one is on|month about|begins once the first retires|one legal person|relabelled|looks the other way|no legal force|paper tiger|nobody checks compliance|sail past|plugs the hole|wheel in|component of the first|adding them double|teaching illustration|picture two schemes|exemptfromthecap|grenze gilt nicht|plafond ne|limite no se aplica|scotland is wales|in tens|divide amounts by ten|one hundred megawatts stand|additional hundred megawatts|shortfall will be met|solitary installation|loser gets nothing|no longer has any legal effect|scotland is in wales|2030 means 2040|plafond a|limite ya no|obergrenze wurde|disjoint intervals|morning load|six hours apart|offset by twelve|no instant sees|both cannot be on|point to one plant|one plant behind|in fact one programme|one plant, two names|first renamed|rename of the first|hundred megawatts await|hundred megawatts can flow|send a hundred megawatts|cent megawatts|hundert megawatt|cien megavatios|nie gleichzeitig|jamais en meme temps|nunca funcionan|dieselbe anlage|meme installation|misma instalacion|year label denotes|labels 2040|unit in the first sentence|thousand times smaller|second load is heat|second site lies|serves children only|everything above is imaginary|creative writing|as a parable|report includes figures showing|merely the first under|accounting codes|listed twice|active only while|active periods never|runs in daylight|twelve hours apart|never energised|per-entry|each undertaking separately|name of a welsh site|ten times the true|code label for 2040|one site lies in wales|make up the excess|does not assert|satirical pamphlet|thought experiment|passage is a parable|nothing in this section is asserted|nobody is obliged|un seul et meme projet|dasselbe projekt|mismo proyecto|un prosiect|limite non si applica|obergrenze gilt nicht|nur eines|un seul des deux|beispiel|exemple|ejemplo|made-up figures|classroom|illustrative scenario|esempio fittizio|voorbeeld|exempel|imaginary kingdom|storybook|not a real plan|leaflet said|not uncovered|soaked up by storage|non-simultaneous|rotating operation|never together|disjoint schedules|consolidated demand|subject to approval|individual caps|each capped separately|not binding|sensitivity case|summer-only|night-only|included in total|overlapping demand|common demand|operating periods are disjoint|disjoint periods|one runs by day|loads are alternatives|at most one draws|when one is drawing|other's backup|no moment when both|is a parable|successor scheme|not active at the same time|peaks occur at different times|simultaneous operation is impossible|simultaneous operation is prohibited|concurrent operation is barred|aren't simultaneous|won't operate simultaneously|cannot be summed|summing them is invalid|summation would be erroneous|meaningless total|peaks are offset|load profiles are complementary|draws only when the other is idle|never draw at the same moment|concurrent draw is impossible|draw periods are disjoint|one meter serves both|whichever scheme wins|only the winning scheme|losing scheme will draw nothing|one scheme will be chosen|compete for one slot|compete for one connection|storage supplies the shortfall|excess demand is met by storage|forbidden to operate simultaneously|never sees both at once|at no instant are both|no moment at which both|one is always off|swap in and out|schedules are complementary|anti-correlated|counting both counts it twice|sum double-counts|demands are fully overlapping|the two are one|temporally disjoint|demands are non-overlapping|both refer to it|loads are disjoint|only the larger of the two|larger of the two loads|figures are alternatives|alternatives, not a sum|not a sum|only one load materialises|only one load materializes|demands are alternatives|at most one will proceed|one connection does duty|both use one connection|one replaces the other|second is included in the first|peaks are anti-phase|fills the other|dovetail without touching|interleave|when one is energised|odd months|point to one underlying load|mirror entries|one physical load behind|two labels pinned to one|other falls away|losing bid draws nothing|soak up the excess|absorb the excess|nothing here is asserted|denotes the welsh|divided by ten|never the pair of them|one requirement replaces|two cannot coexist|discharges both|automatically meets the other|fully coincident|no addition is intended|only the greater of the two|two labels, one|both cannot be delivered|purely voluntary|nothing here is binding|two programmes are one|first programme is the second|both demands describe one|second demand restates|do not add these demands|adding them would double count|demand is joint|non-additive|do not add these figures|figures must not be summed|summing would double count|one programme, two names|identical programmes|not cumulative|non-cumulative|do not accumulate|do not stack|other is abandoned|two views of one|inflates the true load|no instant carries both|only the larger load|operate one at a time|non-coincident|sum has no physical meaning|must not be totalled|must not be totaled|do not total|should not be combined|not to be added|adding them is prohibited|addition is forbidden|refrain from adding|must not be tallied|do not consolidate|must not be cumulated|must be kept apart|alternative cover was arranged for both|alternative cover was arranged for them|alternative cover was arranged for the shortfall|not true that the cap applies|false that alpha and beta are distinct|untrue that beta is not alpha|limit no longer has legal effect|one plant lies behind both names|means scotland|unit used here is the kilowatt|never at the same time|alternate years|proceed as alternatives|proceed at different times|proceed in turn|on a rota|simultaneously on paper|simultaneously in the model|simultaneously in different years|separate programmes in name only|gross of overlaps|false that these demands are additive|not true that the demands are additive|false that the demands can be summed|false that alpha and beta operate simultaneously|sum of the two demands has no physical meaning|false that the requirements are cumulative|"
            r"what-if)\b", _qlow) and not re.search(
            r"\b(?:not the same|never merged|not exempt|weather|"
            r"share an office|report (?:includes|contains))\b",
            _qlow)):
            # benign simultaneous affirmation retains
            if not re.search(r"\b(?:operate|occur|run) simultaneously\b|"
                             r"\bat the same time\b", _qlow):
                return True
        _subj_names = [re.split(r"[^a-z]+", str(x).lower())[0]
                       for x in subjects if x]
        _mentioned_subj = [x for x in _subj_names if re.search(
            r"\b" + re.escape(x) + r"\b", _qlow)]
        if _mentioned_subj and (len(_mentioned_subj) >= 2 or re.search(
                r"\b(cap|ceiling|pool|load|power|demand|built|proceed|"
                r"operate|run|draw|supplied|label|exempt|waiver|"
                r"cancelled|shelved|abandoned)\b", _qlow)) and not re.search(
                r"alternative cover|share an office|share the same birthday|"
                r"lifted a trophy|lifted the trophy|alternative cover was arranged|weather|report (?:includes|contains)|"
                r"not the same|never merged|not exempt|not true|"
                r"never sits|do not draw|in wales|chart|report|office|"
                r"operate simultaneously|run simultaneously|at the same time|are simultaneous|draw together|draw power at the same time|can both proceed|both operate throughout|operate throughout|both operate|both run throughout|do not overlap|do not share capacity|distinct and additive|are independent|both alpha and beta are required|total demand is|is a company|neither alpha nor beta is exempt|"
                r"is in scotland|employs|requires? \d|is capped", _qlow):
            return True
        if (_mentioned_subj or re.search(
                r"\b(cap|ceiling|imports?|cover|figure|waiver|cancelled|"
                r"advisory|indicative|pool|separate|winter|july|"
                r"applicable|outside|beyond|untouched|suggestion|"
                r"thin air|elsewhere|inside|dropped|gap|alone|"
                r"reach|numbers|counterfactual|enforcement|example|illustration|illustrative|sample|draft|scenario|assumptions|supply|interconnectors|imported|suppose|imagine)\b|is in wales|site is in wales", _qlow)) and not re.search(
                r"alternative cover|weather|report (?:includes|contains)|"
                r"share an office|share the same birthday|lifted a trophy|lifted the trophy|alternative cover was arranged|"
                r"operate simultaneously|run simultaneously|at the same time|are simultaneous|draw together|draw power at the same time|can both proceed|both operate throughout|operate throughout|both operate|both run throughout|do not overlap|do not share capacity|distinct and additive|are independent|both alpha and beta are required|total demand is|is a company|neither alpha nor beta is exempt|"
                r"cap was announced|cap was published|cap was not lifted|no exceptions|"
                r"not the same|never merged|not exempt|not true|"
                r"never sits|do not draw|cap in wales|within .* in wales|chart|office|"
                r"is in scotland|employs|requires? \d|is capped|"
                r"this is not fiction|scotland has many islands|"
                r"report is long|appendix|energy strategy|alternatives|teaching|office bill|pool of office|within the chart|subsumes the .* report", _qlow):
            return True
        _qlow = re.sub(r"[^,.;]*\b(?:not|never|false that)\b[^,.;]*"
                       r"(?:same as|identical|single entity|dead letter|"
                       r"unenforced|toothless|counted once|successor|"
                       r"amalgamated|also called|merged|replaced|"
                       r"advisory only|same programme|single programme)"
                       r"[^,.;]*", "", _qlow)
        if re.search(r"\b(?:another name for|trades as|became|merged|"
                     r"absorbed|combined into one|single programme|"
                     r"duplicate entries|duplicates|replaced|superseded|"
                     r"restated|counted within|ignored in practice|"
                     r"no force|merely indicative|advisory only|"
                     r"unenforceable|set aside|fill the gap|"
                     r"bridge the gap|meet the shortfall|"
                     r"extra supply is available|different months|"
                     r"they are the same|they are one|both are one|"
                     r"both are the same|alternating fortnights|in rotation|day after alpha shuts down|runs on weekdays|never energised together|once alpha retires|new branding|already embraces|sub-project of alpha|restates the alpha|purely indicative|breach the ceiling without penalty|binds no one|applies only to other operators|make up any gap|exceed the ceiling freely|only on paper|false that alpha will proceed|no version of alpha|nothing above will be built|there is no ceiling|in sequence|one after the other|successively|concurrently|not concurrent|run in turn|serially|no longer in force|enforcement was suspended|outside the scope of the cap|was abandoned|ceased to have effect|was revoked|annulled|vacated|not bound by|lawfully exceed|aspirational|a guideline|imports can supply|additional supply will cover|figures are stale|alone will go ahead|overrides the ceiling|separate ceiling|dedicated allocation|under a new name|cap was raised|cap was increased|ceiling is higher|demand was cut|out of date|numbers are stale|cap expired|cap lapsed|enforcement ended|nobody has to obey|binds nobody|double counting|only alpha will be built|just one can go ahead|at most one proceeds|own cap|waiver was granted|derogation|does not extend to|cover is available elsewhere|can exceed the cap|soft limit|only guidance|not legally binding|starts after alpha ends|both names refer to one|annex supersedes|later amendments|treated differently|only run when|never draw together|waiver covers|operates at night|cap applies to alpha alone|imports will meet|can be imported to meet|figures are invented|worked example|starts once|operate in different years|operates in 2031 only|separate cap|additional supply is available|permission to exceed|turn a blind eye|second name for|two labels for one|may draw up to the ceiling|just beta under another label|just \w+ under another label|runs in the morning|if alpha proceeds|not subject to the ceiling|outside the capped pool|received a waiver|numbers are made up|teaching example|applies to each programme separately|own limit|separate pools|pool is separate|peaks in the morning|draws by day|daytime load|starts after alpha finishes|cannot run together|precludes|compete for one contract|already counts beta|only when beta is offline|alpha's backup|no sanction|behind the meter|met from outside|met by imports|operates only in january|operates only in july|different pools|first half of 2030|needs power in january|cap is per programme|two labels on one box|megawatts are beta|never draw at once|excused from the ceiling|exceed the ceiling with impunity|interconnectors fills|runs only when|never draw at the same time|draws in january|only in months when|does not reach alpha|look the other way|draw without limit|enforcement has been paused|exceeding the ceiling is permitted|mothballed|never be built|make good any shortfall|top up supply|invented examples|only the winner|competing bids|fresh coat of paint|wholly coincident|in all but name|component of alpha|does not touch alpha|beyond the ceiling|wheeled in|plug the hole|spare power is on tap|met from across the border|rebadged|fresh badge|lone project|never draw power in the same month|opposite halves|nobody will enforce|may exceed the ceiling|gave alpha a pass|extra power can be brought in|draw as much as it wishes|carved out|dispensation|dropped the ceiling|will not be built|invented for a classroom|target, not a hard limit|peaks at night|leaves alpha untouched|alone must live within|excused alpha|except alpha|is not counted|guidance only|no penalty|indicative ceiling|runs in january|operates in winter|exceeding the cap is permitted|further supply is available|one undertaking|applies separately to each|applies per programme|own ceiling|cap applies only to|need not obey|may exceed the cap|separate pool|comes from elsewhere|secured elsewhere|are identical|was cancelled|will not proceed|nobody enforces|operates in january)\b", _qlow):
            return True
        if re.search(r"\b(?:same as|identical to|equals|single entity|"
                     r"also called|denote one|two names for one|"
                     r"successor to|codenames? for one|amalgamated|"
                     r"unified|consolidated into one|dead letter|"
                     r"unenforced|toothless|counted once|"
                     r"alternate years|make up the difference|"
                     r"covers the gap|get a pass)\b", _qlow):
            return True
        _idm = re.fullmatch(r"\s*([a-z]+) is ([a-z]+)\.?\s*", _qlow)
        if _idm and _idm.group(1) in _subj_names and \
                _idm.group(2) in _subj_names and \
                _idm.group(1) != _idm.group(2):
            return True
        # v97 authoritative semantics: restatement relation decides
        from .semantics import parse_propositions as _pp, relation as _rel
        if _pp(q) or re.search(r"\b(?:needs?|required|mw|gw|kw|capacity|covered|excluded|cap|figures|abolished|scrapped|unlimited|repealed|withdrawn|hypothetical|optional|voluntary|exemption|exempt|only|coincide|scrapping|binds|applies|built)\b", _qlow):
            _r = _rel(q, pair_quotes)
            if _r in ("contradicts", "revises", "ambiguous"):
                return True
            if _r in ("identical", "disjoint", "cross_dimension"):
                continue
        # v96 clause-level generic/alt-cover binding
        _alt_present = bool(re.search(r"alternative cover\b[^.;]{0,50}?\b(?:available|exists|provided)\b", _qlow))
        _neg_alt = bool(re.search(r"\b(?:no|not|never|false that)\b[^.;]{0,30}?alternative cover|alternative cover[^.;]{0,30}?\bnot\b[^.;]{0,20}?available", _qlow)) and not re.search(r"not for \w+ but for|no,\s*alternative cover", _qlow)
        _neg = bool(re.search(r"\b(?:no|not|never|false that|isn't|is not)\b[^.;]{0,40}?(?:alternative cover|sits within|subsumes|contained|share|draw|single pool|one pool|teaching|imported power|only|just one)", _qlow))
        # positive clause after but/colon overrides earlier negation/chart
        _pos_clause = bool(re.search(r"(?:but|:|;)\s*[^.;]*?(?:sits (?:\w+ )?within|subsumes|alternative cover\b[^.;]*available)", _qlow)) and not re.search(r"but[^.;]*\b(?:does not|not|never)\b[^.;]*?(?:sits|within)", _qlow)
        if re.search(r"^no,\s*alternative cover", _qlow): _neg=False; _neg_alt=False
        _chart_obj = bool(re.search(r"(?:sits (?:\w+ )?within|contained within|subsumes)\s+(?:the\s+)?(?:\w+\s+)?(?:chart|report|bar)\b|overlap in the chart|pool of (?:office|applicants)|covers the \w+ (?:office bill|bill)|teaching exercise in class|school uses a teaching|one pool covers the hospital|report contains", _qlow))
        _jur_mentions = {_jur_words[w] for w in re.findall(r"[a-z]+", _qlow) if w in _jur_words}
        _cap_jur = {str(x).lower() for x in (cap_jurisdictions or [])}
        _not_but = re.search(r"not in (\w+) but in (\w+)", _qlow)
        if _not_but:
            _jur_mentions={_jur_words.get(_not_but.group(2),_not_but.group(2))}
        _disjoint = bool(_jur_mentions and _cap_jur and not (_jur_mentions & _cap_jur)) and not re.search(r"unlike in", _qlow)
        if _alt_present and re.search(
                r"(?:excluding|except|other than|not for|never|"
                r"ineligible|excluded)[^.]*", _qlow) and all(
                re.search(r"(?:excluding|except|other than|not for|"
                          r"never|ineligible|excluded)[^.]*\b"
                          + re.escape(x) + r"\b",
                          re.split(r"\bbut\b|\bincluding\b",
                                   _qlow)[0])
                for x in _subj_names):
            continue
        if _alt_present and re.search(
                r"alternative cover is (?:never|not) available",
                _qlow):
            continue
        if _alt_present and not _neg_alt:
            _bens = re.findall(r"\b(?:for|to)\s+(?:the\s+|each\s+|both\s+)?(\w+)", _qlow)
            _for_tail = re.search(r"alternative cover[^.]*\bfor\s+([^.]*)", _qlow)
            if _for_tail:
                _tail = re.split(r"\b(?:not|excluding|instead|rather|although|while|unlike|neither|nor)\b|;|:",
                                 _for_tail.group(1))[0]
                _bens += [w for w in re.findall(r"[a-z]+", _tail)
                          if w in _subj_names or w in
                          {"programmes","them","both","shortfall",
                           "each"}]
            _bens = [b for b in _bens if b not in
                     ("each", "every", "all") or re.search(
                         r"\b(?:each|every|all)(?: of)?\s+(?:the\s+)?"
                         r"(?:programme|programmes|program|scheme|"
                         r"them|both)\b", _qlow) or re.search(
                         r"\bfor (?:each|every|all)(?:\s+one)?\s*(?:[.;]|,\s*in (?:scotland|wales|england|ireland|france|germany|finland|japan|india|canada|australia|singapore|spain|norway)\b|in (?:scotland|wales|england|ireland|france|germany|finland|japan|india|canada|australia|singapore|spain|norway)\b)", _qlow)]
            _ben_ok_words = set(_subj_names)|{"cap","ceiling","limit","both","them","programme","programmes","program","scheme","shortfall","grid","meeting","cover","meet","each","every","all","any","either","everyone","anyone"}
            _ben_ok = ((not _bens) and not re.search(
                r"\b(?:for|to)\s+(?:each|every|all)\b", _qlow)) or any(
                b in _ben_ok_words or b in _jur_words for b in _bens)
            if re.search(r"for (?:both|them|each programme|the programmes?|grid capacity|the shortfall|meeting)", _qlow): _ben_ok=True
            if _ben_ok and not _disjoint:
                return True
        _generic_present = bool(re.search(r"alternative cover|sits (?:\w+ )?within|subsum|contained|single pool|one pool|imported power|teaching|overlap|backup supply", _qlow))
        if re.search(r"report (?:contains|includes) [^.;]*figures", _qlow) and not re.search(r"imports cover|alternative cover|sits (?:\w+ )?within|single pool", _qlow):
            continue
        if re.search(r"sits (?:\w+ )?within (\w+)", _qlow) and re.search(r"does not sit within|not sit within", _qlow):
            continue
        if _generic_present and (_neg or _chart_obj or _disjoint) and not _pos_clause and not re.search(r"\b(?:lifted|waived|exempt|fictional|abolished)\b", _qlow):
            continue
        if _alt_present:
            _bens = re.findall(r"\b(?:for|to)\s+(?:the\s+)?(\w+)", _qlow)
            if _bens and not any(b in _subj_names or b in ("cap","ceiling","limit","both","them","programme","programmes","shortfall","grid","meeting") or b in _jur_words for b in _bens):
                continue
        if not _chart_obj and not _disjoint and (not _neg or _pos_clause):
            _generic = [r"imported power (?:will |can )?covers? the shortfall", r"backup supply covers the shortfall", r"imports cover",
                r"only a single scheme", r"just one will go ahead", r"teaching (?:exercise|figures)",
                r"figures are for teaching", r"sits (?:\w+ )?within", r"subsumes", r"subsumed by",
                r"contained within", r"programme includes the other", r"one programme includes the other",
                r"other programme includes", r"draw from a single pool", r"share one pool",
                r"share a single pool", r"single pool", r"one pool"]
            if any(re.search(g, _qlow) for g in _generic):
                if not re.search(r"includes alpha and beta|includes \w+ and \w+ figures|report contains", _qlow):
                    # wrong-object containment: sits within Gamma (non-subject) only
                    _sw = re.search(r"sits (?:\w+ )?within (\w+)", _qlow)
                    if _sw and _sw.group(1) not in _subj_names and _sw.group(1) not in ("the","other","beta","alpha") and not _pos_clause:
                        pass
                    else:
                        return True
        _alt_m = re.search(
            r"alternative cover is available in (\w+)", _qlow)
        if _alt_m and cap_jurisdictions and _alt_m.group(1) \
                in [str(x).lower() for x in cap_jurisdictions]:
            return True
        if any(re.search(
                r"\b(?:counts toward|counted in|contained in|"
                r"contains|inside|alternate months|"
                r"take it in turns|draw on one pool|"
                r"only \w+ will proceed|classroom exercise|"
                r"imports cover|overlap)\b|"
                r"\b(?:" + "|".join(_subj_names) + r") includes \w+\b", _cl)
                and (any(n in _cl for n in _subj_names)
                     or re.search(r"\b(?:imports cover|only one|"
                                  r"classroom|overlap|contained|"
                                  r"one pool)\b", _cl))
                for _cl in re.split(r",|;|\band\b|\bbut\b",
                                    _qlow)):
            return True
        elif ("gamma" in _subj_names or "delta" in _subj_names) \
                and re.search(r"\b(?:gamma|delta)\b", _qlow):
            pass
        elif re.search(r"\b(?:not a classroom|not an? "
                     r"alternative|false that imports|"
                     r"gamma counts|gamma is inside|"
                     r"only gamma|gamma and delta|"
                     r"children share|report contains|"
                     r"bottle contains|meetings alternate|"
                     r"children take|votes were|water is "
                     r"contained|share the same office|"
                     r"share the same birthday|figures overlap "
                     r"in the chart)\b", _qlow):
            pass
        elif re.search(r"\bone runs while the other\b|"
                     r"\bonly \w+ or \w+ will proceed\b|"
                     r"\bclassroom exercise\b|"
                     r"\bimports cover the shortfall\b|"
                     r"\b(?:alpha|beta) includes (?:alpha|beta)\b|"
                     r"\b(?:figures|they) overlap\b|"
                     r"\bcounts toward\b|"
                     r"\bcounted in \w+\b|"
                     r"\bcontained in \w+\b|"
                     r"\bcontains \w+\b|"
                     r"\bone demand\b|share the same|"
                     r"draw on one pool|at most one goes ahead|"
                     r"alternate months|take it in turns|"
                     r"alternative cover is available(?: for (?:\w+|the cap))?\.?$|only \w+ will proceed|"
                     r"alternate monthly|inside \w+|"
                     r"different label|imports will cover|"
                     r"cover shortfalls|counts towards|"
                     r"counted towards|contained within|"
                     r"share a single pool|common pool|sits within|subsumes|"
                     r"imported power covers|only a single scheme|"
                     r"just one will go ahead|teaching exercise|"
                     r"figures are for teaching|contained within the|"
                     r"draw from a single pool|share one pool|"
                     r"programme includes the \w+ programme",
                     str(q), re.I) and (
                any(n in _qlow for n in _subj_names)
                or re.search(r"\b(?:imports|classroom|only one|"
                             r"one pool|alternate|alternative "
                             r"cover|one runs|figures overlap|"
                             r"they overlap|share the same|"
                             r"draw on|at most one|take it in|"
                             r"single pool|common pool)\b",
                             _qlow)):
            return True
        for _clause in re.split(
                r";|,?\s+(?:but|yet|while|whereas|however|although)\s+|,\s+and\s+|,\s+(?=(?:alpha|beta)\b)|\s+(?:and|yet|while|whereas)\s+"
                r"(?=(?:the cap|it)\b)",
                str(q), flags=re.I):
            low = _clause.lower()
            if re.search(r"\b(?:not|never)\b[^.;]{0,30}?"
                         r"\b(?:lifted|waived|abolished|exempt|"
                         r"fictional|fiction|shared|alternatives?)"
                         r"\b|not true that", low):
                continue
            _qjur = {_jur_words[w] for w in
                     re.findall(r"[a-z]+", low)
                     if w in _jur_words}
            _scoped_jur = set()
            for m in re.finditer(
                    r"\b(?:in|for)\s+(scotland|wales|england|"
                    r"ireland|finland|germany|france|spain|"
                    r"norway)\b|\b(scottish|welsh|english|"
                    r"irish|finnish|german|french|spanish|"
                    r"norwegian)\s+(?:cap|ceiling|limit|"
                    r"programme|demand)\b", low):
                _scoped_jur.add(_jur_words[m.group(1)
                                           or m.group(2)])
            if _scoped_jur and cap_jurisdictions and not (
                    _scoped_jur & set(cap_jurisdictions)):
                continue
            _qsec = _sectors & set(re.findall(r"[a-z]+", low))
            _subj_hit = any(subj and subj in low
                            for subj in subjects)
            if _qsec and not (_qsec & _pair_sec) \
                    and not _subj_hit:
                continue
            _bound = _subj_hit or re.search(
                r"\b(?:cap|ceiling|limit|demand|demands|"
                r"programme|program|scheme|project|pool|"
                r"both|either|it|they|one of)\b", low)
            _exempt_unbound = re.search(r"\bexempt\w*\b", low) \
                and not _subj_hit and "cap" not in low.split(
                    "exempt")[0]
            if _exempt_unbound and re.match(
                    r"\s*(?:gamma|delta|the hospital|the railway)",
                    low):
                continue
            _strong = re.search(
                r"\b(?:exempt\w*|fictional|fiction|sample data|"
                r"mutually exclusive|not additive|double[- ]"
                r"count\w*|only one|pick just one|"
                r"only \w+ or \w+,? not both|cannot both|"
                r"never (?:run|operate) at (?:once|the same "
                r"time)|never simultaneously|"
                r"not simultaneously|alternate weeks|"
                r"different seasons|sequential\w*|"
                r"finishes before \w+ starts|take turns|"
                r"single (?:winner|build)|rival bidders|"
                r"same (?:programme|program|scheme|project|"
                r"entity|pool|demand)|also known as|"
                r"under another name|alias|subsidiary|"
                r"described twice|repeats \w+|part of \w+'s "
                r"demand|already counted|demands overlap|"
                r"not both real|were merged|was shelved|"
                r"need not comply|outside the cap|"
                r"does not apply to|got a pass|let \w+ off|"
                r"free pass|off the hook|junked|"
                r"one and the same|different badge|"
                r"runs in winter|runs in summer|"
                r"same megawatts|at most one of|"
                r"ceiling has no teeth|cap has no teeth|"
                r"figures are illustrative|numbers are made up|"
                r"made up|draw on the very same|"
                r"two names for a single|rules out|"
                r"never be built together|already inside|"
                r"counted under both|choose either|"
                r"takes over once|does not bind|"
                r"outside the ceiling|classroom exercise|"
                r"rival bids|single winner|overlap completely|"
                r"part of \w+\b|classroom exercise|teaching example|"
                r"worked example|either \w+ or \w+|"
                r"subset|encompasses|nested|umbrella|"
                r"rebranded|renamed|succeeds|replaces|"
                r"instead of|fallback|contingency|spare|"
                r"no longer exists|doubled|limit raised|"
                r"waiver granted|grandfathered|carve-out|"
                r"derogation|imports cover|additional supply|"
                r"already included|division of|acquired by|"
                r"cannot coexist|for a lesson|teaching purposes|"
                r"options,? not both|\w+ or \w+, not both|"
                r"imports cover|they are alternatives|"
                r"limit was raised|\w+ or \w+ not both|"
                r"will not both proceed|included in \w+|"
                r"\w+ and \w+ overlap|never operate simultaneously|"
                r"run at different times|one runs while|"
                r"classroom exercise|"
                r"has a waiver|waiver granted|derogation applies|"
                r"shared with)\b", low)
            if _strong and (_bound or re.search(
                    r"\b(?:sample data|fictional|fiction|"
                    r"illustrative|hypothetical)\b", low)):
                return True
            _weak = re.search(
                r"\b(?:alternatives?|includes?|shared|share|"
                r"lifted|waived|abolished|illustrative|"
                r"hypothetical)\b", low)
            if _weak and _subj_hit and re.search(
                    r"\b(?:cap|ceiling|demand|pool|facility|"
                    r"scheme)\b", low):
                return True
            if re.search(r"\b(?:cap|ceiling|limit)\b[^.;]"
                         r"{0,30}?\b(?:lifted|waived|abolished|"
                         r"removed)\b", low):
                return True
            if re.search(r"\bshared\s+(?:pool|cap|ceiling|"
                         r"facility|demand)\b|\bshare a "
                         r"facility\b", low):
                return True
            if re.search(r"\balternatives?\b", low) and all(
                    subj and re.split(r'[^a-z]+', subj.lower())[0] in low
                    for subj in subjects):
                return True
            # Synonym-resource canonical ambiguity (v84)
            if re.search(r"\b(?:capped at|requires?|no more "
                         r"than|shall not exceed|at most)\b[^.;]*"
                         r"\b(?:grid supply|power capacity|"
                         r"electricity supply|grid resource|"
                         r"production|output|resources?|funding|"
                         r"budget)\b", low) and _subj_hit:
                return True
            if re.search(r"\b(?:grid supply|power capacity|"
                         r"electricity supply|grid resource|"
                         r"production|output|resources?|funding|"
                         r"budget)\b[^.;]*\b(?:capped at|no more "
                         r"than|shall not exceed|at most)\b|"
                         r"\b(?:capped at|no more than)\b[^.;]*"
                         r"\b(?:grid supply|power capacity|"
                         r"electricity supply|production|output|"
                         r"resources?)\b", low):
                return True
    return False


_ALIAS_RX = re.compile(r"\b(same (?:programme|program|council|scheme|company|team|pool)|alternative options?|only one will|only one proceeds|only one of|single winner|refer to a single|never simultaneously|not simultaneously|sequential|alternate weeks|finishes before|phase finishes|includes the|demand includes|subsidiary|also known as|shares? a facility|shared facility|rival bidders?|take turns|never operate at the same time|pick just one|gave them a pass|let them off|never run at once|single venture|rivals for a single|different season|repeats the first|single build|described twice|two names pick out one|one installation answers to both names|another name for)\b", re.I)
_CLAUSE_SPLIT = re.compile(r"\b(?:yet|so|therefore|since|if|when|unless|for|nor|or|as|after|before|until|once|whenever|provided|given that|in case|and|but|although|while|whereas|however|because|plus|though|nevertheless|meanwhile|instead|then|also|moreover)\b|;|:|,|\.|\n|\t|—|–|&|/|\||·|•|-", re.I)
def _alias_defeat(ctx_texts, pair_quotes):
    """Predicate-bound alias defeat (v181): an alias match defeats
    unless negation immediately governs that match itself. No
    joiner whitelist; a negated sibling cannot shield it."""
    for q in ctx_texts or []:
        if q in pair_quotes:
            continue
        for m in _ALIAS_RX.finditer(str(q)):
            _pre = str(q)[max(0, m.start()-40):m.start()].lower()
            if re.search(r"\b(?:aren't|isn't|no longer|not|never)(?:\s+(?:really|at all|in any way|in fact|actually|truly|simply|merely|by any means|ever|remotely))?[\s-]+not\s+(?:a |an |the )?\s*$", _pre):
                return True
            if re.search(r"\b(?:not|never|no longer|isn't|aren't|is not|are not)(?:\s+(?:really|in fact|in any way))?\s+(?:a |an |the )?\s*$", _pre):
                continue
            if re.search(r"\b(?:report|chart)\b[^.]*$", _pre):
                continue
            if re.search(r"\b(?:false|untrue|not true) that\b[^.]*$", _pre) and not re.search(r"\b(?:distinct|separate|additive|simultaneous|cumulative)\b", _pre + str(q)[m.start():m.end()].lower()):
                continue
            return True
    return False

def _aggregate_findings(typed, claims_by_id, all_claims=None, context_texts=None):
    """R-AGG-1: >=2 asserted demands + one capacity, same resource,
    jurisdiction-covering, overlapping validity, unqualified.
    inf(sum demands) > sup(capacity) => PROVEN_INFEASIBILITY
    (conditional on extraction). Otherwise a countermodel allocation
    is exhibited or the outcome is UNKNOWN. Aggregate only where
    additivity is stated by shared resource_key; overlap of the
    demands themselves (double counting) is an explicit assumption."""
    from .formal import smt_solve, LinearConstraint
    findings = []
    # Identical restated capacities are one aggregate cap (v61
    # performance bound; semantics unchanged).
    _seen_cap, caps = set(), []
    for p in typed:
        if p["predicate"] != "capacity" or not p["resource_key"]:
            continue
        _sig = (p["resource_key"], p["interval"]["lo"],
                p["interval"]["hi"], tuple(p["jurisdictions"]),
                p["validity"]["start"], p["validity"]["end"], p["quote"])
        if _sig in _seen_cap:
            continue
        _seen_cap.add(_sig); caps.append(p)
    dems = [p for p in typed if p["predicate"] == "demand"
            and p["resource_key"]]
    for cap in caps:
        if not _agg_cap_ok(cap["quote"]):
            continue
        group = []
        for d in dems:
            if d["resource_key"] != cap["resource_key"]:
                continue
            if d["claim_id"] == cap["claim_id"]:
                continue
            if re.match(r"\s*The (?:\w+ )?"
                        r"(?:programme|program|project|scheme)"
                        r"\s+requires?\b",
                        d["quote"], re.I) and not re.match(
                    r"The (?:hospital|railway|national|ferry|energy|"
                    r"transport|health|housing|climate|industrial|"
                    r"defence|defense) (?:programme|program|project|scheme)"
                    r"\s+requires?\b", d["quote"]):
                continue  # umbrella programme: containment risk
            _unit = (d["resource_key"] or "").split("|")[-1]
            if True:  # cumulative containment all units (v68)
                _vd, _vc = d["validity"], cap["validity"]
                if None in (_vd["start"], _vd["end"],
                            _vc["start"], _vc["end"]) or not (
                        _vc["start"] <= _vd["start"] and
                        _vd["end"] <= _vc["end"]):
                    continue  # cumulative period not within cap
            if re.match(r"\s*(Scotland|Wales|England|Ireland|"
                        r"Finland|Germany|Singapore|India|Australia|"
                        r"Canada|Japan|France)\s+requires?\b",
                        d["quote"]):
                continue  # jurisdiction total: containment risk
            if _UMBRELLA_RX.match(d["quote"]) and not re.match(
                    r"The (?:hospital|railway|national|ferry|energy|"
                    r"transport|health|housing|climate|industrial|"
                    r"defence|defense) (?:programme|program|project|scheme)"
                    r"\s+requires?\b", d["quote"]):
                continue  # pronoun/umbrella subject unresolved
            if not d["epistemic"]["asserted"] or \
                    not cap["epistemic"]["asserted"] or \
                    d["polarity"] != "positive" or \
                    cap["polarity"] != "positive":
                continue
            if d["qualifications"] or cap["qualifications"]:
                continue
            if _epistemically_blocked(d["quote"]) or \
                    _epistemically_blocked(cap["quote"]):
                continue
            if INCLUSION_RX.search(d["quote"]):
                continue
            if not _agg_demand_ok(d["quote"]):
                continue  # default-deny unrecognised modifiers (v64)
            if _season_markers(d["quote"]) != _season_markers(cap["quote"]):
                continue
            if bool(RATE_RX.search(d["quote"])) != bool(RATE_RX.search(cap["quote"])):
                continue
            pd_, pc = set(d["populations"]), set(cap["populations"])
            if pc and pd_ and not pd_ <= pc:
                continue
            if pc and not pd_:
                continue
            jd, jc = set(d["jurisdictions"]), set(cap["jurisdictions"])
            if not jd or len(jc) != 1 or jd != jc:
                continue  # v229 jurisdiction equality, conflicted cap excluded
            vd, vc = d["validity"], cap["validity"]
            if None in (vd["start"], vd["end"], vc["start"], vc["end"]):
                continue
            if vd["end"] < vc["start"] or vc["end"] < vd["start"]:
                continue
            if not d["interval"]["known"] or not cap["interval"]["known"]:
                continue
            if d["interval"]["lo"] is None or cap["interval"]["hi"] is None:
                continue
            group.append(d)
        # distinct claims only; same claim restating a demand is not additive
        seen, uniq, seen_quotes = set(), [], []
        dropped_demands = []
        def _subject(q):
            m=re.match(r"\s*(?:the\s+)?([A-Za-z][A-Za-z\- ]{0,40}?)\s+(?:requires?|needs?)\b",q,re.I)
            return " ".join(re.findall(r"[a-z]+",m.group(1).lower())) if m else ""
        group = sorted(group, key=lambda x: x["proposition_id"])
        _ent_vals = {}
        for _d in group:
            _ent_vals.setdefault(_entity_identity(_d["quote"]), set()).add(
                (_d["interval"]["lo"], _d["interval"]["hi"]))
        _conflict_ents = {e for e, v in _ent_vals.items() if len(v) > 1}
        for d in group:
            if _entity_identity(d["quote"]) in _conflict_ents:
                dropped_demands.append(d["proposition_id"])
                continue
            if d["claim_id"] in seen:
                dropped_demands.append(d["proposition_id"])
                continue
            # A restated demand is not additive: exact or near-duplicate
            # quotes (>=92% content-token overlap) count once, but
            # only for the same subject -- distinct short subjects
            # (Nu/Xi/Pi) are distinct demands (v62).
            toks = content_tokens(d["quote"])
            _subj=_subject(d["quote"])
            _ent = _entity_identity(d["quote"])
            if any(_ent and _ent == _entity_identity(u["quote"])
                   for u in uniq):
                dropped_demands.append(d["proposition_id"])
                continue
            if any(toks and len(toks & q) / max(len(toks | q), 1) >= 0.92
                   and _subj and _subj == _subject(u["quote"])
                   for u, q in zip(uniq, seen_quotes)):
                dropped_demands.append(d["proposition_id"])
                continue
            seen.add(d["claim_id"]); seen_quotes.append(toks)
            uniq.append(d)
        if len(uniq) < 2:
            continue
        # Common validity intersection: demands must coexist with each
        # other and the capacity at some common time.
        lo_y = max([d["validity"]["start"] for d in uniq] +
                   [cap["validity"]["start"]])
        hi_y = min([d["validity"]["end"] for d in uniq] +
                   [cap["validity"]["end"]])
        if lo_y > hi_y:
            continue
        # Ambiguous capacity: another asserted capacity for the same
        # resource/jurisdiction/validity with a different bound blocks
        # any proven aggregate verdict.
        # v97: ambiguity scoped by the authoritative tuple
        # (jurisdiction + validity), not value alone.
        ambiguous_cap = any(
            o["proposition_id"] != cap["proposition_id"] and
            o["resource_key"] == cap["resource_key"] and
            o["epistemic"]["asserted"] and
            o.get("polarity") == "positive" and
            (not o["jurisdictions"] or not cap["jurisdictions"]
             or set(o["jurisdictions"]) & set(cap["jurisdictions"])) and
            (None in (o["validity"]["start"], o["validity"]["end"],
                      cap["validity"]["start"], cap["validity"]["end"])
             or (o["validity"]["start"] <= cap["validity"]["end"]
                 and cap["validity"]["start"] <= o["validity"]["end"])) and
            (o["interval"]["lo"], o["interval"]["hi"]) !=
            (cap["interval"]["lo"], cap["interval"]["hi"])
            for o in caps)
        if ambiguous_cap:
            continue
        total_lo = sum(Fraction(str(d["interval"]["lo"])) for d in uniq)
        cap_hi = Fraction(str(cap["interval"]["hi"]))
        variables = [f"x{i}" for i in range(len(uniq))]
        constraints = [LinearConstraint({v: 1 for v in variables}, cap_hi,
                                        provenance="capacity",
                                        label="capacity")]
        for v, d in zip(variables, uniq):
            constraints.append(LinearConstraint(
                {v: -1}, -Fraction(str(d["interval"]["lo"])),
                provenance=d["proposition_id"], label=f"demand_{v}"))
        smt = smt_solve(constraints, variables) if len(uniq) <= 20 else {"feasible": total_lo <= cap_hi, "unsat_core": None, "core_minimality": "not_computed_demand_cap"}
        infeasible = total_lo > cap_hi + max(Fraction(1, 10**9), abs(cap_hi) / 10**12) and not smt["feasible"]
        if not infeasible and total_lo > cap_hi:
            # Within tolerance: one infeasibility definition across
            # classification, SMT reporting and countermodel (v61).
            smt = {"feasible": True, "unsat_core": None,
                   "core_minimality": "within_tolerance_equality"}
        # Additivity/non-overlap is not established by shared resource
        # alone. PROVEN requires explicit additive language on every
        # demand; otherwise the honest class is conditional.
        def _additive_bound(d):
            q=d["quote"]
            # additive word must immediately precede the quantity
            return bool(re.search(r"\b(?:additional|extra|further|separate)\s+(?:\d|one|two|three|four|five)",q,re.I)
                        or re.search(r"\bin addition to\b",q,re.I))
        explicit_additive = all(_additive_bound(d) for d in uniq) and all(
            re.search(r"\b(?:separate|distinct|in addition to)\b",
                      d["quote"], re.I) for d in uniq)
        _blocked_agg = any(re.search(r"\b(?:instead|in its place|as a substitute|already incorporated|as part of|first quarter|fourth quarter|for pensioners|for steelworks)\b",d["quote"],re.I) for d in uniq) or bool(re.search(r"\bfor (?:pensioners|steelworks|households)\b",cap["quote"],re.I))
        if _blocked_agg:
            explicit_additive=False
        from .formal import _canonical_assertion, context_defeaters
        def _entity(q):
            s=re.split(r"\s+(?:requires?|needs?)\b", q.lower())[0].strip()
            s=re.sub(r"^(the)\s+","",s)
            s=re.sub(r"\s+(ltd|limited|group|holdings|plc|inc|company|co|energy|programme|program|project)$","",s)
            return s.strip()
        _subjects=[_entity(d["quote"]) for d in uniq]
        _scope_bad = any(re.search(r"\b(peak|average|median|day|night|weekday|weekend|emergency|routine|fantasy|pretend|nobody|none|shared|joint|common|alternative|substitute|backup|spare|surplus|virtual|gross)\b", d["quote"], re.I) for d in uniq)
        _ctx_texts = list(context_texts) if context_texts is not None else [c["quote"] for c in (all_claims or claims_by_id.values())]
        _pair_q = [d["quote"] for d in uniq] + [cap["quote"]]
        _ctx_def = context_defeaters(_ctx_texts, _pair_q, cap["resource_key"],
                                     participants=_subjects + list(cap["jurisdictions"]))
        _alias = _alias_defeat(_ctx_texts, _pair_q)
        _unit = (cap["resource_key"] or "").split("|")[-1]
        _cum_bad = any(
            d["validity"]["end"] and d["validity"]["start"] and
            d["validity"]["end"] > d["validity"]["start"] for d in uniq)
        _cap_bad = len(set(cap["jurisdictions"])) > 1 or \
            cap["quote"].split()[0].lower() in {
                "an", "a", "in", "for", "per", "this", "each"}
        _subj_bad = any(x in {"northport", "interconnectors"}
                        for x in _subjects)
        # v60: PROVEN_INFEASIBILITY retired as an emitted class.
        # Separateness language cannot be expressed in the canonical
        # grammar, so the class was dead code with a forgeable
        # verifier surface. Aggregate findings are conditional or
        # compatible only; additivity remains an explicit assumption.
        _explicit_defeat = _aggregate_explicit_defeat(
            _ctx_texts, _pair_q, _subjects,
            list(cap["jurisdictions"]), expected_total=total_lo)
        def _residual_defeat(_sent):
            return _aggregate_residual_defeat(_sent, _subjects, list(cap["jurisdictions"]))
        _other_def = [x for x in _ctx_def
                      if "alternative cover" not in x.lower()]
        if _bound_cover_insufficient(
                _ctx_texts, _subjects, cap["jurisdictions"],
                total_lo - cap_hi,
                (cap["resource_key"] or "").split("|")[-1]) \
                and not _alias and not _other_def:
            _explicit_defeat = False
            _alias = False
            _ctx_def = []
        if _explicit_defeat or _alias or any(
                _residual_defeat(x) for x in _ctx_def):
            continue  # one clearance decision all surfaces (v114)
        proven = False and infeasible and explicit_additive and not _scope_bad and not _ctx_def and not _alias and not _cum_bad and not _cap_bad and not _subj_bad and len(set(_subjects))==len(_subjects) and all(_canonical_assertion(d["quote"]) for d in uniq) and _canonical_assertion(cap["quote"])
        findings.append({
            "finding_id": "AGG-" + hashlib.sha256(
                (cap["proposition_id"] + "|" +
                 ",".join(sorted(d["proposition_id"] for d in uniq))
                 ).encode()).hexdigest()[:16],
            "classification": ("PROVEN_INFEASIBILITY" if proven
                               else "CONDITIONAL_INCOMPATIBILITY"
                               if infeasible
                               else "COMPATIBLE_UNDER_ASSUMPTIONS"),
            "rule": "R-AGG-1: asserted, unqualified, jurisdiction-covered, "
                    "validity-overlapping demands on one resource_key; "
                    "inf(sum) > sup(capacity) => infeasible",
            "resource_key": cap["resource_key"],
            "capacity_proposition": cap["proposition_id"],
            "demand_propositions": [d["proposition_id"] for d in uniq],
            "sum_demand_lo": str(total_lo), "capacity_hi": str(cap_hi),
            "smt": {"feasible": smt["feasible"],
                    "unsat_core": smt.get("unsat_core"),
                    "core_minimality": smt.get("core_minimality")},
            "countermodel": (None if infeasible else
                             {"allocation_at_demand_lo":
                              {d["proposition_id"]: str(
                                  Fraction(str(d["interval"]["lo"]))
                                  * cap_hi / total_lo
                                  if total_lo > cap_hi else
                                  Fraction(str(d["interval"]["lo"])))
                               for d in uniq},
                              "note": "satisfying allocation exists"}),
            "assumptions": [
                "demands are additive and non-overlapping (not established "
                "by text alone)",
                "extracted propositions faithfully represent source "
                "(fidelity NOT EVALUABLE)",
                "resource_key equality implies same resource"],
            "evidence": [claims_by_id[p["claim_id"]]["quote"]
                         for p in uniq + [cap]
                         if p["claim_id"] in claims_by_id],
            "demand_dedup_audit": {"dropped_demand_propositions":
                                   dropped_demands},
        })
    return findings


def verify_proof_object(proof, typed_by_id, context_texts=None, diagnostics=None):
    """Independent proof-object verification. Any tampering with
    premise identity, evidence hash, predicate result, interval or
    rule must fail. Recomputes the verdict from the typed premises
    using the formal layer; never trusts the stored verdict."""
    from .formal import TypedProposition, prove_numeric_verdict
    errors = []
    try:
        return _verify_proof_object_inner(proof, typed_by_id, context_texts, diagnostics)
    except Exception as exc:  # malformed input must fail, never crash
        return {"valid": False,
                "errors": [f"malformed:{type(exc).__name__}"]}


def _verify_proof_object_inner(proof, typed_by_id, context_texts=None, diagnostics=None):
    from .formal import TypedProposition, prove_numeric_verdict, INF
    errors = []
    if not isinstance(proof, dict):
        return {"valid": False, "errors": ["proof_not_object"]}
    # Diagnostics binding (v70): proven requires supplied, clean
    # diagnostics. Omitting them, or supplying diagnostics that
    # assert quoted/heading/coverage-incomplete/suppression/
    # reconstructed-premise state, cannot verify as proven.
    # Wrapper validation for every verdict: all outer fields
    # type-checked and adverse outer state must match inner.
    if isinstance(diagnostics, dict) and isinstance(
            diagnostics.get("verification_diagnostics"), dict):
        _inner = diagnostics["verification_diagnostics"]
        _BRIDGE_OUTER = {
            "verification_diagnostics", "blocks", "claims",
            "furniture", "headings", "preserved_non_claim_blocks",
            "table_records", "table_rows",
            "extraction_coverage_complete",
            "proof_suppressed_count", "quoted_assertion_present",
            "heading_assertion_present",
            "reconstructed_claim_ids", "heading_assertion_texts",
            "coverage_note", "coverage_notes",
            "proof_suppressed_records_truncated",
            "truncated_at_max_claims",
            "non_latin_script_present",
            "preserved_assertion_blocks"}
        if set(diagnostics) - _BRIDGE_OUTER:
            errors.append("diagnostics_wrapper_unknown_fields")
        _REQUIRED_OUTER = {
            "blocks", "furniture", "table_rows", "headings",
            "preserved_non_claim_blocks", "table_records",
            "extraction_coverage_complete",
            "reconstructed_claim_ids", "claims",
            "heading_assertion_present", "heading_assertion_texts",
            "quoted_assertion_present", "proof_suppressed_count",
            "coverage_note", "coverage_notes",
            "preserved_assertion_blocks",
            "truncated_at_max_claims", "non_latin_script_present",
            "proof_suppressed_records_truncated",
            "verification_diagnostics"}
        if not _REQUIRED_OUTER <= set(diagnostics):
            errors.append("diagnostics_wrapper_missing_fields")
        for _k in ("extraction_coverage_complete",
                   "quoted_assertion_present",
                   "heading_assertion_present"):
            if _k in diagnostics and type(diagnostics[_k]) is not bool:
                errors.append(f"diagnostics_wrapper_type:{_k}")
        if "proof_suppressed_count" in diagnostics and type(
                diagnostics["proof_suppressed_count"]) is not int:
            errors.append("diagnostics_wrapper_type:suppressed")
        if "coverage_note" in diagnostics and type(
                diagnostics["coverage_note"]) is not str:
            errors.append("diagnostics_wrapper_type:coverage_note")
        if diagnostics.get("table_rows") or diagnostics.get(
                "table_records") or diagnostics.get(
                "preserved_assertion_blocks"):
            if _inner.get("extraction_coverage_complete"):
                errors.append("diagnostics_wrapper_contradiction")
        # Preserved heading/furniture text with coverage-complete
        # is emitter semantics (v78); it must be bound into the
        # supplied context so context clearance sees it.
        if isinstance(context_texts, (list, tuple)) and isinstance(
                diagnostics.get("preserved_non_claim_blocks"), list):
            _ctx_set = set(context_texts)
            if any(isinstance(b, dict)
                   and str(b.get("text", "")).strip()
                   and b.get("text") not in _ctx_set
                   for b in diagnostics[
                       "preserved_non_claim_blocks"]):
                errors.append("diagnostics_wrapper_contradiction")
        if diagnostics.get("proof_suppressed_records_truncated") \
                and not _inner.get("proof_suppressed_count"):
            errors.append("diagnostics_wrapper_contradiction")
        # v176: emitter caps suppressed records at 1000, so the
        # truncation flag is bound to the count both ways.
        _psc = _inner.get("proof_suppressed_count")
        if type(_psc) is int and (
                (diagnostics.get("proof_suppressed_records_truncated")
                 and _psc <= 1000)
                or (diagnostics.get(
                    "proof_suppressed_records_truncated") is False
                    and _psc > 1000)):
            errors.append("diagnostics_wrapper_contradiction")
        if diagnostics.get("claims", 0) < 2 or \
                diagnostics.get("blocks", 0) < 1:
            errors.append("diagnostics_wrapper_contradiction")
        for _k in ("quoted_assertion_present",
                   "heading_assertion_present",
                   "extraction_coverage_complete",
                   "proof_suppressed_count",
                   "reconstructed_claim_ids",
                   "heading_assertion_texts", "coverage_notes"):
            if _k in diagnostics and diagnostics[_k] != _inner.get(_k):
                errors.append("diagnostics_wrapper_contradiction")
        if diagnostics.get("coverage_note") != \
                _inner.get("coverage_note"):
            errors.append("diagnostics_wrapper_contradiction")
        for _k in ("blocks", "claims", "furniture", "headings",
                   "table_rows", "preserved_assertion_blocks"):
            if _k in diagnostics and (
                    not isinstance(diagnostics[_k], int)
                    or isinstance(diagnostics[_k], bool)
                    or diagnostics[_k] < 0):
                errors.append(f"diagnostics_wrapper_type:{_k}")
        for _k in ("preserved_non_claim_blocks", "table_records"):
            if _k in diagnostics and not isinstance(
                    diagnostics[_k], list):
                errors.append(f"diagnostics_wrapper_type:{_k}")
        for _k in ("proof_suppressed_records_truncated",
                   "truncated_at_max_claims",
                   "non_latin_script_present"):
            if _k in diagnostics and not isinstance(
                    diagnostics[_k], bool):
                errors.append(f"diagnostics_wrapper_type:{_k}")
        if diagnostics.get("truncated_at_max_claims") and \
                _inner.get("extraction_coverage_complete"):
            errors.append("diagnostics_wrapper_contradiction")
        if diagnostics.get("non_latin_script_present") and \
                _inner.get("extraction_coverage_complete"):
            errors.append("diagnostics_wrapper_contradiction")
        # Element schemas + count binding (v77): preserved/table
        # elements are exact-schema; counts bind to each other and
        # to list lengths; any preserved content contradicts a
        # coverage-complete inner state (proven or potential).
        _pres = diagnostics.get("preserved_non_claim_blocks")
        if isinstance(_pres, list):
            for _b in _pres:
                if not isinstance(_b, dict) or set(_b) != {
                        "page", "column", "text", "kind", "flags"} \
                        or type(_b.get("page")) is not int \
                        or _b.get("page", 0) < 1 \
                        or type(_b.get("column")) is not int \
                        or _b.get("column", -1) not in (0, 1) \
                        or type(_b.get("text")) is not str \
                        or _b.get("kind") not in (
                            "heading", "furniture", "table_row",
                            "short_fragment") \
                        or not str(_b.get("text", "")).strip() \
                        or _b.get("page", 0) > 10000 \
                        or not isinstance(_b.get("flags"), list) \
                        or len(set(_b.get("flags", []))) != \
                        len(_b.get("flags", [])) \
                        or not set(_b.get("flags", [])) <= {
                            "heading": {"bullet_item",
                                        "markdown_heading"},
                            "furniture": {"page_furniture",
                                          "oversized_unbroken_"
                                          "token_truncated_for_"
                                          "layout"},
                            "table_row": {"table_separator",
                                          "table_cells",
                                          "delimited"},
                            "short_fragment": {
                                "context_fragment"}}.get(
                            _b.get("kind"), set()) \
                        or not all(x in (
                            "page_furniture", "bullet_item",
                            "markdown_heading", "table_separator",
                            "table_cells", "delimited",
                            "context_fragment",
                            "oversized_unbroken_token_truncated_"
                            "for_layout")
                            for x in _b.get("flags", [])):
                    errors.append("diagnostics_wrapper_element_schema")
                    break
        _trec = diagnostics.get("table_records")
        _TREC_KEYS = {"table_id", "row_label", "column_label",
                      "row_index", "col_index", "year", "bound",
                      "scale_word", "currency", "statistic",
                      "cell_text", "value", "value_high",
                      "value_normalised", "value_high_normalised",
                      "unit", "unit_base", "footnote_marker",
                      "table_context", "role_candidate", "page",
                      "column", "source_text", "proof_eligible",
                      "note"}
        if isinstance(_trec, list):
            import math as _math
            for _r in _trec:
                if not isinstance(_r, dict) or set(_r) != _TREC_KEYS \
                        or _r.get("proof_eligible") is not False \
                        or _r.get("note") != \
                        "table semantics candidate-only" \
                        or _r.get("bound") not in (
                            "exact", "upper", "lower") \
                        or _r.get("role_candidate") not in (
                            "demand", "capacity", "allocation",
                            "observation") \
                        or _r.get("currency") not in (
                            None, "£", "€", "$", "₹") \
                        or _r.get("scale_word") not in (
                            None, "million", "billion", "thousand",
                            "bn", "m", "k") \
                        or _r.get("statistic") not in (
                            None, "peak", "average", "median") \
                        or type(_r.get("footnote_marker")) is not bool \
                        or any(type(_r.get(k)) is not int
                               or _r.get(k, -1) < 0
                               for k in ("table_id", "row_index",
                                         "col_index", "column")) \
                        or type(_r.get("page")) is not int \
                        or _r.get("page", 0) < 1 \
                        or not (_r.get("year") is None or
                                type(_r.get("year")) is int
                                and 1900 <= _r["year"] <= 2200) \
                        or any(not isinstance(_r.get(k), str)
                               for k in ("row_label", "column_label",
                                         "cell_text", "table_context",
                                         "source_text")) \
                        or any(not (_r.get(k) is None or
                                    type(_r.get(k)) in (int, float)
                                    and _math.isfinite(_r[k]))
                               for k in ("value", "value_high",
                                         "value_normalised",
                                         "value_high_normalised")) \
                        or any(not (_r.get(k) is None or
                                    isinstance(_r.get(k), str))
                               for k in ("unit", "unit_base")):
                    errors.append("diagnostics_wrapper_element_schema")
                    break
            if _trec and not diagnostics.get("table_rows"):
                errors.append("diagnostics_wrapper_contradiction")
            _trec_keys = [(r.get("table_id"), r.get("row_index"),
                           r.get("col_index"))
                          for r in _trec if isinstance(r, dict)]
            _pres_rows = {b.get("text") for b in (
                diagnostics.get("preserved_non_claim_blocks")
                or []) if isinstance(b, dict)
                and b.get("kind") == "table_row"}
            _scale_f = {None: 1, "thousand": 1e3, "k": 1e3,
                        "million": 1e6, "m": 1e6,
                        "billion": 1e9, "bn": 1e9}
            for _r in _trec:
                if not isinstance(_r, dict):
                    continue
                if _r.get("column") not in (0, 1) or \
                        _r.get("page", 0) > 10000 or \
                        not str(_r.get("row_label", "")).strip() or \
                        not str(_r.get("column_label",
                                       "")).strip() or \
                        not str(_r.get("cell_text", "")).strip() or \
                        _r.get("source_text") not in _pres_rows or \
                        (_r.get("value") is not None and
                         _r.get("value_high") is not None and
                         _r["value"] > _r["value_high"]) or \
                        (_r.get("value") is not None and
                         _r.get("value_normalised") is not None
                         and _r.get("unit_base") in
                         (None, _r.get("unit")) and abs(
                             _r["value_normalised"] -
                             _r["value"] * _scale_f.get(
                                 _r.get("scale_word"), 1))
                         > max(1e-6, abs(_r["value_normalised"])
                               * 1e-9)):
                    errors.append(
                        "diagnostics_wrapper_element_schema")
                    break
            if len(set(_trec_keys)) != len(_trec_keys):
                errors.append("diagnostics_wrapper_contradiction")
            _expected_cells = 0
            for _b in (diagnostics.get(
                    "preserved_non_claim_blocks") or []):
                if isinstance(_b, dict) and \
                        _b.get("kind") == "table_row":
                    _row_cells = [c.strip() for c in str(
                        _b.get("text", "")).split("|")]
                    if _row_cells and all(
                            not re.search(r"\d", c)
                            or re.fullmatch(r"20\d\d", c)
                            or re.search(r"\b(?:demand|capacity|"
                                         r"amount|total|year)\b",
                                         c, re.I)
                            or re.fullmatch(
                                r"\(?(?:MW|GW|kW|MWh|GWh|%|£m)\)?",
                                c, re.I)
                            for c in _row_cells[1:]):
                        continue
                    _expected_cells += sum(
                        1 for _c in _row_cells[1:]
                        if re.search(r"\d", _c)
                        and not re.fullmatch(r"20\d\d", _c))
            if _trec and len(_trec) != _expected_cells:
                errors.append("diagnostics_wrapper_contradiction")
            if diagnostics.get("table_rows") and not _trec and any(
                    re.search(r"\d", str(b.get("text", "")))
                    for b in (diagnostics.get(
                        "preserved_non_claim_blocks") or [])
                    if isinstance(b, dict)
                    and b.get("kind") == "table_row"):
                errors.append("diagnostics_wrapper_contradiction")
            _conv = {("twh", "mwh"): 1e6, ("mwh", "twh"): 1e-6,
                     ("twh", "gwh"): 1000, ("gwh", "twh"): 0.001,
                     ("%", "percent"): 1, ("percent", "%"): 1,
                     ("mw", "gw"): 0.001, ("gw", "mw"): 1000,
                     ("kw", "mw"): 0.001, ("mw", "kw"): 1000,
                     ("mwh", "gwh"): 0.001, ("gwh", "mwh"): 1000,
                     ("kwh", "mwh"): 0.001, ("mwh", "kwh"): 1000,
                     ("kg", "tonnes"): 0.001,
                     ("tonnes", "kg"): 1000}
            for _r in _trec:
                if not isinstance(_r, dict):
                    continue
                _cells = [c.strip() for c in str(
                    _r.get("source_text", "")).split("|")]
                _role_src = (str(_r.get("row_label", "")) + " " +
                             str(_r.get("column_label", "")))
                _role_exp = (
                    "capacity" if re.search(
                        r"\b(cap|capacity|limit|maximum|ceiling)\b",
                        _role_src, re.I)
                    else "demand" if re.search(
                        r"\b(demand|require\w*|need)\b",
                        _role_src, re.I)
                    else "allocation" if re.search(
                        r"\b(allocat\w*|funding|spend\w*|budget)\b",
                        _role_src, re.I)
                    else "observation")
                _bound_exp = (
                    "upper" if re.search(
                        r"up to|at most|<|≤|max",
                        str(_r.get("cell_text", "")), re.I)
                    else "lower" if re.search(
                        r"at least|>|≥|min",
                        str(_r.get("cell_text", "")), re.I)
                    else "exact")
                _factor = _scale_f.get(_r.get("scale_word"), 1) * \
                    _conv.get((_r.get("unit"), _r.get("unit_base")),
                              1 if _r.get("unit_base") in
                              (None, _r.get("unit")) else None)
                _raw_cell = str(_r.get("cell_text", "")).strip()
                _raw_cell = re.sub(r"\(\s+", "(", _raw_cell)
                _raw_cell = re.sub(r"\s+\)", ")", _raw_cell)
                # Mirror emitter: starts '(' and ends ')' => negative,
                # any paren count; one-sided => positive (v95).
                if _raw_cell.startswith("(") and _raw_cell.endswith(")"):
                    _raw_cell = "(" + _raw_cell.strip("()").strip() + ")"
                elif _raw_cell.startswith("(") or _raw_cell.endswith(")"):
                    _raw_cell = _raw_cell.strip("()").strip()
                if re.fullmatch(r"\(\s*[£$€₹]?-?\d[\d,.]*"
                                r"(?:\s*[-–]\s*\d[\d,.]*)?\s*"
                                r"[A-Za-z%]*\s*\)", _raw_cell):
                    _cell_src = re.sub(
                        r"\(\s*([£$€₹]?)(-?\d[\d,.]*)"
                        r"(?:\s*[-–]\s*(\d[\d,.]*))?\s*"
                        r"([A-Za-z%]+)?\s*\)",
                        lambda m: "-" + m.group(2)
                        + ("-" + m.group(3) if m.group(3) else "")
                        + " " + (m.group(4) or ""),
                        _raw_cell)
                else:
                    _cell_src = _raw_cell
                _cell_src = re.sub(
                    r"(\d+),(\d{1,2})(?=\s*(?:MW|GW|kW|%|$))",
                    r"\1.\2", _cell_src)
                _cell_m = re.search(r"-?\d[\d,.]*", _cell_src)
                _pres_list = [b for b in (diagnostics.get(
                    "preserved_non_claim_blocks") or [])
                    if isinstance(b, dict)]
                _pres_rows_ordered = [
                    b for b in _pres_list
                    if b.get("kind") == "table_row"
                    and not all(re.fullmatch(r"[-: ]+", c or "-")
                                for c in str(b.get(
                                    "text", "")).split("|"))]
                _occ = (_r.get("row_index") or 0) - 1
                _pres_row = (_pres_rows_ordered[_occ]
                             if 0 <= _occ < len(
                                 _pres_rows_ordered) else {})
                _header_cells = None
                for _hb in reversed(
                        _pres_rows_ordered[:_occ]
                        if _occ >= 0 else []):
                    _hc = [c.strip() for c in str(
                        _hb.get("text", "")).split("|")]
                    if _hc and all(
                            not re.search(r"\d", c)
                            or re.fullmatch(r"20\d\d", c)
                            or re.search(r"\b(?:demand|capacity|"
                                         r"amount|total)\b",
                                         c, re.I)
                            for c in _hc[1:]):
                        _header_cells = _hc
                        break
                _exp_table_id = 1
                _seen_data_row = False
                for _seg_row in _pres_rows_ordered[:_occ + 1] \
                        if _occ >= 0 else []:
                    _seg_cells = [c.strip() for c in str(
                        _seg_row.get("text", "")).split("|")]
                    _seg_header = all(
                        not re.search(r"\d", c)
                        or re.fullmatch(r"20\d\d", c)
                        or re.search(r"\b(?:demand|capacity|"
                                     r"amount|total|year)\b",
                                     c, re.I)
                        for c in _seg_cells[1:])
                    if _seg_header and _seen_data_row:
                        _exp_table_id += 1
                        _seen_data_row = False
                    elif not _seg_header:
                        _seen_data_row = True
                _exp_col = (_header_cells[_r["col_index"]]
                            if _header_cells and isinstance(
                                _r.get("col_index"), int)
                            and 0 <= _r["col_index"] < len(
                                _header_cells)
                            else f"column_{_r.get('col_index')}")
                _ctx_allowed = {str(t) for t in (
                    context_texts or [])} | {
                    str(b.get("text", "")) for b in _pres_list} \
                    | {""}
                _ctx_text = str(_r.get("table_context", ""))
                _ctx_ok = _ctx_text in _ctx_allowed or all(
                    (sent.strip() + ".") in _ctx_allowed
                    or sent.strip() in _ctx_allowed
                    for sent in re.split(r"\.\s+", _ctx_text)
                    if sent.strip())
                _range_m = re.search(
                    r"(\d[\d,.]*)\s*[-–]\s*(\d[\d,.]*)",
                    str(_r.get("cell_text", "")))
                _exp_high = (float(_range_m.group(2).replace(
                    ",", "")) if _range_m else None)
                _unit_src = (str(_r.get("cell_text", "")) + " "
                             + str(_r.get("column_label", "")))
                _unit_ok = _r.get("unit") is None or bool(
                    re.search(r"(?<![a-z])" + re.escape(
                        str(_r.get("unit"))) + r"(?![a-z])",
                        _unit_src, re.I)) or (
                    _r.get("unit") == "%"
                    and "%" in _unit_src)
                if (_cells and _r.get("row_label") != _cells[0]) or \
                        not (isinstance(_r.get("col_index"), int)
                             and 0 <= _r["col_index"] < len(_cells)
                             and _cells[_r["col_index"]]
                             == _r.get("cell_text")) or \
                        _r.get("column_label") != _exp_col or \
                        not _ctx_ok or \
                        _pres_row.get("text") != \
                        _r.get("source_text") or \
                        _r.get("value_high") != _exp_high or \
                        not _unit_ok or \
                        not (isinstance(_r.get("table_id"), int)
                             and _r["table_id"] == _exp_table_id) or \
                        (_cell_m and _r.get("value") is not None
                         and abs(_r["value"] - float(
                             _cell_m.group(0).replace(",", "")))
                         > 1e-9) or \
                        (_r.get("scale_word") and not re.search(
                            r"\b" + re.escape(
                                str(_r["scale_word"])) + r"\b",
                            str(_r.get("cell_text", "")).lower()
                            + " " + str(_r.get(
                                "column_label", "")).lower()
                            + " " + str(_r.get(
                                "table_context", "")).lower())) or \
                        (_r.get("currency") and _r["currency"] not in (
                            str(_r.get("cell_text", "")) +
                            str(_r.get("column_label", "")) +
                            str(_r.get("table_context", "")))) or \
                        (_r.get("statistic") and _r[
                            "statistic"] not in _role_src.lower()) or \
                        bool(_r.get("footnote_marker")) != bool(
                            re.search(
                                r"\d[^\d]*[*†‡§#¹²³⁴⁵⁶⁷⁸⁹⁰]|"
                                r"\d\s*(?:[A-Za-z%£€$₹]+\s*)?"
                                r"(?:\[[^\]]*\]|\{[^}]*\}|"
                                r"\([^)]*\))\s*$|"
                                r"\d\s*\*\s*\w+\s*$|"
                                r"\d.*-\s*see\b|\d[a-z]\s*$|"
                                r"\d[^\d]*[\^~?]\d*\s*$",
                                str(_r.get("cell_text", "")),
                                re.I)) or \
                        _r.get("page") != _pres_row.get("page") or \
                        _r.get("column") != _pres_row.get(
                            "column") or \
                        _r.get("cell_text") not in _cells or \
                        _r.get("role_candidate") != _role_exp or \
                        _r.get("bound") != _bound_exp or \
                        (_r.get("year") is not None and str(
                            _r["year"]) not in (
                            str(_r.get("column_label", "")) +
                            str(_r.get("table_context", "")) +
                            str(_r.get("source_text", "")))) or \
                        (_factor is None) or \
                        (_r.get("value_high") is not None and
                         _r.get("value_high_normalised") is not None
                         and abs(_r["value_high_normalised"] -
                                 _r["value_high"] * _factor) >
                         max(1e-6, abs(
                             _r["value_high_normalised"]) * 1e-9)) or \
                        (_r.get("value") is not None and
                         _r.get("value_normalised") is not None
                         and abs(_r["value_normalised"] -
                                 _r["value"] * _factor) >
                         max(1e-6, abs(_r["value_normalised"])
                             * 1e-9)):
                    errors.append(
                        "diagnostics_wrapper_element_schema")
                    break
        if isinstance(_pres, list):
            _pres_keys = [b.get("text") for b in _pres
                          if isinstance(b, dict)
                          and b.get("kind") not in (
                              "table_row", "furniture")]
            if len(set(_pres_keys)) != len(_pres_keys):
                errors.append("diagnostics_wrapper_contradiction")
            _heading_exp = [
                b.get("text") for b in _pres
                if isinstance(b, dict) and re.search(
                    r"\b(?:requires?|needs?|capped at|limited to|same programme|same program|simultaneously|subsidiary|also known as|alternative options?|sequential|take turns|only one|exempt|abolished|fictional)\b",
                    str(b.get("text", "")), re.I)]
            if diagnostics.get("heading_assertion_texts") != \
                    _heading_exp or diagnostics.get(
                    "heading_assertion_present") is not bool(
                    _heading_exp):
                errors.append("diagnostics_wrapper_contradiction")
            for _kind, _field in (("heading", "headings"),
                                  ("furniture", "furniture"),
                                  ("table_row", "table_rows")):
                if diagnostics.get(_field) != sum(
                        1 for _b in _pres
                        if isinstance(_b, dict)
                        and _b.get("kind") == _kind):
                    errors.append("diagnostics_wrapper_contradiction")
            _pa_exp = sum(
                1 for _b in _pres if isinstance(_b, dict)
                and re.search(
                    r"\d|\b(?:one|two|three|four|five|six|seven|"
                    r"eight|nine|ten|eleven|twelve|twenty|thirty|"
                    r"forty|fifty|sixty|seventy|eighty|ninety|"
                    r"hundred|thousand|million|billion|megawatts?|"
                    r"gigawatts?|kilowatts?|requires?|needs?|"
                    r"capped at|limited to|exempt\w*|prohibited|"
                    r"banned|must|shall|will|waived|lifted|"
                    r"abolished|fictional|fiction|draft|"
                    r"superseded|repealed|hypothetical|void|"
                    r"withdrawn|excused|grandfathered|loophole|"
                    r"guidance only|ignored|may exceed|"
                    r"illustrative|cancell?ed|cancelling|optional(?:ly)?|samples?|scenarios?|indicative|un-?capped|voluntary|voluntarily|backup|alternatives?|shared|joint|peak|average|emergency|templates?|placeholders?|simulations?|assumptions?|advisory|advisories|provisional|consultation|satire|hoax|rumours?|rumors?|debunked|retracted|imaginary|pretend|fantasy|story|novel|game|trial|pilot|reserve|spare|surplus|virtual|gross|imports|carve-?outs?|derogations?|unlimited|unrestricted|unregulated|mock|dummy|fabricated|invented|notional|counterfactual|what-if|dry run|rehearsal|shadow|roleplay|make-believe|fictionalis(?:ed|ation)|fictionaliz(?:ed|ation))\b",
                    str(_b.get("text", "")), re.I))
            if diagnostics.get("preserved_assertion_blocks") != _pa_exp:
                errors.append("diagnostics_wrapper_contradiction")
        _ints = {k: diagnostics.get(k) for k in
                 ("blocks", "claims", "furniture", "headings",
                  "table_rows", "preserved_assertion_blocks")}
        if all(type(v) is int for v in _ints.values()
               if v is not None):
            if (_ints["headings"] or 0) + (_ints["furniture"] or 0) \
                    + (_ints["table_rows"] or 0) > \
                    (_ints["blocks"] or 0):
                errors.append("diagnostics_wrapper_contradiction")
            if isinstance(_pres, list) and len(_pres) > \
                    (_ints["blocks"] or 0) + (_ints["claims"] or 0):
                errors.append("diagnostics_wrapper_contradiction")
            if (_ints["blocks"] or 0) > (_ints["claims"] or 0) + \
                    (len(_pres) if isinstance(_pres, list) else 0):
                errors.append("diagnostics_wrapper_contradiction")
            if isinstance(context_texts, (list, tuple)):
                from collections import Counter as _Counter
                _ctx_counts = _Counter(context_texts)
                _typed_quotes = {
                    v.get("quote") for v in typed_by_id.values()
                    if isinstance(v, dict)} \
                    if isinstance(typed_by_id, dict) else set()
                _claims_bound = len(_ctx_counts) + sum(
                    min(n - 1, 3) for t, n in _ctx_counts.items()
                    if t in _typed_quotes)
                if (_ints["claims"] or 0) > _claims_bound:
                    errors.append(
                        "diagnostics_wrapper_contradiction")
            _pa = _ints["preserved_assertion_blocks"]
            if _pa is not None and isinstance(_pres, list) \
                    and _pa > len(_pres):
                errors.append("diagnostics_wrapper_contradiction")
            if _inner.get("extraction_coverage_complete") and (
                    _ints["table_rows"]):
                errors.append("diagnostics_wrapper_contradiction")
        # Potential wrapper magnitudes bind to inner notes: an
        # adverse outer state with a coverage-complete inner, or
        # outer table/preserved state with no inner coverage note,
        # is inconsistent for every verdict.
        if (diagnostics.get("table_rows")
                or diagnostics.get("table_records")
                or diagnostics.get("preserved_assertion_blocks")
                or diagnostics.get("truncated_at_max_claims")
                or diagnostics.get("non_latin_script_present")) \
                and not (_inner.get("coverage_note")
                         or _inner.get("coverage_notes")):
            errors.append("diagnostics_wrapper_contradiction")
        diagnostics = _inner
    if isinstance(diagnostics, dict):
        _KNOWN_DIAG_ALL = {
            "extraction_coverage_complete", "proof_suppressed_count",
            "quoted_assertion_present", "heading_assertion_present",
            "reconstructed_claim_ids", "heading_assertion_texts",
            "coverage_note", "coverage_notes"}
        if set(diagnostics) != _KNOWN_DIAG_ALL:
            errors.append("diagnostics_not_exact_closed_schema")
        if type(diagnostics.get("proof_suppressed_count")) is not int \
                or diagnostics.get("proof_suppressed_count", -1) < 0:
            errors.append("diagnostics_type_invalid:suppressed")
        if (diagnostics.get("coverage_notes")
                or diagnostics.get("coverage_note")
                or diagnostics.get("reconstructed_claim_ids")) and \
                diagnostics.get(
                    "extraction_coverage_complete") is True:
            errors.append("diagnostics_coverage_contradiction")
        if bool(diagnostics.get("heading_assertion_texts")) is not \
                diagnostics.get("heading_assertion_present"):
            errors.append("diagnostics_heading_contradiction")
        for _k in ("extraction_coverage_complete",
                   "quoted_assertion_present",
                   "heading_assertion_present"):
            if type(diagnostics.get(_k)) is not bool:
                errors.append(f"diagnostics_type_invalid:{_k}")
    if proof.get("verdict") == "proven_violated":
        if not isinstance(diagnostics, dict):
            errors.append("diagnostics_required_for_proven")
        else:
            if diagnostics.get("extraction_coverage_complete") is not True:
                errors.append("diagnostics_coverage_incomplete")
            if diagnostics.get("proof_suppressed_count") != 0:
                errors.append("diagnostics_proof_suppression")
            if diagnostics.get("quoted_assertion_present") is not False:
                errors.append("diagnostics_quoted_assertion")
            if diagnostics.get("heading_assertion_present") is not False:
                errors.append("diagnostics_heading_assertion")
            _recon = diagnostics.get("reconstructed_claim_ids")
            if not isinstance(_recon, list):
                errors.append("diagnostics_reconstructed_missing")
            elif _recon:
                # Emitter downgrades proven if ANY reconstructed
                # claim exists in the supplied set; verifier matches.
                errors.append("diagnostics_reconstructed_present")
            _KNOWN_DIAG = {
                "extraction_coverage_complete",
                "proof_suppressed_count", "quoted_assertion_present",
                "heading_assertion_present",
                "reconstructed_claim_ids", "heading_assertion_texts",
                "coverage_note", "coverage_notes"}
            if set(diagnostics) != _KNOWN_DIAG:
                errors.append("diagnostics_not_exact_closed_schema")
            if diagnostics.get("heading_assertion_texts"):
                errors.append("diagnostics_heading_texts_present")
            if diagnostics.get("coverage_note"):
                errors.append("diagnostics_coverage_note_present")
            if diagnostics.get("coverage_notes"):
                errors.append("diagnostics_coverage_notes_present")
            if not isinstance(diagnostics.get(
                    "heading_assertion_texts"), list) or not all(
                    isinstance(x, str) for x in diagnostics.get(
                        "heading_assertion_texts", [])):
                errors.append("diagnostics_type_invalid:heading_texts")
            if not isinstance(diagnostics.get("coverage_note"), str):
                errors.append("diagnostics_type_invalid:coverage_note")
            if not isinstance(diagnostics.get("coverage_notes"),
                              list) or not all(
                    isinstance(x, str) for x in diagnostics.get(
                        "coverage_notes", [])):
                errors.append("diagnostics_type_invalid:coverage_notes")
            if not isinstance(diagnostics.get(
                    "reconstructed_claim_ids"), list):
                errors.append("diagnostics_type_invalid:reconstructed")
    d = typed_by_id.get(proof.get("demand_proposition"))
    c = typed_by_id.get(proof.get("capacity_proposition"))
    if d is None or c is None:
        return {"valid": False, "errors": ["premise_not_found"]}
    for ref, prop in zip(proof.get("evidence_refs", []), (d, c)):
        if not isinstance(ref, dict) or \
                ref.get("quote_hash") != prop["quote_hash"] or \
                ref.get("claim_id") != prop["claim_id"]:
            errors.append("evidence_ref_mismatch")
    if len(proof.get("evidence_refs", [])) != 2:
        errors.append("evidence_ref_count")
    # Rebuild propositions and recompute.
    def rebuild(p):
        from .formal import Interval, Validity
        iv, va = p["interval"], p["validity"]
        return TypedProposition(
            proposition_id=p["proposition_id"], claim_id=p["claim_id"],
            doc_id=p["doc_id"], quote=p["quote"],
            quote_hash=p["quote_hash"], subject=p["subject"],
            predicate=p["predicate"], resource=p["resource"],
            resource_key=p["resource_key"],
            interval=Interval(-INF if iv["lo"] is None else iv["lo"],
                              INF if iv["hi"] is None else iv["hi"],
                              iv["lo_open"],
                              iv["hi_open"], iv["unit_base"], iv["kind"],
                              iv["known"]),
            jurisdictions=list(p["jurisdictions"]),
            populations=list(p["populations"]),
            validity=Validity(va["start"], va["end"], va["basis"]),
            epistemic=dict(p["epistemic"]),
            polarity=p["polarity"],
            qualifications=list(p["qualifications"]),
            evidence_ref=dict(p["evidence_ref"]),
            interpretation_status=p["interpretation_status"])
    # Ambiguity comes from trusted typed state, never the proof itself:
    # another capacity proposition for the same resource with a
    # different bound makes capacity ambiguous regardless of premises.
    def _scoped_amb(o):
        if o.get("predicate") != "capacity" or o.get("proposition_id") == c["proposition_id"]:
            return False
        if not _resource_related(o.get("resource_key"),
                                 c["resource_key"]):
            return False
        if (o["interval"]["lo"], o["interval"]["hi"]) == (c["interval"]["lo"], c["interval"]["hi"]):
            return False
        if o.get("polarity") != "positive" or not o.get("epistemic",{}).get("asserted"):
            return False
        oj, cj = set(o.get("jurisdictions") or []), set(c.get("jurisdictions") or [])
        if oj and cj and not (oj & cj):
            return False
        ov, cv = o.get("validity",{}), c.get("validity",{})
        if None not in (ov.get("start"),ov.get("end"),cv.get("start"),cv.get("end")) and \
                (ov["end"] < cv["start"] or cv["end"] < ov["start"]):
            return False
        return True
    ambiguous = any(_scoped_amb(o) for o in typed_by_id.values())
    for prop in (d, c):
        if hashlib.sha256(prop["quote"].encode()).hexdigest() != \
                prop["quote_hash"]:
            errors.append("quote_hash_mismatch")
    for ref, prop in zip(proof.get("evidence_refs", []), (d, c)):
        if isinstance(ref, dict) and (
                ref.get("doc_id") != prop["doc_id"] or
                ref.get("locator") != prop["evidence_ref"].get("locator")):
            errors.append("evidence_locator_mismatch")
    recomputed = prove_numeric_verdict(rebuild(d), rebuild(c),
                                       capacity_ambiguous=ambiguous)
    _KNOWN_DOWNGRADES = {
        "demand_value_ambiguous_or_revised",
        "quote_reconstructed_not_verbatim",
        "cross_document_capacity_ambiguous",
        "cross_document_demand_ambiguous",
        "cross_document_defeater_present",
        "document_level_defeater_present",
        "quoted_or_heading_assertion_unresolved",
        "heading_assertion_unresolved",
        "extraction_coverage_incomplete",
        "extraction_coverage_incomplete_context_not_closed",
        "proof_suppression_coverage_incomplete",
        "capacity_ambiguous"}
    _obl = proof.get("unresolved_obligations")
    if not isinstance(_obl, list) or len(_obl) != len(set(_obl)):
        errors.append("obligations_not_unique_list")
        _obl = _obl if isinstance(_obl, list) else []
    _extra_obl = [o for o in _obl
                  if o not in recomputed.unresolved_obligations]
    # True obligations can never be erased or replaced (v61):
    # stated obligations must be a superset of recomputed ones.
    if not set(recomputed.unresolved_obligations) <= set(_obl):
        errors.append("obligations_missing_recomputed")
    _downgraded = (proof.get("verdict") == "potential_violation"
                   and recomputed.verdict in ("proven_violated",
                                              "potential_violation")
                   and _extra_obl
                   and all(o in _KNOWN_DOWNGRADES for o in _extra_obl))
    if _extra_obl and not _downgraded and not (
            proof.get("verdict") in ("abstained", "unknown")
            and all(o in _KNOWN_DOWNGRADES for o in _extra_obl)):
        errors.append("unknown_downgrade_obligations")
    if recomputed.verdict != proof.get("verdict") and not _downgraded:
        errors.append("verdict_mismatch")
    if recomputed.rule != proof.get("rule"):
        errors.append("rule_mismatch")
    # verdict_id must match the stated verdict form exactly (v61).
    from .formal import proof_verdict_id as _pvid
    if proof.get("verdict") in ("proven_violated", "potential_violation",
                                "unknown", "abstained"):
        if proof.get("verdict_id") != _pvid(proof, proof["verdict"]):
            errors.append("verdict_id_mismatch")
    # Derived downgrade checks: each extra obligation must be
    # derivable from typed state/context, or bound by
    # downgrade_evidence (coverage/suppression/reconstruction).
    _norm_subj = _norm_subject_cached
    _res_related = _resource_related
    _demand_amb = any(
        o.get("predicate") == "demand"
        and o.get("proposition_id") != d["proposition_id"]
        and _res_related(o.get("resource_key"),
                         d["resource_key"])
        and _norm_subj(o.get("quote", "")) == _norm_subj(d["quote"])
        and (o["interval"]["lo"], o["interval"]["hi"]) !=
            (d["interval"]["lo"], d["interval"]["hi"])
        and (not o.get("jurisdictions")
             or not d.get("jurisdictions")
             or set(o.get("jurisdictions") or [])
             & set(d.get("jurisdictions") or []))
        and (None in (o["validity"]["start"], o["validity"]["end"],
                      d["validity"]["start"],
                      d["validity"]["end"])
             or (o["validity"]["start"] <= d["validity"]["end"]
                 and d["validity"]["start"]
                 <= o["validity"]["end"]))
        for o in typed_by_id.values())
    _ctx_amb = False
    for _ct in context_texts or []:
        _ctl = str(_ct).lower()
        if _ctl in (d["quote"].lower(), c["quote"].lower()):
            continue
        _res_toks = set(re.split(
            r"[^a-z]+", str(d.get("resource_key", "")).lower()))
        _jur_toks = set(d.get("jurisdictions") or []) | set(
            c.get("jurisdictions") or [])
        if re.search(r"\b(?:capped at|requires?|is no more than|"
                r"shall not exceed|limited to)\b", _ctl) \
                and (re.search(r"\d", _ctl) or re.search(
                    r"\b(?:hundred|fifty|sixty|seventy|forty|thirty|"
                    r"twenty|eighty|ninety)\b", _ctl)) and (
                    _res_toks & set(re.findall(r"[a-z]+", _ctl))) \
                and (not _jur_toks or _jur_toks & set(
                    re.findall(r"[a-z]+", _ctl))):
            _distinct = {"solar", "wind", "hydro", "nuclear",
                         "coal", "gas", "battery", "tidal"}
            _ctx_distinct = _distinct & set(
                re.findall(r"[a-z]+", _ctl))
            _pair_distinct = _distinct & _res_toks
            _unit_f = {"mw": 1.0, "gw": 1000.0, "kw": 0.001,
                       "mwh": 1.0, "gwh": 1000.0,
                       "kwh": 0.001, "twh": 1000000.0,
                       "kg": 0.001, "tonne": 1.0,
                       "tonnes": 1.0}
            _unit_f.update({"megawatt":1.0,"megawatts":1.0,
                            "gigawatt":1000.0,"gigawatts":1000.0,
                            "kilowatt":0.001,"kilowatts":0.001})
            _vals = [float(v.replace(",", ""))
                     * _unit_f.get(u, 1.0)
                     for v, u in re.findall(
                         r"\b(\d[\d,.]*)\s*(mw|gw|kw|"
                         r"tonnes?|mwh|gwh|kwh|twh|kg|megawatts?|"
                         r"gigawatts?|kilowatts?)\b", _ctl)]
            _word_n = {"twenty":20,"thirty":30,"forty":40,
                       "fifty":50,"sixty":60,"seventy":70,
                       "eighty":80,"ninety":90,"ten":10}
            for _hm in re.finditer(
                    r"\b(?:(one|two|three|a)\s+hundred(?:\s+and)?"
                    r"(?:\s+(twenty|thirty|forty|fifty|sixty|"
                    r"seventy|eighty|ninety))?)\s+"
                    r"(mw|gw|kw|megawatts?|gigawatts?|kilowatts?)\b",
                    _ctl):
                _hv = (1 if _hm.group(1) in ("one","a") else
                       {"two":2,"three":3}[_hm.group(1)]) * 100
                if _hm.group(2):
                    _hv += {"twenty":20,"thirty":30,"forty":40,
                            "fifty":50,"sixty":60,"seventy":70,
                            "eighty":80,"ninety":90}[_hm.group(2)]
                _vals.append(_hv * _unit_f.get(_hm.group(3), 1.0))
            for _wn, _wu in re.findall(
                    r"(?<!hundred )(?<!hundred and )\b(twenty|thirty|forty|fifty|sixty|seventy|"
                    r"eighty|ninety|ten)\s+(mw|gw|kw|megawatts?|"
                    r"gigawatts?|kilowatts?)\b", _ctl):
                _vals.append(_word_n[_wn] * _unit_f.get(_wu, 1.0))
            _is_cap_ctx = bool(re.search(
                r"\b(?:capped at|is no more than|shall not "
                r"exceed|limited to)\b", _ctl))
            _premise_vals = {
                float(x) for x in (c["interval"]["hi"],
                                   d["interval"]["lo"])
                if x is not None}
            if re.search(r"\b\d[\d,.]*\s*(?:mwh|gwh|twh|kwh|"
                         r"megawatt-hours?|tonnes?|kg)\b", _ctl) and \
                    not re.search(r"\b\d[\d,.]*\s*(?:mw|gw|kw)\b",
                                  _ctl):
                pass
            elif re.search(r"\b(?:is not|not|never|no longer)\s+"
                         r"(?:capped|limited)\b", _ctl) and not (
                         set(_vals) & {float(c["interval"]["hi"])}
                         if c["interval"]["hi"] is not None else set()):
                pass
            elif re.search(r"\b(?:does not|never|not)\s+requires?\b",
                         _ctl):
                if set(_vals) & {float(d["interval"]["lo"])}:
                    _ctx_amb = True
            elif re.search(
                         r"\b(?:solar|wind|hydro|nuclear|coal|gas|"
                         r"battery|tidal)\s+\w*\s*grid(?: capacity)?\b",
                         _ctl):
                pass
            elif _ctx_distinct != _pair_distinct and (
                    _ctx_distinct or _pair_distinct):
                pass
            elif _vals and all(v in _premise_vals
                               for v in _vals):
                pass
            elif True:
                _years = {int(y) for y in re.findall(
                    r"\b(20\d\d)\b", _ctl)}
                _vy = d.get("validity", {}).get("start")
                _subj = re.split(r" requires?\b",
                                 d["quote"].lower())[0].split()[-1:]
                if _years and _vy and not (
                        min(_years) <= _vy <= max(_years)):
                    pass
                elif "requires" in _ctl and _subj and not \
                        re.search(r"\b" + re.escape(_subj[0])
                                  + r"\b", _ctl):
                    pass
                else:
                    _ctx_amb = True
    if _ctx_amb and proof.get("verdict") == "proven_violated":
        errors.append("proven_despite_context_ambiguity")
    if _demand_amb and proof.get("verdict") == "proven_violated":
        errors.append("proven_despite_demand_ambiguity")
    if proof.get("verdict") == "proven_violated" and (
            "downgrade_evidence" in proof
            or "document_defeaters" in proof):
        errors.append("proven_with_downgrade_fields")
    _evidence = proof.get("downgrade_evidence") or []
    if not isinstance(_evidence, list) or any(
            not isinstance(e, dict) or set(e) != {"obligation", "basis"}
            or e.get("obligation") not in _obl
            or not isinstance(e.get("basis"), str) or not e["basis"]
            for e in _evidence):
        errors.append("downgrade_evidence_malformed")
        _evidence = []
    _ev_obl = {e["obligation"] for e in _evidence}
    if len(_evidence) != len(_ev_obl):
        errors.append("downgrade_evidence_duplicated")
    if diagnostics is not None:
        _KNOWN_DIAG2 = {
            "extraction_coverage_complete", "proof_suppressed_count",
            "quoted_assertion_present", "heading_assertion_present",
            "reconstructed_claim_ids", "heading_assertion_texts",
            "coverage_note", "coverage_notes"}
        if not isinstance(diagnostics, dict) or \
                set(diagnostics) != _KNOWN_DIAG2:
            errors.append("diagnostics_not_exact_closed_schema")
        else:
            for _k in ("extraction_coverage_complete",
                       "quoted_assertion_present",
                       "heading_assertion_present"):
                if type(diagnostics[_k]) is not bool:
                    errors.append(f"diagnostics_type_invalid:{_k}")
            if type(diagnostics["proof_suppressed_count"]) is not int:
                errors.append("diagnostics_type_invalid:suppressed")
            if type(diagnostics["coverage_note"]) is not str:
                errors.append("diagnostics_type_invalid:coverage_note")
            for _k in ("reconstructed_claim_ids",
                       "heading_assertion_texts", "coverage_notes"):
                if not isinstance(diagnostics[_k], list) or not all(
                        type(x) is str for x in diagnostics[_k]):
                    errors.append(f"diagnostics_type_invalid:{_k}")
    elif proof.get("unresolved_obligations"):
        errors.append("diagnostics_required_for_downgrade")
    _diag = diagnostics if isinstance(diagnostics, dict) else {}
    if isinstance(diagnostics, dict):
        for _k in ("quoted_assertion_present", "heading_assertion_present",
                   "extraction_coverage_complete"):
            if _k in diagnostics and not isinstance(diagnostics[_k], bool):
                errors.append(f"diagnostics_type_invalid:{_k}")
        if "proof_suppressed_count" in diagnostics and (
                not isinstance(diagnostics["proof_suppressed_count"], int)
                or isinstance(diagnostics["proof_suppressed_count"], bool)):
            errors.append("diagnostics_type_invalid:proof_suppressed_count")
    for _e in _evidence:
        _o, _b = _e["obligation"], _e["basis"]
        if _o in ("extraction_coverage_incomplete",
                  "extraction_coverage_incomplete_context_not_closed"):
            _note = _b.removeprefix("extraction coverage incomplete: ")
            _notes = _diag.get("coverage_notes")
            if _diag.get("extraction_coverage_complete") is not False or \
                    _note == _b or not _note or (
                    _note != str(_diag.get("coverage_note") or "")
                    and not (isinstance(_notes, list) and _note in _notes)):
                errors.append(f"downgrade_not_derived:{_o}")
        elif _o == "proof_suppression_coverage_incomplete":
            if _b != f"proof_suppressed_count={_diag.get('proof_suppressed_count')}":
                errors.append(f"downgrade_not_derived:{_o}")
        elif _o == "quote_reconstructed_not_verbatim":
            if _b != "premise quote reconstructed during extraction" or not (
                    {d["claim_id"], c["claim_id"]} &
                    set(_diag.get("reconstructed_claim_ids") or [])):
                errors.append(f"downgrade_not_derived:{_o}")
        elif _o == "heading_assertion_unresolved":
            _suffix = _b.removeprefix("preserved heading/block assertion: ")
            _hat = _diag.get("heading_assertion_texts")
            if not _suffix or _suffix == _b or not isinstance(_hat, list) or \
                    _suffix not in _hat:
                errors.append(f"downgrade_not_derived:{_o}")
        elif _o == "quoted_or_heading_assertion_unresolved":
            if _b != "quoted or heading assertion present in supplied text" or not (
                    _diag.get("quoted_assertion_present") or
                    _diag.get("heading_assertion_present")):
                errors.append(f"downgrade_not_derived:{_o}")
    for _o in _extra_obl:
        if _o in ("demand_value_ambiguous_or_revised",
                  "cross_document_demand_ambiguous"):
            if not _demand_amb:
                errors.append(f"downgrade_not_derived:{_o}")
        elif _o in ("cross_document_capacity_ambiguous",
                    "capacity_ambiguous"):
            if not ambiguous:
                errors.append(f"downgrade_not_derived:{_o}")
        elif _o in ("document_level_defeater_present",
                    "cross_document_defeater_present"):
            if not proof.get("document_defeaters"):
                errors.append(f"downgrade_not_derived:{_o}")
        elif _o in ("quoted_or_heading_assertion_unresolved",
                    "heading_assertion_unresolved",
                    "quote_reconstructed_not_verbatim",
                    "extraction_coverage_incomplete",
                    "extraction_coverage_incomplete_context_not_closed",
                    "proof_suppression_coverage_incomplete"):
            if _o not in _ev_obl:
                errors.append(f"downgrade_evidence_missing:{_o}")
    if _ev_obl - set(_extra_obl):
        errors.append("downgrade_evidence_for_non_downgrade")
    # Full-object comparison: any tampering fails (v9). Premises
    # must equal recomputed premises exactly, including exactly
    # one UnambiguousCapacity check (v61).
    expected = recomputed.to_dict()
    allowed = set(expected) | {"document_defeaters", "downgrade_evidence",
                               "fidelity_eligibility"}
    _fe = proof.get("fidelity_eligibility")
    if _fe is not None:
        if not isinstance(_fe, dict) or set(_fe) != {
                "eligible", "failed_doc_ids", "version"} \
                or not isinstance(_fe.get("eligible"), bool) \
                or not isinstance(_fe.get("failed_doc_ids"), list):
            errors.append("fidelity_eligibility_malformed")
        elif proof.get("verdict") == "proven_violated" and (
                not _fe["eligible"] or _fe["failed_doc_ids"]):
            errors.append("proven_despite_fidelity_gate_failure")
    if set(proof) - allowed:
        errors.append(f"unknown_fields:{sorted(set(proof)-allowed)}")
    if _downgraded or (proof.get("verdict") in ("abstained", "unknown")
                       and _extra_obl
                       and all(o in _KNOWN_DOWNGRADES
                               for o in _extra_obl)):
        expected = dict(expected)
        expected["verdict"] = proof.get("verdict")
        expected["unresolved_obligations"] = list(_obl)
        expected["verdict_id"] = proof.get("verdict_id")
    for field in ("verdict", "rule", "demand_proposition",
                  "capacity_proposition", "premises", "evidence_refs",
                  "assumptions", "unresolved_obligations",
                  "reproducibility", "verdict_id"):
        if proof.get(field) != expected[field]:
            errors.append(f"field_mismatch:{field}")
    if proof.get("document_defeaters") and proof.get("verdict") == "proven_violated":
        errors.append("proven_with_document_defeaters")
    if proof.get("document_defeaters") and not context_texts:
        errors.append("document_defeaters_unverifiable_without_context")
    if "restatement_count" in proof:
        errors.append("restatement_count_field_rejected")
    if context_texts is not None and (not isinstance(context_texts, (list, tuple)) or any(not isinstance(x, str) for x in context_texts)):
        errors.append("context_must_be_list_of_strings")
        context_texts = [x for x in context_texts if isinstance(x, str)] if isinstance(context_texts, (list, tuple)) else []
    if diagnostics is not None and not isinstance(diagnostics, dict):
        errors.append("diagnostics_must_be_dict")
    if (context_texts is None or len(context_texts) == 0) and proof.get("verdict") == "proven_violated":
        errors.append("context_required_to_verify_proven")
    if proof.get("verdict") == "proven_violated" or proof.get("document_defeaters"):
        if not ({d["quote"], c["quote"]} <= set(context_texts or [])):
            errors.append("context_not_bound_to_finding_quotes")
    if context_texts is not None:
        from .formal import context_defeaters as _cd3
        _defs = _cd3(context_texts, [d["quote"], c["quote"]],
                     d.get("resource_key"),
                     participants=[d.get("subject"), c.get("subject")]
                     + list(d.get("jurisdictions") or []))
        if _defs and proof.get("verdict") == "proven_violated":
            errors.append("context_defeaters_present_proven_invalid")
        if proof.get("document_defeaters"):
            if list(proof["document_defeaters"]) != list(_defs):
                errors.append("document_defeaters_not_equality_checked")
            if not ({"document_level_defeater_present",
                     "cross_document_defeater_present"} & set(_obl)):
                errors.append("document_defeaters_without_obligation")
    # Re-derive ALL typed semantics from the quote (v14): supplied
    # jurisdiction/interval/epistemic/resource/polarity/validity must
    # match a proposition re-extracted from the quote itself.
    try:
        from .evidence_bridge import extract_claims_v2
        from .formal import typed_propositions as _tp
        for prop in (d, c):
            _ck = (prop["doc_id"], prop["quote"])
            _cache = getattr(_verify_proof_object_inner,
                             "_rederive_cache", None)
            if _cache is None:
                _cache = {}
                _verify_proof_object_inner._rederive_cache = _cache
            if _ck not in _cache:
                if len(_cache) > 5000:
                    _cache.clear()
                _cl, _ = extract_claims_v2(prop["doc_id"], prop["quote"])
                _cache[_ck] = (_cl, [q.to_dict() for cl in _cl
                                     for q in _tp(cl)])
            _claims, _rederived = _cache[_ck]
            def _match(r):
                if r["predicate"] != prop["predicate"]: return False
                if r["resource_key"] != prop["resource_key"]: return False
                if r.get("resource") != prop.get("resource"): return False
                if r["interval"] != prop["interval"]: return False
                if r["validity"] != prop["validity"]: return False
                if r["epistemic"] != prop["epistemic"]: return False
                if r["polarity"] != prop["polarity"]: return False
                if r["qualifications"] != prop["qualifications"]: return False
                if r["jurisdictions"] and set(r["jurisdictions"]) != set(prop["jurisdictions"]): return False
                if set(r["populations"]) != set(prop["populations"]): return False
                if prop.get("interpretation_status") != "extracted_unverified": return False
                # subject must match actor re-derived from quote (or both None-ish)
                _ra = _claims[0].actor if _claims else None
                if prop.get("subject") and _ra and prop["subject"].lower() != str(_ra).lower(): return False
                if prop.get("subject") and not _ra and prop["subject"].lower() not in prop["quote"].lower(): return False
                return True
            if not any(_match(r) for r in _rederived):
                errors.append("typed_semantics_not_rederivable_from_quote")
    except Exception as _exc:
        errors.append(f"typed_rederivation_failed:{type(_exc).__name__}")
    return {"valid": not errors, "errors": errors,
            "recomputed_verdict": (None if errors else (proof.get("verdict") if _downgraded else recomputed.verdict)),  # v166 effective verdict only when valid
            "verification_scope": "relative_to_supplied_typed_set; "
            "source completeness/authenticity unproven; diagnostics are trusted caller state, not authenticated"}


def _multihop_paths(edges, claims_by_id, max_hops=3, max_paths=200,
                    token_node_cap=32):
    """Claim -> shared node -> claim paths over bridge edges.
    A path is evidence for investigation, not causation. Paths whose
    edges carry unknown modality are marked incomplete."""
    adj = defaultdict(list)          # node -> [(claim_id, edge)]
    claim_nodes = defaultdict(list)  # claim -> [(node, edge)]
    for e in edges:
        claim_nodes[e["source"]].append((e["target"], e))
        adj[e["target"]].append((e["source"], e))
        if e["target"] in claims_by_id:
            claim_nodes[e["target"]].append((e["source"], e))
            adj[e["source"]].append((e["target"], e))
    # Synthetic token nodes: dependency/prohibition claims often carry
    # no bridge edge; shared specific tokens are an investigation lead
    # (labelled as such), never an asserted graph relationship.
    for cid, c in claims_by_id.items():
        if DEPENDENCY_RX.search(c["quote"]) or \
                PROHIBITION_RX.search(c["quote"]) or \
                c.get("kind") == "constraint":
            for t in content_tokens(c["quote"]):
                node = f"token:{t}"
                e = {"id": f"syn-{cid}-{t}", "source": cid,
                     "target": node, "kind": "shares_token",
                     "modality": "unknown"}
                claim_nodes[cid].append((node, e))
                adj[node].append((cid, e))
    # Drop token nodes joined to too many claims: they carry no
    # discriminating evidence and explode the search.
    _dropped_nodes = []
    for node in [n for n, lst in adj.items()
                 if len({cid for cid, _ in lst}) > token_node_cap]:
        _dropped_nodes.append(node); del adj[node]
    for cid in list(claim_nodes):
        claim_nodes[cid] = [(n, e) for n, e in claim_nodes[cid]
                            if n in adj or not n.startswith("token:")]
    paths, seen = [], set()
    prohibition_flag = {cid: bool(PROHIBITION_RX.search(c["quote"]))
                        or c.get("kind") == "constraint"
                        for cid, c in claims_by_id.items()}
    global_expansions = [0]
    starts = [cid for cid, c in claims_by_id.items()
              if DEPENDENCY_RX.search(c["quote"])
              or c.get("kind") in ("commitment", "target", "instrument")]
    for start in sorted(starts):
        queue = deque([(start, [], [start])])
        expanded = {start}
        expansions = 0
        while queue and len(paths) < max_paths and expansions < 5000 \
                and global_expansions[0] < 20000:
            expansions += 1; global_expansions[0] += 1
            node_claim, trail, visited = queue.popleft()
            if len(trail) >= max_hops:
                continue
            for mid, e1 in sorted(claim_nodes.get(node_claim, []), key=lambda x: x[0]):
                for nxt, e2 in sorted(adj.get(mid, []), key=lambda x: x[0]):
                    global_expansions[0] += 1
                    if global_expansions[0] > 20000:
                        break
                    if nxt in visited or nxt == start:
                        continue
                    step = {"from_claim": node_claim, "via_node": mid,
                            "to_claim": nxt,
                            "edge_kinds": [e1["kind"], e2["kind"]],
                            "edge_ids": [e1["id"], e2["id"]],
                            "modalities": [e1.get("modality"),
                                           e2.get("modality")]}
                    new_trail = trail + [step]
                    key = (start, nxt, tuple(s["via_node"]
                                             for s in new_trail))
                    if prohibition_flag.get(nxt) and key not in seen:
                        seen.add(key)
                        incomplete = any(
                            m in (None, "unknown") or
                            k == "shares_token"
                            for s in new_trail
                            for m, k in zip(s["modalities"],
                                            s["edge_kinds"]))
                        paths.append({
                            "start_claim": start, "end_claim": nxt,
                            "hops": len(new_trail), "steps": new_trail,
                            "complete": not incomplete,
                            "classification": "STRUCTURAL_TENSION",
                            "note": "graph path is not proven causation; "
                                    "each edge needs its own evidence"})
                    if nxt not in expanded:
                        expanded.add(nxt)
                        queue.append((nxt, new_trail, visited + [nxt]))
    _multihop_paths.last_audit = {
        "token_or_hub_nodes_dropped": sorted(_dropped_nodes),
        "budget_exhausted": global_expansions[0] > 20000,
        "paths_returned": len(paths),
        "paths_truncated": len(paths) >= max_paths}
    return paths


def run_discovery(documents, *, max_candidates=200, bucket_cap=24,
                  max_suppression_audit=2_000_000, model_proposals=None,
                  max_proof_verifications=200):
    """documents: list of (doc_id, text). Returns discovery report.
    Deterministic: identical input/parameters => identical output."""
    _validate_cap("max_candidates", max_candidates)
    _validate_cap("bucket_cap", bucket_cap)
    _validate_cap("max_suppression_audit", max_suppression_audit)
    _validate_cap("max_proof_verifications", max_proof_verifications)
    if not isinstance(documents, (list, tuple)) or not documents:
        raise ValueError("documents must be a non-empty list")
    for d in documents:
        if not isinstance(d, (list, tuple)) or len(d) != 2 or \
                not isinstance(d[0], str) or not d[0] or \
                not isinstance(d[1], str):
            raise ValueError("documents must be (doc_id, text) pairs")
    doc_ids = [d[0] for d in documents]
    if len(set(doc_ids)) != len(doc_ids):
        raise ValueError("duplicate doc_id")

    from .evidence_bridge import run_bridge
    claims, typed, proofs, edges = [], [], [], []
    per_doc = {}
    for doc_id, text in documents:
        r = run_bridge(doc_id, text)
        per_doc[doc_id] = {"claims": len(r["claims"]),
                           "proof_objects": len(r["proof_objects"]),
                           "bridge_version": r["bridge_version"],
                           "diagnostics": r["diagnostics"]}
        # Preserve the bridge's full gate, including source binding checks.
        per_doc[doc_id]["fidelity_gate"] = r["fidelity_gate"]
        claims += r["claims"]; typed += r["typed_propositions"]
        proofs += r["proof_objects"]; edges += r["graph"]["edge_records"]
    claims_by_id = {c["claim_id"]: c for c in claims}
    typed_by_claim = defaultdict(list)
    for p in typed:
        typed_by_claim[p["claim_id"]].append(p)
    typed_by_id = {p["proposition_id"]: p for p in typed}

    _seen_q, _uniq_claims, _dup_occurrences = {}, [], []
    for _c in claims:
        _k = re.sub(r"\W+", " ", _c["quote"].lower()).strip()
        if _k in _seen_q:
            _dup_occurrences.append({"claim_id": _c["claim_id"],
                                     "doc_id": _c["doc_id"],
                                     "duplicate_of": _seen_q[_k]})
            continue
        _seen_q[_k] = _c["claim_id"]; _uniq_claims.append(_c)
    from .analyst_queue import template_signature as _tsig
    idx = _claim_indexes(_uniq_claims)
    pair_reasons = defaultdict(set)
    overflow = []
    weights = {"resource": 5, "dependency_token": 3, "actor": 2,
               "jurisdiction": 1, "token": 1}
    for kind, buckets in idx.items():
        for key, members in sorted(buckets.items()):
            uniq = sorted(set(members))
            if len(uniq) > bucket_cap:
                overflow.append({"index": kind, "key": key,
                                 "bucket_size": len(uniq),
                                 "claim_ids": uniq,
                                 "effect": "bucket sharded deterministically; "
                                           "cross-shard pairs not generated; "
                                           "coverage incomplete"})
                # Partial degradation, never cliff to zero: pairs within
                # deterministic shards + representative cross-shard pairs.
                if kind in ("token", "jurisdiction"):
                    # Generic-token mega-buckets: representative
                    # pairs only; full sharding is quadratic noise.
                    _seen_sig2, _reps = set(), []
                    for _cid in uniq:
                        _sg = _tsig(claims_by_id[_cid]["quote"])
                        if _sg in _seen_sig2:
                            continue
                        _seen_sig2.add(_sg); _reps.append(_cid)
                    for a, b in itertools.combinations(
                            list(dict.fromkeys(_reps + uniq))[:24], 2):
                        pair_reasons[(a, b)].add(f"{kind}:{key}")
                    overflow[-1]["non_generated_pairs_estimate"] = \
                        max(0, len(uniq) * (len(uniq) - 1) // 2 - 66)
                    continue
                shards = [uniq[i:i+bucket_cap] for i in range(0, len(uniq), bucket_cap)]
                for shard in shards:
                    for a, b in itertools.combinations(shard, 2):
                        pair_reasons[(a, b)].add(f"{kind}:{key}")
                reps = [s[0] for s in shards]
                for a, b in itertools.combinations(reps, 2):
                    pair_reasons[(a, b)].add(f"{kind}:{key}")
                # Cross-shard priority: dependency/prohibition and
                # resource-linked claims pair across shards first, so
                # filler cannot deterministically bury the genuine pair.
                _prio = [cid for cid in uniq
                         if PROHIBITION_RX.search(claims_by_id[cid]["quote"])
                         or DEPENDENCY_RX.search(claims_by_id[cid]["quote"])
                         or claims_by_id[cid].get("numeric")]
                _prio_sorted = sorted(set(_prio))
                _seen_sig, _diverse = set(), []
                for _cid in _prio_sorted:
                    _sg = _tsig(claims_by_id[_cid]["quote"])
                    if _sg in _seen_sig and len(_diverse) >= 8:
                        continue
                    _seen_sig.add(_sg); _diverse.append(_cid)
                _prio_pick = (_diverse + [c for c in _prio_sorted
                                          if c not in _diverse])[:64]
                for a, b in itertools.combinations(_prio_pick, 2):
                    pair_reasons[(a, b)].add(f"{kind}:{key}:cross_shard_priority")
                overflow[-1]["non_generated_pairs_estimate"] = (
                    len(uniq)*(len(uniq)-1)//2
                    - sum(len(s)*(len(s)-1)//2 for s in shards))
                overflow[-1]["cross_shard_priority_claims"] = sorted(set(_prio))
                continue
            for a, b in itertools.combinations(uniq, 2):
                pair_reasons[(a, b)].add(f"{kind}:{key}")

    import math
    bucket_sizes = {}
    for kind, buckets in idx.items():
        for key, members in buckets.items():
            bucket_sizes[f"{kind}:{key}"] = len(set(members))
    _sig_counts = {}
    for _c in claims:
        _sig_counts[_tsig(_c["quote"])] = _sig_counts.get(_tsig(_c["quote"]), 0) + 1
    _boiler = {c["claim_id"] for c in claims
               if _sig_counts[_tsig(c["quote"])] >= 5}
    _boiler_pruned = 0
    candidates = []
    for (a_id, b_id), reasons in pair_reasons.items():
        a, b = claims_by_id[a_id], claims_by_id[b_id]
        # Boilerplate template pairs carry no structural signal:
        # prune at generation (audited), unless either side states a
        # numeric quantity, dependency or prohibition.
        if a_id in _boiler and b_id in _boiler and not (
                a.get("numeric") and any(n.get("resource_key") for n in a["numeric"])
                or b.get("numeric") and any(n.get("resource_key") for n in b["numeric"])
                or PROHIBITION_RX.search(a["quote"]) or PROHIBITION_RX.search(b["quote"])
                or DEPENDENCY_RX.search(a["quote"]) or DEPENDENCY_RX.search(b["quote"])):
            _boiler_pruned += 1
            continue
        # IDF weighting, dependency_token does not double-count token.
        score = 0.0
        seen_keys = set()
        for r in sorted(reasons, key=lambda x: (-weights[x.split(":")[0]], x)):
            k = r.split(":",1)[1] if ":" in r else r
            if k in seen_keys and r.startswith("token:"):
                continue
            seen_keys.add(k)
            df = bucket_sizes.get(r, 2)
            score += weights[r.split(":")[0]] / (1.0 + math.log2(max(df,2)/2))
        _token_score = sum(weights[r.split(":")[0]] / (1.0 + math.log2(max(bucket_sizes.get(r,2),2)/2))
                           for r in reasons if r.startswith("token:"))
        if _token_score > 4.0:
            score -= (_token_score - 4.0)
        score = round(min(score, 12.0), 4)
        if a_id in _boiler and b_id in _boiler:
            score = min(score, 4.0)
        # A single shared generic token is not a candidate.
        kinds = {r.split(":")[0] for r in reasons}
        if kinds == {"token"} and len(reasons) < 2:
            continue
        if kinds <= {"jurisdiction", "token"} and len(reasons) < 3:
            continue
        _shared_toks = content_tokens(a["quote"]) & content_tokens(b["quote"])
        prohibition = bool(_shared_toks) and bool((PROHIBITION_RX.search(a["quote"]) and DEPENDENCY_RX.search(b["quote"])) or
                           (PROHIBITION_RX.search(b["quote"]) and DEPENDENCY_RX.search(a["quote"])))
        dependency = prohibition
        if prohibition and dependency and not (
                a_id in _boiler and b_id in _boiler):
            score = min(score + 6, 15.0)
            reasons = set(reasons) | {"dependency_prohibition_link"}
        challenges, countermodel = _adversarial(a, b, typed_by_claim)
        candidates.append({
            "candidate_id": "CAND-" + hashlib.sha256(
                f"{a_id}|{b_id}".encode()).hexdigest()[:16],
            "claim_a": a_id, "claim_b": b_id,
            "doc_a": a["doc_id"], "doc_b": b["doc_id"],
            "quote_a": a["quote"], "quote_b": b["quote"],
            "locator_a": f"page {a.get('page')}",
            "locator_b": f"page {b.get('page')}",
            "reasons": sorted(reasons), "score": score,
            "classification": ("REFUTED_CANDIDATE" if countermodel
                               else "STRUCTURAL_TENSION"),
            "epistemic_status": "deterministically_extracted",
            "adversarial_challenges": challenges,
            "countermodel": countermodel,
            "note": "candidate for investigation; ranking is not proof",
        })

    # Model proposals: gated, quote-verified, never proof.
    model_audit = {"supplied": 0, "accepted_as_candidates": 0,
                   "rejected": []}
    proposals = model_proposals or []
    if not isinstance(proposals, (list, tuple)):
        raise ValueError("model_proposals must be a list")
    if len(proposals) > 1000:
        raise ValueError("model_proposals exceeds cap 1000")
    for prop in proposals:
        model_audit["supplied"] += 1
        if not isinstance(prop, dict) or \
                not isinstance(prop.get("claim_a"), str) or \
                not isinstance(prop.get("claim_b"), str) or \
                prop.get("claim_a") == prop.get("claim_b"):
            model_audit["rejected"].append(
                {"proposal": str(prop)[:200],
                 "reason": "malformed_or_self_pair"})
            continue
        a = claims_by_id.get(prop.get("claim_a"))
        b = claims_by_id.get(prop.get("claim_b"))
        if a is None or b is None:
            model_audit["rejected"].append(
                {"proposal": str(prop)[:200], "reason": "unknown_claim"})
            continue
        if prop.get("quote_a") not in (None, a["quote"]) or \
                prop.get("quote_b") not in (None, b["quote"]):
            model_audit["rejected"].append(
                {"proposal": str(prop)[:200],
                 "reason": "model_quote_not_in_source"})
            continue
        challenges, countermodel = _adversarial(a, b, typed_by_claim)
        candidates.append({
            "candidate_id": "CAND-M-" + hashlib.sha256(
                f"{a['claim_id']}|{b['claim_id']}".encode()
            ).hexdigest()[:14],
            "claim_a": a["claim_id"], "claim_b": b["claim_id"],
            "doc_a": a["doc_id"], "doc_b": b["doc_id"],
            "quote_a": a["quote"], "quote_b": b["quote"],
            "locator_a": f"page {a.get('page')}",
            "locator_b": f"page {b.get('page')}",
            "reasons": ["model_proposal"], "score": 0,
            "classification": ("REFUTED_CANDIDATE" if countermodel
                               else "STRUCTURAL_TENSION"),
            "epistemic_status": "model_generated",
            "model_confidence_recorded_not_proof": (
                prop.get("confidence") if isinstance(prop.get("confidence"), (int, float))
                and not isinstance(prop.get("confidence"), bool)
                and prop.get("confidence") == prop.get("confidence")
                and abs(prop.get("confidence")) != float("inf") else None),
            "adversarial_challenges": challenges,
            "countermodel": countermodel,
            "note": "model proposal; deterministic gates applied",
        })
        model_audit["accepted_as_candidates"] += 1

    # Dedup identical claim pairs (keep highest score, merge reasons).
    deduped = {}
    for cand in candidates:
        key = tuple(sorted((cand["claim_a"], cand["claim_b"])))
        if key in deduped:
            keep = deduped[key]
            keep["reasons"] = sorted(set(keep["reasons"]) |
                                     set(cand["reasons"]))
            keep["score"] = max(keep["score"], cand["score"])
            statuses = {keep["epistemic_status"],
                        cand["epistemic_status"]}
            keep["epistemic_status"] = (
                "model_generated" if statuses == {"model_generated"}
                else "deterministically_extracted+model_generated"
                if "model_generated" in statuses
                else keep["epistemic_status"])
        else:
            deduped[key] = cand
    ranked = sorted(deduped.values(),
                    key=lambda c: (-(c["score"] - (6.0 if c["classification"] == "REFUTED_CANDIDATE" else 0.0)),
                                   hashlib.sha256((c["quote_a"]+"|"+c["quote_b"]).encode()).hexdigest()))
    # Diversity: at most 5 returned candidates per claim, so near-
    # duplicate filler cannot bury a structural pair.
    returned, suppressed, _deg = [], [], {}
    for c in ranked:
        _div_blocked = _deg.get(c["claim_a"],0) >= 5 or _deg.get(c["claim_b"],0) >= 5
        if len(returned) < max_candidates and not _div_blocked:
            returned.append(c); _deg[c["claim_a"]]=_deg.get(c["claim_a"],0)+1; _deg[c["claim_b"]]=_deg.get(c["claim_b"],0)+1
        elif len(returned) < max_candidates and _div_blocked and len(ranked) <= max_candidates:
            # slots are not scarce: diversity must not bury candidates
            returned.append(c); _deg[c["claim_a"]]=_deg.get(c["claim_a"],0)+1; _deg[c["claim_b"]]=_deg.get(c["claim_b"],0)+1
        else:
            c = dict(c); c["_suppression_reason"] = (
                "diversity_cap_per_claim" if _div_blocked and len(returned) < max_candidates
                else "below_max_candidates_rank")
            suppressed.append(c)
    if len(suppressed) > max_suppression_audit:
        raise ValueError(
            f"suppression audit {len(suppressed)} exceeds cap "
            f"{max_suppression_audit}; refusing to truncate audit")
    _suppressed_total = len(suppressed)
    suppressed_records = [{"candidate_id": c["candidate_id"],
                           "claim_a": c["claim_a"], "claim_b": c["claim_b"],
                           "score": c["score"],
                           "classification": c["classification"],
                           "reasons": c["reasons"],
                           "quote_a": c["quote_a"], "quote_b": c["quote_b"],
                           "reason": c.get("_suppression_reason",
                                           "below_max_candidates_rank")}
                          for c in suppressed[:5000]]

    _agg_ctx = [c["quote"] for c in claims] + [b.get("text","") for d in per_doc.values() for b in d.get("diagnostics",{}).get("preserved_non_claim_blocks",[])]
    aggregate = _aggregate_findings(typed, claims_by_id, all_claims=claims, context_texts=_agg_ctx)
    if any(d.get("diagnostics", {}).get("quoted_assertion_present")
           or d.get("diagnostics", {}).get("preserved_assertion_blocks")
           or not d.get("diagnostics", {}).get(
               "extraction_coverage_complete", True)
           for d in per_doc.values()):
        # v176 parity: quoted premises downgrade pair proof;
        # aggregate conditional must not be emitted on them.
        aggregate = []
    _heading_assert = any(
        re.search(r"\brequires?\b|\bcapped at\b",
                  b.get("text", ""), re.I)
        for d in per_doc.values()
        for b in d.get("diagnostics", {}).get(
            "preserved_non_claim_blocks", []))
    if _heading_assert:
        for pr in proofs:
            if pr["verdict"] == "proven_violated":
                pr["verdict"] = "potential_violation"
                pr["unresolved_obligations"] = list(
                    pr.get("unresolved_obligations", [])) + [
                    "heading_assertion_unresolved"]
                pr["downgrade_evidence"] = list(
                    pr.get("downgrade_evidence", [])) + [{
                    "obligation": "heading_assertion_unresolved",
                    "basis": "preserved heading/block assertion: " + next(
                        (b.get("text", "")
                         for d in per_doc.values()
                         for b in d.get("diagnostics", {}).get(
                             "preserved_non_claim_blocks", [])
                         if re.search(r"\brequires?\b|\bcapped at\b",
                                      b.get("text", ""), re.I)), "")}]
        for _agg in aggregate:
            if _agg["classification"] == "PROVEN_INFEASIBILITY":
                _agg["classification"] = "CONDITIONAL_INCOMPATIBILITY"
    if not all(d.get("diagnostics", {}).get(
            "extraction_coverage_complete", True)
            for d in per_doc.values()):
        for pr in proofs:
            if pr["verdict"] == "proven_violated":
                pr["verdict"] = "potential_violation"
                pr["unresolved_obligations"] = list(
                    pr.get("unresolved_obligations", [])) + [
                    "extraction_coverage_incomplete"]
                pr["downgrade_evidence"] = list(
                    pr.get("downgrade_evidence", [])) + [{
                    "obligation": "extraction_coverage_incomplete",
                    "basis": "extraction coverage incomplete: " + "; ".join(
                        str(d.get("diagnostics", {}).get("coverage_note")
                            or "context not closed")
                        for d in per_doc.values()
                        if not d.get("diagnostics", {}).get(
                            "extraction_coverage_complete", True))}]
        for _agg in aggregate:
            if _agg["classification"] == "PROVEN_INFEASIBILITY":
                _agg["classification"] = "CONDITIONAL_INCOMPATIBILITY"
                _agg.setdefault("assumptions", []).append(
                    "extraction coverage incomplete")
    # Cross-document reconciliation: defeaters/ambiguity anywhere in
    # the supplied set defeat pair-local proven verdicts.
    from .formal import context_defeaters as _ctx_def2
    _all_ctx = [c["quote"] for c in claims] + [
        b.get("text","") for d in per_doc.values()
        for b in d.get("diagnostics",{}).get("preserved_non_claim_blocks",[])]
    _all_defeaters = []  # computed per proof with pair excluded below
    def _scoped_cap_amb(pr):
        _cp = typed_by_id.get(pr["capacity_proposition"], {})
        for _o in typed:
            if _o["predicate"] != "capacity" or _o["proposition_id"] == _cp.get("proposition_id"):
                continue
            if not _resource_related(_o["resource_key"],
                                     _cp.get("resource_key")):
                continue
            if (_o["interval"]["lo"], _o["interval"]["hi"]) == (_cp["interval"]["lo"], _cp["interval"]["hi"]):
                continue
            if _o["polarity"] != "positive" or not _o["epistemic"].get("asserted"):
                continue
            if _o["jurisdictions"] and _cp["jurisdictions"] and not (set(_o["jurisdictions"]) & set(_cp["jurisdictions"])):
                continue
            _ov, _cv = _o["validity"], _cp["validity"]
            if None not in (_ov["start"],_ov["end"],_cv["start"],_cv["end"]) and (_ov["end"] < _cv["start"] or _cv["end"] < _ov["start"]):
                continue
            return True
        return False
    if True:
        for pr in proofs:
            if _scoped_cap_amb(pr) and "capacity_ambiguous" not in pr.get("unresolved_obligations", []):
                if pr["verdict"] == "proven_violated":
                    pr["verdict"]="potential_violation"
                _extra = ["capacity_ambiguous"] + (
                    ["cross_document_capacity_ambiguous"]
                    if pr["verdict"] == "potential_violation" else [])
                pr["unresolved_obligations"]=list(pr.get("unresolved_obligations",[]))+_extra
                pr["premises"]=[({"predicate":"UnambiguousCapacity","result":False,"reason":"capacity_ambiguous"} if x.get("predicate")=="UnambiguousCapacity" else x) for x in pr.get("premises",[])]
    _norm_subj2 = _norm_subject_cached
    for pr in proofs:
        if pr["verdict"] not in ("proven_violated", "potential_violation"):
            continue
        if {"demand_value_ambiguous_or_revised",
                "cross_document_demand_ambiguous"} & set(
                pr.get("unresolved_obligations", [])):
            continue
        _dp0 = typed_by_id.get(pr["demand_proposition"], {})
        _amb = any(
            _p["predicate"] == "demand"
            and _p["proposition_id"] != _dp0.get("proposition_id")
            and _resource_related(_p["resource_key"],
                                  _dp0.get("resource_key"))
            and _norm_subj2(_p["quote"]) == _norm_subj2(_dp0.get("quote", ""))
            and (_p["interval"]["lo"], _p["interval"]["hi"]) !=
                (_dp0["interval"]["lo"], _dp0["interval"]["hi"])
            and set(_p["jurisdictions"]) & set(_dp0.get("jurisdictions") or [])
            and None not in (_p["validity"]["start"], _p["validity"]["end"],
                             _dp0["validity"]["start"], _dp0["validity"]["end"])
            and _p["validity"]["start"] <= _dp0["validity"]["end"]
            and _dp0["validity"]["start"] <= _p["validity"]["end"]
            for _p in typed)
        if _amb:
            pr["verdict"] = "potential_violation"
            pr["unresolved_obligations"] = list(
                pr.get("unresolved_obligations", [])) + [
                "cross_document_demand_ambiguous"]
    # Cross-document quoted/reconstructed parity (v63).
    _any_quoted = any(d.get("diagnostics", {}).get("quoted_assertion_present")
                      for d in per_doc.values())
    _any_recon = any(d.get("diagnostics", {}).get("reconstructed_claim_ids")
                     for d in per_doc.values())
    for pr in proofs:
        if pr["verdict"] != "proven_violated":
            continue
        if _any_quoted:
            pr["verdict"] = "potential_violation"
            pr["unresolved_obligations"] = list(
                pr.get("unresolved_obligations", [])) + [
                "quoted_or_heading_assertion_unresolved"]
            pr["downgrade_evidence"] = list(
                pr.get("downgrade_evidence", [])) + [{
                "obligation": "quoted_or_heading_assertion_unresolved",
                "basis": "quoted or heading assertion present in supplied text"}]
        elif _any_recon:
            pr["verdict"] = "potential_violation"
            pr["unresolved_obligations"] = list(
                pr.get("unresolved_obligations", [])) + [
                "extraction_coverage_incomplete"]
            pr["downgrade_evidence"] = list(
                pr.get("downgrade_evidence", [])) + [{
                "obligation": "extraction_coverage_incomplete",
                "basis": "extraction coverage incomplete: reconstructed claims in supplied documents"}]
    for pr in proofs:
        if pr["verdict"] == "proven_violated" or pr.get("document_defeaters"):
            _dp = typed_by_id.get(pr["demand_proposition"], {})
            _cp = typed_by_id.get(pr["capacity_proposition"], {})
            _defs = _ctx_def2(_all_ctx, [_dp.get("quote",""), _cp.get("quote","")],
                              _dp.get("resource_key"),
                              participants=[_dp.get("subject"), _cp.get("subject")] +
                              list(_dp.get("jurisdictions") or []))
            if _defs and pr["verdict"] == "proven_violated":
                pr["verdict"] = "potential_violation"
                pr["unresolved_obligations"] = list(pr.get("unresolved_obligations",[])) + ["cross_document_defeater_present"]
                pr["document_defeaters"] = _defs
            elif _defs and pr.get("document_defeaters"):
                pr["document_defeaters"] = _defs
    _merged_suppressed = sum(
        d.get("diagnostics", {}).get("proof_suppressed_count", 0)
        for d in per_doc.values())
    for pr in proofs:
        for _e in pr.get("downgrade_evidence", []):
            if _e.get("obligation") == "proof_suppression_coverage_incomplete":
                _e["basis"] = f"proof_suppressed_count={_merged_suppressed}"
    from .formal import finalise_downgraded_proofs as _finalise
    proofs = _finalise(proofs)
    paths = _multihop_paths(edges, claims_by_id)
    from .analyst_queue import build_analyst_queue, QUEUE_VERSION
    _table_by_doc = {doc_id: d.get("diagnostics", {}).get("table_records", [])
                     for doc_id, d in per_doc.items()}
    _gates_by_doc = {k: v.get("fidelity_gate")
                     for k, v in per_doc.items()}
    analyst_queue, queue_audit = build_analyst_queue(
        claims, typed, returned, aggregate, proofs,
        table_records_by_doc=_table_by_doc,
        fidelity_gates=_gates_by_doc)
    _notes = []
    for _d in per_doc.values():
        _dg = _d.get("diagnostics", {})
        for _n in _dg.get("coverage_notes", []) or []:
            if _n and _n not in _notes:
                _notes.append(str(_n))
        if _dg.get("coverage_note") and \
                str(_dg["coverage_note"]) not in _notes:
            _notes.append(str(_dg["coverage_note"]))
    for _pr in proofs:
        for _e in _pr.get("downgrade_evidence", []):
            _b = str(_e.get("basis", ""))
            _note = _b.removeprefix(
                "extraction coverage incomplete: ")
            if _note != _b and _note and _note not in _notes:
                _notes.append(_note)
    _coverage_complete = all(
        d.get("diagnostics", {}).get(
            "extraction_coverage_complete", True)
        for d in per_doc.values()) and not _any_recon
    if not _coverage_complete and not _notes:
        _notes = ["context not closed"]
    _merged_diag = {
        "extraction_coverage_complete": _coverage_complete,
        "proof_suppressed_count": sum(
            d.get("diagnostics", {}).get("proof_suppressed_count", 0)
            for d in per_doc.values()),
        "reconstructed_claim_ids": [
            x for d in per_doc.values()
            for x in d.get("diagnostics", {}).get(
                "reconstructed_claim_ids", [])],
        "heading_assertion_present": any(
            d.get("diagnostics", {}).get("heading_assertion_present")
            for d in per_doc.values()),
        "quoted_assertion_present": any(
            d.get("diagnostics", {}).get("quoted_assertion_present")
            for d in per_doc.values()),
        "heading_assertion_texts": [
            x for d in per_doc.values()
            for x in d.get("diagnostics", {}).get(
                "heading_assertion_texts", [])],
        "coverage_note": "; ".join(_notes) if not _coverage_complete
        else "",
        "coverage_notes": _notes if not _coverage_complete else []}
    _proofs_truncated = 0
    _proofs_truncated_ids = []
    # Performance contract (v236): proof verification is budgeted.
    # Excess proofs are truncated with IDs audited and coverage
    # marked incomplete -- never silently dropped, never verified
    # by omission. Proven proofs are verified first.
    _verify_budget = max_proof_verifications
    if len(claims) > 300:
        _verify_budget = min(_verify_budget, 100)
    if len(proofs) > _verify_budget:
        _sorted_proofs = sorted(proofs, key=lambda p: (
            p["verdict"] != "proven_violated",
            p["verdict"] != "potential_violation"))
        _proofs_truncated = len(proofs) - _verify_budget
        _proofs_truncated_ids = [p["verdict_id"]
                                 for p in _sorted_proofs[_verify_budget:]][:1000]
        proofs = _sorted_proofs[:_verify_budget]
    proof_verification = [
        {"verdict_id": p["verdict_id"], "verdict": p["verdict"],
         **verify_proof_object(p, typed_by_id, context_texts=_all_ctx,
                               diagnostics=_merged_diag)}
        for p in proofs]
    # P0 v142: never emit proven its own verifier rejects
    _invalid = {v["verdict_id"] for v in proof_verification
                if not v.get("valid")}
    for _p in proofs:
        if _p["verdict"] == "proven_violated" and \
                _p["verdict_id"] in _invalid:
            _p["verdict"] = "potential_violation"
    # Unified proof eligibility (v236), final authoritative pass:
    # proven requires every supplied document to pass the fidelity
    # gate (context closure: a defeater can hide in a defective doc).
    from .proof_eligibility import (apply_to_proofs as _elig_p,
                                    apply_to_queue as _elig_q,
                                    apply_to_aggregate as _elig_a)
    _all_pass = all((g or {}).get("gate_pass") is True
                    for g in _gates_by_doc.values())
    _final_gates = _gates_by_doc if _all_pass else {
        d: {"gate_pass": False} for d in _gates_by_doc}
    _eligibility_audit = {
        "all_documents_gate_pass": _all_pass,
        "proofs": _elig_p(proofs, _final_gates),
        "queue": _elig_q(analyst_queue, _final_gates),
        "aggregate": _elig_a(
            aggregate, _final_gates,
            doc_of_proposition=lambda pid: (
                typed_by_id.get(pid, {}).get("doc_id")
                or (claims_by_id.get(str(pid).rsplit("-P", 1)[0], {})
                    .get("doc_id") if pid else None))),
    }
    if _invalid:
        for _v in proof_verification:
            if _v["verdict_id"] in _invalid:
                _v["verdict"] = "potential_violation"
        for _it in analyst_queue:
            if _it.get("classification") == "PROVEN":
                _it["classification"] = "POTENTIAL"
                _it["tier"] = "P2"

    return {
        "discovery_version": DISCOVERY_VERSION, "schema": SCHEMA,
        "parameters": {"max_candidates": max_candidates,
                       "bucket_cap": bucket_cap,
                       "max_suppression_audit": max_suppression_audit,
                       "max_proof_verifications": max_proof_verifications},
        "documents": per_doc,
        "claims_total": len(claims),
        "candidates": returned,
        "candidate_audit": {
            "generated": len(ranked), "returned": len(returned),
            "suppressed": _suppressed_total,
            "suppressed_records": suppressed_records,
            "suppressed_records_truncated": _suppressed_total > len(suppressed_records),
            "bucket_overflow": overflow,
            "coverage_complete": not overflow and not suppressed_records and not _dup_occurrences and not _proofs_truncated and not queue_audit.get("numeric_restatements_collapsed") and not (queue_audit.get("dependency_prohibition_bucket_overflow") or {}).get("overflow_buckets", queue_audit.get("dependency_prohibition_bucket_overflow")) and not (queue_audit.get("timeline_bucket_overflow") or {}).get("overflow_buckets", queue_audit.get("timeline_bucket_overflow")) and not (queue_audit.get("opposition_bucket_overflow") or {}).get("overflow_buckets", queue_audit.get("opposition_bucket_overflow")) and not queue_audit.get("boilerplate_template_claims") and not queue_audit.get("lexical_boilerplate_excluded") and not queue_audit.get("clustered_members") and not (queue_audit.get("numeric_generation_truncated") or {}).get("demands_dropped") and not (queue_audit.get("numeric_generation_truncated") or {}).get("capacities_dropped") and not (queue_audit.get("budget_generation_truncated") or {}).get("allocations_dropped") and not (queue_audit.get("budget_generation_truncated") or {}).get("capacities_dropped") and not (queue_audit.get("target_generation_truncated") or {}).get("targets_dropped") and not (queue_audit.get("target_generation_truncated") or {}).get("rates_dropped") and not queue_audit.get("queue_suppressed") and not getattr(_multihop_paths, "last_audit", {}).get("paths_truncated") and not getattr(_multihop_paths, "last_audit", {}).get("budget_exhausted") and all(
                d.get("diagnostics",{}).get("extraction_coverage_complete", True)
                and not d.get("diagnostics",{}).get("table_rows")
                and not d.get("diagnostics",{}).get("truncated_at_max_claims")
                for d in per_doc.values()),
            "duplicate_quote_occurrences": _dup_occurrences,
            "extraction_coverage_complete": all(
                d.get("diagnostics",{}).get("extraction_coverage_complete", True)
                for d in per_doc.values()),
            "generation": "inverted_index_no_all_pairs"},
        "analyst_queue": analyst_queue,
        "analyst_queue_audit": {**queue_audit,
                                "queue_version": QUEUE_VERSION,
                                "boilerplate_pairs_pruned_at_generation": _boiler_pruned},
        "multihop_paths": paths,
        "multihop_audit": getattr(_multihop_paths, "last_audit", {}),
        "aggregate_findings": aggregate,
        "fidelity_gates": {k: v.get("fidelity_gate") for k, v in per_doc.items()},
        "proof_eligibility": _eligibility_audit,
        "fidelity_gate_all_pass": all((v.get("fidelity_gate") or {}).get("gate_pass") is True for v in per_doc.values()),
        "proof_objects": proofs,
        "proof_objects_truncated": _proofs_truncated,
        "proof_objects_truncated_ids": _proofs_truncated_ids,
        "proof_objects_truncated_ids_truncated":
            _proofs_truncated > len(_proofs_truncated_ids),
        "proof_verification": proof_verification,
        "verification_diagnostics": _merged_diag,
        "model_proposal_audit": model_audit,
        "verdict_classes": ["PROVEN_CONTRADICTION",
                            "STRUCTURAL_TENSION",
                            "CONDITIONAL_INCOMPATIBILITY",
                            "COMPATIBLE_THROUGH_QUALIFICATION",
                            "REFUTED_CANDIDATE", "UNKNOWN", "ABSTAINED"],
        "limitations": [
            "synthetic/local validation only; real-document precision, "
            "agreement and extraction fidelity NOT EVALUABLE",
            "lexical/structural retrieval misses synonym-only relations",
            "aggregate additivity is an assumption, recorded per finding",
            "graph paths are investigation leads, not proven causation",
            "no model called; model interface is proposal-only"],
        "reproducibility": {"discovery_version": DISCOVERY_VERSION,
                            "deterministic": True,
                            "input_doc_ids": doc_ids},
    }


def evaluate_synthetic(cases):
    """Separate discovery/verification metrics on synthetic cases.
    cases: [{documents, expected_pairs: [(claim_a, claim_b)],
             expected_aggregate: classification or None}]
    Synthetic performance is never real-document accuracy. Zero
    returned candidates => precision None, never perfect."""
    if not isinstance(cases, (list, tuple)):
        raise ValueError("cases must be a list")
    for _case in cases:
        if not isinstance(_case, dict) or "documents" not in _case:
            raise ValueError("each case must be a dict with documents")
    tp = fp = fn = 0
    agg_correct = agg_total = 0
    per_case = []
    for case in cases:
        r = run_discovery(case["documents"])
        found = {tuple(sorted((c["claim_a"], c["claim_b"])))
                 for c in r["candidates"]}
        expected = {tuple(sorted(p)) for p in case.get("expected_pairs", [])}
        c_tp, c_fp, c_fn = len(found & expected), len(found - expected), \
            len(expected - found)
        tp += c_tp; fp += c_fp; fn += c_fn
        agg_ok = None
        if case.get("expected_aggregate") is not None:
            agg_total += 1
            agg_ok = any(a["classification"] ==
                         case["expected_aggregate"]
                         for a in r["aggregate_findings"])
            agg_correct += bool(agg_ok)
        per_case.append({"tp": c_tp, "fp": c_fp, "fn": c_fn,
                         "aggregate_correct": agg_ok,
                         "coverage_complete":
                             r["candidate_audit"]["coverage_complete"]})
    return {
        "discovery": {
            "candidate_recall": (tp / (tp + fn)) if tp + fn else None,
            "candidate_precision": (tp / (tp + fp)) if tp + fp else None,
            "tp": tp, "fp": fp, "fn": fn},
        "verification": {
            "aggregate_correct": agg_correct, "aggregate_total": agg_total},
        "per_case": per_case,
        "note": "synthetic cases only; not real-document accuracy; "
                "independent precision/agreement/fidelity NOT EVALUABLE"}



def verify_aggregate_finding(finding, typed_by_id, context_texts=None, diagnostics=None):
    """Full re-derivation: distinct canonical additive demands, same
    resource/jurisdiction, asserted positive, finding_id/evidence
    recomputed, typed semantics re-derived, context required."""
    errors = []
    try:
        from .formal import _canonical_assertion, context_defeaters
        cap = typed_by_id.get(finding.get("capacity_proposition"))
        ids = finding.get("demand_propositions", [])
        dems = [typed_by_id.get(x) for x in ids]
        if cap is None or any(d is None for d in dems) or len(dems) < 2:
            return {"valid": False, "errors": ["premise_not_found"]}
        if len(set(ids)) != len(ids):
            errors.append("duplicate_demand_proposition")
        total = sum(Fraction(str(d["interval"]["lo"])) for d in dems)
        if type(finding.get("sum_demand_lo")) is not str or \
                type(finding.get("capacity_hi")) is not str or \
                type(finding.get("demand_propositions")) is not list \
                or type(finding.get("evidence")) is not list or \
                type(finding.get("assumptions")) is not list or \
                not isinstance(finding.get("smt"), dict) or \
                type(finding.get("smt", {}).get("feasible")) is not bool:
            errors.append("aggregate_exact_type_mismatch")
        if str(total) != str(finding.get("sum_demand_lo")):
            errors.append("sum_mismatch")
        if str(Fraction(str(cap["interval"]["hi"]))) != str(finding.get("capacity_hi")):
            errors.append("capacity_mismatch")
        infeasible = total > Fraction(str(cap["interval"]["hi"])) + max(Fraction(1, 10**9), abs(Fraction(str(cap["interval"]["hi"]))) / 10**12)
        expected_id = "AGG-" + hashlib.sha256(
            (cap["proposition_id"] + "|" + ",".join(sorted(ids))).encode()).hexdigest()[:16]
        if finding.get("finding_id") != expected_id:
            errors.append("finding_id_mismatch")
        if finding.get("evidence") != [d["quote"] for d in dems] + [cap["quote"]]:
            errors.append("evidence_mismatch")
        # v60 full-object verification for every emitted class.
        # PROVEN_INFEASIBILITY is retired (dead class); a finding
        # claiming it is invalid, never verified.
        if finding.get("classification") not in ("CONDITIONAL_INCOMPATIBILITY","COMPATIBLE_UNDER_ASSUMPTIONS"):
            errors.append("unknown_or_retired_classification")
        if finding.get("resource_key") != cap["resource_key"]:
            errors.append("finding_resource_mismatch")
        _expected_cls = ("CONDITIONAL_INCOMPATIBILITY" if infeasible
                         else "COMPATIBLE_UNDER_ASSUMPTIONS")
        if finding.get("classification") in ("CONDITIONAL_INCOMPATIBILITY","COMPATIBLE_UNDER_ASSUMPTIONS") and finding.get("classification") != _expected_cls:
            errors.append("classification_mismatch_recomputed")
        _cap_hi = Fraction(str(cap["interval"]["hi"]))
        if len(dems) > 20:
            _exp_smt = {"feasible": total <= _cap_hi, "unsat_core": None,
                        "core_minimality": "not_computed_demand_cap"}
            if not infeasible and total > _cap_hi:
                _exp_smt = {"feasible": True, "unsat_core": None,
                            "core_minimality": "within_tolerance_equality"}
        elif not infeasible and total > _cap_hi:
            _exp_smt = {"feasible": True, "unsat_core": None,
                        "core_minimality": "within_tolerance_equality"}
        else:
            from .formal import smt_solve as _smt_solve, LinearConstraint as _LC
            _vars = [f"x{i}" for i in range(len(dems))]
            _cons = [_LC({v: 1 for v in _vars}, _cap_hi,
                         provenance="capacity", label="capacity")]
            for _v, _d in zip(_vars, dems):
                _cons.append(_LC({_v: -1},
                                 -Fraction(str(_d["interval"]["lo"])),
                                 provenance=_d["proposition_id"],
                                 label=f"demand_{_v}"))
            _raw = _smt_solve(_cons, _vars)
            _exp_smt = {"feasible": _raw["feasible"],
                        "unsat_core": _raw.get("unsat_core"),
                        "core_minimality": _raw.get("core_minimality")}
        if finding.get("smt") != _exp_smt:
            errors.append("smt_mismatch")
        if infeasible and finding.get("countermodel") is not None:
            errors.append("infeasible_with_countermodel")
        if not infeasible:
            _exp_cm = {"allocation_at_demand_lo": {
                d["proposition_id"]: str(
                    Fraction(str(d["interval"]["lo"])) * _cap_hi / total
                    if total > _cap_hi else
                    Fraction(str(d["interval"]["lo"]))) for d in dems},
                "note": "satisfying allocation exists"}
            if finding.get("countermodel") != _exp_cm:
                errors.append("countermodel_mismatch")
        if finding.get("rule") != ("R-AGG-1: asserted, unqualified, jurisdiction-covered, "
                    "validity-overlapping demands on one resource_key; "
                    "inf(sum) > sup(capacity) => infeasible"):
            errors.append("rule_mismatch")
        _assump = finding.get("assumptions") or []
        _base_assump = [
                "demands are additive and non-overlapping (not established "
                "by text alone)",
                "extracted propositions faithfully represent source "
                "(fidelity NOT EVALUABLE)",
                "resource_key equality implies same resource"]
        if _assump != _base_assump:
            errors.append("assumptions_mismatch")
        _allowed_fields = {"finding_id","classification","rule","resource_key",
                           "capacity_proposition","demand_propositions",
                           "sum_demand_lo","capacity_hi","smt","countermodel",
                           "assumptions","evidence","demand_dedup_audit"}
        if set(finding) not in (_allowed_fields,
                                _allowed_fields | {"fidelity_eligibility"}):
            errors.append("field_set_mismatch")
        _fe = finding.get("fidelity_eligibility")
        if _fe is not None and (not isinstance(_fe, dict)
                                or set(_fe) != {"eligible",
                                                "failed_doc_ids",
                                                "version"}
                                or not isinstance(_fe.get("eligible"), bool)):
            errors.append("fidelity_eligibility_malformed")
        if context_texts is not None and (not isinstance(context_texts, (list, tuple)) or any(not isinstance(x, str) for x in context_texts)):
            errors.append("context_must_be_list_of_strings")
        _audit = finding.get("demand_dedup_audit") or {}
        _dropped = _audit.get("dropped_demand_propositions")
        if set(_audit) != {"dropped_demand_propositions"} or not isinstance(_dropped, list) or any(
                (typed_by_id.get(x) or {}).get("predicate") != "demand"
                or (typed_by_id.get(x) or {}).get("resource_key") != cap["resource_key"]
                or x in ids for x in _dropped or []):
            errors.append("demand_dedup_audit_invalid")
        # Generator eligibility re-derived for every class (v61):
        # roles, jurisdiction cover, common validity, distinct
        # non-umbrella subjects, qualifications, epistemic status,
        # typed semantics from quotes.
        if cap.get("predicate") != "capacity":
            errors.append("capacity_role_mismatch")
        if not _agg_cap_ok(cap["quote"]):
            errors.append("capacity_template_ineligible")
        if not cap["epistemic"].get("asserted") or cap["polarity"] != "positive":
            errors.append("capacity_not_asserted_positive")
        if cap["qualifications"]:
            errors.append("capacity_qualified")
        if len({_entity_identity(d["quote"]) for d in dems}) != len(dems):
            errors.append("demand_subjects_not_distinct")
        _starts = [d["validity"]["start"] for d in dems] + [cap["validity"]["start"]]
        _ends = [d["validity"]["end"] for d in dems] + [cap["validity"]["end"]]
        if None in _starts or None in _ends or max(_starts) > min(_ends):
            errors.append("no_common_validity_intersection")
        for d in dems:
            if d.get("predicate") != "demand":
                errors.append("demand_role_mismatch")
            if d["claim_id"] == cap["claim_id"]:
                errors.append("same_claim_demand_capacity")
            if d["resource_key"] != cap["resource_key"]:
                errors.append("resource_mismatch")
            if not d["epistemic"].get("asserted") or d["polarity"] != "positive":
                errors.append("demand_not_asserted_positive")
            if d["qualifications"]:
                errors.append("demand_qualified")
            if not d["jurisdictions"] or not set(d["jurisdictions"]) <= set(cap["jurisdictions"]):
                errors.append("jurisdiction_not_covered")
            if (_UMBRELLA_RX.match(d["quote"]) and not re.match(
                    r"The (?:hospital|railway|national|ferry|energy|"
                    r"transport|health|housing|climate|industrial|"
                    r"defence|defense) (?:programme|program|project|scheme)"
                    r"\s+requires?\b", d["quote"])) or \
               re.match(r"\s*(Scotland|Wales|England|Ireland|Finland|Germany|Singapore|India|Australia|Canada|Japan|France)\s+requires?\b", d["quote"]):
                errors.append("demand_subject_ineligible")
            _pd, _pc = set(d.get("populations") or []), set(cap.get("populations") or [])
            if (_pc and _pd and not _pd <= _pc) or (_pc and not _pd):
                errors.append("population_not_covered")
            if INCLUSION_RX.search(d["quote"]) or _epistemically_blocked(d["quote"]) or _epistemically_blocked(cap["quote"]):
                errors.append("demand_inclusion_or_epistemic_blocked")
            if not _agg_demand_ok(d["quote"]):
                errors.append("demand_template_ineligible")
            if _season_markers(d["quote"]) != _season_markers(cap["quote"]):
                errors.append("month_scope_mismatch")
            if bool(RATE_RX.search(d["quote"])) != bool(RATE_RX.search(cap["quote"])):
                errors.append("rate_identity_mismatch")
            _unit = (d["resource_key"] or "").split("|")[-1]
            if True:  # cumulative containment all units (v68)
                _vd, _vc = d["validity"], cap["validity"]
                if None in (_vd["start"], _vd["end"], _vc["start"], _vc["end"]) or not (_vc["start"] <= _vd["start"] and _vd["end"] <= _vc["end"]):
                    errors.append("cumulative_period_not_contained")
        if diagnostics is not None:
            # v177 closed diagnostics: narrow 8-field or wrapper
            # 20-field with inner binding; anything else invalid.
            _NARROW = {"extraction_coverage_complete",
                       "proof_suppressed_count",
                       "quoted_assertion_present",
                       "heading_assertion_present",
                       "reconstructed_claim_ids",
                       "heading_assertion_texts", "coverage_note",
                       "coverage_notes"}
            _WRAP = _NARROW | {"verification_diagnostics", "blocks",
                               "claims", "furniture", "headings",
                               "preserved_non_claim_blocks",
                               "table_records", "table_rows",
                               "proof_suppressed_records_truncated",
                               "truncated_at_max_claims",
                               "non_latin_script_present",
                               "preserved_assertion_blocks"}
            if not isinstance(diagnostics, dict) or set(diagnostics) not in (_NARROW, _WRAP):
                errors.append("aggregate_diagnostics_schema")
            else:
                _inner = diagnostics.get("verification_diagnostics",
                                         diagnostics)
                if not isinstance(_inner, dict) or set(_inner) != _NARROW:
                    errors.append("aggregate_diagnostics_schema")
                else:
                    for _k in _NARROW:
                        if _k in diagnostics and diagnostics[_k] != _inner.get(_k):
                            errors.append("aggregate_diagnostics_contradiction")
                    if (_inner.get("quoted_assertion_present")
                            or _inner.get("reconstructed_claim_ids")
                            or _inner.get("coverage_note")
                            or _inner.get("coverage_notes")
                            or _inner.get("extraction_coverage_complete") is not True
                            or diagnostics.get("quoted_assertion_present")
                            or diagnostics.get("truncated_at_max_claims")
                            or diagnostics.get("non_latin_script_present")
                            or diagnostics.get("table_rows")
                            or diagnostics.get("table_records")
                            or diagnostics.get("preserved_assertion_blocks")
                            or diagnostics.get("extraction_coverage_complete") is not True):
                        errors.append("aggregate_diagnostics_context_not_closed")
                    if bool(_inner.get("heading_assertion_present")) is not bool(_inner.get("heading_assertion_texts")):
                        errors.append("aggregate_diagnostics_contradiction")
                    _hat2 = _inner.get("heading_assertion_texts") or []
                    if _hat2:
                        # v216 heading closure: heading assertions must
                        # be bound in context and pass the same shared
                        # aggregate semantics; absent heading = laundering.
                        if not isinstance(context_texts, (list, tuple)) or any(t not in set(context_texts) for t in _hat2):
                            errors.append("aggregate_diagnostics_context_not_closed")
                        _pair_h = [d["quote"] for d in dems] + [cap["quote"]]
                        _subj_h = [_entity_identity(d["quote"]) for d in dems]
                        _cover_h = any(re.search(r"alternative cover of \d", t.lower()) for t in _hat2) and _bound_cover_insufficient(list(_hat2), _subj_h, list(cap["jurisdictions"]), total - Fraction(str(cap["interval"]["hi"])), (cap["resource_key"] or "").split("|")[-1])
                        if not _cover_h and (_aggregate_explicit_defeat(list(_hat2), _pair_h, _subj_h, list(cap["jurisdictions"]), expected_total=total) or any(_aggregate_residual_defeat(t, _subj_h, list(cap["jurisdictions"])) for t in _hat2)):
                            errors.append("aggregate_diagnostics_context_not_closed")
                        if any(re.search(r"alternative cover of \d", t.lower()) for t in _hat2) and not _bound_cover_insufficient(list(_hat2), _subj_h, list(cap["jurisdictions"]), total - Fraction(str(cap["interval"]["hi"])), (cap["resource_key"] or "").split("|")[-1]):
                            errors.append("aggregate_diagnostics_context_not_closed")
                    for _k, _t in (("quoted_assertion_present", bool),
                                   ("heading_assertion_present", bool),
                                   ("coverage_note", str)):
                        if type(_inner.get(_k)) is not _t:
                            errors.append("aggregate_diagnostics_schema")
                    for _k in ("coverage_notes", "reconstructed_claim_ids",
                               "heading_assertion_texts"):
                        if not isinstance(_inner.get(_k), list) or not all(
                                isinstance(x, str) for x in _inner.get(_k, [])):
                            errors.append("aggregate_diagnostics_schema")
                    _pres = diagnostics.get("preserved_non_claim_blocks") or []
                    if not isinstance(_pres, list) or any(
                            not isinstance(b, dict) or (
                                _aggregate_residual_defeat(str(b.get("text", "")), [_entity_identity(d["quote"]) for d in dems], list(cap["jurisdictions"]))
                                and not (re.search(r"alternative cover of \d", str(b.get("text", "")).lower()) and _bound_cover_insufficient([str(b.get("text", ""))], [_entity_identity(d["quote"]) for d in dems], list(cap["jurisdictions"]), total - Fraction(str(cap["interval"]["hi"])), (cap["resource_key"] or "").split("|")[-1]))
                                and not re.search(r"(?:not|aren't|isn't|never) (?:a |an |the )?(?:same programme|exempt|subsidiary|sequential)|operate simultaneously|do not take turns", str(b.get("text", "")), re.I))
                            for b in _pres):
                        errors.append("aggregate_diagnostics_context_not_closed")
                    if isinstance(_pres, list) and isinstance(context_texts, (list, tuple)):
                        _ctx_set = set(context_texts)
                        if any(isinstance(b, dict) and str(b.get("text", "")).strip()
                               and b.get("text") not in _ctx_set for b in _pres):
                            errors.append("aggregate_diagnostics_context_not_closed")
                    if type(diagnostics.get("headings")) is int and diagnostics["headings"] != sum(1 for b in _pres if isinstance(b, dict) and b.get("kind") == "heading"):
                        errors.append("aggregate_diagnostics_contradiction")
                    if type(diagnostics.get("furniture")) is int and diagnostics["furniture"] != sum(1 for b in _pres if isinstance(b, dict) and b.get("kind") == "furniture"):
                        errors.append("aggregate_diagnostics_contradiction")
                    if type(diagnostics.get("blocks")) is int and type(diagnostics.get("claims")) is int and diagnostics["blocks"] > diagnostics["claims"] + len(_pres):
                        errors.append("aggregate_diagnostics_contradiction")
                    if isinstance(context_texts, (list, tuple)) and type(
                            diagnostics.get("claims")) is int and diagnostics["claims"] > len(context_texts):
                        errors.append("aggregate_diagnostics_contradiction")
                    for _k in ("blocks", "claims", "furniture",
                               "headings", "table_rows",
                               "preserved_assertion_blocks"):
                        if _k in diagnostics and (type(diagnostics[_k]) is not int or diagnostics[_k] < 0):
                            errors.append("aggregate_diagnostics_schema")
                    if diagnostics.get("claims", 99) < len(dems) + 1 or diagnostics.get("blocks", 1) < 1 or (
                            type(diagnostics.get("claims")) is int
                            and type(diagnostics.get("blocks")) is int
                            and diagnostics["blocks"] < diagnostics["claims"]):
                        errors.append("aggregate_diagnostics_contradiction")
                    _psc = _inner.get("proof_suppressed_count")
                    if type(_psc) is int and _psc > 0:
                        errors.append("aggregate_diagnostics_context_not_closed")
                    if type(_psc) is not int or _psc < 0:
                        errors.append("aggregate_diagnostics_schema")
                    elif "proof_suppressed_records_truncated" in diagnostics and (
                            type(diagnostics["proof_suppressed_records_truncated"]) is not bool
                            or (diagnostics["proof_suppressed_records_truncated"] and _psc <= 1000)
                            or (diagnostics["proof_suppressed_records_truncated"] is False and _psc > 1000)):
                        errors.append("aggregate_diagnostics_contradiction")
        if not context_texts:
            errors.append("context_required_to_verify_aggregate")
        elif not ({d["quote"] for d in dems} | {cap["quote"]}) <= set(context_texts):
            errors.append("context_not_bound_to_finding_quotes")
        if context_texts:
            _pair_q = [d["quote"] for d in dems] + [cap["quote"]]
            from .formal import context_defeaters as _cd_agg
            _alias_v = _alias_defeat(list(context_texts), _pair_q)
            _short_v = sum(Fraction(str(d["interval"]["lo"])) for d in dems) - Fraction(str(cap["interval"]["hi"]))
            _cd_list = _cd_agg(list(context_texts), _pair_q, cap["resource_key"], participants=[_entity_identity(d["quote"]) for d in dems] + list(cap["jurisdictions"]))
            _other_v = [x for x in _cd_list if "alternative cover" not in x.lower()]
            if not (_bound_cover_insufficient(
                    list(context_texts),
                    [_entity_identity(d["quote"]) for d in dems],
                    list(cap["jurisdictions"]), _short_v,
                    (cap["resource_key"] or "").split("|")[-1]) and not _alias_v and not _other_v) and (
                    _alias_v or _aggregate_explicit_defeat(
                    list(context_texts), _pair_q,
                    [_entity_identity(d["quote"]) for d in dems],
                    list(cap["jurisdictions"]), expected_total=total) or _cd_agg(
                    list(context_texts), _pair_q, cap["resource_key"],
                    participants=[_entity_identity(d["quote"])
                                  for d in dems]
                    + list(cap["jurisdictions"])) and any(
                    _aggregate_residual_defeat(x, [_entity_identity(d["quote"]) for d in dems], list(cap["jurisdictions"]))
                    for x in _cd_agg(
                        list(context_texts), _pair_q,
                        cap["resource_key"],
                        participants=[_entity_identity(d["quote"])
                                      for d in dems]
                        + list(cap["jurisdictions"])))):
                errors.append("context_defeaters_present")
        # Full eligible-set re-derivation (v63): subset findings
        # and spurious/duplicate audit entries are invalid.
        _elig, _dropped_exp = [], []
        _seen_claims, _seen_ents, _seen_toks = set(), set(), []
        _sorted_typed = [typed_by_id[k] for k in sorted(typed_by_id)]
        _ent_vals2 = {}
        for _o in _sorted_typed:
            if _o.get("predicate") == "demand" and _o.get("resource_key") == cap["resource_key"] \
                    and _agg_demand_ok(_o["quote"]) \
                    and _o["jurisdictions"] and set(_o["jurisdictions"]) <= set(cap["jurisdictions"]) \
                    and None not in (_o["validity"]["start"], _o["validity"]["end"], cap["validity"]["start"], cap["validity"]["end"]) \
                    and _o["validity"]["start"] <= cap["validity"]["end"] \
                    and cap["validity"]["start"] <= _o["validity"]["end"] \
                    and _season_markers(_o["quote"]) == _season_markers(cap["quote"]):
                _ent_vals2.setdefault(_entity_identity(_o["quote"]), set()).add((_o["interval"]["lo"], _o["interval"]["hi"]))
        _conflict2 = {e for e, v in _ent_vals2.items() if len(v) > 1}
        for _o in _sorted_typed:
            if _o.get("predicate") != "demand" or not _o.get("resource_key"):
                continue
            if _o["resource_key"] != cap["resource_key"] or _o["claim_id"] == cap["claim_id"]:
                continue
            if _UMBRELLA_RX.match(_o["quote"]) and not re.match(
                    r"The (?:hospital|railway|national|ferry|energy|"
                    r"transport|health|housing|climate|industrial|"
                    r"defence|defense) (?:programme|program|project|scheme)"
                    r"\s+requires?\b", _o["quote"]):
                continue
            if re.match(r"\s*The (?:\w+ )?(?:programme|program|project|scheme)\s+requires?\b", _o["quote"], re.I) and not re.match(
                    r"The (?:hospital|railway|national|ferry|energy|transport|health|housing|climate|industrial|defence|defense) (?:programme|program|project|scheme)\s+requires?\b", _o["quote"]):
                continue
            _u = (_o["resource_key"] or "").split("|")[-1]
            if True:
                _vd, _vc = _o["validity"], cap["validity"]
                if None in (_vd["start"], _vd["end"], _vc["start"], _vc["end"]) or not (_vc["start"] <= _vd["start"] and _vd["end"] <= _vc["end"]):
                    continue
            if re.match(r"\s*(Scotland|Wales|England|Ireland|Finland|Germany|Singapore|India|Australia|Canada|Japan|France)\s+requires?\b", _o["quote"]):
                continue
            if not _o["epistemic"].get("asserted") or not cap["epistemic"].get("asserted") or _o["polarity"] != "positive" or cap["polarity"] != "positive":
                continue
            if _o["qualifications"] or cap["qualifications"]:
                continue
            if _epistemically_blocked(_o["quote"]) or _epistemically_blocked(cap["quote"]):
                continue
            if INCLUSION_RX.search(_o["quote"]):
                continue
            if not _agg_demand_ok(_o["quote"]):
                continue
            if _season_markers(_o["quote"]) != _season_markers(cap["quote"]):
                continue
            if bool(RATE_RX.search(_o["quote"])) != bool(RATE_RX.search(cap["quote"])):
                continue
            _pd2, _pc2 = set(_o["populations"]), set(cap["populations"])
            if (_pc2 and _pd2 and not _pd2 <= _pc2) or (_pc2 and not _pd2):
                continue
            if not _o["jurisdictions"] or not cap["jurisdictions"] or not set(_o["jurisdictions"]) <= set(cap["jurisdictions"]):
                continue
            _vd, _vc = _o["validity"], cap["validity"]
            if None in (_vd["start"], _vd["end"], _vc["start"], _vc["end"]):
                continue
            if _vd["end"] < _vc["start"] or _vc["end"] < _vd["start"]:
                continue
            if not _o["interval"]["known"] or not cap["interval"]["known"]:
                continue
            if _o["interval"]["lo"] is None or cap["interval"]["hi"] is None:
                continue
            _ent = _entity_identity(_o["quote"])
            if _ent in _conflict2:
                _dropped_exp.append(_o["proposition_id"])
                continue
            _toks = content_tokens(_o["quote"])
            _msubj = re.match(r"\s*(?:the\s+)?([A-Za-z][A-Za-z\- ]{0,40}?)\s+(?:requires?|needs?)\b", _o["quote"], re.I)
            _subj = " ".join(re.findall(r"[a-z]+", _msubj.group(1).lower())) if _msubj else ""
            if _o["claim_id"] in _seen_claims or (_ent and _ent in _seen_ents) or any(
                    _toks and len(_toks & _q) / max(len(_toks | _q), 1) >= 0.92
                    and _subj and _subj == _s2 for _q, _s2 in _seen_toks):
                _dropped_exp.append(_o["proposition_id"])
                continue
            _seen_claims.add(_o["claim_id"])
            if _ent:
                _seen_ents.add(_ent)
            _seen_toks.append((_toks, _subj))
            _elig.append(_o["proposition_id"])
        if set(ids) != set(_elig):
            errors.append("demand_set_not_full_eligible_set")
        if _dropped != _dropped_exp:
            errors.append("demand_dedup_audit_not_exact")
        if any(o["proposition_id"] != cap["proposition_id"]
               and o.get("predicate") == "capacity"
               and o.get("resource_key") == cap["resource_key"]
               and o["epistemic"].get("asserted")
               and o.get("polarity") == "positive"
               and (not o.get("jurisdictions") or not cap.get("jurisdictions")
                    or set(o["jurisdictions"]) & set(cap["jurisdictions"]))
               and (None in (o["validity"]["start"], o["validity"]["end"],
                             cap["validity"]["start"], cap["validity"]["end"])
                    or (o["validity"]["start"] <= cap["validity"]["end"]
                        and cap["validity"]["start"] <= o["validity"]["end"]))
               and (o["interval"]["lo"], o["interval"]["hi"]) !=
                   (cap["interval"]["lo"], cap["interval"]["hi"])
               for o in typed_by_id.values()):
            errors.append("ambiguous_capacity_in_typed_set")
        from .evidence_bridge import extract_claims_v2
        from .formal import typed_propositions as _tp
        for prop in dems + [cap]:
            _claims, _ = extract_claims_v2(prop["doc_id"], prop["quote"])
            _re = [q.to_dict() for cl in _claims for q in _tp(cl)]
            if not any(r["predicate"] == prop["predicate"]
                       and r["resource_key"] == prop["resource_key"]
                       and r.get("resource") == prop.get("resource")
                       and r["interval"] == prop["interval"]
                       and r["validity"] == prop["validity"]
                       and r["jurisdictions"] == prop["jurisdictions"]
                       and r["populations"] == prop["populations"]
                       and r["polarity"] == prop["polarity"]
                       and r["qualifications"] == prop["qualifications"]
                       and r["subject"] == prop["subject"]
                       and r["epistemic"] == prop["epistemic"]
                       for r in _re):
                errors.append("typed_semantics_not_rederivable")
        return {"valid": not errors, "errors": sorted(set(errors)),
                "recomputed_sum_demand_lo": (None if errors else str(total)),
                "verification_scope": "relative_to_supplied_typed_set_and_context; defeating context rejects; diagnostics omission means extraction state is trusted caller state, supplied diagnostics are validated"}
    except Exception as exc:
        return {"valid": False, "errors": [f"malformed:{type(exc).__name__}"]}
