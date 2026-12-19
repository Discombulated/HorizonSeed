"""Candidate-pair labelling: deterministic rules over two exact quotations.

These are candidate pairs for analyst review, not findings of contradiction.
Labels: demonstrated (numeric proof from the quotes alone), conditional
(possible structural tension, needs quantified evidence), unsupported.
Conditional is never upgraded without numbers in the quotes.

Fresh validation (verification P 16/26, R 16/48) showed two failure modes
addressed here: pairs linked only by a cross-cutting topic
(workforce/procurement) on unrelated subjects were labelled conditional,
and commitment-vs-commitment pairs on novel subjects were missed. A
conditional label now requires a subject link: DF-aware subject overlap
recorded by pairing (or unweighted overlap computed here for direct
calls), or a shared specific topic domain. A shared weak/generic topic
alone is explicitly insufficient. Historical/resolved constraints and
feasible timelines (the constraint lifts before the target year) are
downgraded: they are evidence against present tension, not for it.

Every pair then passes through incompatibility.evaluate_incompatibility:
actor / scope / time / constraint-prevents / exception-qualification-
sequencing gates, each pass/fail/unknown.  A failed gate, or unknown
actor/scope, rejects the pair as unsupported with reasons (shared
vocabulary or a topic label alone never makes a finding, dependency
alone is insufficient, and compatible/unrelated pairs are rejected).
Unknown time (or unknown prevents/exception) caps the label at
conditional and is flagged.  Demonstrated requires every gate to pass;
an explicit opposite-polarity pair with every gate passing is
demonstrated, as is numeric infeasibility with every gate passing.
"""
import re

from .claims import (constraint_lift_year, dependency_remedy_pair,
                     is_historical_resolved_limitation,
                     is_resolved_constraint, opposite_polarity_link,
                     scope_tension, scope_tension_strength, subject_overlap)
from .incompatibility import evaluate_incompatibility
from .pairing import SPECIFIC_TOPICS, WEAK_TOPICS

def verify_pair(a, b, pair):
    types = []; reasons = []; label = "unsupported"
    kinds = {a.kind, b.kind}
    shared_topics = [t for t in pair.get("shared_topics", [])
                     if t in SPECIFIC_TOPICS]
    if not shared_topics:
        shared_topics = sorted(
            (set(a.topics) & set(b.topics)) & SPECIFIC_TOPICS)
    weak_topics = pair.get("weak_topics") or sorted(
        (set(a.topics) & set(b.topics)) & WEAK_TOPICS)
    if "subject_link" in pair:
        subject_link = bool(pair["subject_link"])
        overlap_stems = pair.get("subject_overlap", [])
        overlap_bigrams = pair.get("shared_bigrams", [])
    else:
        overlap = subject_overlap(a.quote, b.quote)
        subject_link = overlap["link"]
        overlap_stems = overlap["stems"]
        overlap_bigrams = overlap["bigrams"]
    # The subject link: shared subject matter beyond the topic label, or a
    # shared specific subject domain. Weak/generic topics do not count.
    link = subject_link or bool(shared_topics)
    link_desc = []
    if overlap_bigrams:
        link_desc.append("shared subject phrase(s): "
                         + ", ".join(overlap_bigrams))
    if overlap_stems:
        link_desc.append("shared subject term(s): "
                         + ", ".join(overlap_stems))
    if shared_topics:
        link_desc.append("shared specific topic(s): "
                         + ", ".join(shared_topics))
    link_text = "; ".join(link_desc) or "no subject overlap"

    dep = re.compile(r"\b(depend\w*|imports?|imported|foreign suppliers?|external)\b", re.I)
    ind = re.compile(r"\b(independen\w*|domestic|self-sufficien\w*|sovereign)\b", re.I)
    dependency = (dep.search(a.quote) and ind.search(b.quote)) or \
        (dep.search(b.quote) and ind.search(a.quote))

    if "constraint" in kinds and kinds & {"target", "commitment", "instrument"}:
        if link:
            types.append("instrument_vs_constraint" if "instrument" in kinds
                         else "target_vs_mechanism")
            reasons.append("Candidate only: a stated aim/instrument and a stated "
                           f"limitation are linked by {link_text}. "
                           "This does not establish a contradiction.")
            label = "conditional"
        else:
            reasons.append(
                "Not a candidate on these quotes: aim and limitation share "
                + (f"only cross-cutting topic(s) {', '.join(weak_topics)} "
                   if weak_topics else "no specific topic ")
                + "with no subject overlap, so they may concern unrelated "
                  "subjects.")
    if a.kind == "commitment" and b.kind == "commitment" \
            and a.polarity != b.polarity:
        if link and opposite_polarity_link(a.quote, b.quote):
            types.append("commitment_vs_commitment")
            reasons.append("Candidate only: opposite-polarity commitments "
                           f"linked by {link_text}.")
            label = "conditional"
        else:
            reasons.append("Not a candidate on these quotes: opposite-polarity "
                           "commitments with no subject overlap, or the "
                           "negation does not scope over the asserted "
                           "action/subject.")
    if kinds == {"target", "commitment"} and a.polarity != b.polarity and link \
            and opposite_polarity_link(a.quote, b.quote):
        types.append("target_vs_commitment")
        reasons.append("Candidate only: a stated target and an "
                       f"opposite-polarity commitment linked by {link_text}.")
        label = "conditional"
    if "constraint" in kinds and dep.search(
            (a if a.kind == "constraint" else b).quote) \
            and overlap_stems and (set(a.topics) & set(b.topics)):
        types.append("dependency")
        reasons.append("Candidate only: stated aim alongside a stated "
                       "dependency constraint on the same subject/topic "
                       f"({link_text}). Capacity figures are not in the quotes.")
        label = "conditional"
    if scope_tension(a.quote, b.quote) \
            and scope_tension_strength(a.quote, b.quote) >= 2:
        types.append("scope_vs_breadth")
        reasons.append("Candidate only: a limiting-scope statement "
                       "(limited support / prioritisation / primary "
                       "responsibility elsewhere) alongside an expansive "
                       "commitment over the same alliance/regional scope. "
                       "Whether allied capacity and resources close the "
                       "gap is not stated in the quotes.")
        label = "conditional"
    if dependency:
        if link or ("constraint" in kinds and overlap_stems
                    and (set(a.topics) & set(b.topics))):
            types.append("dependency")
            reasons.append("Candidate only: independence/domestic aim alongside "
                           f"an external-dependency statement, linked by "
                           f"{link_text}.")
            label = "conditional"
        else:
            reasons.append("Not a candidate on these quotes: independence and "
                           "dependency statements with no subject overlap may "
                           "concern unrelated subjects.")
    # Timeline: a constraint that lifts before the target year is feasible
    # on the stated timeline; one that lifts after it is a timeline tension.
    timeline_conflict = False
    feasible_timeline = None
    if "constraint" in kinds and kinds & {"target", "commitment"}:
        constraint = a if a.kind == "constraint" else b
        other = b if constraint is a else a
        lift = constraint_lift_year(constraint.quote)
        if lift is not None and other.years:
            target_year = max(other.years)
            if lift < target_year:
                feasible_timeline = (lift, target_year)
            elif lift > target_year:
                timeline_conflict = True
                types.append("timeline_vs_capability")
                reasons.append(
                    f"Stated limitation runs until {lift}, after the stated "
                    f"target year {target_year} (scope/period confirmation "
                    "still required).")
    elif a.years and b.years and "target" in kinds and "constraint" in kinds:
        types.append("timeline_vs_capability")
        reasons.append(f"Years mentioned in evidence: {a.years} vs {b.years} "
                       "(mentions alone do not prove a timeline conflict).")

    compatible = []
    numeric_tension = False
    for x, y in ((a, b), (b, a)):
        if x.kind in ("target", "commitment") and y.kind == "constraint":
            for nx in x.numbers:
                for ny in y.numbers:
                    if nx["unit"] and nx["unit"] == ny["unit"] \
                            and nx["value"] > ny["value"] > 0:
                        numeric_tension = True
                        # Same-unit numbers prove infeasibility only if the
                        # quotes are about the same subject: subject link,
                        # any shared topic, or a dependency pattern.
                        if link or dependency or \
                                (set(a.topics) & set(b.topics)):
                            types.append("quantitative_infeasibility")
                            reasons.append(
                                f"Target {nx['value']} {nx['unit']} exceeds "
                                f"stated capacity/limit {ny['value']} "
                                f"{ny['unit']}.")
                            label = "demonstrated"
                        else:
                            reasons.append(
                                "Not demonstrated on these quotes: same-unit "
                                "numbers but no subject overlap or shared "
                                "topic linking them.")
                    elif nx["unit"] and nx["unit"] == ny["unit"] \
                            and ny["value"] >= nx["value"] > 0:
                        compatible.append((nx, ny))
    if compatible and label == "conditional" and not (dependency and link) \
            and "instrument" not in kinds \
            and "commitment_vs_commitment" not in types \
            and not timeline_conflict \
            and not (a.years and b.years and not feasible_timeline):
        # Same-unit numbers in the quotes show the target at or below the
        # stated limit: that is evidence against tension, not for it.
        # Validation found such compatible pairs labelled conditional
        # purely for sharing a topic (validation/RESULTS.md).
        nx, ny = compatible[0]
        label = "unsupported"
        types = [t for t in types if t != "target_vs_mechanism"]
        reasons.append(f"Not a candidate on these quotes: target "
                       f"{nx['value']} {nx['unit']} is at or below the stated "
                       f"limit {ny['value']} {ny['unit']}.")

    if label != "unsupported" and "constraint" in kinds \
            and dependency_remedy_pair(a.quote, b.quote) \
            and not numeric_tension:
        label = "unsupported"
        reasons.append("Downgraded: the second quote is a remedy "
                       "directed at the stated dependency, not in "
                       "tension with it.")
    # Downgrades: evidence in the quotes against present tension.
    # Historical-resolved limitation on EITHER side, whatever kind it was
    # classified as and whichever order the pair arrives in (v2 controls:
    # "five years ago a shortage ... that shortfall has since closed"
    # verified conditional against maintain-at-the-recovered-level).
    # A bare recovered-level commitment states no limitation and does
    # not trigger this (see claims.is_historical_resolved_limitation).
    if label != "unsupported" and (
            is_historical_resolved_limitation(a.quote)
            or is_historical_resolved_limitation(b.quote)
            or ("constraint" in kinds and is_resolved_constraint(
                (a if a.kind == "constraint" else b).quote))):
        label = "unsupported"
        reasons.append("Downgraded: a quote itself states the limitation "
                       "is historical and has been resolved/closed, so "
                       "it is not a present constraint on the aim.")
    if feasible_timeline and label != "unsupported":
        lift, target_year = feasible_timeline
        # Demonstrated arithmetic does not survive a limit that lifts
        # before the target year (post-lift capacity is unstated);
        # conditional tension is feasible on the stated timeline.
        label = "conditional" if label == "demonstrated" else "unsupported"
        reasons.append(
            f"Downgraded: stated limitation lifts by {lift}, before the "
            f"target year {target_year}; feasible on the stated timeline "
            "unless post-lift capacity is shown insufficient.")
    # Named link basis: every conditional candidate must say what
    # links it (subject overlap, specific topic, typed scope, or a
    # dependency pattern on a shared subject/topic).
    dependency_link = bool(dependency or (
        "constraint" in kinds and overlap_stems
        and (set(a.topics) & set(b.topics))
        and dep.search((a if a.kind == "constraint" else b).quote)))
    # Incompatibility gates: the candidate patterns above propose; the
    # gates dispose.  Rejection clears the finding types (the proposed
    # candidate types are kept separately for audit), unknown
    # time/prevents/exception caps at conditional with flags, and
    # demonstrated requires every gate to pass.
    candidate_types = sorted(set(types))
    incompatibility = evaluate_incompatibility(a, b, {
        "subject_link": subject_link,
        "opposite_polarity": opposite_polarity_link(a.quote, b.quote),
        "scope_strength": scope_tension_strength(a.quote, b.quote),
        "numeric_tension": numeric_tension,
        "compatible_numeric": bool(compatible) and not numeric_tension,
        "dependency": dependency_link,
        "timeline_conflict": timeline_conflict,
        "feasible_timeline": feasible_timeline,
    })
    if incompatibility["verdict"] == "rejected":
        if label != "unsupported":
            reasons.append(
                "Rejected by incompatibility gates: "
                + "; ".join(incompatibility["rejection_reasons"]) + ".")
        else:
            for reason in incompatibility["rejection_reasons"]:
                if not any(reason.split(": ", 1)[-1][:40] in r
                           for r in reasons):
                    reasons.append("Rejected: " + reason + ".")
        label = "unsupported"
        types = []
    elif label != "unsupported":
        if incompatibility["max_label"] == "conditional" \
                and label == "demonstrated":
            label = "conditional"
            reasons.append(
                "Capped at conditional: "
                + "; ".join(incompatibility["flags"]) + ".")
        elif incompatibility["flags"]:
            reasons.append(
                "Flagged: " + "; ".join(incompatibility["flags"]) + ".")
        elif label == "conditional" and (
                "commitment_vs_commitment" in candidate_types
                or "target_vs_commitment" in candidate_types):
            # Explicit opposite polarity with actor, scope, time,
            # prevents and exception gates all passing is a
            # demonstrated incompatibility, not merely a candidate.
            label = "demonstrated"
            reasons.append(
                "Demonstrated: explicit opposite polarity with actor, "
                "scope, time, constraint-prevents and "
                "exception/qualification/sequencing gates all passing.")
    missing_evidence = []
    if label != "demonstrated":
        missing_evidence = [
            "Same-scope/same-period confirmation for both quotes",
            "Quantified capacity/demand/timeline figures to test feasibility"]
        for name, gate in incompatibility["gates"].items():
            if gate["status"] == "unknown":
                missing_evidence.append(
                    f"{name} gate unknown: {gate['reason']}")
    return {"a": a.claim_id, "b": b.claim_id, "score": pair.get("score", 0),
            "shared_topics": shared_topics, "weak_topics": weak_topics,
            "dependency_tension": dependency_link,
            "scope_strength": scope_tension_strength(a.quote, b.quote),
            "subject_overlap": overlap_stems, "scope_tension": scope_tension(a.quote, b.quote),
            "shared_bigrams": overlap_bigrams, "subject_link": subject_link,
            "types": sorted(set(types)),
            "candidate_types": candidate_types,
            "incompatibility": incompatibility,
            "label": label, "reasons": reasons,
            "evidence": [{"claim_id": c.claim_id, "doc_id": c.doc_id, "page": c.page,
                          "start": c.start, "end": c.end, "quote": c.quote,
                          "kind": c.kind} for c in (a, b)],
            "missing_evidence": missing_evidence}
