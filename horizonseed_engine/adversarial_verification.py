"""Progress 33: adversarial verification of discovery hypotheses.

The verifier's job is to attack a hypothesis -- including, via
``self_challenge``, hypotheses this system generated itself -- and to say
plainly when the attack succeeds.  It can only downgrade: verdicts are
``refuted_as_stated``, ``weakened``,
``undecidable_without_independent_evidence``,
``survives_challenges_with_open_uncertainty`` or ``survives_challenges``.
"Survives" means these deterministic challenges did not defeat it; it is
never "proven", "true", or an upgrade of the hypothesis ceiling, and no
numeric confidence is produced.

Challenges are evidence-linked: each names its severity, the evidence ids
it is about, and what evidence would resolve it.  Checks include missing
or failed-verification refs, non-independent / duplicated support,
actor/scope/period mismatch, resolved constraints, uncited opposing
evidence elsewhere in the pool (cherry-picking), circular verification
(the derivation evidence re-used as its own verification), absence of a
competing hypothesis, and overclaiming language in the statement.

Isolated like ``hypothesis_generation``: no pipeline/model/historical
imports, no model call, no network, no file I/O, deterministic.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .hypothesis_generation import (Hypothesis, generate_hypotheses,
                                    index_pool, link_basis,
                                    tension_blockers)

SEVERITIES = frozenset({"fatal", "major", "minor"})
VERDICTS = frozenset({
    "refuted_as_stated", "weakened",
    "undecidable_without_independent_evidence",
    "survives_challenges_with_open_uncertainty", "survives_challenges",
    "abstention_upheld",
})
_OVERCLAIM = re.compile(
    r"\b(proves?|proven|demonstrated contradiction|established that|"
    r"certainly|undoubtedly|will inevitably)\b", re.I)
_QUALIFYING = frozenset({"exception", "sequencing", "resolved"})


@dataclass(frozen=True)
class Challenge:
    code: str
    severity: str                         # fatal | major | minor
    description: str
    evidence_ids: tuple = ()
    resolvable_by: str = ""

    def __post_init__(self):
        if self.severity not in SEVERITIES:
            raise ValueError(f"bad severity {self.severity!r}")
        object.__setattr__(self, "evidence_ids",
                           tuple(dict.fromkeys(self.evidence_ids)))


@dataclass(frozen=True)
class VerificationResult:
    hypothesis_id: str
    hypothesis_kind: str
    verdict: str
    challenges: tuple = ()                # tuple[Challenge]
    next_evidence_needed: tuple = ()
    ceiling_preserved: str = "candidate_only_not_a_finding"
    note: str = ("Surviving these challenges is not proof; the ceiling "
                 "is unchanged and no confidence score is implied.")

    def __post_init__(self):
        if self.verdict not in VERDICTS:
            raise ValueError(f"bad verdict {self.verdict!r}")

    def to_dict(self):
        return asdict(self)


def _overlaps(a, b):
    return (a.source_id == b.source_id and a.span and b.span
            and a.span[0] < b.span[1] and b.span[0] < a.span[1])


def verify_hypothesis(hypothesis, pool, *, verification_evidence_ids=(),
                      competing_hypotheses=()):
    """Attack ``hypothesis`` against the full evidence ``pool``.

    ``verification_evidence_ids`` are evidence obtained *independently* of
    the derivation (not in supporting/opposing/examined ids).  Without
    any, the best attainable verdict is undecidable: a hypothesis cannot
    verify itself with the evidence that suggested it.
    ``competing_hypotheses`` are rival readings actually considered.
    """
    if not isinstance(hypothesis, Hypothesis):
        raise TypeError("hypothesis must be a Hypothesis")
    index = index_pool(pool)
    challenges = []

    def add(code, severity, description, ids=(), resolvable=""):
        challenges.append(Challenge(code, severity, description,
                                    tuple(ids), resolvable))

    cited = hypothesis.supporting_ids + hypothesis.opposing_ids
    missing = tuple(i for i in cited if i not in index)
    if missing:
        add("missing_evidence_refs", "fatal",
            "Cited evidence is absent from the pool; the hypothesis "
            "cannot be checked as stated.", missing,
            "Supply the cited evidence items or withdraw the hypothesis.")
    support = [index[i] for i in hypothesis.supporting_ids if i in index]
    support_ids = tuple(i.evidence_id for i in support)

    _stmt = re.sub(
        r"\b(?:not|never|no)\s+(?:a\s+|an\s+)?(?:demonstrated contradiction|"
        r"proven|proof|established)\b", "", hypothesis.statement, flags=re.I)
    if hypothesis.status == "abstain" and (missing or _OVERCLAIM.search(_stmt)):
        if _OVERCLAIM.search(_stmt):
            add("statement_overclaim", "fatal",
                "An abstention statement uses proof/certainty language.",
                support_ids, "Restate as an abstention.")
        return _result(hypothesis, "refuted_as_stated", challenges)
    if hypothesis.status == "abstain":
        # An abstention is upheld unless the pool now contains a linked
        # complementary pair it failed to use -- challenge it too.
        generated = generate_hypotheses(pool)
        if any(h.status == "candidate" for h in generated):
            add("abstention_no_longer_warranted", "major",
                "The pool now yields candidate hypotheses; the "
                "abstention is stale.",
                tuple(i for h in generated for i in h.supporting_ids),
                "Regenerate hypotheses from the current pool.")
            verdict = "weakened"
        else:
            verdict = "abstention_upheld"
        return _result(hypothesis, verdict, challenges)

    # Negated disclaimers ("not a demonstrated contradiction") are the
    # opposite of an overclaim and must not trip this check.
    statement = re.sub(
        r"\b(?:not|never|no)\s+(?:a\s+|an\s+)?(?:demonstrated contradiction|"
        r"proven|proof|established)\b", "", hypothesis.statement, flags=re.I)
    if _OVERCLAIM.search(statement):
        add("statement_overclaim", "fatal",
            "The statement uses proof/certainty language above the "
            "candidate ceiling.", support_ids,
            "Restate as a candidate hypothesis with its uncertainty.")

    failed = tuple(i.evidence_id for i in support if i.verified is False)
    if failed:
        add("span_verification_failed", "fatal",
            "Supporting quote(s) failed verbatim span verification; "
            "nothing built on them stands as stated.", failed,
            "Re-extract verbatim or remove the item and regenerate.")
    unverified = tuple(i.evidence_id for i in support if i.verified is None)
    if unverified:
        add("span_unverified", "major",
            "Supporting quote(s) have unknown verbatim-verification "
            "status.", unverified,
            "Verify each quote against its source span.")

    if len(support) > 1 and len({i.source_id for i in support}) == 1:
        add("non_independent_support", "major",
            "All supporting evidence is from a single source; agreement "
            "within one document is not corroboration.", support_ids,
            "Independent evidence from another source.")
    for pos, a in enumerate(support):
        for b in support[pos + 1:]:
            if _overlaps(a, b) or a.quote.strip().lower() == \
                    b.quote.strip().lower():
                add("duplicated_evidence", "major",
                    f"{a.evidence_id} and {b.evidence_id} overlap or "
                    "duplicate each other and must not count twice.",
                    (a.evidence_id, b.evidence_id),
                    "De-duplicate by source span before regenerating.")

    if hypothesis.kind == "structural_tension":
        for pos, a in enumerate(support):
            for b in support[pos + 1:]:
                blockers = tension_blockers(a, b)
                if blockers:
                    add("tension_blocked", "fatal",
                        "Structured fields defeat the tension reading: "
                        + ", ".join(blockers) + ".",
                        (a.evidence_id, b.evidence_id),
                        "Evidence that actor, scope and period actually "
                        "coincide and the constraint is unresolved.")
        # Cherry-picking: qualifying/opposing evidence in the pool, linked
        # to the support, that the hypothesis never cited.
        for item in index.values():
            if item.evidence_id in cited:
                continue
            qualifying = bool(set(item.qualifiers) & _QUALIFYING) \
                or item.kind == "explanation"
            if qualifying and any(link_basis(item, s) for s in support):
                resolved = "resolved" in item.qualifiers
                add("uncited_opposing_evidence",
                    "fatal" if resolved else "major",
                    f"Pool evidence {item.evidence_id} qualifies or "
                    "opposes this reading but was not cited"
                    + (" and marks the constraint resolved." if resolved
                       else "."),
                    (item.evidence_id,) + support_ids,
                    "Cite and address the qualifying evidence, or show "
                    "it does not apply on actor/scope/period.")
        if not hypothesis.competing_ids and not competing_hypotheses:
            add("no_competing_hypothesis", "minor",
                "No compatible/qualification rival reading was "
                "considered alongside the tension reading.", support_ids,
                "Generate and retain the competing compatibility "
                "hypothesis.")

    for code, missing_fn, label in (
            ("unknown_actor", lambda i: i.actor is None, "actor"),
            ("unknown_scope", lambda i: not i.scopes, "scope"),
            ("unknown_period", lambda i: i.period is None, "period")):
        hit = tuple(i.evidence_id for i in support if missing_fn(i))
        if hit:
            add(code, "minor",
                f"Same-{label} applicability is assumed, not shown, for "
                "supporting evidence.", hit,
                f"Evidence naming the {label}.")

    derivation = set(cited) | set(hypothesis.examined_ids)
    verification = tuple(dict.fromkeys(verification_evidence_ids))
    absent = tuple(i for i in verification if i not in index)
    if absent:
        add("missing_verification_evidence", "fatal",
            "Claimed verification evidence is absent from the pool.",
            absent, "Supply the verification evidence items.")
    derivation_items = [index[i] for i in derivation if i in index]
    derivation_sources = {i.source_id for i in derivation_items}
    valid_independent, invalid_verification = [], []
    for i in verification:
        if i in derivation or i not in index:
            continue
        item = index[i]
        # Independence is substantive, not a token: the item must be
        # span-verified, from a different source, non-overlapping with
        # derivation evidence, relevant to the support (linked), and
        # not itself a resolved-qualifier refutation.
        relevant = any(link_basis(item, sup) for sup in support)
        overlaps = any(_overlaps(item, d) for d in derivation_items)
        if (item.verified is True and relevant and not overlaps
                and item.source_id not in derivation_sources
                and "resolved" not in item.qualifiers):
            valid_independent.append(i)
        else:
            invalid_verification.append(i)
    if invalid_verification:
        add("invalid_verification_evidence", "major",
            "Claimed verification evidence is unverified, irrelevant, "
            "same-source, overlapping, or itself refuting; it does not "
            "count as independent verification.",
            tuple(invalid_verification),
            "Verified evidence from a different source, relevant to "
            "the supporting claims.")
    independent = tuple(valid_independent)
    circular = not independent
    if circular:
        add("circular_or_absent_independent_verification", "major",
            "No verification evidence independent of the derivation "
            "evidence was supplied; the hypothesis cannot verify "
            "itself.", support_ids,
            "Evidence obtained independently of the cited pool items "
            "(new source, measurement, or governing text).")

    severities = [c.severity for c in challenges]
    non_circular_major = any(
        c.severity == "major"
        and c.code != "circular_or_absent_independent_verification"
        for c in challenges)
    if "fatal" in severities:
        verdict = "refuted_as_stated"
    elif non_circular_major:
        verdict = "weakened"
    elif circular:
        verdict = "undecidable_without_independent_evidence"
    elif "minor" in severities:
        verdict = "survives_challenges_with_open_uncertainty"
    else:
        verdict = "survives_challenges"
    return _result(hypothesis, verdict, challenges)


def _result(hypothesis, verdict, challenges):
    needed = []
    for challenge in challenges:
        if challenge.resolvable_by and \
                challenge.resolvable_by not in needed:
            needed.append(challenge.resolvable_by)
    for falsifier in hypothesis.falsifiers:
        if falsifier.evidence_needed not in needed:
            needed.append(falsifier.evidence_needed)
    order = {"fatal": 0, "major": 1, "minor": 2}
    ordered = tuple(sorted(challenges,
                           key=lambda c: (order[c.severity], c.code,
                                          c.evidence_ids)))
    return VerificationResult(
        hypothesis_id=hypothesis.hypothesis_id,
        hypothesis_kind=hypothesis.kind, verdict=verdict,
        challenges=ordered, next_evidence_needed=tuple(needed),
        ceiling_preserved=hypothesis.ceiling)


def self_challenge(pool):
    """Generate hypotheses from ``pool`` and adversarially verify each one
    against the same pool, with its generated competitors considered and
    -- honestly -- no independent verification evidence, since none
    exists yet.  Returns tuple[(Hypothesis, VerificationResult), ...].

    Expect tension readings to come back at best ``weakened`` /
    ``undecidable...`` here: that is the point.  Generation is discovery,
    not confirmation.
    """
    hypotheses = generate_hypotheses(pool)
    by_id = {h.hypothesis_id: h for h in hypotheses}
    return tuple(
        (h, verify_hypothesis(
            h, pool,
            competing_hypotheses=tuple(by_id[i] for i in h.competing_ids
                                       if i in by_id)))
        for h in hypotheses)


def challenge_table_comparisons(graph, kernel_findings):
    """Challenge kernel table results using the original typed graph evidence.

    A repeated calculation cannot independently establish a source interpretation.
    """
    from fractions import Fraction
    from .table_semantics import assess_cells
    results = []
    for finding in kernel_findings:
        if finding.rule_id != "table.plan_actual_variance":
            continue
        detail = dict(finding.detail)
        edge_id = detail["comparison_id"]
        a, b = (graph.node(i) for i in finding.subject_ids)
        aa, bb = dict(a.attributes), dict(b.attributes)
        assessment = assess_cells(aa, bb)
        refs = tuple(sorted({e.evidence_id for node in (a, b) for e in node.evidence}))
        challenges = [Challenge("role_difference", "major",
                                "An actual and a plan can differ without contradicting each other.", refs,
                                "Identify a claim that both values must be equal."),
                      Challenge("no_independent_source_review", "major",
                                "Table associations and definitions have not been independently reviewed.", refs,
                                "Review the original table and its notes.")]
        invalid = bool(assessment["blockers"] or detail.get("blockers") or not a.evidence or not b.evidence)
        try:
            expected = Fraction(aa["value"]) - Fraction(bb["value"])
            if Fraction(detail["difference"]) != expected:
                invalid = True
                challenges.append(Challenge("arithmetic_mismatch", "fatal", "Kernel difference does not match the cells.", refs))
        except (KeyError, ValueError, TypeError, ZeroDivisionError):
            invalid = True
        if assessment["unknown_fields"]:
            challenges.append(Challenge("unknown_basis", "major",
                "Unstated fields: " + ", ".join(assessment["unknown_fields"]), refs,
                "Establish the institution, definition and denominator from source context."))
        results.append(VerificationResult(edge_id, "plan_actual_variance",
            "refuted_as_stated" if invalid else "undecidable_without_independent_evidence",
            tuple(challenges), ("Review original cells, headers and footnotes.",)).to_dict())
    return results


__all__ = ["Challenge", "VerificationResult", "verify_hypothesis",
           "self_challenge", "challenge_table_comparisons", "SEVERITIES", "VERDICTS"]
