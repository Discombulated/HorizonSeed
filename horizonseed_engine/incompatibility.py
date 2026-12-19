"""Incompatibility gates for candidate claim pairs.

Verification proposes candidate types from lexical/numeric patterns.  A
candidate is not an incompatibility merely because the quotes share policy
vocabulary, a topic label, or a dependency statement.  This module applies
five explicit gates, each ``pass`` / ``fail`` / ``unknown`` with a reason:

``actor``
    The commitments must be attributable to the same actor, or (for a
    constraint) the constraint must be attributable to the document/scope
    that binds the aim.  Same-document claims pass on a relational
    document-speaker basis; disjoint named actors fail; different
    documents with no shared named actor are ``unknown``.
``scope``
    The quotes must concern the same concrete subject/scope.  Shared
    generic vocabulary or a shared topic label alone is ``unknown``;
    explicitly disjoint subjects/qualifiers ``fail``.
``time``
    The periods must overlap.  A constraint that lifts before the aim's
    date, or disjoint explicit periods, ``fail``.  Missing temporal
    anchors are ``unknown`` and cap the label at ``conditional``.
``constraint_prevents``
    Something in the quotes must actually prevent the aim: numeric
    infeasibility, explicit opposite polarity over the same action,
    a timeline that runs past the deadline, an independence aim negated
    by foreign dependency, a typed scope limit, or an explicit
    cannot/shortage/unavailable mechanism.  Dependency alone, and
    numerically compatible target/limit pairs, ``fail``.  A generic
    unquantified limitation is ``unknown`` (conditional at most).
``exception_qualification_sequencing``
    An exception carving the aim out of the constraint, a qualification
    on the aim ("where feasible", "subject to ..."), a remedy/resolved
    limitation, or sequencing that places the aim after the constraint
    lifts ``fail``.  An exception/sequencing marker whose scope cannot
    be tied to the aim from the quotes is ``unknown`` (conditional at
    most).  Absence of such a marker in the two quotes is a ``pass`` for
    these quotes only; it is not proof none exists elsewhere.

Verdict rules (applied by verification.py, which never upgrades a pair
verification itself labelled unsupported):

* any ``fail``, or ``unknown`` actor, or ``unknown`` scope -> rejected
  (``unsupported``) with the gate reasons recorded;
* ``unknown`` time / prevents / exception -> at most ``conditional``,
  flagged in reasons and missing evidence;
* ``demonstrated`` requires every gate to pass.

This is deterministic quote-local logic.  It does not establish actor
identity, scope identity, or period overlap beyond what the two quotes
(and same-document provenance) state, and it is not a validated accuracy
claim.
"""
import re

from .claims import (constraint_lift_year, dependency_remedy_pair,
                     is_historical_resolved_limitation,
                     is_resolved_constraint, opposite_polarity_link,
                     scope_tension_strength, subject_overlap, subject_terms)

PASS, FAIL, UNKNOWN = "pass", "fail", "unknown"
GATE_NAMES = ("actor", "scope", "time", "constraint_prevents",
              "exception_qualification_sequencing")

_SPECIFIC_TOPICS = {"semiconductors", "energy", "supply_chain"}

_NAMED_INSTITUTION = re.compile(
    r"\b(?:[Tt]he )?([A-Z][\w&-]*(?: [A-Z][\w&-]*)* "
    r"(?:Department|Ministry|Agency|Council|Board|Authority|Commission|"
    r"Command|Institute|University|Company|Corporation|Administration))\b")
_PROPER_SUBJECT = re.compile(
    r"^\W*([A-Z][a-z]+(?: [A-Z][a-z]+){0,3}) "
    r"(?:will|shall|must|pledges?|commits?|guarantees?|aims?|targets?)\b")
_GENERIC_SPEAKER = re.compile(
    r"\b(we|the government|the department|the ministry|the state|"
    r"ministers|the administration)\b", re.I)
_NOT_ACTORS = {"the goal", "the target", "the programme", "the program",
               "existing arrangements", "the strategy", "the plan"}

_QUALIFIERS = ("north", "south", "east", "west", "central", "urban",
               "rural", "domestic", "overseas", "abroad")
_QUALIFIER_RE = re.compile(r"\b(" + "|".join(_QUALIFIERS) + r")\b", re.I)
_UNIVERSAL_SCOPE = re.compile(
    r"\b(every|each|all) (?:key )?(?:region|valley|area|district|sector)s?\b",
    re.I)

_DEP = re.compile(
    r"\b(depend\w*|reliant|reliance|imports?|imported|foreign suppliers?|"
    r"external)\b", re.I)
_INDEPENDENCE_AIM = re.compile(
    r"\b(independen\w*|self-sufficien\w*|self-relian\w*|sovereign\w*|"
    r"domestic[- ]only|no longer depend\w*|end (?:our )?dependence)\b", re.I)
_PREVENTS = re.compile(
    r"\b(cannot|can not|unable to|unavailable|not available|insufficient|"
    r"not enough|shortages?|shortfall|bottleneck|scarce|scarcity|"
    r"prevents?|blocks?|halts?|beyond reach|out of reach|overstretched|"
    r"understaffed|unfilled|backlogs? (?:mean|means|delay|delays|prevent|"
    r"prevents|block|blocks)|falls? below|below (?:the )?(?:required|"
    r"agreed|published) (?:level|standard|target)|waiting lists?)\b", re.I)
_LIMITED_NUMERIC = re.compile(
    r"\b(limited to|capped at|cap of|ceiling of|maximum of|no more than|"
    r"at most)\b[^.]{0,40}?\d", re.I)
_DEPENDENCY_DISRUPTION = re.compile(
    r"\b(halt\w*|disrupt\w*|suspend\w*|interrupt\w*|cut ?off|embargo|"
    r"sole (?:supplier|source)|single (?:supplier|source))\b", re.I)

_EXCEPTION_MARKER = re.compile(
    r"\b(except(?:ion|ing)?|excluding|other than|apart from|unless|"
    r"provided that|subject to|where (?:feasible|possible|practicable)|"
    r"as resources (?:allow|permit)|if resources (?:allow|permit)|"
    r"once|after|following|phase (?:one|two|1|2|i|ii))\b", re.I)
_WITHOUT_EXCEPTION = re.compile(r"\bwithout exception\b", re.I)
_QUALIFIED_AIM = re.compile(
    r"\b(where (?:feasible|possible|practicable)|subject to|"
    r"as resources (?:allow|permit)|if resources (?:allow|permit)|"
    r"where resources (?:allow|permit))\b", re.I)
_SEQUENCED_AIM = re.compile(
    r"\b(?:after|once|following)\b[^.]{0,80}?\b(?:complet\w*|expand\w*|"
    r"lift\w*|resolv\w*|open\w*|deliver\w*|finish\w*|end\w*)\b", re.I)
_EXCEPTION_CLAUSE = re.compile(
    r"\b(?:except(?:ing)?|excluding|other than|apart from)\b([^.;]*)", re.I)


def _gate(status, reason):
    return {"status": status, "reason": reason}


def _named_actors(claim):
    actors = set()
    declared = getattr(claim, "actor", None)
    if declared:
        actors.add(str(declared).strip().lower())
    for m in _NAMED_INSTITUTION.finditer(claim.quote):
        actors.add(m.group(1).strip().lower())
    m = _PROPER_SUBJECT.search(claim.quote)
    if m and m.group(1).lower() not in _NOT_ACTORS:
        actors.add(m.group(1).strip().lower())
    return actors


def _actor_gate(a, b):
    actors_a, actors_b = _named_actors(a), _named_actors(b)
    if actors_a and actors_b:
        if actors_a & actors_b:
            return _gate(PASS, "same named actor: "
                         + ", ".join(sorted(actors_a & actors_b)))
        if "constraint" in (a.kind, b.kind):
            # An external constraint need not share the aim's actor; the
            # scope gate decides whether it binds the aim's subject.
            return _gate(PASS, "named constraint actor differs from the "
                         "aim's actor; an external constraint can still "
                         "bind the aim if the scope gate passes")
        return _gate(FAIL, "different named actors ("
                     + ", ".join(sorted(actors_a)) + " vs "
                     + ", ".join(sorted(actors_b))
                     + "); one actor's commitment does not contradict "
                       "another's")
    if a.doc_id == b.doc_id:
        return _gate(PASS, "same document: commitments are attributable "
                     "to the same issuing source on a relational basis "
                     "(named identity is not established by the quotes)")
    if actors_a or actors_b:
        return _gate(UNKNOWN, "different documents and only one quote "
                     "names an actor; same-actor attribution is not "
                     "established")
    return _gate(UNKNOWN, "different documents and neither quote names "
                 "an actor; same-actor attribution is not established")


def _scope_gate(a, b, ctx, overlap):
    stems_a, _ = subject_terms(a.quote)
    stems_b, _ = subject_terms(b.quote)
    shared_stems = sorted(stems_a & stems_b)
    if ctx.get("scope_strength", 0) >= 2:
        return _gate(PASS, "typed limiting-vs-expansive scope over the "
                     "same alliance/regional domain")
    if ctx.get("opposite_polarity"):
        return _gate(PASS, "negation scopes over the same asserted "
                     "action/subject")
    qual_a = {q.lower() for q in _QUALIFIER_RE.findall(a.quote)}
    qual_b = {q.lower() for q in _QUALIFIER_RE.findall(b.quote)}
    if qual_a and qual_b and not (qual_a & qual_b) \
            and not (_UNIVERSAL_SCOPE.search(a.quote)
                     or _UNIVERSAL_SCOPE.search(b.quote)):
        # Domestic-vs-overseas is the dependency tension itself, not a
        # scope mismatch, when the subject otherwise links.
        if not (overlap["link"] and qual_a | qual_b <=
                {"domestic", "overseas", "abroad"}):
            return _gate(FAIL, "disjoint scope qualifiers ("
                         + ", ".join(sorted(qual_a)) + " vs "
                         + ", ".join(sorted(qual_b)) + ")")
    if ctx.get("subject_link") or overlap["link"]:
        basis = overlap["bigrams"] or shared_stems
        return _gate(PASS, "shared concrete subject: "
                     + ", ".join(basis))
    shared_topics = set(a.topics) & set(b.topics)
    disjoint_subjects = bool(stems_a and stems_b and not shared_stems)
    if disjoint_subjects:
        return _gate(FAIL, "unrelated subjects ("
                     + ", ".join(sorted(stems_a)[:4]) + " vs "
                     + ", ".join(sorted(stems_b)[:4])
                     + "); shared vocabulary/topic alone does not "
                       "establish the same scope")
    if (ctx.get("numeric_tension") or ctx.get("compatible_numeric")) \
            and shared_topics:
        return _gate(PASS, "same-unit numeric aim/limit in a shared "
                     "topic domain (" + ", ".join(sorted(shared_topics))
                     + ") with no disjoint subject terms")
    if shared_topics & _SPECIFIC_TOPICS and not (stems_a or stems_b):
        return _gate(PASS, "shared specific subject domain ("
                     + ", ".join(sorted(shared_topics
                                         & _SPECIFIC_TOPICS))
                     + ") and no disjoint subject terms in either quote")
    if shared_stems:
        return _gate(UNKNOWN, "only weak shared subject term(s) "
                     + ", ".join(shared_stems)
                     + "; same scope is not established")
    return _gate(UNKNOWN, "no shared concrete subject; shared "
                 "vocabulary or topic label alone never establishes "
                 "the same scope")


def _deadline_year(claim):
    m = re.search(r"\b(?:by|before|through|until|in) (20\d\d)\b",
                  claim.quote, re.I)
    if m:
        return int(m.group(1))
    return max(claim.years) if claim.years else None


def _start_year(claim):
    m = re.search(r"\b(?:from|after|starting in|beginning in) (20\d\d)\b",
                  claim.quote, re.I)
    return int(m.group(1)) if m else None


def _time_gate(a, b, ctx):
    if ctx.get("feasible_timeline"):
        lift, target_year = ctx["feasible_timeline"]
        if ctx.get("numeric_tension"):
            return _gate(UNKNOWN, f"limitation lifts by {lift}, before "
                         f"the aim's {target_year} date, but post-lift "
                         "capacity is unstated")
        return _gate(FAIL, f"limitation lifts by {lift}, before the "
                     f"aim's {target_year} date; feasible on the stated "
                     "timeline")
    if ctx.get("timeline_conflict"):
        return _gate(PASS, "stated limitation runs past the aim's "
                     "stated date")
    constraint = a if a.kind == "constraint" else \
        b if b.kind == "constraint" else None
    if constraint is not None:
        other = b if constraint is a else a
        lift = constraint_lift_year(constraint.quote)
        deadline = _deadline_year(other)
        if lift is not None and deadline is not None:
            if lift < deadline:
                if ctx.get("numeric_tension"):
                    return _gate(UNKNOWN, f"limitation lifts by {lift}, "
                                 f"before the aim's {deadline} date, but "
                                 "post-lift capacity is unstated")
                return _gate(FAIL, f"limitation lifts by {lift}, before "
                             f"the aim's {deadline} date")
            if lift > deadline:
                return _gate(PASS, f"limitation runs until {lift}, past "
                             f"the aim's {deadline} date")
            return _gate(PASS, f"limitation and aim both anchor to "
                         f"{deadline}")
        start = _start_year(other)
        if lift is not None and start is not None and start > lift:
            return _gate(FAIL, f"aim starts in {start}, after the "
                         f"limitation lifts by {lift} (sequencing)")
        c_start = _start_year(constraint)
        if c_start is not None and deadline is not None \
                and c_start > deadline:
            return _gate(FAIL, f"limitation starts in {c_start}, after "
                         f"the aim's {deadline} date")
    years_a, years_b = set(a.years), set(b.years)
    if years_a and years_b:
        if years_a & years_b:
            return _gate(PASS, "both quotes anchor to "
                         + ", ".join(str(y) for y in sorted(years_a
                                                            & years_b)))
        # Both anchored but to different years: overlap is possible
        # (a through-2032 pledge vs a by-2030 negation) but not proven
        # by the quotes alone.
        return _gate(UNKNOWN, "quotes anchor to different years ("
                     + ", ".join(str(y) for y in sorted(years_a))
                     + " vs "
                     + ", ".join(str(y) for y in sorted(years_b))
                     + "); period overlap is not established")
    return _gate(UNKNOWN, "at least one quote has no temporal anchor; "
                 "period overlap is not established")


def _prevents_gate(a, b, ctx):
    _constraint = a if a.kind == "constraint" else \
        b if b.kind == "constraint" else None
    _aim = (b if _constraint is a else a) if _constraint is not None else None
    _independence_negated = bool(
        _constraint is not None and _aim is not None
        and _INDEPENDENCE_AIM.search(_aim.quote)
        and _DEP.search(_constraint.quote))
    if ctx.get("compatible_numeric") and not (
            ctx.get("opposite_polarity") or ctx.get("timeline_conflict")
            or ctx.get("scope_strength", 0) >= 2
            or _independence_negated):
        return _gate(FAIL, "compatible on the stated numbers: the aim "
                     "is at or below the stated same-unit limit")
    if ctx.get("numeric_tension"):
        return _gate(PASS, "same-unit aim exceeds the stated "
                     "capacity/limit")
    if ctx.get("opposite_polarity"):
        return _gate(PASS, "explicit opposite polarity over the same "
                     "action/subject")
    if ctx.get("timeline_conflict"):
        return _gate(PASS, "limitation runs past the aim's stated date")
    if ctx.get("scope_strength", 0) >= 2:
        return _gate(PASS, "typed limiting scope against expansive "
                     "coverage scope")
    constraint = a if a.kind == "constraint" else \
        b if b.kind == "constraint" else None
    aim = None
    if constraint is not None:
        aim = b if constraint is a else a
    dependency = bool(ctx.get("dependency")) or (
        constraint is not None and _DEP.search(constraint.quote)
        and _DEP.search(a.quote + " " + b.quote))
    if constraint is not None and aim is not None \
            and _INDEPENDENCE_AIM.search(aim.quote) \
            and _DEP.search(constraint.quote):
        return _gate(PASS, "independence/self-sufficiency aim against a "
                     "stated foreign/external dependency on the same "
                     "subject")
    if constraint is not None and _PREVENTS.search(constraint.quote):
        return _gate(PASS, "constraint states an explicit preventing "
                     "mechanism (cannot/unavailable/shortage/below "
                     "standard or similar) on the linked subject")
    if constraint is not None and _LIMITED_NUMERIC.search(constraint.quote):
        return _gate(PASS, "constraint states a numeric cap on the "
                     "linked subject (aim magnitude unquantified)")
    if dependency:
        if constraint is not None and _DEPENDENCY_DISRUPTION.search(
                constraint.quote) and _PREVENTS.search(constraint.quote):
            return _gate(PASS, "dependency with a stated disruption "
                         "mechanism")
        return _gate(FAIL, "dependency alone is insufficient: a stated "
                     "dependency/import link, without an independence "
                     "aim it negates or a disruption/preventing "
                     "mechanism, does not show the aim cannot be met")
    if constraint is not None:
        return _gate(UNKNOWN, "a limitation is stated but no preventing "
                     "mechanism or magnitude is established by the "
                     "quotes")
    return _gate(UNKNOWN, "no constraint, opposite polarity, numeric "
                 "infeasibility, or typed scope mechanism in the quotes")


def _exception_gate(a, b, ctx, overlap):
    if is_historical_resolved_limitation(a.quote) \
            or is_historical_resolved_limitation(b.quote) \
            or ("constraint" in (a.kind, b.kind) and is_resolved_constraint(
                (a if a.kind == "constraint" else b).quote)):
        return _gate(FAIL, "a quote states the limitation is "
                     "historical/resolved, so it does not presently "
                     "prevent the aim")
    if dependency_remedy_pair(a.quote, b.quote) \
            and not ctx.get("numeric_tension"):
        return _gate(FAIL, "one quote is a remedy directed at the "
                     "stated dependency, not in tension with it")
    if ctx.get("feasible_timeline") and not ctx.get("numeric_tension"):
        lift, target_year = ctx["feasible_timeline"]
        return _gate(FAIL, f"sequencing resolves the pair: limitation "
                     f"lifts by {lift} before the {target_year} aim")
    for claim in (a, b):
        if claim.kind in ("target", "commitment", "instrument") \
                and _QUALIFIED_AIM.search(claim.quote):
            return _gate(FAIL, "the aim is qualified ("
                         + _QUALIFIED_AIM.search(claim.quote).group(0)
                         + "); a qualified commitment can coexist with "
                           "the limitation")
        if claim.kind in ("target", "commitment", "instrument") \
                and _SEQUENCED_AIM.search(claim.quote):
            return _gate(FAIL, "the aim is sequenced after a stated "
                         "completion/expansion/lift, so the present "
                         "limitation does not prevent it")
    subject_stems = set(overlap["stems"])
    for claim in (a, b):
        for m in _EXCEPTION_CLAUSE.finditer(claim.quote):
            clause_stems, _ = subject_terms(m.group(1))
            if subject_stems and clause_stems & subject_stems:
                return _gate(FAIL, "exception carves the linked subject "
                             "out of the statement: '"
                             + m.group(0).strip() + "'")
    markers = []
    for claim in (a, b):
        text = _WITHOUT_EXCEPTION.sub("", claim.quote)
        markers.extend(m.group(0) for m in _EXCEPTION_MARKER.finditer(text))
    if markers:
        return _gate(UNKNOWN, "exception/qualification/sequencing "
                     "marker(s) present (" + ", ".join(sorted(
                         {m.lower() for m in markers}))
                     + ") but their scope cannot be tied to the aim "
                       "from the quotes")
    return _gate(PASS, "no exception, qualification, remedy, or "
                 "resolving sequencing marker in either quote")


def evaluate_incompatibility(a, b, context=None):
    """Evaluate the five gates for claims ``a`` and ``b``.

    ``context`` carries facts verification already computed (subject
    link, numeric tension/compatibility, dependency, timeline, scope
    strength, opposite polarity); missing facts are recomputed from the
    quotes so the function is usable standalone.
    """
    ctx = dict(context or {})
    overlap = subject_overlap(a.quote, b.quote)
    ctx.setdefault("subject_link", overlap["link"])
    ctx.setdefault("opposite_polarity",
                   opposite_polarity_link(a.quote, b.quote))
    ctx.setdefault("scope_strength",
                   scope_tension_strength(a.quote, b.quote))
    if "numeric_tension" not in ctx or "compatible_numeric" not in ctx:
        tension = compatible = False
        for x, y in ((a, b), (b, a)):
            if x.kind in ("target", "commitment") \
                    and y.kind == "constraint":
                for nx in x.numbers:
                    for ny in y.numbers:
                        if nx["unit"] and nx["unit"] == ny["unit"]:
                            if nx["value"] > ny["value"] > 0:
                                tension = True
                            elif ny["value"] >= nx["value"] > 0:
                                compatible = True
        ctx.setdefault("numeric_tension", tension)
        ctx.setdefault("compatible_numeric", compatible and not tension)
    ctx.setdefault("dependency", bool(
        (_DEP.search(a.quote) and _INDEPENDENCE_AIM.search(b.quote))
        or (_DEP.search(b.quote) and _INDEPENDENCE_AIM.search(a.quote))))

    gates = {
        "actor": _actor_gate(a, b),
        "scope": _scope_gate(a, b, ctx, overlap),
        "time": _time_gate(a, b, ctx),
        "constraint_prevents": _prevents_gate(a, b, ctx),
        "exception_qualification_sequencing":
            _exception_gate(a, b, ctx, overlap),
    }
    rejection_reasons = []
    for name in GATE_NAMES:
        gate = gates[name]
        if gate["status"] == FAIL:
            rejection_reasons.append(f"{name} gate failed: {gate['reason']}")
        elif gate["status"] == UNKNOWN and name in ("actor", "scope"):
            rejection_reasons.append(
                f"{name} gate unknown (rejected): {gate['reason']}")
    flags = [f"{name} gate unknown: {gates[name]['reason']}"
             for name in GATE_NAMES
             if gates[name]["status"] == UNKNOWN
             and name not in ("actor", "scope")]
    if rejection_reasons:
        verdict, max_label = "rejected", "unsupported"
    elif flags:
        verdict, max_label = "conditional", "conditional"
    else:
        verdict, max_label = "incompatible", "demonstrated"
    return {"gates": gates, "verdict": verdict, "max_label": max_label,
            "rejection_reasons": rejection_reasons, "flags": flags}
