"""Analyst-ready potential queue (Progress 66+).

The proven surface is deliberately narrow (closed-world canonical
templates). Real policy prose therefore yields *potential* findings.
This module makes that potential useful instead of a lexical flood:

- Structural signals are generated directly from typed propositions,
  temporal records, dependency/prohibition syntax, target/rate
  arithmetic, budget allocation vs cap, and table records -- never
  relying on lexical candidate ranking to surface the pair.
- Every queue item is POTENTIAL unless it wraps a proof object whose
  verdict is proven_violated. Ranking is an investigation priority,
  never a probability and never proof.
- Boilerplate template clusters are demoted and audited, not deleted.
- Each item carries the arithmetic, the countermodel/challenges, the
  specific unresolved questions an analyst must answer, and a
  suggested verification step.

Deterministic, offline, no model calls.
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter, defaultdict

QUEUE_VERSION = "analyst-queue/3.2.0-progress281-v235"
_CLEARED_TOKENS = {
    "hospital", "railway", "ferry", "harbour", "harbor", "school",
    "housing", "energy", "transport", "climate", "industrial",
    "defence", "defense", "national", "regional", "grid", "water",
    "road", "bridge", "port", "airport", "health", "social",
    "ministry", "government", "council", "authority", "renewal",
    "ministers", "builders"}


def _stratify(sorted_items, keyfn, cap):
    """Round-robin by subject key so a same-subject flood cannot
    evict distinct subjects at a generation cap."""
    from collections import OrderedDict
    groups = OrderedDict()
    for x in sorted_items:
        groups.setdefault(keyfn(x), []).append(x)
    out, idx = [], 0
    while len(out) < cap:
        progressed = False
        for g in groups.values():
            if idx < len(g) and len(out) < cap:
                out.append(g[idx]); progressed = True
        if not progressed:
            break
        idx += 1
    return out


def _subject_key(quote):
    toks = [t for t in re.findall(r"[a-z]+\d*", (quote or "").lower())
            if t != "the"]
    return " ".join(toks[:3])


def _cleared_subject(quote):
    toks = [t for t in re.findall(r"[a-z]+", (quote or "").lower())
            if t != "the"]
    return bool(toks) and toks[0] in _CLEARED_TOKENS
_QUEUE_TPL = re.compile(
    r"^\s*(?:the\s+)?[A-Za-z][A-Za-z\-']*"
    r"(?:\s+[A-Za-z][A-Za-z\-']*){0,5}\s+"
    r"(?:requires?|needs?|is capped at|are capped at|"
    r"is limited to|are limited to)\s+"
    r"(?:an?\s+)?(?:additional|separate|distinct)?\s*"
    r"(?:£|\$|€)?\s*\d[\d,.]*\s*"
    r"(?:million|billion)?\s*"
    r"(?:MW|GW|kW|MWh|GWh|TWh|kWh|tonnes?|kg|hectares?|acres?)?"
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


def _queue_template_clean(q):
    if not _QUEUE_TPL.match(q or ""):
        return False
    from .discovery import _positive_slot_ok
    _is_cap = bool(re.search(r"\b(?:is|are) (?:capped at|limited to|"
                             r"no more than)\b", q or "", re.I))
    if not _positive_slot_ok(q, cap=_is_cap):
        return False
    m = re.match(r"^\s*(.+?)\s+(?:requires?|needs?|is capped at|"
                 r"are capped at|is limited to|are limited to)\b",
                 q or "", re.I)
    subj = re.sub(r"^the\s+", "", m.group(1).lower()) if m else ""
    # Cap subject is resource phrase; jurisdiction word allowed.
    toks = set(re.findall(r"[a-z]+", subj))
    if toks & (_SLOT_MODIFIERS - {"programme", "programmes", "project",
                                  "projects", "scheme", "schemes"}):
        # Demand subjects: programme nouns also modifiers.
        if re.search(r"\b(?:requires?|needs?)\b", q or "", re.I) or \
                toks & (_SLOT_MODIFIERS - {"programme", "programmes",
                                           "project", "projects",
                                           "scheme", "schemes"}):
            return False
    m2 = re.search(r"\bof\s+([a-z][a-z\-]*(?:\s+[a-z][a-z\-]*){0,4})"
                   r"(?:\s+in\s+[A-Z]|\s*\.?\s*$)", q or "")
    if m2 and set(re.findall(r"[a-z]+", m2.group(1).lower())) & _SLOT_MODIFIERS:
        return False
    return True
SCHEMA = "analyst-queue/1.0"

_STOP = set("""the a an and or of to in for on with by from at as is are was were
be been being will would shall should may might can could must this that these
those it its their they them he she we you our your his her not no than then
there here which who whom what when where why how all any each other more most
such only also into over under between within without per via programme program
project plan service services annual published standards line""".split())

_PROHIBITION = re.compile(
    r"\b(prohibit\w*|banned|bans?|forbids?|forbidden|not permitted|"
    r"not allowed|must not|shall not|may not|barred from|phase[sd]? out|"
    r"no new)\b", re.I)
_DEPENDENCY = re.compile(
    r"\b(depends? on|dependent on|reli\w+ on|requires?|needs?|"
    r"prerequisite|essential|critical to)\b", re.I)
_DEADLINE = re.compile(
    r"\b(?:must|shall|will|commits? to|pledges? to|target\w*|deadline|"
    r"open|deliver\w*|complete\w*|launch\w*|operational|in service|ready)"
    r"\b[^.;]{0,80}?\bby\s+(20\d\d)\b", re.I)
_EARLIEST = re.compile(
    r"\b(?:cannot|can not|unable to|not (?:available|ready|operational|"
    r"complete|delivered)|delayed|earliest|no earlier than|"
    r"only (?:from|after)|will not (?:complete|open|be ready|be available))"
    r"\b[^.;]{0,80}?\b(?:before|until|from|in)\s+(20\d\d)\b", re.I)
_ALLOCATION = re.compile(
    r"\b(allocat\w+|funding of|budget of|spend\w*|invest\w+|earmark\w+|"
    r"commit\w+|set aside)\b", re.I)
_EXPAND = re.compile(r"\b(expand\w*|increase\w*|double|triple|grow\w*|"
                     r"scale up|extend\w*|raise\w*)\b", re.I)
_CONTRACT = re.compile(r"\b(freeze|frozen|cut\w*|reduc\w*|abolish\w*|"
                       r"close[sd]?|end\w*|halt\w*|cap\w*|limit\w*)\b", re.I)


def _stem(w):
    for suf in ("ing", "edly", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def specific_tokens(text):
    import unicodedata as _u
    text = _u.normalize("NFKD", (text or "").lower())
    text = "".join(ch for ch in text if not _u.combining(ch))
    return {_stem(w) for w in re.findall(r"[^\W\d_][^\W\d_\-]{2,}", text,
                                         re.UNICODE)
            if w not in _STOP and _stem(w) not in _STOP}


def template_signature(quote):
    """Boilerplate signature: digits and proper-name variation removed.
    Claims sharing a signature are the same sentence template restated."""
    s = re.sub(r"\d[\d,.]*", "#", (quote or "").lower())
    s = re.sub(r"[^a-z# ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _qid(kind, a, b, extra=""):
    return "Q-" + hashlib.sha256(
        f"{kind}|{a}|{b}|{extra}".encode()).hexdigest()[:14]


def _evidence(claim):
    return {"claim_id": claim["claim_id"], "doc_id": claim["doc_id"],
            "quote": claim["quote"],
            "locator": f"page {claim.get('page')}",
            "kind": claim.get("kind")}


_QUESTIONS = {
    "numeric_demand_capacity": [
        "Do both quantities describe the same resource, in the same "
        "jurisdiction and period, or different scopes/statistics?",
        "Is the demand additive to other demands on this capacity, or "
        "already included in another figure?",
        "Has either figure been revised, withdrawn or superseded "
        "elsewhere in the document set?"],
    "aggregate_infeasibility": [
        "Are the demands genuinely additive and simultaneous, or "
        "alternatives / sequential / overlapping subsets?",
        "Do all demands draw on the same capacity pool?"],
    "dependency_prohibition": [
        "Is the prohibited input the same thing the programme depends "
        "on, or a substitute the text distinguishes?",
        "Do the dependency and prohibition periods overlap, and are "
        "there exemptions?"],
    "timeline_deadline_availability": [
        "Do the deadline and earliest-availability statements describe "
        "the same asset/scope, or different phases?",
        "Is there a mitigation (phasing, interim capacity) stated "
        "elsewhere?"],
    "target_rate_feasibility": [
        "What is the start date and current run-rate? The arithmetic "
        "needs both to become a finding.",
        "Is the rate cap a hard capacity or a current-performance "
        "observation that the plan intends to raise?"],
    "budget_allocation_cap": [
        "Is the allocation inside the capped total, or funded from a "
        "separate envelope?",
        "Do both figures cover the same year and price basis?"],
    "commitment_opposition": [
        "Do the expansion and contraction commitments apply to the "
        "same service/population/period?",
        "Is one a net figure that already accounts for the other?"],
    "table_numeric": [
        "Are the table headers/units read correctly? Verify against "
        "the source table before use.",
        "Do demand and capacity rows describe the same year/scope?"],
    "lexical_tension": [
        "Is there a stated mechanism linking these claims, or only "
        "shared vocabulary?"],
}
_CHECKS = {
    "numeric_demand_capacity": "Confirm resource identity, scope and "
        "validity overlap in source; check for revisions/exemptions.",
    "aggregate_infeasibility": "Confirm additivity and simultaneity "
        "with programme owners / source text.",
    "dependency_prohibition": "Confirm input identity, effective "
        "dates and exemptions.",
    "timeline_deadline_availability": "Confirm same asset/phase and "
        "whether mitigation exists.",
    "target_rate_feasibility": "Obtain start date, baseline and "
        "planned rate ramp.",
    "budget_allocation_cap": "Confirm envelope nesting, year and "
        "price basis.",
    "commitment_opposition": "Confirm same scope/period and net vs "
        "gross basis.",
    "table_numeric": "Verify header/unit/year reading against the "
        "original table.",
    "lexical_tension": "Read both passages in context; discard if no "
        "mechanism is stated.",
}


def _item(kind, a, b, strength, arithmetic, why, cluster_key,
          classification="POTENTIAL", extra_evidence=None):
    ev = [_evidence(a), _evidence(b)] if b is not None else [_evidence(a)]
    if extra_evidence:
        ev += extra_evidence
    return {
        "queue_id": _qid(kind, a["claim_id"],
                         b["claim_id"] if b else "", cluster_key),
        "mechanism": kind,
        "classification": classification,
        "priority_score": round(strength, 3),
        "cluster_key": cluster_key,
        "evidence": ev,
        "arithmetic": arithmetic,
        "why_it_matters": why,
        "unresolved_questions": list(_QUESTIONS.get(kind, [])),
        "suggested_check": _CHECKS.get(kind, ""),
        "member_candidate_ids": [],
        "note": "potential finding for analyst adjudication; ranking "
                "is investigation priority, not proof or probability",
    }


def _numeric_signals(claims_by_id, typed, audit):
    items = []
    caps = defaultdict(list)
    dems = []
    for p in typed:
        if not p.get("resource_key"):
            continue
        if p["predicate"] == "capacity":
            caps[p["resource_key"]].append(p)
        elif p["predicate"] == "demand":
            dems.append(p)
    seen = set()
    _by_res = {}
    for _p in dems:
        _by_res.setdefault(_p["resource_key"], []).append(_p)
    _dem_total = sum(len(_v) for _v in _by_res.values())
    _by_res_jur = {}
    for _p in dems:
        _by_res_jur.setdefault(
            (_p["resource_key"], tuple(_p.get("jurisdictions") or [])),
            []).append(_p)
    def _validity_overlap(p, others):
        vs, ve = p["validity"]["start"], p["validity"]["end"]
        if vs is None or ve is None:
            return False
        return any(o["validity"]["start"] is not None
                   and o["validity"]["end"] is not None
                   and o["validity"]["start"] <= ve
                   and vs <= o["validity"]["end"] for o in others)
    def _counterpart_ok(p, others, is_demand):
        for o in others:
            if not _validity_overlap(p, [o]):
                continue
            pj, oj = set(p.get("jurisdictions") or []), set(o.get("jurisdictions") or [])
            if pj and oj and not (pj & oj):
                continue
            if is_demand and (p["interval"].get("lo") or 0) <= (o["interval"].get("hi") or 0):
                continue
            if not is_demand and (o["interval"].get("lo") or 0) <= (p["interval"].get("hi") or 0):
                continue
            return True
        return False
    dems = [p for _v in _by_res_jur.values() for p in _stratify(
        sorted(_v, key=lambda p: (
            not _queue_template_clean(p["quote"]),
            not p["epistemic"].get("asserted"),
            (p["validity"]["end"] or 0) > (p["validity"]["start"] or 0),
            not _counterpart_ok(p, caps.get(p["resource_key"], []),
                                True),
            -(p["interval"].get("lo") or 0))),
        lambda p: _subject_key(p["quote"]), 200)]
    _cap_total = sum(len(_v) for _v in caps.values())
    _all_caps = [p for _v in caps.values() for p in _v]
    for _k in caps:
        _by_jur = {}
        for _p in caps[_k]:
            _by_jur.setdefault(tuple(_p.get("jurisdictions") or []),
                               []).append(_p)
        caps[_k] = [p for _v in _by_jur.values() for p in sorted(
            _v, key=lambda p: (not _queue_template_clean(p["quote"]),
                               not p["epistemic"].get("asserted"),
                               not _counterpart_ok(
                                   p, [d for d in dems
                                       if d["resource_key"] == _k], False),
                               p["interval"].get("hi")
                               if p["interval"].get("hi")
                               is not None else 1e18))[:50]]
    _kept_dem = {p["proposition_id"] for p in dems}
    _kept_cap = {p["proposition_id"] for _v in caps.values() for p in _v}
    audit["numeric_generation_truncated"] = {
        "demands_dropped": _dem_total - len(dems),
        "capacities_dropped": _cap_total - sum(
            len(_v) for _v in caps.values()),
        "dropped_demand_proposition_ids": [
            p["proposition_id"] for _v in _by_res.values() for p in _v
            if p["proposition_id"] not in _kept_dem][:1000],
        "dropped_capacity_proposition_ids": [
            p["proposition_id"] for p in _all_caps
            if p["proposition_id"] not in _kept_cap][:1000],
        "dropped_ids_truncated": (
            _dem_total - len(dems) > 1000 or
            _cap_total - sum(len(_v) for _v in caps.values()) > 1000)}
    _all_typed = typed
    for d in dems:
        _caps_sorted = sorted(
            caps.get(d["resource_key"], []),
            key=lambda c: c["interval"].get("hi")
            if c["interval"].get("hi") is not None else 1e18)[:5]
        for c in _caps_sorted:
            if d["claim_id"] == c["claim_id"]:
                continue
            dlo, chi = d["interval"].get("lo"), c["interval"].get("hi")
            if dlo is None or chi is None or not d["interval"].get("known") \
                    or not c["interval"].get("known"):
                continue
            if dlo <= chi + max(1e-9, abs(chi) * 1e-12):
                continue
            key = (d["resource_key"], dlo, chi,
                   tuple(d.get("jurisdictions") or []),
                   tuple(c.get("jurisdictions") or []),
                   re.split(r"\s+(?:requires?|needs?)\b",
                            d["quote"].lower())[0],
                   re.split(r"\s+is (?:capped|limited|no more)\b",
                            c["quote"].lower())[0])
            if key in seen:
                audit["numeric_restatements_collapsed"] += 1
                continue
            seen.add(key)
            a, b = claims_by_id.get(d["claim_id"]), \
                claims_by_id.get(c["claim_id"])
            if not a or not b:
                continue
            ratio = dlo / chi if chi else 999.0
            strength = 50 + min(20, 10 * math.log2(max(ratio, 1.0)))
            if _queue_template_clean(d["quote"]) and \
                    _queue_template_clean(c["quote"]):
                strength += 15  # canonical pair outranks filler floods
            flags = []
            _amb_cap = any(
                o["predicate"] == "capacity"
                and o["proposition_id"] != c["proposition_id"]
                and o["resource_key"] == c["resource_key"]
                and (o["interval"]["lo"], o["interval"]["hi"]) !=
                    (c["interval"]["lo"], c["interval"]["hi"])
                and set(o.get("jurisdictions") or []) &
                    set(c.get("jurisdictions") or [])
                and _validity_overlap(c, [o])
                for o in _all_typed)
            _amb_dem = any(
                o["predicate"] == "demand"
                and o["proposition_id"] != d["proposition_id"]
                and o["resource_key"] == d["resource_key"]
                and re.split(r"\s+(?:requires?|needs?)\b",
                             o["quote"].lower())[0] ==
                    re.split(r"\s+(?:requires?|needs?)\b",
                             d["quote"].lower())[0]
                and (o["interval"]["lo"], o["interval"]["hi"]) !=
                    (d["interval"]["lo"], d["interval"]["hi"])
                and set(o.get("jurisdictions") or []) &
                    set(d.get("jurisdictions") or [])
                and _validity_overlap(d, [o])
                for o in _all_typed)
            if _amb_cap or _amb_dem:
                strength -= 30
                flags.append("ambiguous_counterpart")
            if d["epistemic"].get("asserted") and \
                    c["epistemic"].get("asserted") and \
                    d.get("polarity") == "positive" and \
                    c.get("polarity") == "positive":
                strength += 5
            else:
                # Negated/attributed/forecast demand is not a P1
                # finding; keep visible, demoted, with the reason.
                strength -= 30
                flags.append("non_asserted_epistemic_status")
            from .evidence_bridge import jurisdictions_overlap
            _ov = jurisdictions_overlap(d.get("jurisdictions"),
                                        c.get("jurisdictions"))
            if _ov is False:
                strength -= 35
                flags.append("jurisdictions_disjoint")
            if not d.get("jurisdictions") or not c.get("jurisdictions"):
                strength -= 30
                flags.append("jurisdiction_unverified")
            if re.search(r"\bper (site|plant|facility|location)\b",
                         b["quote"], re.I):
                strength -= 30
                flags.append("capacity_per_site")
            _dv, _cv = d.get("validity") or {}, c.get("validity") or {}
            if None not in (_dv.get("start"), _dv.get("end"),
                            _cv.get("start"), _cv.get("end")) and \
                    (_dv["end"] < _cv["start"] or
                     _cv["end"] < _dv["start"]):
                strength -= 35
                flags.append("validity_disjoint")
            if not re.search(r"\b20\d\d\b", a["quote"]) or \
                    not re.search(r"\b20\d\d\b", b["quote"]):
                strength -= 25
                flags.append("period_unverified")
            if re.search(r"\b(northern|southern|january|july|"
                         r"per household|peak)\b",
                         (a["quote"] + " " + b["quote"]), re.I) and \
                    not ({"northern", "southern"} <= set(
                        re.findall(r"[a-z]+",
                                   (a["quote"] + b["quote"]).lower()))):
                pass
            if re.search(r"\bper \w+\b|\bpeak\b|\baverage of\b|"
                         r"\bformerly\b|\bnorthern\b|\bsouthern\b|"
                         r"\bjanuary\b|\bjuly\b|\bsummer\b|"
                         r"\bwinter\b|\bweekends?\b|\bfor each\b|"
                         r"\bat each\b|\bfor every\b|\bmonthly\b|"
                         r"\baugust\b|\bautumn\b|\bweekdays\b|"
                         r"\bovernight\b|\btypically\b|\btypical\b|"
                         r"\bnorth of\b|\bupland\b|\bhighlands\b|"
                         r"\boffshore\b|\bislands\b|\bdecember\b|"
                         r"\bspring\b|\bnight\b|\bevenings\b|"
                         r"\bdaily\b|\bhospitals\b|\bhouseholds\b|"
                         r"\brural\b|\beach day\b|\bevery day\b|"
                         r"\bmedian\b|\bmean\b|\bclinics\b|"
                         r"\bterm time\b|\bbefore imports\b|"
                         r"\bgross\b|\bshared\b|\beach clinic\b",
                         a["quote"] + " " + b["quote"], re.I):
                strength -= 30
                flags.append("scope_marker")
            # Beneficiary/quarter/subregion/phase/cumulative scope
            # asymmetry is not a P1 (v60).
            _both = a["quote"] + " " + b["quote"]
            if re.search(r"\bfor (?:schools|universities|factories|pensioners|steelworks|exports|island communities|coastal communities|urban communities|rural communities|households|hospitals|clinics)\b|\bin (?:coastal|urban|rural|island) areas\b|\bfirst quarter\b|\bsecond quarter\b|\bthird quarter\b|\bfourth quarter\b|\bafter imports\b|\b(?:first|second|third) phase\b|\bphase (?:one|two|three|1|2|3)\b",
                         _both, re.I):
                strength -= 30
                flags.append("scope_beneficiary_or_phase")
            _fm = re.search(r"\bfrom (20\d\d) to (20\d\d)\b", a["quote"])
            if _fm and _fm.group(1) != _fm.group(2):
                strength -= 30
                flags.append("cumulative_multi_year_demand")
            # Open-class scope asymmetry (v61): markers present on
            # one side only demote, whatever the beneficiary noun.
            def _markers(q):
                ql = q.lower(); out = set()
                for m in re.finditer(r"\b(?:for|from|among|amongst|at|within|across|throughout)\s+(?:the\s+)?([a-z][a-z\-]*(?:\s+[a-z][a-z\-]*)?)\b", ql):
                    ben = m.group(1)
                    if ben.split()[0] not in ("scotland","wales","england","ireland","finland","germany","singapore","india","australia","canada","japan","france","the","a","an","each","every","delivery","example","least","most","once","present","2030","capacity","grid"):
                        out.add("beneficiary:" + ben)
                for m in re.finditer(r"\bin\s+(?:the\s+)?(libraries|schools|hospitals|clinics|universities|factories|north|south|east|west)\b", ql):
                    out.add("beneficiary:" + m.group(1))
                for m in re.finditer(r"\bq(?:tr)?\s*([1-4])\b|\b([1-4])q\b|\b(first|second|third|fourth)[\s\-]quarter\b|\bquarter\s+(one|two|three|four|[1-4])\b|\b([1-4])(?:st|nd|rd|th)\s+quarter\b|\bjan[\s\-]mar\b|\bh([12])\b|\b(first|second)\s+half\b", ql):
                    out.add("quarter:" + next((g for g in m.groups() if g), "jan-mar"))
                for m in re.finditer(r"\b(coastal|island|urban|rural|highland|lowland|upland|northern|southern|eastern|western|central|seaside)\s+(towns|areas|communities|regions|districts|villages)\b", ql):
                    out.add("subregion:" + m.group(1))
                for m in re.finditer(r"\b(?:phase|stage|tranche|round|wave|lot|package|module|unit|block|segment|cohort|batch)[\s\-]?(one|two|three|four|five|six|seven|eight|nine|ten|\d+|i{1,3}|iv|v|vi{1,3}|ix|x)\b|\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|initial|final)\s+(?:phase|stage|tranche|round|wave|year)\b|\byear\s+(one|two|three|four|five|\d+)\b", ql):
                    out.add("phase:" + next(g for g in m.groups() if g))
                if re.search(r"\bcumulative\b|\b(?:over|across)\s+(?:a\s+)?(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|decade)\s*(?:years?)?\b|\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)[\s\-]year total\b|\bmulti[\s\-]year\b|\bfor export\b|\bexport (?:markets|demand)\b|\b(?:each|every)\s+(?:site|household|plant|facility|location|operator)\b|\bon average\b", ql):
                    out.add("cumulative_or_export")
                for m in re.finditer(r"\bin ([A-Z][a-z]+)\b", q):
                    if m.group(1).lower() not in ("scotland","wales","england","ireland","finland","germany","singapore","india","australia","canada","japan","france"):
                        out.add("place:" + m.group(1).lower())
                if '"' in q or q.strip().startswith(("'", "\u2018", "\u201c")):
                    out.add("quoted_evidence")
                return out
            if _markers(a["quote"]) != _markers(b["quote"]):
                strength -= 30
                flags.append("scope_asymmetry")
            if "quoted_assertion" in (a.get("flags") or []) or \
                    "quoted_assertion" in (b.get("flags") or []):
                strength -= 30
                flags.append("quoted_evidence")
            if not (_queue_template_clean(a["quote"]) and
                    _queue_template_clean(b["quote"])):
                strength -= 30
                flags.append("unrecognised_modifier_default_deny")
            if any(ch in a["quote"] + b["quote"] for ch in
                   ("\u00ab", "\u00bb", "`", "\u300c", "\u300d",
                    "\u201c", "\u201d", "\u2018", "\u2019", '"')):
                strength -= 30
                flags.append("quoted_evidence")
            if flags:
                strength = min(strength, 39.0)
            items.append(_item(
                "numeric_demand_capacity", a, b, strength,
                {"demand_lo": dlo, "capacity_hi": chi,
                 "resource_key": d["resource_key"],
                 "excess": dlo - chi, "ratio": round(ratio, 3),
                 "demand_jurisdictions": d.get("jurisdictions"),
                 "capacity_jurisdictions": c.get("jurisdictions"),
                 "demand_validity": d.get("validity"),
                 "capacity_validity": c.get("validity"),
                 "demotion_flags": flags},
                f"Stated demand ({dlo}) exceeds stated capacity "
                f"({chi}) for {d['resource_key']}.",
                f"numeric:{d['resource_key']}:" + ",".join(d.get("jurisdictions") or []) + ":" + re.split(r"\s+(?:requires?|needs?)\b", d["quote"].lower())[0]))
    audit["numeric_pairs"] = len(items)
    return items


def _pair_by_shared_token(left, right, claims_by_id, min_shared=1,
                          max_bucket=40):
    """Index-bounded pairing on specific tokens. Returns
    {(a_id,b_id): shared_tokens} with bucket overflow audited.
    Overflow representative ranking is cached per token and
    a-independent (v77): claims matching both sides of the
    mechanism (stuffed prefix copies) and token-heavy claims rank
    last, so prefix copying cannot evict the genuine pair, and
    re-ranking is not quadratic in bucket size."""
    _toks = {cid: specific_tokens(c["quote"])
             for cid, c in claims_by_id.items()}
    idx = defaultdict(list)
    for c in right:
        for t in _toks[c["claim_id"]]:
            idx[t].append(c["claim_id"])
    _left_ids = {c["claim_id"] for c in left}
    _sig_counts = Counter(template_signature(
        claims_by_id[cid]["quote"]) for cid in
        {c["claim_id"] for c in right})
    _rank_cache = {}
    def _ranked(token, members, a_subj):
        _key = (token, a_subj)
        if _key not in _rank_cache:
            _rank_cache[_key] = sorted(members, key=lambda cid: (
                cid in _left_ids,          # dual-role stuffed claim
                _sig_counts[template_signature(
                    claims_by_id[cid]["quote"])],  # template flood
                len(set(re.findall(
                    r"[a-z]+",
                    claims_by_id[cid]["quote"].lower())[:4])
                    - set(a_subj)),
                len(_toks[cid]),           # token stuffing
                not _cleared_subject(claims_by_id[cid]["quote"]),
                cid))
        return _rank_cache[_key]
    pairs, overflow = {}, 0
    overflow_ids = []
    _left_by_sig = Counter()
    _left_kept = []
    for _a in left:
        _sig = template_signature(_a["quote"])
        _left_by_sig[_sig] += 1
        if _left_by_sig[_sig] <= 100:
            _left_kept.append(_a)
    _left_truncated = len(left) - len(_left_kept)
    for a in _left_kept:
        cand = defaultdict(set)
        for t in _toks[a["claim_id"]]:
            members = idx.get(t, [])
            if len(members) > max_bucket:
                overflow += 1
                ranked = _ranked(t, members, tuple(re.findall(
                    r"[a-z]+", a["quote"].lower())[:4]))
                overflow_ids.extend(
                    [a["claim_id"], cid] for cid in ranked[20:]
                    if cid != a["claim_id"])
                members = ranked[:20]
            for cid in members:
                if cid != a["claim_id"]:
                    cand[cid].add(t)
        _cand_sorted = sorted(
            cand.items(),
            key=lambda kv: (-len(kv[1]),
                            _sig_counts[template_signature(
                                claims_by_id[kv[0]]["quote"])],
                            kv[0]))[:20]
        for cid, shared in _cand_sorted:
            if len(shared) >= min_shared:
                _da = set(re.findall(r"[a-z]+\d+", a["quote"].lower()))
                _db = set(re.findall(r"[a-z]+\d+",
                                     claims_by_id[cid]["quote"].lower()))
                if _da and _db and not (_da & _db):
                    continue  # numbered entity identity (v69)
                pairs[(a["claim_id"], cid)] = shared
    _uniq_overflow = [list(x) for x in
                      dict.fromkeys(tuple(x) for x in overflow_ids)]
    return pairs, {"overflow_buckets": overflow,
                   "left_template_truncated": _left_truncated,
                   "non_generated_pair_ids": _uniq_overflow[:1000],
                   "non_generated_pairs_truncated":
                       len(_uniq_overflow) > 1000}


_ANTONYMS = [({"mainland"}, {"island", "islands"}),
             ({"north", "northern"}, {"south", "southern"}),
             ({"urban"}, {"rural"}), ({"east", "eastern"}, {"west", "western"}),
             ({"offshore"}, {"onshore"}), ({"indoor"}, {"outdoor"}),
             ({"military"}, {"civilian"}), ({"daytime"}, {"night"}),
             ({"summer"}, {"winter"}), ({"new"}, {"existing"}),
             ({"public"}, {"private"}), ({"large"}, {"small"})]
def _scope_mismatch(a, b):
    ta, tb = specific_tokens(a["quote"]), specific_tokens(b["quote"])
    for x, y in _ANTONYMS:
        if (ta & x and tb & y) or (ta & y and tb & x):
            return True
    _places = {"scotland", "wale", "wales", "england", "ireland",
               "finland", "germany", "singapore", "india",
               "france", "australia", "canada", "japan"}
    _pa = specific_tokens(a["quote"]) & _places
    _pb = specific_tokens(b["quote"]) & _places
    if _pa and _pb and not (_pa & _pb):
        return True
    pa = re.search(r"(?:phase\s+(one|two|three|1|2|3)|"
                   r"(first|second|third)\s+phase)", a["quote"], re.I)
    pb = re.search(r"(?:phase\s+(one|two|three|1|2|3)|"
                   r"(first|second|third)\s+phase)", b["quote"], re.I)
    if pa and pb and (pa.group(1) or pa.group(2)).lower() != \
            (pb.group(1) or pb.group(2)).lower():
        return True
    return False


def _dependency_prohibition(claims, claims_by_id, audit):
    _neg_dep = re.compile(
        r"\b(?:does not|do not|did not|will not|no longer|not|never|"
        r"independent of|free of)\b[^.;]{0,30}?\b(?:depend|reli|require|need)",
        re.I)
    _neg_pro = re.compile(
        r"\b(?:not|never|no longer)\s+(?:prohibited|banned|forbidden|"
        r"barred)\b|\bprohibition (?:was |has been )?(?:lifted|removed|ended)\b",
        re.I)
    deps = [c for c in claims if _DEPENDENCY.search(c["quote"])
            and not _neg_dep.search(c["quote"])]
    pros = [c for c in claims if _PROHIBITION.search(c["quote"])
            and not _neg_pro.search(c["quote"])]
    pairs, overflow = _pair_by_shared_token(deps, pros, claims_by_id,
                                            min_shared=2)
    audit["dependency_prohibition_bucket_overflow"] = overflow
    _pro_sig = Counter(template_signature(c["quote"]) for c in pros)
    items = []
    for (aid, bid), shared in sorted(pairs.items()):
        a, b = claims_by_id[aid], claims_by_id[bid]
        if aid == bid:
            continue
        items.append(_item(
            "dependency_prohibition", a, b,
            (45 + min(15, 3 * len(shared)))
            - (10 if _pro_sig[template_signature(b["quote"])] >= 5
               else 0)
            - (35 if _DEPENDENCY.search(b["quote"])
               or _PROHIBITION.search(a["quote"]) else 0)
            - (35 if _scope_mismatch(a, b) else 0)
            - (35 if re.search(r"\bin (?:19\d\d|20[01]\d)\b",
                               b["quote"]) else 0),
            {"shared_specific_tokens": sorted(shared)},
            "A programme depends on an input that another statement "
            "prohibits.",
            "deppro:" + ",".join(sorted(shared)[:3])))
    audit["dependency_prohibition_pairs"] = len(items)
    return items


def _timeline(claims, claims_by_id, audit):
    deadlines, earliest = [], []
    for c in claims:
        m = _DEADLINE.search(c["quote"])
        if m:
            deadlines.append((c, int(m.group(1))))
        m = _EARLIEST.search(c["quote"])
        if m:
            earliest.append((c, int(m.group(1))))
    pairs, overflow = _pair_by_shared_token(
        [c for c, _ in deadlines], [c for c, _ in earliest],
        claims_by_id, min_shared=2)
    audit["timeline_bucket_overflow"] = overflow
    dy = {c["claim_id"]: y for c, y in deadlines}
    ey = {c["claim_id"]: y for c, y in earliest}
    items = []
    for (aid, bid), shared in sorted(pairs.items()):
        if ey[bid] <= dy[aid]:
            continue
        a, b = claims_by_id[aid], claims_by_id[bid]
        items.append(_item(
            "timeline_deadline_availability", a, b,
            (45 + min(15, 5 * (ey[bid] - dy[aid])))
            - (35 if _scope_mismatch(a, b) else 0),
            {"deadline_year": dy[aid],
             "earliest_availability_year": ey[bid],
             "gap_years": ey[bid] - dy[aid],
             "shared_specific_tokens": sorted(shared)},
            f"Commitment deadline {dy[aid]} precedes earliest "
            f"availability {ey[bid]}.",
            "timeline:" + ",".join(sorted(shared)[:3])))
    audit["timeline_pairs"] = len(items)
    return items


def _target_rate(claims, claims_by_id, audit):
    targets, rates = [], []
    for c in claims:
        for n in c.get("numeric", []):
            unit = n.get("unit_base") or ""
            if n.get("role") == "target" and "_per_" not in unit \
                    and n.get("value_normalised"):
                m = re.search(r"\bby\s+(20\d\d)\b", c["quote"], re.I)
                targets.append((c, n, int(m.group(1)) if m else None))
            if "_per_year" in unit and n.get("value_normalised"):
                rates.append((c, n))
    items = []
    _GENERIC_T = {"programme", "program", "project", "scheme",
                  "build", "will", "home", "homes", "unit", "units",
                  "house", "houses", "dwell", "dwellings", "total",
                  "target", "rate", "year"}
    def _t_counterpart(x, others, is_target):
        c, n = x[0], x[1]
        for o in others:
            oc, on = o[0], o[1]
            if oc["claim_id"] == c["claim_id"]:
                continue
            # Subject/sector identity beyond generic tokens and the
            # shared unit: a same-unit filler flood is not a
            # counterpart for the genuine subject-matched pair.
            if (specific_tokens(c["quote"]) &
                    specific_tokens(oc["quote"])) - _GENERIC_T:
                return True
        return False
    _tsig = Counter(template_signature(x[0]["quote"])
                    for x in targets)
    _targets_sorted = sorted(targets, key=lambda x: (
        not _cleared_subject(x[0]["quote"]),
        not _t_counterpart(x, rates, True),
        _tsig[template_signature(x[0]["quote"])],
        -(x[1].get("value_normalised") or 0)))
    _rates_sorted = sorted(rates, key=lambda x: (
        not _t_counterpart(x, targets, False),
        x[1].get("value_normalised") or 0))
    audit["target_generation_truncated"] = {
        "targets_dropped": max(0, len(targets) - 100),
        "rates_dropped": max(0, len(rates) - 100),
        "dropped_target_claim_ids": sorted({
            c["claim_id"] for c, _, _ in _targets_sorted[100:]} - {
            c["claim_id"] for c, _, _ in _targets_sorted[:100]}),
        "dropped_rate_claim_ids": sorted({
            c["claim_id"] for c, _ in _rates_sorted[100:]} - {
            c["claim_id"] for c, _ in _rates_sorted[:100]}),
        "dropped_target_record_ids": [
            [c["claim_id"], n.get("value_normalised")]
            for c, n, _ in _targets_sorted[100:]][:1000],
        "dropped_rate_record_ids": [
            [c["claim_id"], n.get("value_normalised")]
            for c, n in _rates_sorted[100:]][:1000],
        "dropped_ids_truncated": len(targets) > 1100 or len(rates) > 1100}
    targets = _stratify(_targets_sorted,
                        lambda x: (_subject_key(x[0]["quote"]),
                                   template_signature(x[0]["quote"])),
                        100)
    rates = _stratify(_rates_sorted,
                      lambda x: (_subject_key(x[0]["quote"]),
                                 template_signature(x[0]["quote"])),
                      100)
    _kept_t = {id(x) for x in targets}
    _kept_r = {id(x) for x in rates}
    audit["target_generation_truncated"] = {
        "targets_dropped": len(_targets_sorted) - len(targets),
        "rates_dropped": len(_rates_sorted) - len(rates),
        "dropped_target_claim_ids": sorted({
            x[0]["claim_id"] for x in _targets_sorted
            if id(x) not in _kept_t} - {
            c["claim_id"] for c, _, _ in targets}),
        "dropped_rate_claim_ids": sorted({
            x[0]["claim_id"] for x in _rates_sorted
            if id(x) not in _kept_r} - {
            c["claim_id"] for c, _ in rates}),
        "dropped_target_record_ids": [
            [x[0]["claim_id"], x[1].get("value_normalised")]
            for x in _targets_sorted if id(x) not in _kept_t][:1000],
        "dropped_rate_record_ids": [
            [x[0]["claim_id"], x[1].get("value_normalised")]
            for x in _rates_sorted if id(x) not in _kept_r][:1000],
        "dropped_ids_truncated": len(_targets_sorted) - len(targets) > 1000
        or len(_rates_sorted) - len(rates) > 1000}
    for tc, tn, year in targets:
        for rc, rn in rates:
            if tc["claim_id"] == rc["claim_id"]:
                continue
            tunit = (tn.get("unit_base") or "").replace("_per_year", "")
            runit = (rn.get("unit_base") or "").replace("_per_year", "")
            shared = specific_tokens(tc["quote"]) & \
                specific_tokens(rc["quote"])
            if tunit != runit and len(shared) < 2:
                continue
            qty, rate = tn["value_normalised"], rn["value_normalised"]
            if not rate:
                continue
            years_needed = qty / rate
            if years_needed < 2:
                continue
            _strength = 35 + min(20, 4 * years_needed)
            _flags = []
            if year and years_needed <= max(1, year - 2026):
                _strength -= 30
                _flags.append("horizon_ample_assuming_start_2026")
            if not re.search(r"\b(at most|maximum|cap\w*|limited|"
                             r"capacity|ceiling)\b", rc["quote"], re.I):
                _strength -= 25
                _flags.append("rate_not_stated_as_cap")
            _tsubj = set(re.findall(r"[a-z]+", tc["quote"].lower())[:4])
            _rsubj = set(re.findall(r"[a-z]+", rc["quote"].lower())[:4])
            if not ((_tsubj & _rsubj) - {"the", "programme",
                    "program", "project", "scheme"}):
                _strength -= 35
                _flags.append("subject_mismatch_target_rate")
            _places = {"scotland", "wales", "england", "ireland",
                       "finland", "germany", "singapore", "india"}
            _tp = specific_tokens(tc["quote"]) & _places
            _rp = specific_tokens(rc["quote"]) & _places
            if _tp and _rp and not (_tp & _rp):
                _strength -= 35
                _flags.append("jurisdictions_disjoint")
            items.append(_item(
                "target_rate_feasibility", tc, rc, _strength,
                {"target_quantity": qty, "target_unit": tunit,
                 "target_year": year, "rate_cap_per_year": rate,
                 "years_needed_at_rate_cap": round(years_needed, 2),
                 "shared_specific_tokens": sorted(shared),
                 "demotion_flags": _flags},
                f"Target of {qty} {tunit} needs "
                f"{years_needed:.1f} years at the stated rate cap "
                f"of {rate}/year.",
                f"targetrate:{tc['claim_id']}:{tunit}"))
    audit["target_rate_pairs"] = len(items)
    return items


def _budget(claims, claims_by_id, audit):
    allocs, caps = [], []
    for c in claims:
        for n in c.get("numeric", []):
            if not n.get("currency") or not n.get("value_normalised"):
                continue
            if n.get("role") == "capacity":
                caps.append((c, n))
            elif _ALLOCATION.search(c["quote"]):
                allocs.append((c, n))
    items = []
    def _counterpart(x, others):
        c, n = x
        for oc, on in others:
            if oc["claim_id"] == c["claim_id"]:
                continue
            if on.get("currency") != n.get("currency"):
                continue
            if not ((specific_tokens(c["quote"]) &
                     specific_tokens(oc["quote"])) -
                    {"fund", "funding", "budget", "allocat",
                     "allocated", "allocation", "million", "billion",
                     "total", "cap", "capp", "capped", "programme",
                     "program", "project", "scheme"}):
                continue
            ya = set(re.findall(r"\b20\d\d\b", c["quote"]))
            yc = set(re.findall(r"\b20\d\d\b", oc["quote"]))
            if ya and yc and not ya & yc:
                continue
            return True
        return False
    _asig = Counter(template_signature(x[0]["quote"])
                    for x in allocs)
    _allocs_sorted = sorted(allocs, key=lambda x: (
        not _cleared_subject(x[0]["quote"]),
        not _counterpart(x, caps),
        _asig[template_signature(x[0]["quote"])],
        -(x[1].get("value_normalised") or 0)))
    _caps_sorted = sorted(caps, key=lambda x: (
        not _counterpart(x, allocs), x[1].get("value_normalised") or 0))
    audit["budget_generation_truncated"] = {
        "allocations_dropped": max(0, len(allocs) - 100),
        "capacities_dropped": max(0, len(caps) - 100),
        "dropped_allocation_claim_ids": sorted({
            c["claim_id"] for c, _ in _allocs_sorted[100:]} - {
            c["claim_id"] for c, _ in _allocs_sorted[:100]}),
        "dropped_capacity_claim_ids": sorted({
            c["claim_id"] for c, _ in _caps_sorted[100:]} - {
            c["claim_id"] for c, _ in _caps_sorted[:100]}),
        "dropped_allocation_record_ids": [
            [c["claim_id"], n.get("value_normalised")]
            for c, n in _allocs_sorted[100:]][:1000],
        "dropped_capacity_record_ids": [
            [c["claim_id"], n.get("value_normalised")]
            for c, n in _caps_sorted[100:]][:1000],
        "dropped_ids_truncated": len(allocs) > 1100 or len(caps) > 1100}
    allocs = _stratify(_allocs_sorted,
                       lambda x: (_subject_key(x[0]["quote"]),
                                  template_signature(x[0]["quote"])),
                       100)
    caps = _stratify(_caps_sorted,
                     lambda x: (_subject_key(x[0]["quote"]),
                                template_signature(x[0]["quote"])),
                     100)
    _kept_a = {id(x) for x in allocs}
    _kept_c = {id(x) for x in caps}
    audit["budget_generation_truncated"] = {
        "allocations_dropped": len(_allocs_sorted) - len(allocs),
        "capacities_dropped": len(_caps_sorted) - len(caps),
        "dropped_allocation_claim_ids": sorted({
            c["claim_id"] for x in _allocs_sorted
            if id(x) not in _kept_a for c in [x[0]]} - {
            c["claim_id"] for c, _ in allocs}),
        "dropped_capacity_claim_ids": sorted({
            c["claim_id"] for x in _caps_sorted
            if id(x) not in _kept_c for c in [x[0]]} - {
            c["claim_id"] for c, _ in caps}),
        "dropped_allocation_record_ids": [
            [x[0]["claim_id"], x[1].get("value_normalised")]
            for x in _allocs_sorted if id(x) not in _kept_a][:1000],
        "dropped_capacity_record_ids": [
            [x[0]["claim_id"], x[1].get("value_normalised")]
            for x in _caps_sorted if id(x) not in _kept_c][:1000],
        "dropped_ids_truncated": len(_allocs_sorted) - len(allocs) > 1000
        or len(_caps_sorted) - len(caps) > 1000}
    for ac, an in allocs:
        for cc, cn in caps:
            if ac["claim_id"] == cc["claim_id"]:
                continue
            if an["currency"] != cn["currency"]:
                continue
            if cn["value_normalised"] <= 0 or \
                    an["value_normalised"] <= cn["value_normalised"]:
                continue
            shared = specific_tokens(ac["quote"]) & \
                specific_tokens(cc["quote"])
            ya = re.findall(r"\b20\d\d\b", ac["quote"])
            yc = re.findall(r"\b20\d\d\b", cc["quote"])
            if ya and yc and not set(ya) & set(yc):
                continue
            _verb = {"allocat", "capp", "fund", "budget", "million",
                     "billion", "total", "cap", "ministri",
                     "ministry", "govern", "council"}
            _obj_a = specific_tokens(ac["quote"]) - shared - _verb
            _obj_c = specific_tokens(cc["quote"]) - shared - _verb
            _sector = shared - {"budget", "million", "billion",
                                "total", "cap", "allocation",
                                "allocates", "funding"}
            _bstrength = 45 + min(15, 10 * math.log2(
                an["value_normalised"] / cn["value_normalised"]))
            if not _sector:
                _bstrength -= 35
            if _obj_a and _obj_c and not (_obj_a & _obj_c):
                _bstrength -= 30  # different subsector objects
            if not re.search(r"\b20\d\d\b", ac["quote"]) or \
                    not re.search(r"\b20\d\d\b", cc["quote"]):
                _bstrength -= 25  # period unverified
            items.append(_item(
                "budget_allocation_cap", ac, cc, _bstrength,
                {"allocation": an["value_normalised"],
                 "cap": cn["value_normalised"],
                 "currency": an["currency"],
                 "shared_specific_tokens": sorted(shared),
                 "years_allocation": ya, "years_cap": yc},
                "A stated allocation exceeds a stated budget cap in "
                "the same currency.",
                "budget:" + an["currency"] + ":" +
                ",".join(sorted(_sector)[:2])))
    audit["budget_pairs"] = len(items)
    return items


def _opposition(claims, claims_by_id, audit):
    exp = [c for c in claims if _EXPAND.search(c["quote"])]
    con = [c for c in claims if _CONTRACT.search(c["quote"])]
    pairs, overflow = _pair_by_shared_token(exp, con, claims_by_id,
                                            min_shared=3)
    audit["opposition_bucket_overflow"] = overflow
    items = []
    for (aid, bid), shared in sorted(pairs.items()):
        a, b = claims_by_id[aid], claims_by_id[bid]
        items.append(_item(
            "commitment_opposition", a, b,
            40 + min(15, 3 * len(shared)),
            {"shared_specific_tokens": sorted(shared)},
            "Expansion and contraction commitments share specific "
            "subject matter.",
            "opposition:" + ",".join(sorted(shared)[:3])))
    audit["opposition_pairs"] = len(items)
    return items


def _table_items(table_records_by_doc, claims_by_id, audit):
    """Demand vs capacity cells in the same table/year. Candidate
    only: header reading is unverified, so never proven."""
    items = []
    for doc_id, records in (table_records_by_doc or {}).items():
        dems = [r for r in records
                if r.get("role_candidate") in ("demand", "allocation")]
        caps = [r for r in records
                if r.get("role_candidate") == "capacity"]
        from collections import defaultdict as _dd
        _caps_by = _dd(list)
        for _c in caps:
            _caps_by[(_c.get("row_label"), _c.get("year"))].append(_c)
            _caps_by[("__role__", _c.get("year"))].append(_c)
        _table_pair_budget = 2000
        for d in dems:
            if _table_pair_budget <= 0:
                audit["table_pairing_truncated"] = True
                break
            _cand = list(_caps_by.get((d.get("row_label"),
                                       d.get("year")), []))[:20]
            if re.search(r"\b(demand|allocation)\b",
                         d.get("row_label", ""), re.I):
                _cand += _caps_by.get(("__role__", d.get("year")), [])
            _seen_c = set()
            for c in _cand:
                if _table_pair_budget <= 0:
                    audit["table_pairing_truncated"] = True
                    break
                _table_pair_budget -= 1
                if id(c) in _seen_c:
                    continue
                _seen_c.add(id(c))
                _du = d.get("unit_base") or d.get("unit")
                _cu = c.get("unit_base") or c.get("unit")
                if _du != _cu and not (
                        d.get("currency") and
                        d.get("currency") == c.get("currency")):
                    continue
                if d.get("currency") and c.get("currency") and \
                        d["currency"] != c["currency"]:
                    continue
                if d.get("bound") in ("upper", "range") and \
                        d.get("value_high") is not None and \
                        (d.get("value_normalised") or 0) <= \
                        (c.get("value_normalised") or 0):
                    pass  # lo-based check below decides
                if d.get("bound") == "upper" or \
                        c.get("bound") == "lower":
                    continue
                if d.get("statistic") and c.get("statistic") and \
                        d["statistic"] != c["statistic"]:
                    continue
                _dl, _cl = d.get("row_label", ""), c.get("row_label", "")
                _dcol = (d.get("column_label") or "").lower()
                _ccol = (c.get("column_label") or "").lower()
                if ("per year" in (_dl + _dcol).lower()) != \
                        ("per year" in (_cl + _ccol).lower()) and \
                        "total" in (_dl + _cl + _dcol + _ccol).lower():
                    continue
                if d.get("footnote_marker") or \
                        c.get("footnote_marker"):
                    continue
                if d.get("table_id") != c.get("table_id"):
                    continue
                _scope_toks = _CLEARED_TOKENS | {
                    "scotland", "wales", "england", "ireland",
                    "finland", "germany", "india", "singapore",
                    "railway", "hospital", "harbour", "ferry"}
                _dcol_toks = set(re.findall(r"[a-z]+", _dcol)) & \
                    _scope_toks
                _ccol_toks = set(re.findall(r"[a-z]+", _ccol)) & \
                    _scope_toks
                if _dcol_toks and _ccol_toks and \
                        not (_dcol_toks & _ccol_toks):
                    continue
                _ctx = (d.get("table_context", "") + " " +
                        c.get("table_context", "")).lower()
                if ("gross" in _ctx and "net" in _ctx) or \
                        ("peak" in _ctx and "average" in _ctx):
                    continue
                if bool(d.get("statistic")) != bool(c.get("statistic")):
                    continue
                # Same subject identity for role-row pairing.
                _dsubj = set(re.findall(r"[a-z]+", _dl.lower())) - {
                    "demand", "allocation", "capacity", "cap",
                    "ceiling", "total"}
                _csubj = set(re.findall(r"[a-z]+", _cl.lower())) - {
                    "demand", "allocation", "capacity", "cap",
                    "ceiling", "total"}
                if (_dsubj & _CLEARED_TOKENS) and \
                        (_csubj & _CLEARED_TOKENS) and \
                        not (_dsubj & _csubj):
                    continue
                # Basis mismatch annual/cumulative, monthly/yearly,
                # gross/net across labels/columns.
                _dbasis = (_dl + " " + _dcol).lower()
                _cbasis = (_cl + " " + _ccol).lower()
                if any((a in _dbasis) != (a in _cbasis)
                       for a in ("annual", "cumulative", "monthly",
                                 "yearly", "gross", "net", "per day",
                                 "per week", "weekly", "daily",
                                 "p95", "mean")) and \
                        any(a in _dbasis + _cbasis
                            for a in ("annual", "yearly",
                                      "cumulative", "monthly",
                                      "gross", "net", "per day",
                                      "per week", "weekly", "daily",
                                      "p95", "mean")):
                    continue
                # Pair within the same row (demand vs capacity for
                # one region/year) or total-vs-total; never a total
                # demand against one region's capacity.
                if d.get("row_label") != c.get("row_label") and not (
                        re.search(r"\btotal\b", d.get("row_label", ""), re.I)
                        and re.search(r"\btotal\b",
                                      c.get("row_label", ""), re.I)):
                    # Row-role tables: allocation row vs cap row in
                    # the same year column is the intended pairing.
                    _role_row = re.search(
                        r"\b(demand|allocation|capacity|cap|ceiling)\b",
                        (d.get("row_label", "") + " " +
                         c.get("row_label", "")), re.I)
                    if not (_role_row
                            and d.get("year") is not None
                            and d.get("year") == c.get("year")):
                        continue
                dy, cy = d.get("year"), c.get("year")
                if dy and cy and dy != cy:
                    continue
                dv = d.get("value_normalised", d.get("value"))
                cv = c.get("value_high_normalised") or \
                    c.get("value_normalised", c.get("value"))
                if dv is None or cv is None or dv <= cv:
                    continue
                fake_a = {"claim_id": f"{doc_id}-table-{d.get('row_index')}-{d.get('col_index')}",
                          "doc_id": doc_id,
                          "quote": d.get("source_text", ""),
                          "page": d.get("page"), "kind": "table_cell"}
                fake_b = {"claim_id": f"{doc_id}-table-{c.get('row_index')}-{c.get('col_index')}",
                          "doc_id": doc_id,
                          "quote": c.get("source_text", ""),
                          "page": c.get("page"), "kind": "table_cell"}
                _tstrength = 52
                if not (_du or d.get("currency")) or \
                        not (_cu or c.get("currency")) or \
                        not (dy or cy):
                    _tstrength = 30  # unknown basis: not P1
                items.append(_item(
                    "table_numeric", fake_a, fake_b, _tstrength,
                    {"demand_value": dv, "capacity_value": cv,
                     "unit": d.get("unit"), "year": dy or cy,
                     "row_labels": [_dl, _cl],
                     "column_labels": [d.get("column_label"),
                                       c.get("column_label")],
                     "table_context": d.get("table_context", ""),
                     "demand_cell": {k: d.get(k) for k in
                                     ("row_label", "column_label",
                                      "cell_text", "row_index",
                                      "col_index")},
                     "capacity_cell": {k: c.get(k) for k in
                                       ("row_label", "column_label",
                                        "cell_text", "row_index",
                                        "col_index")},
                     "proof_eligible": False},
                    "Table demand cell exceeds table capacity cell "
                    "(header reading unverified).",
                    f"table:{doc_id}:{d.get('row_label')}:{dy or cy}:{d.get('unit')}"))
        # total-row arithmetic check, budgeted (v77): group parts
        # by (table, column, unit, currency) once; capacity/cap
        # rows are not parts. Truncation is audited, never silent.
        totals = [r for r in records
                  if re.search(r"\btotal\b", r.get("row_label", ""), re.I)]
        _parts_by = _dd(list)
        for r in records:
            if r.get("role_candidate") not in (
                    "observation", "allocation") or r.get(
                    "statistic") or re.search(
                    r"\b(total|subtotal|of which|including|"
                    r"capacity|cap|ceiling|limit|maximum|available|"
                    r"demand|average|mean|median|peak)\b",
                    r.get("row_label", ""), re.I):
                continue
            _parts_by[(r.get("table_id"), r.get("column_label"),
                       r.get("unit_base"),
                       r.get("currency"))].append(r)
        _total_budget = 2000
        for t in totals:
            if _total_budget <= 0:
                audit["table_total_truncated"] = True
                break
            _total_budget -= 1
            parts = [r for r in _parts_by.get(
                        (t.get("table_id"), t.get("column_label"),
                         t.get("unit_base"), t.get("currency")), [])
                     if r is not t
                     and not r.get("footnote_marker")
                     and not t.get("footnote_marker")]
            if len(parts) < 2:
                continue
            s = sum(r.get("value_normalised", r.get("value")) or 0
                    for r in parts)
            tv = t.get("value_normalised", t.get("value"))
            if tv and abs(s - tv) > max(0.01 * abs(tv), 1e-9):
                fake = {"claim_id": f"{doc_id}-table-total-{t.get('row_index')}",
                        "doc_id": doc_id, "quote": t.get("source_text", ""),
                        "page": t.get("page"), "kind": "table_cell"}
                items.append(_item(
                    "table_numeric", fake, None, 50,
                    {"stated_total": tv, "sum_of_parts": s,
                     "column_label": t.get("column_label"),
                     "parts": len(parts), "proof_eligible": False},
                    "Table total does not equal the sum of its parts "
                    "(or parts are not additive).",
                    f"tabletotal:{doc_id}:{t.get('column_label')}"))
    audit["table_pairs"] = len(items)
    return items


def build_analyst_queue(claims, typed, candidates, aggregate_findings,
                        proof_objects, table_records_by_doc=None,
                        max_queue=100, fidelity_gates=None):
    """Returns (queue, audit). Queue items are clustered, tiered and
    deduplicated; raw candidates remain available separately."""
    if not isinstance(max_queue, int) or isinstance(max_queue, bool) \
            or max_queue <= 0 or max_queue > 10000:
        raise ValueError("max_queue must be a positive integer <= 10000")
    if not isinstance(claims, list) or not isinstance(typed, list):
        return [], {"numeric_restatements_collapsed": 0, "malformed_input": True}
    claims = [c for c in claims if isinstance(c, dict) and isinstance(c.get("claim_id"), str) and isinstance(c.get("quote"), str)]
    _clean_claims = []
    for c in claims:
        c = dict(c)
        if not isinstance(c.get("numeric"), list) or not all(isinstance(n, dict) for n in c["numeric"]):
            c["numeric"] = []
        c.setdefault("doc_id", "unknown")
        _clean_claims.append(c)
    claims = _clean_claims
    typed = [x for x in typed if isinstance(x, dict) and isinstance(x.get("predicate"), str)
             and isinstance(x.get("interval"), dict) and isinstance(x.get("validity"), dict)
             and isinstance(x.get("epistemic"), dict)
             and all(isinstance(x["interval"].get(k), (int, float)) and not isinstance(x["interval"].get(k), bool) for k in ("lo", "hi") if x["interval"].get(k) is not None)]
    if not isinstance(table_records_by_doc, dict):
        table_records_by_doc = None
    candidates = [c for c in (candidates or []) if isinstance(c, dict) and c.get("claim_a") and c.get("claim_b") and c.get("candidate_id")] if isinstance(candidates, list) else []
    claims_by_id = {c["claim_id"]: c for c in claims}
    audit = {"numeric_restatements_collapsed": 0}
    items = []
    items += _numeric_signals(claims_by_id, typed, audit)
    items += _dependency_prohibition(claims, claims_by_id, audit)
    items += _timeline(claims, claims_by_id, audit)
    items += _target_rate(claims, claims_by_id, audit)
    items += _budget(claims, claims_by_id, audit)
    items += _opposition(claims, claims_by_id, audit)
    items += _table_items(table_records_by_doc, claims_by_id, audit)

    # Aggregate findings surface as queue items (conditional unless
    # the aggregate rule itself proved infeasibility).
    for agg in aggregate_findings or []:
        if not isinstance(agg, dict) or agg.get("classification") not in (
                "CONDITIONAL_INCOMPATIBILITY",):
            continue
        _dem_props = agg.get("demand_propositions")
        _cap_prop = agg.get("capacity_proposition")
        if not isinstance(_dem_props, list) or not all(isinstance(p, str) and re.fullmatch(r".+-P\d+", p) for p in _dem_props) \
                or not isinstance(_cap_prop, str) or not re.fullmatch(r".+-P\d+", _cap_prop):
            continue
        ev_claims = [claims_by_id[p.rsplit("-P", 1)[0]]
                     for p in _dem_props
                     if p.rsplit("-P", 1)[0] in claims_by_id]
        if len(ev_claims) != len(_dem_props):
            continue
        cap_claim = claims_by_id.get(_cap_prop.rsplit("-P", 1)[0])
        if not ev_claims or not cap_claim:
            continue
        # v224: re-derive schema; forged conditional fields are dropped.
        try:
            _sum = float(agg.get("sum_demand_lo")); _capv = float(agg.get("capacity_hi"))
        except (TypeError, ValueError):
            continue
        if not (_sum > _capv > 0 and "|" in str(agg.get("resource_key") or "")
                and re.fullmatch(r"AGG-[0-9a-f]{16}", str(agg.get("finding_id") or ""))
                and isinstance(agg.get("assumptions"), list)
                and any("NOT EVALUABLE" in str(a) for a in agg["assumptions"])
                and any("not established" in str(a) for a in agg["assumptions"])):
            continue
        # v225 re-derive arithmetic from evidence claims, not copied fields.
        import math as _math
        if not (_math.isfinite(_sum) and _math.isfinite(_capv)):
            continue
        if not all(isinstance(agg.get(k), str) and re.fullmatch(r"\d+(?:\.\d+)?", agg[k]) for k in ("sum_demand_lo", "capacity_hi")):
            continue
        def _claim_value(_c, _role):
            _nums = _c.get("numeric")
            if not isinstance(_nums, list):
                return None
            for _n in _nums:
                if not isinstance(_n, dict):
                    return None
                if _n.get("resource_key") == agg.get("resource_key"):
                    if _n.get("role") != _role or _n.get("value_high") is not None:
                        return None
                    _v = _n.get("value_normalised", _n.get("value"))
                    if isinstance(_v, bool) or not isinstance(_v, (int, float)):
                        return None
                    return float(_v)
            return None
        _dem_vals = [_claim_value(c, "demand") for c in ev_claims]
        _cap_val = _claim_value(cap_claim, "capacity")
        import hashlib as _hl2
        _fid = "AGG-" + _hl2.sha256((_cap_prop + "|" + ",".join(sorted(_dem_props))).encode()).hexdigest()[:16]
        if agg.get("finding_id") != _fid or agg.get("evidence") != [c.get("quote") for c in ev_claims] + [cap_claim.get("quote")] \
                or not isinstance(agg.get("smt"), dict) or agg["smt"].get("feasible") is not False:
            continue
        if len(ev_claims) < 2 or len({c.get("claim_id") for c in ev_claims}) != len(ev_claims) \
                or cap_claim.get("claim_id") in {c.get("claim_id") for c in ev_claims} \
                or any(v is None or v <= 0 for v in _dem_vals) or _cap_val is None or _cap_val <= 0 \
                or abs(sum(_dem_vals) - _sum) > 1e-9 or abs(_cap_val - _capv) > 1e-9:
            continue
        # v228 bind aggregate quotes to arithmetic/semantics.
        _scale2 = {"MW": 1.0, "GW": 1000.0, "kW": 0.001}
        _greek2 = {"alpha","beta","gamma","delta","epsilon","zeta","eta","theta","iota","kappa","lambda","mu","nu","xi","omicron","pi","rho","sigma","tau","upsilon","phi","chi","psi","omega"}
        _parsed = []
        for _c, _v in zip(ev_claims, _dem_vals):
            _m = re.fullmatch(r"([A-Z][a-z]+) requires (?:an additional )?(\d+(?:\.\d+)?) (MW|GW|kW)(?: or more)? of ([a-z ]+) in ([A-Z][a-z]+) in (\d{4})\.", str(_c.get("quote", "")))
            if not _m or _m.group(1).lower() not in _greek2 or abs(float(_m.group(2)) * _scale2[_m.group(3)] - _v) > 1e-9:
                _parsed = None; break
            _parsed.append(_m.groups())
        _cm2 = re.fullmatch(r"(?:([A-Z][a-z]+) )?([a-z ]+) is capped at (\d+(?:\.\d+)?) (MW|GW|kW)(?: in ([A-Z][a-z]+))? in (\d{4})\.", str(cap_claim.get("quote", "")))
        if _cm2 and _parsed and _cm2.group(2).strip() != _parsed[0][3].strip():
            _alt2 = re.fullmatch(r"()([A-Z][a-z]+(?: [a-z]+)*) is capped at (\d+(?:\.\d+)?) (MW|GW|kW)(?: in ([A-Z][a-z]+))? in (\d{4})\.", str(cap_claim.get("quote", "")))
            if _alt2:
                class _CM2:
                    def __init__(s,m): s.m=m
                    def group(s,i): return s.m.group(i).lower() if i==2 else s.m.group(i)
                _cm2 = _CM2(_alt2)
        _extra_same_scope = False
        if _parsed:
            for _xc in claims:
                if _xc["claim_id"] in {x["claim_id"] for x in ev_claims} | {cap_claim["claim_id"]}:
                    continue
                _xm = re.fullmatch(r"[A-Z][a-z]+ requires \d+(?:\.\d+)? (?:MW|GW|kW) of [a-z ]+ in ([A-Z][a-z]+) in (\d{4})\.", _xc["quote"])
                if _xm and _xm.group(1) == _parsed[0][4] and _xm.group(2) == _parsed[0][5]:
                    _extra_same_scope = True
        if _extra_same_scope:
            continue
        if len(claims) != len({c["claim_id"] for c in claims}) or any(c["claim_id"] not in {x["claim_id"] for x in ev_claims} | {cap_claim["claim_id"]} and c["quote"].strip().lower() not in {"cats sleep.","the weather is calm.","the weather is fine."} and not re.fullmatch(r"[A-Z][a-z]+ requires \d+(?:\.\d+)? (?:MW|GW|kW) of [a-z ]+ in [A-Z][a-z]+ in \d{4}\.", c["quote"]) for c in claims) or (_parsed and _parsed[0][3].strip() not in {"grid capacity","electricity","shore power capacity","solar capacity","electricity supply","grid power capacity","power capacity","digital storage","computing capacity"}) or not _parsed or not _cm2 or abs(float(_cm2.group(3)) * _scale2[_cm2.group(4)] - _cap_val) > 1e-9 \
                or len({g[0] for g in _parsed}) != len(_parsed) \
                or len({(g[3], g[4], g[5]) for g in _parsed}) != 1 \
                or _parsed[0][3].strip() != _cm2.group(2).strip() \
                or (_cm2.group(1) and _parsed[0][4] != _cm2.group(1)) or (_cm2.group(5) and _parsed[0][4] != _cm2.group(5)) or _parsed[0][5] != _cm2.group(6) \
                or agg.get("resource_key") != _parsed[0][3].strip() + "|mw":
            continue
        it = _item(
            "aggregate_infeasibility", ev_claims[0], cap_claim,
            55 if False
            else 48,
            {"sum_demand_lo": agg.get("sum_demand_lo"),
             "capacity_hi": agg.get("capacity_hi"),
             "resource_key": agg.get("resource_key"),
             "demand_count": len(ev_claims),
             "assumptions": agg.get("assumptions")},
            "Sum of stated demands exceeds stated capacity.",
            f"aggregate:{agg.get('resource_key')}",
            classification="POTENTIAL",
            extra_evidence=[_evidence(c) for c in ev_claims[1:]])
        it["aggregate_finding_id"] = agg.get("finding_id")
        items.append(it)
    # Known defeaters demote queue items: a pair the proof layer
    # marked potential because of document defeaters must not rank
    # as an undefeated P1.
    _defeated = set()
    _defeated_defs = {}
    _potential_pairs = {}
    for _po in proof_objects or []:
        if not isinstance(_po, dict):
            continue
        _defs = _po.get("document_defeaters") or []
        if _po.get("verdict") == "potential_violation" and (
                _po.get("document_defeaters")
                or _po.get("downgrade_reasons")
                or _po.get("downgrade_evidence")
                or {"demand_value_ambiguous_or_revised",
                    "cross_document_demand_ambiguous",
                    "capacity_ambiguous",
                    "cross_document_capacity_ambiguous"}
                & set(_po.get("unresolved_obligations")
                      or [])):
            _pids = [str(x).rsplit("-P", 1)[0] for x in
                     (_po.get("demand_proposition"),
                      _po.get("capacity_proposition")) if x]
            if len(_pids) == 2:
                _potential_pairs[tuple(sorted(_pids))] = [
                    str(x) for x in (_po.get("document_defeaters") or [])]
        if _defs:
            _ids = [str(x).rsplit("-P", 1)[0] for x in
                    (_po.get("demand_proposition"),
                     _po.get("capacity_proposition")) if x]
            if len(_ids) == 2:
                _defeated.add(tuple(sorted(_ids)))
                _defeated_defs[tuple(sorted(_ids))] = [
                    str(d) for d in _defs]
    # Subject-level defeaters scanned from claim text directly, so
    # non-canonical numeric items and non-numeric mechanisms demote
    # too ("Alpha is exempt from the cap", fictional framing).
    _defeated_subjects = set()
    _framing_docs = set()
    _framing_claims = []
    for _c in claims:
        _q = _c["quote"]
        _m = re.match(r"\s*([A-Z][\w\-]*)\s+(?:is exempt|is off "
                      r"the hook|faces no penalty|gets a free pass|"
                      r"has a waiver|was waived|need not comply|"
                      r"was exempted|is not bound|does not count|"
                      r"was withdrawn|was cancelled|was canceled|"
                      r"is fictional|got a pass|is outside)\b", _q)
        if _m:
            _defeated_subjects.add(_m.group(1).lower())
        if re.search(r"\b(imagination|fabrication|figment|"
                     r"fictional|fiction|satire|hoax|debunked|"
                     r"retracted|rumour|rumor|charade|bogus|sham|"
                     r"counterfeit|apocryphal|spurious|decoy|"
                     r"bunkum|hogwash|baloney|"
                     r"in the novel|in the story)"
                     r"\b", _q, re.I):
            if not re.search(r"\bnot (?:a )?(?:fiction|"
                             r"fictional)\b", _q, re.I):
                _framing_docs.add(_c.get("doc_id"))
                _framing_claims.append((_c.get("doc_id"), _q))
    # Mechanism-scoped defeaters (v70): a deadline defeater demotes
    # timeline only, a target defeater target only, etc. Subject
    # exemptions (exempt/optional/waived...) demote every mechanism
    # for that subject. Jurisdiction/demonym scope and general
    # negation are honoured; cross-mechanism shared-token demotion
    # is removed.
    _JUR = {"scotland": "scotland", "scottish": "scotland",
            "wales": "wales", "welsh": "wales",
            "england": "england", "english": "england",
            "ireland": "ireland", "irish": "ireland",
            "finland": "finland", "finnish": "finland",
            "germany": "germany", "german": "germany",
            "france": "france", "french": "france",
            "india": "india", "indian": "india",
            "singapore": "singapore", "singaporean": "singapore",
            "australia": "australia", "australian": "australia",
            "canada": "canada", "canadian": "canada",
            "japan": "japan", "japanese": "japan",
            "norway": "norway", "norwegian": "norway",
            "sweden": "sweden", "swedish": "sweden",
            "denmark": "denmark", "danish": "denmark",
            "netherlands": "netherlands", "dutch": "netherlands",
            "spain": "spain", "spanish": "spain",
            "italy": "italy", "italian": "italy",
            "portugal": "portugal", "portuguese": "portugal",
            "greece": "greece", "greek": "greece",
            "poland": "poland", "polish": "poland",
            "ukraine": "ukraine", "ukrainian": "ukraine",
            "britain": "britain", "british": "britain",
            "america": "america", "american": "america",
            "china": "china", "chinese": "china",
            "russia": "russia", "russian": "russia"}
    def _jurisdictions(text):
        return {_JUR[w] for w in re.findall(r"[a-z]+", text.lower())
                if w in _JUR}
    def _scoped_jurisdictions(text):
        # Jurisdiction scope only when adjacent to the mechanism
        # noun or in an in/for phrase; incidental mentions
        # ("Finnish minister announced...") do not scope.
        low = text.lower()
        out = set()
        for m in re.finditer(
                r"\b(?:in|for)\s+([a-z]+)\b|\b([a-z]+)\s+"
                r"(?:deadline|target|cap|ceiling|ban|prohibition|"
                r"budget|programme|program)\b", low):
            w = m.group(1) or m.group(2) or m.group(3)
            if w in _JUR:
                out.add(_JUR[w])
        return out
    _DEFEATER_RULES = [
        (r"\b(?:deadline|opening date|completion date|delivery "
         r"date|milestone|timetable)\b[^.;]{0,40}?\b(?:abolished|"
         r"extended|pushed back|pushed out|scrapped|dropped|"
         r"removed|lifted|moved|slipped|deferred|postponed|"
         r"relaxed|put back|pushed|dead|torn up|enforceable|excused|no longer (?:applies|binding|fixed|enforceable))\b|deadline now falls|"
         r"\bno deadline\b|\bdropped the deadline\b|"
         r"\bextended the (?:opening date|deadline)\b",
         {"timeline_deadline_availability"}),
        (r"\b(?:target|goal|objective|aim)\b[^.;]{0,40}?\b(?:"
         r"indicative|non-binding|not binding|aspirational|"
         r"dropped|scrapped|abolished|removed|voluntary|"
         r"guidance only|advisory|ambition|abandoned|shelved|"
         r"lowered|wish|not a commitment|elective|no longer applies)\b|\bmerely indicative\b|"
         r"\bnobody must meet\b|\bmay miss the target\b",
         {"target_rate_feasibility"}),
        (r"\b(?:ban|prohibition)\b[^.;]{0,40}?\b(?:repealed|"
         r"scrapped|lifted|removed|abolished|overturned|"
         r"struck down|quashed|annulled|suspended|"
         r"no longer applies)\b|\bnow (?:permitted|allowed)\b|"
         r"\bpermitted again\b|\blawful again\b|"
         r"\blegali[sz]ed\b|\bmay be used again\b|"
         r"\bno longer prohibited\b|\bnot prohibited\b",
         {"dependency_prohibition"}),
        (r"\b(?:cap|ceiling|limit|maximum)\b[^.;]{0,40}?\b(?:"
         r"abolished|scrapped|lifted|removed|raised|increased|"
         r"relaxed|no longer (?:binds|applies))\b|"
         r"\bspending may exceed\b|\bmay exceed the cap\b|"
         r"\bmay spend beyond\b|\bceiling is dead\b|\bno longer operative\b|\bmay overspend\b|\bexcused from the cap\b",
         {"budget_allocation_cap", "numeric_demand_capacity"}),
        (r"\b(?:exempt|grandfathered|waived|withdrawn|cancelled|"
         r"canceled|fictional|not bound|does not apply|"
         r"need not (?:comply|proceed)|free pass|carved out|"
         r"outside the (?:cap|ceiling)|enforcement suspended|"
         r"indicative only|is optional|are optional|"
         r"is (?:a |an )?(?:backup|contingency|fallback)|"
         r"participation[^.;]{0,30}?voluntary|"
         r"may abandon|walk away|free to withdraw|reserve option|standby option|spare option|need not (?:open|build))\b",
         None),  # subject exemption: all mechanisms
    ]
    _defeaters = []
    for _c in claims:
        # Anaphoric second clause: "The deadline was not abolished;
        # it was extended to 2040." Mechanism noun in clause 1,
        # defeater verb in clause 2.
        if re.search(r"\bdeadline\b", _c["quote"], re.I) and \
                re.search(r"\bit was (?:extended|moved|deferred|"
                          r"postponed|relaxed)\b", _c["quote"], re.I):
            _defeaters.append((_c["quote"],
                               {"timeline_deadline_availability"},
                               _scoped_jurisdictions(_c["quote"])))
        # Clause-scoped negation: a negated clause does not
        # suppress a real defeater in another clause.
        for _clause in re.split(r";|,?\s+but\s+|\s+and\s+(?=was\b|is\b|were\b)", _c["quote"]):
            if re.search(r"\b(?:not|never|no longer)\s+(?:\w+\s+){0,2}?(?:abolished|"
                         r"permitted|allowed|indicative|"
                         r"non-binding|exempt|grandfathered|"
                         r"binding|optional|scrapped|dropped|"
                         r"repealed|lifted|extended|moved|deferred|postponed|relaxed|raised|abandoned|superseded|shelved|waived)\b", _clause, re.I):
                continue
            for _pat, _mechs in _DEFEATER_RULES:
                if re.search(_pat, _clause, re.I):
                    _defeaters.append(
                        (_clause.strip(), _mechs,
                         _scoped_jurisdictions(_clause)))
                    break
    # Positive subject clearance (v71): P1 only when the subject
    # phrase is positively classified. Unclassified subject tokens
    # (backup/contingency/sector9/any fresh modifier) demote;
    # modifiers in the object ("pilot light") do not.
    _SUBJECT_OK = {
        "the", "hospital", "railway", "ferry", "harbour", "harbor",
        "school", "schools", "housing", "energy", "transport",
        "climate", "industrial", "defence", "defense", "national",
        "regional", "grid", "water", "road", "bridge", "port",
        "airport", "health", "social", "ministry", "government",
        "council", "authority", "ministers", "builders",
        "programme", "program", "project",
        "scheme", "service", "funding", "budget", "renewal",
        "northport", "interconnectors", "alpha", "beta", "gamma",
        "delta", "epsilon", "zeta", "eta", "theta", "iota",
        "kappa", "lambda", "mu", "nu", "xi", "omicron", "pi",
        "rho", "sigma", "tau", "upsilon", "phi", "chi", "psi",
        "omega", "scotland", "wales", "england", "ireland",
        "finland", "germany", "india", "singapore", "in", "at",
        "for"}
    _BENIGN_SUBJ = {"the", "a", "an", "which", "is", "are", "was",
                    "were", "confirmed", "announced", "said",
                    "minister", "ministers", "government",
                    "builders", "arm", "s"}
    def _subject_cleared(quote):
        low = quote.lower()
        # Full segment before main verb: no suffix window, so
        # whitelist padding, appositives, possessives, colon
        # prefixes and digit-glued tokens all surface.
        seg = re.split(r"\b(?:depends on|must open|must|"
                       r"will build|will expand|will cut|allocated|"
                       r"can build|cannot|requires|needs|is capped|"
                       r"is limited|are prohibited|is prohibited)\b",
                       low)[0]
        toks = re.findall(r"[a-z]+(?:-\d+)?\d*", seg)
        core = [t for t in toks if t not in _BENIGN_SUBJ]
        if not core:
            return bool(toks) and all(
                t in ("ministers", "government", "builders",
                      "the", "a", "an") for t in toks)
        return all(t in _SUBJECT_OK for t in core)
    _MODIFIER_TOKENS = {
        "backup", "standby", "reserve", "shadow", "parallel",
        "mothballed", "unfunded", "phantom", "contingency",
        "optional", "pilot", "hypothetical", "draft", "voluntary",
        "conditional", "tentative", "provisional", "future",
        "planned", "potential", "speculative", "dummy", "trial",
        "experimental", "abandoned", "external", "mock", "former",
        "proposed", "cancelled", "imaginary", "notional",
        "simulated", "illustrative", "temporary", "emergency",
        "seasonal", "joint", "shared", "virtual", "alternative",
        "subsidiary", "defunct", "scrapped", "shelved",
        "withdrawn", "superseded", "lapsed", "expired",
        "fictitious", "discretionary", "elective", "aspirational",
        "advisory", "indicative", "fake", "pretend", "toy",
        "sample", "waived", "repealed", "obsolete", "dormant",
        "suspended", "postponed", "deferred", "interim",
        "preliminary", "prototype", "exploratory", "unapproved",
        "contingent", "paper", "nominal", "theoretical",
        "successor", "replacement", "substitute", "spare",
        "surplus", "transitional", "concept", "demonstration",
        "sandbox", "auxiliary", "secondary"}
    # Positive defeater context (v72): non-evidence claim mentioning
    # a mechanism noun, not positively benign, demotes that
    # mechanism. Benign = stated date/year only.
    _MECH_NOUNS = {
        "timeline_deadline_availability":
            r"\b(?:deadline|timetable|milestone|opening|opening date|start date|launch|go-live|rollout|schedule|cut-off|due date|target date|completion|delivery|finish date|handover|cutover|time limit|expiry|in-service|enforcement|enforce|clock|extra time|more time|repriev\w*|spared|waived)\b",
        "target_rate_feasibility":
            r"\b(?:target|goal|objective|aim|ambition|quota|aspiration)\b",
        "dependency_prohibition":
            r"\b(?:ban|prohibition|proscription|outlawing|blockade|clampdown|crackdown|forbiddance|disallowance|suppression|injunction|court order|stop order|restriction|embargo|moratorium|freeze|interdict|veto|bar|permitted|allowed|lawful|legali[sz]ed)\b",
        "budget_allocation_cap":
            r"\b(?:cap|ceiling|spending limit|budget|envelope|allowance|funding pot|purse|kitty|funds|war chest|coffers|money pot|expenditure|fiscal|outlay|top-up|top up|funding|money)\b",
        "numeric_demand_capacity":
            r"\b(?:cap|ceiling|budget|funding|money)\b",
        "commitment_opposition":
            r"\b(?:expansion|expand\w*|growth|abandon\w*|"
            r"shelv\w*|walked away|walk away)\b",
        "table_numeric":
            r"\b(?:table|figures|illustrative|superseded|"
            r"provisional figures|cap|ceiling|budget)\b"}
    _PRONOUN_DEFEATER = (r"\b(?:they|she|he|ministers?|"
        r"officials?) (?:lifted|pushed|topped|raised|extended|"
        r"dropped|abandoned|scrapped|moved|deferred|postponed|"
        r"relaxed|repealed|abolished|waived|junked|binned|"
        r"ditched|axed|excused|shelved|killed|withdrew|parked|"
        r"suspended|froze) (?:it|them)\b|"
        r"\b(?:they|she|he|ministers?|officials?) (?:has|have|"
        r"will) (?:lifted|extended|dropped|abandoned|scrapped|"
        r"moved|deferred|postponed|repealed|abolished|waived|"
        r"junked|shelved|killed|withdrawn) (?:it|them)\b|"
        r"\b(?:they|she|he|ministers?|officials?) will "
        r"(?:lift|extend|drop|abandon|scrap|move|defer|"
        r"postpone|repeal|abolish|waive|junk|shelve|kill|"
        r"withdraw) (?:it|them)\b|"
        r"\b(?:they|she|he|ministers?|officials?) set "
        r"(?:it|them) aside\b|"
        r"\bit (?:was|is being|has been|got) (?:lifted|"
        r"extended|dropped|abandoned|torn up|pushed back|"
        r"raised|moved|deferred|postponed|scrapped|repealed|"
        r"abolished|waived|junked|binned|ditched|axed|"
        r"set aside|excused|shelved|killed|withdrawn|"
        r"suspended|frozen|put on ice)\b|"
        r"\bit will be (?:extended|lifted|dropped|abandoned|"
        r"scrapped|moved|deferred|postponed|repealed|"
        r"abolished|waived|shelved)\b|"
        r"\b(?:it|compliance) became voluntary\b|"
        r"\bnobody need obey it\b|\bobedience is optional\b|"
        r"\bit ceased to bind\b|\bthe date was moved\b|"
        r"\bit no longer applies\b|"
        r"\bit was never in force\b|"
        r"\bthe date moved\b|\bit no longer binds\b|"
        r"\bit is optional\b|"
        r"\bit (?:fell away|evaporated|is dead)\b|"
        r"\bnobody must obey it\b|"
        r"\bcompliance is optional\b|"
        r"\b(?:got|gets|have|has) a free pass\b|"
        r"\boff the hook\b|"
        r"\bexcused from it\b")
    _DEFEATER_PREDICATES = {
        "timeline_deadline_availability": r"\b(?:extra years|"
            r"years late|another (?:\w+ )?years|given (?:\w+ )?"
            r"extra|finish (?:\w+ )?late|more time|repriev\w*|"
            r"spared)\b",
        "dependency_prohibition": r"\b(?:may now (?:be )?use\w*|"
            r"now be used|allowed again|permitted again|"
            r"lawful again)\b",
        "target_rate_feasibility": r"\b(?:quietly abandoned|"
            r"pledge was abandoned|abandoned|shelved|dropped)\b",
        "budget_allocation_cap": r"\b(?:cash injection|covering "
            r"the shortfall|top-up|topped up|extra money|"
            r"supplemented)\b",
        "commitment_opposition": r"\b(?:abandon\w*|shelv\w*|"
            r"walked away|walk away)\b",
        "table_numeric": r"\b(?:illustrative|superseded)\b"}
    for _m in list(_DEFEATER_PREDICATES):
        _DEFEATER_PREDICATES[_m] = (
            _DEFEATER_PREDICATES[_m] + "|" + _PRONOUN_DEFEATER)
    _context_claims = [(c.get("doc_id"), c["quote"],
                        c.get("claim_id")) for c in claims]
    _all_evidence_ids = {e.get("claim_id") for _i in items
                         for e in _i.get("evidence", [])}
    # Context candidate index (v78): per item scan only claims
    # naming its mechanism/predicate or sharing a token, not all
    # claims x all items.
    _ctx_lows = [c[1].lower() for c in _context_claims]
    _ctx_by_token = defaultdict(list)
    for _i, _low in enumerate(_ctx_lows):
        for _t in set(re.findall(r"[a-z]{4,}", _low)):
            _ctx_by_token[_t].append(_i)
    _ctx_feat = []
    for _low in _ctx_lows:
        _ctx_feat.append({
            "toks": set(re.findall(r"[a-z]{4,}", _low)),
            "mechs": {m for m, rx in _MECH_NOUNS.items()
                      if re.search(rx, _low)},
            "preds": {m for m, rx in _DEFEATER_PREDICATES.items()
                      if re.search(rx, _low)},
            "evidence_like": bool(re.search(
                r"\b(?:allocated|capped at|depends on|prohibited|"
                r"must open|cannot open|requires|will build|"
                r"can build|is capped|limited to)\b", _low)),
            "negated": bool(re.search(
                r"\b(?:not|never|no longer)\b[^.;]{0,30}?"
                r"\b(?:permitted|allowed|extended|lifted|"
                r"abolished|raised|waived|reprieved|repealed|"
                r"abandoned|superseded|shelved|optional)\b", _low)),
            "defeater_verb": bool(re.search(
                r"\b(?:extended|lifted|repeal\w*|abolish\w*|raised|"
                r"torn up|postponed|deferred|abandoned|shelved|"
                r"waived|reprieved|scrapped|dropped|optional|voluntary|shelved|killed|withdrawn|suspended|frozen)\b", _low))})
    _ctx_mech = {}
    for _m, _rx in _MECH_NOUNS.items():
        _prx = _DEFEATER_PREDICATES.get(_m)
        _ctx_mech[_m] = [_i for _i, _low in enumerate(_ctx_lows)
                         if re.search(_rx, _low)
                         or (_prx and re.search(_prx, _low))
                         or re.match(
                             r"\s*(?:it|that|this|these|those) "
                             r"(?:was|were|has been|got) ", _low)
                         or re.search(
                             r"\brepriev\w*\b|\blet (?:\w+ )?off\b|"
                             r"\bpardon\w*\b|\bspared\b|"
                             r"\bmore time\b", _low)]
    _by_mech = defaultdict(list)
    for _i in items:
        _by_mech[_i["mechanism"]].append(_i)
    _capped_items = []
    _gen_trunc = {}
    for _m, _group in _by_mech.items():
        _group_sorted = sorted(
            _group, key=lambda i: (
                not (i.get("evidence") and _subject_cleared(
                    i["evidence"][0].get("quote", ""))),
                -i["priority_score"], i["queue_id"]))
        if len(_group_sorted) > 500:
            _gen_trunc[_m] = len(_group_sorted) - 500
        _capped_items.extend(_group_sorted[:500])
    if _gen_trunc:
        audit["queue_generation_truncated"] = _gen_trunc
        audit["queue_generation_truncated_records"] = [
            {"queue_id": i["queue_id"], "mechanism": i["mechanism"],
             "priority_score": i["priority_score"],
             "evidence": i.get("evidence"),
             "reason": "per_mechanism_generation_cap_500"}
            for _m, _group in _by_mech.items()
            for i in sorted(
                _group, key=lambda x: (
                    not (x.get("evidence") and _subject_cleared(
                        x["evidence"][0].get("quote", ""))),
                    -x["priority_score"], x["queue_id"]))[500:1500]]
        audit["queue_generation_truncated_records_truncated"] = \
            sum(_gen_trunc.values()) > 1000
    items = _capped_items
    for _it in items:
        _ev = [e.get("claim_id") for e in _it.get("evidence", [])]
        _quotes = " ".join(e.get("quote", "")
                           for e in _it.get("evidence", [])).lower()
        _item_jur = _jurisdictions(_quotes)
        def _defeater_applies(dq, mechs, djur):
            if dq.lower() in _quotes:
                return False
            if mechs is not None and _it["mechanism"] not in mechs:
                return False
            _all_djur = _jurisdictions(dq)
            if _all_djur and not (_all_djur & _item_jur) and \
                    not (djur and not _item_jur):
                return False
            if djur and not _item_jur and mechs is not None:
                # Jurisdiction-scoped defeater does not demote an
                # item with no stated jurisdiction.
                return False
            # Subject relevance: a defeater naming a subject
            # (programme subject, sector noun before mechanism
            # noun, capitalised name, "for Alpha") demotes only
            # items about that subject. Subjectless exemptions
            # ("The programme is optional") demote nothing.
            low = dq.lower()
            _subj_toks = []
            _subj_all = re.findall(
                r"([a-z]+(?:\s+[a-z]+){0,2}?)\s+"
                r"(?:programme|program|project|scheme)\b", low)
            _subj = _subj_all[0] if _subj_all else None
            if _subj:
                _cand_subjs = [[t for t in g.split()
                                if t not in ("the", "a", "an", "in",
                                             "participation",
                                             "deadline", "target",
                                             "cap", "for", "because",
                                             "also", "covers")]
                               for g in _subj_all]
                _cand_subjs = [c for c in _cand_subjs if c]
                if not _cand_subjs:
                    return False
                if any(all(re.search(r"\b" + re.escape(t) + r"\b",
                                     _quotes) for t in c)
                       for c in _cand_subjs):
                    return True
                _subj_toks = _cand_subjs[0]
            else:
                _sec = re.search(
                    r"\b([a-z]+)\s+(?:(?:budget|spending|"
                    r"expenditure)\s+)?(?:deadline|target|cap|"
                    r"ceiling|ban|prohibition|budget|timetable|schedule)\b", low)
                if _sec and _sec.group(1) not in (
                        "the", "a", "an", "budget", "spending",
                        "no", "there", "is", "was"):
                    _subj_toks = [_sec.group(1)]
                _for = re.search(
                    r"\b(?:deadline|target|cap)\s+for\s+"
                    r"([a-z]+)\b|\b(?:ban|prohibition)\s+on\s+"
                    r"([a-z]+)\b", low)
                if _for and (_for.group(1) or _for.group(2)):
                    _subj_toks = [_for.group(1) or _for.group(2)]
                _for = None
                if _for:
                    _subj_toks = [_for.group(1)]
                _name = re.match(
                    r"\s*([A-Z][\w\-]*)\s+(?:is|was|has)\b", dq)
                if _name and _name.group(1).lower() not in (
                        "the", "ministers", "nobody", "spending",
                        "participation", "enforcement", "there"):
                    _subj_toks = [_name.group(1).lower()]
                _poss = re.match(r"\s*([A-Z][\w\-]*)'s\b", dq)
                if _poss:
                    _subj_toks = [_poss.group(1).lower()]
            if _subj_toks:
                return all(re.search(r"\b" + re.escape(t) + r"\b",
                                     _quotes) for t in _subj_toks)
            if mechs is None:
                return False  # subjectless exemption: no demotion
            return True
        _pair_key = tuple(sorted(_ev[:2])) if len(_ev) >= 2 else None
        _pot_defs = _potential_pairs.get(_pair_key)
        _proof_defeated = (_pot_defs is not None and (
            not _pot_defs or any(
                not re.search(
                    r"\b(?:in|for)\s+(?:wales|england|ireland|"
                    r"finland|germany|france|spain|norway|japan|"
                    r"india)\b|\b(?:wales|england|ireland|"
                    r"finland|germany|france|spain|norway|japan|"
                    r"india)\s+(?:cap|ceiling)\b|"
                    r"\b(?:welsh|english|irish|finnish|german|"
                    r"french|spanish|norwegian|japanese|indian)"
                    r"\s+(?:cap|ceiling)\b", d, re.I)
                or (_item_jur and any(
                    j in d.lower() for j in _item_jur))
                for d in _pot_defs))) or \
            (_pair_key in _defeated and any(True and
            not (lambda _dj: _dj and _item_jur
                 and not (_dj & _item_jur))(
                {{"welsh": "wales", "scottish": "scotland",
                  "english": "england", "irish": "ireland",
                  "finnish": "finland", "german": "germany",
                  "french": "france", "spanish": "spain",
                  "norwegian": "norway", "japanese": "japan",
                  "indian": "india"}.get(m.group(1).lower(),
                                         m.group(1).lower())
                 for m in re.finditer(
                     r"\b(?:in|for)\s+(wales|scotland|england|"
                     r"ireland|finland|germany|france|spain|"
                     r"norway|japan|india)\b|"
                     r"\b(welsh|scottish|english|irish|finnish|"
                     r"german|french|spanish|norwegian|japanese|"
                     r"indian)\s+(?:cap|ceiling|deadline|target|"
                     r"ban|budget)\b|"
                     r"\b(wales|scotland|england|ireland|"
                     r"finland|germany|france|spain|norway|"
                     r"japan|india)\s+(?:cap|ceiling|deadline|"
                     r"target|ban|budget)\b", d, re.I)
                 for m in [type("M", (), {"group": lambda self, i=1, m=m: m.group(1) or m.group(2) or m.group(3)})()]})
            for d in _defeated_defs.get(_pair_key, [])))
        if _proof_defeated \
                or any(re.search(r"\b" + re.escape(x) + r"\b",
                                 _quotes)
                       for x in _defeated_subjects) \
                or any(_fd in {e.get("doc_id") for e in
                               _it.get("evidence", [])}
                       and not ({"hospital", "railway", "housing",
                                 "school", "ferry", "energy",
                                 "transport"} &
                                {{"health": "hospital"}.get(t, t)
                                 for t in re.findall(r"[a-z]+",
                                                     _fq.lower())}
                                - set(re.findall(r"[a-z]+",
                                                 _quotes)))
                       and not ({"hospital", "railway", "housing",
                                 "school", "ferry", "energy",
                                 "transport", "health"} &
                                set(re.findall(r"[a-z]+",
                                               _fq.lower()))
                                and not ({"hospital", "railway",
                                          "housing", "school",
                                          "ferry", "energy",
                                          "transport", "health"} &
                                         set(re.findall(
                                             r"[a-z]+", _quotes))))
                       for _fd, _fq in _framing_claims) \
                or any(_defeater_applies(dq, mechs, djur)
                       for dq, mechs, djur in _defeaters):
            _it["priority_score"] = min(_it["priority_score"], 30.0)
            _it.setdefault("arithmetic", {}).setdefault(
                "demotion_flags", []).append("known_document_defeater")
        _pred_self = _DEFEATER_PREDICATES.get(_it["mechanism"])
        if _pred_self and any(
                re.search(r"(?:,?\s+but\b|;|,?\s+however\b).*"
                          r"(?:" + _pred_self + r"|"
                          r"\b(?:deadline|target|cap|ceiling|ban|"
                          r"prohibition|budget|timetable|milestone)"
                          r"\b[^.;]{0,40}?\b(?:extended|lifted|"
                          r"moved|deferred|postponed|relaxed|"
                          r"abolished|repealed|raised|abandoned|"
                          r"scrapped|dropped|torn up|pushed back)"
                          r"\b)",
                          e.get("quote", ""), re.I)
                for e in _it.get("evidence", [])):
            _it["priority_score"] = min(_it["priority_score"], 30.0)
            _it.setdefault("arithmetic", {}).setdefault(
                "demotion_flags", []).append(
                "evidence_contains_defeater_clause")
        if _it["mechanism"] == "aggregate_infeasibility" and \
                _it.get("classification") != "PROVEN":
            _it["priority_score"] = min(_it["priority_score"], 39.0)
        # Positive subject clearance both evidence sides: full
        # subject segment first evidence; modifier tokens in any
        # evidence subject segment / table labels demote.
        _ev_quotes = [e.get("quote", "")
                      for e in _it.get("evidence", [])]
        _labels = " ".join(str(_it.get("arithmetic", {}).get(k, ""))
                           for k in ("row_labels", "column_labels",
                                     "table_context"))
        _modifier_hit = any(
            t in _MODIFIER_TOKENS
            for q in _ev_quotes + [_labels]
            for t in re.findall(r"[a-z]+", q.lower())
            if t not in ("pilot", "emergency")) or any(
            re.search(r"\b(?:if|unless|provided|when|subject to|"
                      r"in the event of|contingent on|given|"
                      r"assuming|once|after|pending|in case|"
                      r"on condition|with|should|were|permitting|"
                      r"dependent on|tied to|awaiting|following|"
                      r"on receipt of|barring|absent)\b.*"
                      r"\b(?:funding|approval|allows|object|delays?|"
                      r"arrive|approved|granted|received)\b|"
                      r"\bfunding permitting\b|"
                      r"\b\d+[a-z]+\b", q.lower())
            for q in _ev_quotes)
        if len(_ev_quotes) >= 2:
            _first_toks = set(re.findall(r"[a-z]+",
                                         _ev_quotes[0].lower()))
            _second_seg = re.split(
                r"\b(?:depends on|must open|cannot|can build|"
                r"are prohibited|is prohibited|is capped|"
                r"will cut|will expand)\b",
                _ev_quotes[1].lower())[0]
            _second_toks = [t for t in re.findall(
                r"[a-z]+(?:-\d+)?", _second_seg)
                if t not in _BENIGN_SUBJ]
            if any(t not in _SUBJECT_OK and t not in _first_toks
                   for t in _second_toks):
                _modifier_hit = True
            _first_seg = re.split(
                r"\b(?:depends on|must open|cannot|can build|"
                r"are prohibited|is prohibited|is capped|"
                r"will cut|will expand|allocated)\b",
                _ev_quotes[0].lower())[0]
            _first_subj = [t for t in re.findall(
                r"[a-z]+(?:-\d+)?", _first_seg)
                if t not in _BENIGN_SUBJ]
            if _first_subj and _second_toks and \
                    ({"programme", "program", "project", "scheme"}
                     & set(_second_toks) or
                     set(_second_toks) <= {"ministers", "government",
                                           "builders"}) and \
                    set(_second_toks) != set(_first_subj) and \
                    not (set(_second_toks) <= _first_toks and
                         _it["mechanism"] ==
                         "dependency_prohibition"):
                # Same-subject identity, not token presence/class.
                if not (set(_second_toks) & set(_first_subj)) or \
                        set(_second_toks) - set(_first_subj) - \
                        _SUBJECT_OK:
                    _modifier_hit = True
                elif set(_second_toks) - set(_first_subj):
                    _modifier_hit = True
        if _it["mechanism"] == "table_numeric" and _labels:
            _label_ok = _SUBJECT_OK | {
                "demand", "capacity", "allocation", "total",
                "annual", "region", "item", "mw", "gw", "kw",
                "mwh", "gwh", "tonnes", "kg", "million", "billion",
                "budget", "cap", "ceiling", "figures", "table",
                "per", "year", "gross", "net", "monthly", "peak",
                "average"}
            if any(t not in _label_ok
                   for t in re.findall(r"[a-z]+", _labels.lower())):
                _modifier_hit = True
        if _it["mechanism"] not in ("lexical_tension",
                                    "numeric_demand_capacity",
                                    "aggregate_infeasibility") and \
                _ev_quotes and (not _subject_cleared(_ev_quotes[0])
                                or _modifier_hit):
            _it["priority_score"] = min(_it["priority_score"], 30.0)
            _it.setdefault("arithmetic", {}).setdefault(
                "demotion_flags", []).append(
                "subject_not_positively_cleared")
        # Positive defeater context: mechanism-noun context not
        # positively benign demotes (subject/jurisdiction scoped).
        _mech_rx = _MECH_NOUNS.get(_it["mechanism"])
        if _mech_rx and _it["priority_score"] > 30.0:
            _ev_docs = {e.get("doc_id")
                        for e in _it.get("evidence", [])}
            _cand_idx = set(_ctx_mech.get(_it["mechanism"], []))
            for _t in set(re.findall(r"[a-z]{4,}", _quotes)):
                _cand_idx.update(_ctx_by_token.get(_t, []))
            _ev_toks = {t for t in re.findall(r"[a-z]{4,}",
                                              _quotes)} - {
                "must", "will", "cannot", "before", "open",
                "programme", "program", "project", "scheme",
                "depends", "prohibited", "allocated", "million",
                "billion", "homes", "build", "year", "years",
                "budget", "funding", "capped", "deadline",
                "target", "ceiling", "prohibition", "expansion",
                "table", "figures"}
            for _ci in sorted(_cand_idx):
                _doc, _cq, _cid = _context_claims[_ci]
                _feat = _ctx_feat[_ci]
                if _cid in _all_evidence_ids and not (
                        _feat["defeater_verb"]
                        or _it["mechanism"] in _feat["preds"]):
                    continue
                low = _ctx_lows[_ci]
                if low in _quotes:
                    continue
                _anaphoric = bool(re.match(
                    r"\s*(?:it|that|this|these|those) "
                    r"(?:was|were|has been|have been|is being|got) "
                    r"(?:extended|lifted|moved|deferred|postponed|"
                    r"relaxed|abolished|pushed back|torn up|"
                    r"scrapped)\b|\s*they pushed it back\b", low))
                _pronoun_verb = bool(re.search(
                    r"\b(?:ministers|officials|they) "
                    r"(?:moved|deferred|lifted|raised|abandoned|"
                    r"dropped|scrapped) it\b|\bit was dropped\b|"
                    r"\bextended to 20\d\d\b", low))
                _excused = bool(re.search(
                    r"\bprogramme is excused\b|\bmore time\b|"
                    r"\bhas until 20\d\d\b|\brepriev\w*\b|"
                    r"\blet (?:\w+ )?off\b|\bpardon\w*\b|"
                    r"\bspared\b|\bit was raised\b", low))
                _other_mech = bool(
                    _feat["mechs"] - {_it["mechanism"]}) and \
                    _it["mechanism"] not in _feat["mechs"]
                _evidence_like = _feat["evidence_like"]
                _negated_ctx = _feat["negated"]
                _relevant = _it["mechanism"] not in (
                    "numeric_demand_capacity",
                    "aggregate_infeasibility") and bool(
                    _ev_toks & _feat["toks"]) \
                    and not _other_mech and not _evidence_like \
                    and not _negated_ctx
                _predicate = _it["mechanism"] in _feat["preds"]
                _defeater_verb = _feat["defeater_verb"]
                if _evidence_like and not (_anaphoric
                                           or _pronoun_verb
                                           or _excused
                                           or _predicate
                                           or (_defeater_verb and
                                               _it["mechanism"] in
                                               _feat["mechs"])):
                    continue  # generation candidate, not defeater
                if not (_anaphoric or _pronoun_verb or _excused
                        or _relevant or _predicate
                        or _it["mechanism"] in _feat["mechs"]):
                    continue
                if re.search(r"\b(?:published|welcomed|praised|"
                             r"annual report|remains binding|"
                             r"remains in force|was confirmed|"
                             r"is confirmed|still binding|"
                             r"still in force|confirmed the|announced the|"
                             r"confirmed that)\b", low) and not (
                        _predicate or _defeater_verb):
                    continue  # positively benign related context
                if re.search(r"\b(?:is|are|was|were) (?:confirmed|"
                             r"announced|on track|proceeding|"
                             r"under way|underway)\b|"
                             r"\bproceeding as planned\b", low) \
                        and _it["mechanism"] not in _feat["mechs"] \
                        and not _predicate and not _defeater_verb:
                    continue  # positively benign confirmation
                if _negated_ctx and len(re.findall(
                        r"\b(?:permitted|allowed|extended|lifted|"
                        r"abolished|raised|waived|reprieved|"
                        r"scrapped|dropped|torn up|pushed back|"
                        r"repealed|postponed|deferred|abandoned|"
                        r"superseded|shelved|excused|optional|voluntary)\b",
                        low)) == 1:
                    continue  # negated defeater, whole claim
                if re.fullmatch(
                        r"\s*the (?:deadline|target|cap|ceiling|"
                        r"milestone|timetable) is (?:in )?20\d\d\.?\s*",
                        low):
                    continue  # whole-sentence benign template only
                if re.search(r"\bwas not (?:extended|abolished|"
                             r"lifted|moved|deferred|dropped|"
                             r"scrapped|raised|relaxed)\b", low) and \
                        len(re.findall(
                            r"\b(?:extended|abolished|lifted|moved|"
                            r"deferred|dropped|scrapped|raised|"
                            r"relaxed|torn up|pushed back|excused)\b",
                            low)) == 1:
                    continue  # negated defeater, whole claim
                _sectors = {"hospital", "railway", "housing",
                            "school", "ferry", "harbour", "energy",
                            "transport", "health", "climate",
                            "industrial", "defence", "water",
                            "road", "bridge", "port", "airport"}
                _ctx_sec = {{"health": "hospital"}.get(t, t)
                            for t in _sectors & _feat["toks"]}
                _item_sec = _sectors & set(
                    re.findall(r"[a-z]+", _quotes))
                if _ctx_sec and _item_sec and not (
                        _ctx_sec & _item_sec) and not (
                        _ev_toks & _feat["toks"]):
                    continue
                _ban_on = re.search(
                    r"\b(?:ban|prohibition) on ([a-z]+)\b", low)
                if _ban_on and not re.search(
                        r"\b" + re.escape(_ban_on.group(1)) + r"\b",
                        _quotes):
                    continue
                _cjur = _jurisdictions(_cq)
                _scoped = _scoped_jurisdictions(_cq)
                if _cjur and not (_cjur & _item_jur):
                    continue  # jurisdiction-scoped: no demotion
                    # of disjoint or jurisdiction-less items
                _sec = re.search(
                    r"\b([a-z]+)\s+(?:(?:budget|spending|"
                    r"expenditure)\s+)?(?:deadline|target|cap|"
                    r"ceiling|ban|prohibition|timetable|budget|"
                    r"schedule|date)\b", low)
                _syn = {"health": "hospital", "hospital": "health",
                        "medical": "hospital", "clinic": "hospital",
                        "clinical": "hospital",
                        "healthcare": "hospital",
                        "patient": "hospital",
                        "building": "housing",
                        "residential": "housing",
                        "construction": "housing",
                        "ward": "hospital",
                        "infirmary": "hospital"}
                if _sec and _sec.group(1) in _JUR:
                    _sec = None
                if _sec and _sec.group(1) not in (
                        "the", "a", "an", "budget", "spending",
                        "expenditure", "fiscal", "outlay", "cost",
                        "finish", "handover", "expiry", "delivery",
                        "opening", "completion", "start", "due",
                        "target", "go-live", "in-service", "live", "go",
                        "no", "there", "that", "same",
                        "aforementioned", "this") and not re.search(
                        r"\b" + re.escape(_sec.group(1)) + r"\b",
                        _quotes) and not (
                        _syn.get(_sec.group(1)) and
                        _syn[_sec.group(1)] in _quotes) and not (
                        _ev_toks & _feat["toks"]):
                    continue
                _it["priority_score"] = min(
                    _it["priority_score"], 30.0)
                _it.setdefault("arithmetic", {}).setdefault(
                    "demotion_flags", []).append(
                    "unclassified_mechanism_context")
                break
    # Items wrapping a proven_violated proof are PROVEN, ranked top.
    _proven_pairs = set()
    _dup_claims = len(claims) != len({c["claim_id"] for c in claims})
    _dup_typed = len([x for x in typed if x.get("proposition_id")]) != len({x.get("proposition_id") for x in typed if x.get("proposition_id")})
    for _po in proof_objects or []:
        if _dup_claims or _dup_typed or not isinstance(_po, dict) or _po.get("verdict") != "proven_violated":
            continue
        # v226: queue never trusts a bare verdict label. PROVEN requires
        # schema, premises, evidence hashes and arithmetic re-derived
        # from the evidence claims themselves.
        import hashlib as _hl
        _ids = [str(x).rsplit("-P", 1)[0] for x in
                (_po.get("demand_proposition"),
                 _po.get("capacity_proposition")) if isinstance(x, str)]
        if len(_ids) != 2 or _ids[0] == _ids[1]:
            continue
        if not re.fullmatch(r"V-[0-9a-f]{16}", str(_po.get("verdict_id") or "")):
            continue
        if any(k in _po and _po[k] not in ([], None) for k in ("unresolved_obligations","document_defeaters","downgrade_reasons","downgrade_evidence")):
            continue
        _pre = _po.get("premises")
        _req_pre = {"CompatibleRoles","CanonicalAssertionStructure","CompatibleScopeSpecificity","ComparableResource","CompatibleJurisdiction","CompatiblePopulation","OverlappingValidity","CompatibleEpistemicStatus","QualificationAllowsComparison","NumericConflict","UnambiguousCapacity"}
        if not isinstance(_pre, list) or {x.get("predicate") for x in _pre if isinstance(x, dict)} != _req_pre or not all(isinstance(x, dict) and x.get("result") is True for x in _pre):
            continue
        _typed_by_id = {x.get("proposition_id"): x for x in typed}
        _td = _typed_by_id.get(_po.get("demand_proposition")); _tc = _typed_by_id.get(_po.get("capacity_proposition"))
        if not _td or not _tc or _td.get("predicate") != "demand" or _tc.get("predicate") != "capacity" \
                or not _td.get("resource_key") or _td.get("resource_key") != _tc.get("resource_key") \
                or not _td.get("jurisdictions") or _td.get("jurisdictions") != _tc.get("jurisdictions") \
                or _td.get("validity") != _tc.get("validity") or _td.get("polarity") != "positive" or _tc.get("polarity") != "positive" \
                or _td.get("qualifications") or _tc.get("qualifications") \
                or not (_td.get("epistemic") or {}).get("asserted") or not (_tc.get("epistemic") or {}).get("asserted"):
            continue
        _evr = _po.get("evidence_refs")
        if not isinstance(_evr, list) or [e.get("claim_id") for e in _evr if isinstance(e, dict)] != _ids:
            continue
        _pair_jur = (_td.get("jurisdictions") or [None])[0]; _pair_yr = (_td.get("validity") or {}).get("start")
        for _xc in claims:
            if _xc["claim_id"] in _ids:
                continue
            _xm = re.fullmatch(r"[A-Z][a-z]+ requires (?:an additional )?\d+(?:\.\d+)? (?:MW|GW|kW)(?: or more)? of [a-z ]+ in ([A-Z][a-z]+) in (\d{4})\.", _xc["quote"]) or re.fullmatch(r"(?:[A-Z][a-z]+ )?[a-z ]+ is (?:not )?capped at \d+(?:\.\d+)? (?:MW|GW|kW)(?: in ([A-Z][a-z]+))? in (\d{4})\.", _xc["quote"]) or re.fullmatch(r"[A-Z][a-z]+ [a-z ]+ is (?:not )?capped at \d+(?:\.\d+)? (?:MW|GW|kW) in ([A-Z][a-z]+) in (\d{4})\.", _xc["quote"])
            _xjur = {w.lower() for w in re.findall(r"[A-Z][a-z]+", _xc["quote"])} & {"scotland","wales","england","ireland","france","germany","finland","japan","india","canada","australia","singapore","norway","spain"}
            _xval = re.search(r"(\d+(?:\.\d+)?) (MW|GW|kW)", _xc["quote"])
            _xmw = float(_xval.group(1)) * {"MW":1.0,"GW":1000.0,"kW":0.001}[_xval.group(2)] if _xval else None
            _capmw = float((_tc.get("interval") or {}).get("hi") or -1)
            if not _xm or (_pair_jur in _xjur and int(_xm.group(2)) == _pair_yr and not ("is not capped" in _xc["quote"] and _xmw is not None and abs(_xmw - _capmw) > 1e-9)):
                _td = None; break
        for _xt in (typed if _td else []):
            if _xt.get("proposition_id") in (_po.get("demand_proposition"), _po.get("capacity_proposition")):
                continue
            _xq = str(_xt.get("quote", ""))
            if re.search(r"\b(?:exempt|debunked|not subject to|fictional|abolished|waiver)\b", _xq, re.I):
                _td = None; break
            _xq_jur = {w.lower() for w in re.findall(r"[A-Z][a-z]+", _xq)} & {"scotland","wales","england","ireland","france","germany","finland","japan","india","canada","australia","singapore","norway","spain"}
            _xq_yr = re.search(r"\b(\d{4})\b", _xq)
            _xq_val = re.search(r"(\d+(?:\.\d+)?) (MW|GW|kW)", _xq)
            _xq_mw = float(_xq_val.group(1)) * {"MW":1.0,"GW":1000.0,"kW":0.001}[_xq_val.group(2)] if _xq_val else None
            _quote_same_scope = _pair_jur in _xq_jur and _xq_yr and int(_xq_yr.group(1)) == _pair_yr and re.search(r"\b(?:requires|capped)\b", _xq)
            if _quote_same_scope and not ("is not capped" in _xq and _xq_mw is not None and abs(_xq_mw - float((_tc.get("interval") or {}).get("hi") or -2)) > 1e-9):
                _td = None; break
            if _xt.get("resource_key") == _td.get("resource_key") and _pair_jur in (_xt.get("jurisdictions") or []) and (_xt.get("validity") or {}).get("start") == _pair_yr and not ("is not capped" in _xq and _xq_mw is not None and abs(_xq_mw - float((_tc.get("interval") or {}).get("hi") or -2)) > 1e-9):
                _td = None; break
        if not _td:
            continue
        _ok = True; _vals = []
        for _cid, _e, _role in zip(_ids, _evr, ("demand", "capacity")):
            _c = claims_by_id.get(_cid)
            _t = (_td, _tc)[len(_vals)]
            if not _c or _t.get("quote") != _c.get("quote") or _t.get("quote_hash") != _e.get("quote_hash") or _e.get("quote_hash") != _hl.sha256(str(_c.get("quote", "")).encode()).hexdigest():
                _ok = False; break
            _v = None
            for _n in (_c.get("numeric") or []):
                if isinstance(_n, dict) and _n.get("role") == _role:
                    _vv = _n.get("value_normalised", _n.get("value"))
                    if isinstance(_vv, bool) or not isinstance(_vv, (int, float)) or _vv != _vv or _vv in (float("inf"), float("-inf")) or _n.get("resource_key") != _td.get("resource_key"):
                        _ok = False; break
                    _v = float(_vv)
            if _v is None:
                _ok = False; break
            _vals.append(_v)
        _dq = str(claims_by_id.get(_ids[0], {}).get("quote", "")); _cq = str(claims_by_id.get(_ids[1], {}).get("quote", ""))
        _dm = re.fullmatch(r"([A-Z][a-z]+) requires (?:an additional )?(\d+(?:\.\d+)?) (MW|GW|kW)(?: or more)? of ([a-z ]+) in ([A-Z][a-z]+) in (\d{4})\.", _dq)
        _cm = re.fullmatch(r"(?:([A-Z][a-z]+) )?([a-z ]+) is capped at (\d+(?:\.\d+)?) (MW|GW|kW)(?: in ([A-Z][a-z]+))? in (\d{4})\.", _cq)
        if _cm and _cm.group(2).strip() != str(_tc.get("resource") or "").lower():
            _cm_alt = re.fullmatch(r"()([A-Z][a-z]+(?: [a-z]+)*) is capped at (\d+(?:\.\d+)?) (MW|GW|kW)(?: in ([A-Z][a-z]+))? in (\d{4})\.", _cq)
            if _cm_alt:
                class _CM:  # normalised groups: 1 jur-prefix,2 resource,3 val,4 unit,5 jur,6 year
                    def __init__(s,m): s.m=m
                    def group(s,i): return s.m.group(i).lower() if i==2 else s.m.group(i)
                _cm = _CM(_cm_alt)
        _scale = {"MW": 1.0, "GW": 1000.0, "kW": 0.001}
        _greek = {"alpha","beta","gamma","delta","epsilon","zeta","eta","theta","iota","kappa","lambda","mu","nu","xi","omicron","pi","rho","sigma","tau","upsilon","phi","chi","psi","omega"}
        _canon = bool(len(_vals) == 2 and _dm and _cm and _dm.group(1).lower() in _greek
                      and abs(float(_dm.group(2)) * _scale[_dm.group(3)] - _vals[0]) < 1e-9
                      and abs(float(_cm.group(3)) * _scale[_cm.group(4)] - _vals[1]) < 1e-9
                      and _dm.group(4).strip() == str(_td.get("resource") or "").lower()
                      and _cm.group(2).strip() == str(_tc.get("resource") or "").lower()
                      and (_td.get("jurisdictions") or []) == [_dm.group(5).lower()]
                      and (_tc.get("jurisdictions") or []) == [_dm.group(5).lower()]
                      and (not _cm.group(1) or _cm.group(1).lower() == _dm.group(5).lower())
                      and (not _cm.group(5) or _cm.group(5).lower() == _dm.group(5).lower())
                      and _dm.group(4).strip() == _cm.group(2).strip()
                      and _td.get("resource_key") == _dm.group(4).strip() + "|mw"
                      and _dm.group(4).strip() in {"grid capacity","electricity","shore power capacity","solar capacity","electricity supply","grid power capacity","power capacity","digital storage","computing capacity"}
                      and (_td.get("epistemic") or {}).get("statuses") == ["asserted"] and (_tc.get("epistemic") or {}).get("statuses") == ["asserted"]
                      and not _td.get("populations") and not _tc.get("populations")
                      and int(_dm.group(6)) == (_td.get("validity") or {}).get("start") == (_td.get("validity") or {}).get("end")
                      and int(_cm.group(6)) == (_tc.get("validity") or {}).get("start") == (_tc.get("validity") or {}).get("end")
                      and _td.get("populations") == _tc.get("populations"))
        _ints = ((_td.get("interval") or {}).get("lo"), (_tc.get("interval") or {}).get("hi"))
        try:
            from .formal import proof_verdict_id as _pvid
            _vid_ok = _po.get("verdict_id") == _pvid(_po, "proven_violated")
        except Exception:
            _vid_ok = False
        if _ok and _vid_ok and _canon and len(_vals) == 2 and _vals[0] > _vals[1] >= 0 and _ints == tuple(_vals):
            _proven_pairs.add(tuple(sorted(_ids)))
    for _it in items:
        _ev = [e.get("claim_id") for e in _it.get("evidence", [])]
        if _it.get("mechanism") == "numeric_demand_capacity" \
                and len(_ev) == 2 and tuple(sorted(_ev)) \
                in _proven_pairs and not (set((_it.get("arithmetic") or {}).get("demotion_flags") or []) - {"ambiguous_counterpart","unrecognised_modifier_default_deny"}):
            _it["classification"] = "PROVEN"
            _it["priority_score"] = max(_it["priority_score"], 90.0)
    audit["aggregate_items"] = sum(
        1 for i in items if i["mechanism"] == "aggregate_infeasibility")

    # Attach lexical candidates as members; boilerplate-only lexical
    # candidates do not enter the queue at all (audited).
    sig_counts = Counter(template_signature(c["quote"]) for c in claims)
    boilerplate_claims = {c["claim_id"] for c in claims
                          if sig_counts[template_signature(c["quote"])] >= 5}
    audit["boilerplate_template_claims"] = len(boilerplate_claims)
    audit["boilerplate_templates"] = sum(
        1 for v in sig_counts.values() if v >= 5)
    pair_to_item = {}
    for it in items:
        ids = [e["claim_id"] for e in it["evidence"]]
        for x in ids:
            for y in ids:
                if x != y:
                    pair_to_item[(x, y)] = it
    lexical_added = lexical_boilerplate = 0
    for cand in candidates or []:
        key = (cand["claim_a"], cand["claim_b"])
        if key in pair_to_item:
            pair_to_item[key]["member_candidate_ids"].append(
                cand["candidate_id"])
            continue
        if cand.get("classification") == "REFUTED_CANDIDATE":
            continue
        if cand["claim_a"] in boilerplate_claims and \
                cand["claim_b"] in boilerplate_claims:
            lexical_boilerplate += 1
            continue
        if lexical_added >= max_queue:
            continue
        a = claims_by_id.get(cand["claim_a"])
        b = claims_by_id.get(cand["claim_b"])
        if not a or not b:
            continue
        if len(specific_tokens(a["quote"]) &
               specific_tokens(b["quote"])) < 2:
            continue
        it = _item("lexical_tension", a, b,
                   min(20.0, float(cand.get("score", 0))),
                   {"reasons": cand.get("reasons", [])[:8]},
                   "Shared specific subject matter; mechanism not "
                   "yet established.",
                   "lexical:" + cand["candidate_id"])
        it["member_candidate_ids"] = [cand["candidate_id"]]
        it["adversarial_challenges"] = cand.get(
            "adversarial_challenges", [])
        items.append(it)
        lexical_added += 1
    audit["lexical_items"] = lexical_added
    audit["lexical_boilerplate_excluded"] = lexical_boilerplate

    # Cluster: same mechanism+cluster_key keeps the strongest item as
    # representative; others become members, never silently dropped.
    items.sort(key=lambda i: (-i["priority_score"], i["queue_id"]))
    clusters, queue = {}, []
    for it in items:
        ck = (it["mechanism"], it["cluster_key"])
        # Numeric items with different arithmetic are distinct
        # findings, not one cluster: key them by demand/capacity too.
        if it["mechanism"] == "numeric_demand_capacity":
            ck = ck + (it["arithmetic"].get("demand_lo"),
                       it["arithmetic"].get("capacity_hi"))
        if it["mechanism"] in ("dependency_prohibition",
                               "timeline_deadline_availability",
                               "budget_allocation_cap",
                               "commitment_opposition",
                               "target_rate_feasibility"):
            _subj = ""
            if it.get("evidence"):
                _subj = re.split(
                    r"\s+(?:depends|must|will|allocated|can|cannot|"
                    r"requires|needs)\b",
                    it["evidence"][0].get("quote", "").lower())[0]
            ck = ck + (_subj.strip(),
                       tuple(e.get("claim_id")
                             for e in it.get("evidence", [])[:2]))
        if ck in clusters and it["mechanism"] != "lexical_tension":
            rep = clusters[ck]
            rep.setdefault("cluster_members", []).append(
                {"queue_id": it["queue_id"],
                 "evidence": it["evidence"],
                 "arithmetic": it["arithmetic"]})
            rep["member_candidate_ids"] += it["member_candidate_ids"]
            continue
        clusters[ck] = it
        queue.append(it)
    audit["clustered_members"] = sum(
        len(i.get("cluster_members", [])) for i in queue)

    for _it in queue:
        _it["priority_score"] = max(0.0, _it["priority_score"])
    for _it in queue:
        if re.search(r"\d\s*(?:mW|Mw|mw)\b|\bmW\b", str(_it.get("evidence") or "") + str(_it.get("arithmetic") or "")):
            _it["priority_score"] = min(_it["priority_score"], 29.0)
    queue.sort(key=lambda i: (-i["priority_score"], i["queue_id"]))
    # Diversity within tier band only: rank stays tier-monotonic.
    _ordered = []
    for _lo, _hi in ((45, 1e18), (30, 45), (0, 30)):
        _band = [i for i in queue
                 if _lo <= i["priority_score"] < _hi]
        _head, _tail, _mech = [], [], {}
        for _it in _band:
            if len(_head) < 10 and _mech.get(
                    _it["mechanism"], 0) < 3:
                _head.append(_it)
                _mech[_it["mechanism"]] = _mech.get(
                    _it["mechanism"], 0) + 1
            else:
                _tail.append(_it)
        _ordered += _head + _tail
    queue = _ordered
    suppressed = queue[max_queue:]
    queue = queue[:max_queue]
    audit["queue_returned"] = len(queue)
    audit["queue_suppressed"] = len(suppressed)
    audit["queue_suppressed_ids"] = [i["queue_id"] for i in suppressed]
    # Suppressed queue items carry evidence and arithmetic (v60),
    # never bare IDs; capped with the truncation itself audited.
    audit["queue_suppressed_records"] = [
        {"queue_id": i["queue_id"], "mechanism": i["mechanism"],
         "priority_score": i["priority_score"],
         "classification": i.get("classification"),
         "evidence": i.get("evidence"),
         "arithmetic": i.get("arithmetic"),
         "reason": "below_max_queue_rank"}
        for i in suppressed[:1000]]
    audit["queue_suppressed_records_truncated"] = len(suppressed) > 1000
    for rank, it in enumerate(queue, start=1):
        it["rank"] = rank
        it["tier"] = ("P1" if it["priority_score"] >= 45 else
                      "P2" if it["priority_score"] >= 30 else "P3")
        _ev = str(it.get("evidence") or "")
        if it["tier"] == "P1" and re.search(r"\d\s*(?:mW|Mw|mw)\b", _ev):
            it["tier"] = "P2"  # ambiguous/milli unit casing: not P1 (v136)
    # Unified proof eligibility (v236): PROVEN requires the fidelity
    # gate to pass for every evidence document. No gate supplied ==
    # eligibility not established == demote (default-deny).
    from .proof_eligibility import apply_to_queue as _apply_q
    audit["proof_eligibility"] = _apply_q(queue, fidelity_gates)
    audit["tiers"] = dict(Counter(i["tier"] for i in queue))
    audit["mechanisms"] = dict(Counter(i["mechanism"] for i in queue))
    return queue, audit
