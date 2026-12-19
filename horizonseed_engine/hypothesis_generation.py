"""Progress 32: discovery hypothesis generation (isolated, offline).

Purpose
-------
Turn a pool of already-extracted, evidence-linked items into *competing*
candidate hypotheses for analyst review -- never into findings.  For every
linked aim/constraint (or opposite-polarity) pair this module emits BOTH

* a ``structural_tension`` reading, and
* a ``compatible_via_qualification`` reading of the same evidence,

cross-referenced as competitors, so the generator cannot silently commit
to the more dramatic interpretation.  When no linked complementary pair
exists it abstains with a single ``insufficient_evidence`` hypothesis that
records what was examined and what evidence would be needed.

Honesty boundaries (do not soften)
----------------------------------
- Isolated: imports nothing from the pipeline, pairing, verification,
  model client, or any historical/validation data.  No model call, no
  network, no file I/O.  Pure deterministic stdlib.
- Not tuned on historical material: rules use only the structured fields
  supplied by the caller (kind, actor, scope, period, topics, qualifiers,
  verification status).  The only text inspection is a shared-content-token
  link fallback and a digit-presence check for quantification; neither is
  fitted to any document set.
- No invented probability.  Uncertainty is qualitative
  (low/medium/high) and every factor cites the evidence ids it is about
  and states what would resolve it.  A hypothesis with no evidence refs
  is only ever the explicit abstention.
- Statements are templated from evidence ids/kinds/topics only; no entity,
  number, or mechanism absent from the input can appear in a statement.
- ``candidate`` is the ceiling.  Nothing here demonstrates a
  contradiction, a cause, or a forecast.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field, replace

KINDS = frozenset({
    "commitment", "target", "constraint", "instrument",
    "observation", "explanation", "assumption", "unknown",
})
AIM_KINDS = frozenset({"commitment", "target", "instrument"})
QUALIFIERS = frozenset({"exception", "sequencing", "resolved", "conditional"})
HYPOTHESIS_KINDS = frozenset({
    "structural_tension", "compatible_via_qualification",
    "insufficient_evidence",
})
UNCERTAINTY_LEVELS = frozenset({"low", "medium", "high"})

_STOP = frozenset(
    "the a an and or of to in for on by with is are was were be been will "
    "shall must should would can could this that these those it its as at "
    "from into than then not no".split())
_TOKEN = re.compile(r"[a-z][a-z\-]{2,}")


def _norm_tuple(values, *, lower=True):
    out = []
    for v in values or ():
        if not isinstance(v, str) or not v.strip():
            raise ValueError(f"expected non-empty strings, got {v!r}")
        v = v.strip().lower() if lower else v.strip()
        if v not in out:
            out.append(v)
    return tuple(sorted(out))


@dataclass(frozen=True)
class EvidenceItem:
    """One extracted evidence unit.  Caller supplies every field; unknown
    actor/scope/period/verification must be stated as unknown (None / ()),
    never guessed, because the uncertainty accounting reads them."""
    evidence_id: str
    quote: str
    source_id: str
    kind: str = "unknown"
    actor: str | None = None
    scopes: tuple = ()
    period: tuple | None = None          # (start_year, end_year) inclusive
    topics: tuple = ()
    polarity: int = 0                     # -1, 0, +1
    qualifiers: tuple = ()                # subset of QUALIFIERS
    verified: bool | None = None          # verbatim-span check result
    span: tuple | None = None             # (start, end) offsets in source

    def __post_init__(self):
        for name in ("evidence_id", "quote", "source_id"):
            v = getattr(self, name)
            if not isinstance(v, str) or not v.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if self.kind not in KINDS:
            raise ValueError(f"unknown evidence kind {self.kind!r}")
        if self.polarity not in (-1, 0, 1):
            raise ValueError("polarity must be -1, 0 or +1")
        if self.verified is not None and not isinstance(self.verified, bool):
            raise ValueError("verified must be True, False or None")
        if self.actor is not None and (not isinstance(self.actor, str)
                                       or not self.actor.strip()):
            raise ValueError("actor must be None or a non-empty string")
        object.__setattr__(self, "actor",
                           self.actor.strip() if self.actor else None)
        object.__setattr__(self, "scopes", _norm_tuple(self.scopes))
        object.__setattr__(self, "topics", _norm_tuple(self.topics))
        quals = _norm_tuple(self.qualifiers)
        bad = set(quals) - QUALIFIERS
        if bad:
            raise ValueError(f"unknown qualifiers {sorted(bad)}")
        object.__setattr__(self, "qualifiers", quals)
        for name in ("period", "span"):
            v = getattr(self, name)
            if v is not None:
                if (not isinstance(v, (tuple, list)) or len(v) != 2
                        or not all(isinstance(x, int) for x in v)):
                    raise ValueError(f"{name} must be a pair of ints or None")
                lo, hi = v
                if name == "period" and lo > hi:
                    raise ValueError("period start after period end")
                if name == "span" and not (0 <= lo < hi):
                    raise ValueError("span must satisfy 0 <= start < end")
                object.__setattr__(self, name, (lo, hi))


@dataclass(frozen=True)
class UncertaintyFactor:
    """One named source of uncertainty, tied to the evidence it concerns."""
    code: str
    level: str                            # low | medium | high
    description: str
    evidence_ids: tuple = ()
    resolvable_by: str = ""

    def __post_init__(self):
        if self.level not in UNCERTAINTY_LEVELS:
            raise ValueError(f"bad uncertainty level {self.level!r}")
        if not self.code.strip() or not self.description.strip():
            raise ValueError("uncertainty factor needs code and description")
        object.__setattr__(self, "evidence_ids",
                           tuple(dict.fromkeys(self.evidence_ids)))


@dataclass(frozen=True)
class Falsifier:
    """A discriminating observation: what would support vs refute, and the
    evidence that would have to be obtained to tell."""
    description: str
    would_support: str
    would_refute: str
    evidence_needed: str


@dataclass(frozen=True)
class Hypothesis:
    hypothesis_id: str
    kind: str
    statement: str
    status: str                           # candidate | abstain
    generation_rule: str
    supporting_ids: tuple = ()
    opposing_ids: tuple = ()
    examined_ids: tuple = ()
    competing_ids: tuple = ()
    link_basis: tuple = ()
    uncertainty: tuple = ()               # tuple[UncertaintyFactor]
    falsifiers: tuple = ()                # tuple[Falsifier]
    ceiling: str = "candidate_only_not_a_finding"

    def __post_init__(self):
        if self.kind not in HYPOTHESIS_KINDS:
            raise ValueError(f"unknown hypothesis kind {self.kind!r}")
        if self.status not in ("candidate", "abstain"):
            raise ValueError(f"bad status {self.status!r}")
        if self.status == "candidate" and not self.supporting_ids:
            raise ValueError("a candidate hypothesis must cite evidence")
        overlap = set(self.supporting_ids) & set(self.opposing_ids)
        if overlap:
            raise ValueError(f"evidence both supporting and opposing: {overlap}")

    def to_dict(self):
        return asdict(self)


def index_pool(pool):
    """Validate a pool and return {evidence_id: EvidenceItem}.  Duplicate
    ids are rejected: silently merging them would double-count evidence."""
    index = {}
    for item in pool:
        if not isinstance(item, EvidenceItem):
            raise TypeError(f"pool items must be EvidenceItem, got {type(item)}")
        if item.evidence_id in index:
            raise ValueError(f"duplicate evidence_id {item.evidence_id!r}")
        index[item.evidence_id] = item
    return index


def content_tokens(quote):
    return {t for t in _TOKEN.findall(quote.lower()) if t not in _STOP}


def link_basis(a, b):
    """Why two items may concern the same subject, or () if unlinked.
    A shared caller-supplied topic links; otherwise >=2 shared content
    tokens are required, so one generic word never links a pair."""
    shared_topics = sorted(set(a.topics) & set(b.topics))
    shared = sorted(content_tokens(a.quote) & content_tokens(b.quote))
    # A single generic topic word ("funding", "capacity") is a domain,
    # not a shared subject: it links only with token corroboration.
    # A specific (multi-word) shared topic links on its own.
    specific = [t for t in shared_topics if " " in t or "-" in t]
    if specific:
        return tuple(f"shared_topic:{t}" for t in specific)
    if shared_topics and shared:
        return tuple([f"shared_topic:{t}" for t in shared_topics]
                     + [f"shared_term:{t}" for t in shared])
    if len(shared) >= 2:
        return tuple(f"shared_term:{t}" for t in shared)
    return ()


def tension_blockers(a, b):
    """Structured reasons a tension reading of this pair is not available:
    different known actors, disjoint known scopes/periods, or a constraint
    the evidence itself marks resolved.  Unknowns do not block; they are
    recorded as uncertainty instead."""
    blockers = []
    if a.actor and b.actor and a.actor.lower() != b.actor.lower():
        blockers.append(f"actor_mismatch:{a.evidence_id}!={b.evidence_id}")
    _universal = {"nationwide", "national", "all", "everywhere",
                  "countrywide", "uk-wide", "nation-wide"}
    if (a.scopes and b.scopes and not (set(a.scopes) & set(b.scopes))
            and not (set(a.scopes) & _universal)
            and not (set(b.scopes) & _universal)):
        blockers.append("disjoint_scopes")
    if a.period and b.period and (a.period[1] < b.period[0]
                                   or b.period[1] < a.period[0]):
        blockers.append("disjoint_periods")
    for item in (a, b):
        if item.kind == "constraint" and "resolved" in item.qualifiers:
            blockers.append(f"resolved_constraint:{item.evidence_id}")
    return tuple(blockers)


def _complementary(a, b):
    kinds = {a.kind, b.kind}
    if "constraint" in kinds and kinds & AIM_KINDS:
        # A negated aim ("will not guarantee X") agrees with a
        # constraint on X; it is not in tension with it.
        aim = a if a.kind in AIM_KINDS else b
        return aim.polarity >= 0
    return (a.kind in AIM_KINDS and b.kind in AIM_KINDS
            and a.polarity != 0 and a.polarity == -b.polarity)


def _uncertainty(support, *, quantified_matters):
    factors = []
    ids = tuple(i.evidence_id for i in support)
    sources = {i.source_id for i in support}
    if len(sources) == 1 and len(support) > 1:
        factors.append(UncertaintyFactor(
            "single_source", "high",
            "All supporting evidence comes from one source; it cannot "
            "corroborate itself.", ids,
            "Independent evidence from a different source on the same "
            "actor, scope and period."))
    failed = tuple(i.evidence_id for i in support if i.verified is False)
    if failed:
        factors.append(UncertaintyFactor(
            "span_verification_failed", "high",
            "Supporting quote(s) failed verbatim span verification.",
            failed, "Re-extract the quote or drop the evidence item."))
    unverified = tuple(i.evidence_id for i in support if i.verified is None)
    if unverified:
        factors.append(UncertaintyFactor(
            "span_unverified", "medium",
            "Verbatim span verification status is unknown for supporting "
            "quote(s).", unverified,
            "Run span verification against the source text."))
    for code, missing, label in (
            ("unknown_actor", lambda i: i.actor is None, "actor"),
            ("unknown_scope", lambda i: not i.scopes, "scope"),
            ("unknown_period", lambda i: i.period is None, "period")):
        hit = tuple(i.evidence_id for i in support if missing(i))
        if hit:
            factors.append(UncertaintyFactor(
                code, "medium",
                f"The {label} is unknown for supporting evidence, so "
                f"same-{label} applicability is assumed, not shown.", hit,
                f"Evidence naming the {label} for the cited item(s)."))
    if quantified_matters and not any(any(c.isdigit() for c in i.quote)
                                      for i in support):
        factors.append(UncertaintyFactor(
            "unquantified", "high",
            "No supporting quote contains a quantity, so feasibility "
            "cannot be assessed from this evidence.", ids,
            "Quantified requirement and quantified capacity in the same "
            "units, scope and period."))
    return tuple(factors)


def _hypothesis_id(kind, rule, supporting, opposing):
    canonical = json.dumps(
        {"kind": kind, "rule": rule, "supporting": list(supporting),
         "opposing": list(opposing)}, sort_keys=True)
    return "H-" + hashlib.sha256(canonical.encode()).hexdigest()[:12]


def _make(kind, rule, statement, support, opposing, basis, falsifiers,
          quantified_matters):
    supporting = tuple(i.evidence_id for i in support)
    opposing_ids = tuple(i.evidence_id for i in opposing)
    return Hypothesis(
        hypothesis_id=_hypothesis_id(kind, rule, supporting, opposing_ids),
        kind=kind, statement=statement, status="candidate",
        generation_rule=rule, supporting_ids=supporting,
        opposing_ids=opposing_ids, link_basis=basis,
        uncertainty=_uncertainty(support,
                                 quantified_matters=quantified_matters),
        falsifiers=falsifiers)


_TENSION_FALSIFIERS = (
    Falsifier(
        "Compare quantified requirement against quantified capacity for "
        "the same actor, scope and period.",
        "Capacity below requirement with no stated remedy.",
        "Capacity at or above requirement, or a funded remedy closing "
        "the gap in period.",
        "Requirement and capacity figures with units, scope and dates."),
    Falsifier(
        "Look for an exception, sequencing or qualification clause "
        "covering the constrained case.",
        "No applicable qualification after searching the governing text.",
        "An applicable exception/sequencing clause is produced.",
        "The governing text around both cited spans, in full."),
)
_COMPAT_FALSIFIERS = (
    Falsifier(
        "Test whether any qualification actually covers the constrained "
        "case, rather than merely existing nearby.",
        "A qualification whose actor, scope and period match the pair.",
        "Qualifications exist but none matches on actor/scope/period.",
        "Qualification text with its actor, scope and period."),
    Falsifier(
        "Compare quantified requirement against quantified capacity.",
        "Capacity sufficient, or sequencing that removes the overlap.",
        "Capacity insufficient in the overlapping period.",
        "Requirement and capacity figures with units, scope and dates."),
)


def generate_hypotheses(pool):
    """Return competing candidate hypotheses, deterministically ordered.

    Input order does not affect output.  Every tension hypothesis is
    paired with a compatibility competitor over the same evidence (and
    vice versa); pairs blocked from a tension reading yield only the
    compatibility reading, with the blockers named in its statement.
    """
    index = index_pool(pool)
    items = [index[k] for k in sorted(index)]
    hypotheses = []
    for pos, a in enumerate(items):
        for b in items[pos + 1:]:
            basis = link_basis(a, b)
            if not basis or not _complementary(a, b):
                continue
            pair = (a, b)
            # Opposing/qualifying evidence elsewhere in the pool is cited
            # up front, so generation cannot cherry-pick by omission.
            qualifiers = tuple(
                i for i in items if i not in pair
                and (set(i.qualifiers) & {"exception", "sequencing", "resolved"}
                     or i.kind == "explanation")
                and (link_basis(i, a) or link_basis(i, b)))
            subjects = ", ".join(sorted(set(a.topics) & set(b.topics))) \
                or "the linked subject terms"
            blockers = tension_blockers(a, b)
            if blockers:
                hypotheses.append(_make(
                    "compatible_via_qualification", "blocked_tension_pair",
                    f"Evidence {a.evidence_id} ({a.kind}) and "
                    f"{b.evidence_id} ({b.kind}) on {subjects} do not "
                    f"support a tension reading: {', '.join(blockers)}. "
                    "They may be compatible as stated.",
                    pair + qualifiers, (), basis, _COMPAT_FALSIFIERS,
                    quantified_matters=False))
                continue
            tension = _make(
                "structural_tension", "linked_aim_constraint_pair",
                f"Evidence {a.evidence_id} ({a.kind}) and "
                f"{b.evidence_id} ({b.kind}) on {subjects} may indicate "
                "a structural tension. This is a candidate for review, "
                "not a demonstrated contradiction.",
                pair, qualifiers, basis, _TENSION_FALSIFIERS,
                quantified_matters=True)
            compat = _make(
                "compatible_via_qualification", "competing_compatibility",
                f"Evidence {a.evidence_id} ({a.kind}) and "
                f"{b.evidence_id} ({b.kind}) on {subjects} may instead "
                "be compatible via an exception, sequencing, scope "
                "difference, or sufficient capacity not present in this "
                "evidence.",
                pair + qualifiers, (), basis, _COMPAT_FALSIFIERS,
                quantified_matters=False)
            hypotheses.append(replace(tension,
                                      competing_ids=(compat.hypothesis_id,)))
            hypotheses.append(replace(compat,
                                      competing_ids=(tension.hypothesis_id,)))
    if hypotheses:
        return tuple(sorted(hypotheses,
                            key=lambda h: (h.supporting_ids, h.kind,
                                           h.hypothesis_id)))
    examined = tuple(i.evidence_id for i in items)
    if examined:
        factor = UncertaintyFactor(
            "no_linked_complementary_pair", "high",
            "No linked aim/constraint or opposite-polarity pair exists in "
            "the examined evidence, so no candidate hypothesis is "
            "warranted.", examined,
            "Linked evidence pairing an aim/instrument with a constraint "
            "(or opposite-polarity aims) on a shared subject.")
    else:
        factor = UncertaintyFactor(
            "empty_evidence_pool", "high",
            "The evidence pool is empty; nothing was examined.", (),
            "Any verified evidence item.")
    return (Hypothesis(
        hypothesis_id=_hypothesis_id("insufficient_evidence", "abstain",
                                     (), examined),
        kind="insufficient_evidence",
        statement="Insufficient evidence: no candidate hypothesis is "
                  "generated from the examined pool.",
        status="abstain", generation_rule="abstain_no_linked_pair",
        examined_ids=examined, uncertainty=(factor,),
        falsifiers=(Falsifier(
            "Add linked complementary evidence and regenerate.",
            "A linked aim/constraint pair appears.",
            "The pool remains unlinked or single-kind.",
            "Verified aim and constraint evidence on a shared subject."),)),)


__all__ = [
    "EvidenceItem", "UncertaintyFactor", "Falsifier", "Hypothesis",
    "generate_hypotheses", "index_pool", "link_basis", "tension_blockers",
    "content_tokens", "KINDS", "QUALIFIERS", "HYPOTHESIS_KINDS",
]
