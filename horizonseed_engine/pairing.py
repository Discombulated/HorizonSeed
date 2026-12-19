"""Deterministic candidate pairing (demo heuristic, code only).

A shared generic topic is not evidence of tension: in a defence strategy
"defence" matches almost everything, and production/funding/timeline are
similarly broad, so none alone can create a pair. Fresh validation showed
the previous rule (shared topic from a fixed five-topic list) also missed
novel subjects entirely (novel topics 3/21 paired vs in-vocabulary 13/19)
and paired unrelated subjects that merely shared a cross-cutting topic
(workforce/procurement).

A pair now needs complementary kinds plus a subject link, where a link is
any of:
  * DF-aware subject overlap: a shared subject bigram, two shared subject
    stems, or one shared stem occurring in only these two claims of the
    corpus (see claims.subject_terms; topic/cue/generic words excluded,
    and stems too frequent in the corpus are ineligible);
  * a shared specific topic (semiconductors/energy/supply_chain), which is
    a subject domain; workforce/procurement are cross-cutting functions
    and only corroborate, never link alone;
  * a same-unit numeric target-vs-limit, corroborated by subject overlap
    or any shared topic (numbers alone, on unrelated subjects, do not
    link);
  * an independence-vs-dependency pattern, corroborated the same way.
Commitment-vs-commitment pairs require opposite polarity (the only form
verification can label), and target-vs-instrument / target-vs-commitment
pairs require a dependency pattern or opposite polarity, so unlabelable
pairs do not consume claims under the one-pair-per-claim selection.
Context/assumption claims never pair. Each claim appears in at most one
selected pair, so one sentence cannot be recycled as the "constraint"
under many candidates.

Candidate generation uses inverted indexes over link keys (topics, subject
stems/bigrams, numeric units) instead of an O(n^2) scan, so the larger
extraction cap does not make maximum-size requests quadratic.
"""
import math
import re
from collections import Counter, defaultdict

from .claims import (EXPANSIVE_SCOPE, LIMITING_SCOPE,
                     dependency_remedy_pair,
                     is_historical_resolved_limitation,
                     opposite_polarity_link, scope_marker_count,
                     scope_tension, scope_tension_strength, subject_terms)

SPECIFIC_TOPICS = {"semiconductors", "energy", "supply_chain"}
# Cross-cutting functions: shared workforce/procurement paired unrelated
# subjects on the fresh set, so these corroborate but never link alone.
WEAK_TOPICS = {"workforce", "procurement"}
GENERIC_TOPICS = {"defence", "production", "timeline", "funding"}
COMPLEMENT = {("target", "constraint"), ("constraint", "target"),
 ("commitment", "constraint"), ("constraint", "commitment"),
 ("instrument", "constraint"), ("constraint", "instrument"),
 ("target", "instrument"), ("instrument", "target"),
 ("target", "commitment"), ("commitment", "target"),
 ("commitment", "commitment"), ("assumption", "commitment"),
 ("commitment", "assumption")}
DEP = re.compile(r"\b(depend\w*|imports?|imported|foreign suppliers?|external)\b", re.I)
IND = re.compile(r"\b(independen\w*|domestic|self-sufficien\w*|sovereign)\b", re.I)

def _numeric_tension(a, b):
    for x, y in ((a, b), (b, a)):
        if x.kind in ("target", "commitment") and y.kind == "constraint":
            for nx in x.numbers:
                for ny in y.numbers:
                    if nx["unit"] and nx["unit"] == ny["unit"] and nx["value"] > ny["value"] > 0:
                        return True
    return False

def _dependency_tension(a_dep, a_ind, b_dep, b_ind):
    return (a_dep and b_ind) or (b_dep and a_ind)

def pair_candidates(claims, max_pairs=50):
    # Historical-resolved limitations never pair, whatever kind they
    # were classified as: they are evidence against present tension and
    # must not consume a claim's one pair slot (v2 control FPs).
    # Assumptions normally never pair, except expansive-scope forecasts
    # ("allies will be able to field forces in every region, even under
    # simultaneous aggression"), which are breadth claims a limiting
    # statement can tension against.
    eligible = [c for c in claims
                if c.kind != "context"
                and (c.kind != "assumption" or EXPANSIVE_SCOPE.search(c.quote))
                and not is_historical_resolved_limitation(c.quote)]
    n = len(eligible)
    if n < 2:
        return []
    # Document frequency over the pairing population: a stem appearing in a
    # large share of claims is corpus-generic, whatever the fixed stoplist
    # says, and cannot link. A stem in exactly two claims is a precise
    # lexical link on its own.
    df_cap = max(8, math.ceil(0.02 * n))
    facts = []
    stem_df = Counter()
    bigram_df = Counter()
    for c in eligible:
        stems, bigrams = subject_terms(c.quote)
        stem_df.update(stems)
        bigram_df.update(bigrams)
        facts.append({
            "claim": c, "stems": stems, "bigrams": bigrams,
            "specific": set(c.topics) & SPECIFIC_TOPICS,
            "weak": set(c.topics) & WEAK_TOPICS,
            "topics": set(c.topics),
            "dep": bool(DEP.search(c.quote)),
            "ind": bool(IND.search(c.quote)),
        })
    for f in facts:
        f["stems"] = {s for s in f["stems"] if stem_df[s] <= df_cap}
        f["bigrams"] = {b for b in f["bigrams"] if bigram_df[b] <= df_cap}

    # Inverted index over every key that can contribute to a link.
    buckets = defaultdict(list)
    numeric_buckets = defaultdict(lambda: {"aim": [], "limit": []})
    for i, f in enumerate(facts):
        for t in f["specific"] | f["weak"]:
            buckets[("topic", t)].append(i)
        for s in f["stems"]:
            buckets[("stem", s)].append(i)
        for b in f["bigrams"]:
            buckets[("bigram", b)].append(i)
        # Numeric tension needs an aim above a same-unit limit, corroborated
        # by a shared topic (subject-overlap pairs arrive via stem buckets).
        # Generate only cross-kind pairs whose values can actually tension,
        # so a corpus full of same-unit numbers is not a quadratic bucket.
        side = "aim" if f["claim"].kind in ("target", "commitment") else \
            "limit" if f["claim"].kind == "constraint" else None
        if side:
            for num in f["claim"].numbers:
                if num["unit"] and num["value"] > 0:
                    for t in f["topics"]:
                        numeric_buckets[(num["unit"], t)][side].append(
                            (num["value"], i))
    candidate_idx = set()
    for (kind, _key), idxs in buckets.items():
        # A topic shared by a large share of claims is corpus-generic
        # and cannot link alone (stem/bigram buckets still generate
        # subject-linked pairs). Without this cap topic buckets make
        # candidate generation quadratic on shared-topic corpora.
        if kind == "topic" and len(idxs) > max(50, df_cap * 4):
            continue
        for x in range(len(idxs)):
            for y in range(x + 1, len(idxs)):
                candidate_idx.add((idxs[x], idxs[y]))
    # Scope pairs may share no subject stem at all (refusal to backfill
    # vs conditional unilateral fallback), so stem buckets never
    # generate them. Generate limiting x expansive cross pairs, but
    # only typed moderate/strong complements (strength >= 2):
    # prioritise-only x simultaneous-only would flood the list.
    # Sides are capped so a corpus repeating scope phrases cannot make
    # candidate generation quadratic; one-pair-per-claim selection
    # needs at most max_pairs of them.
    limiting_idx = [i for i, f in enumerate(facts)
                    if LIMITING_SCOPE.search(f["claim"].quote)][:200]
    expansive_idx = [i for i, f in enumerate(facts)
                     if EXPANSIVE_SCOPE.search(f["claim"].quote)][:200]
    for i in limiting_idx:
        for j in expansive_idx:
            if i != j and scope_tension_strength(
                    facts[i]["claim"].quote,
                    facts[j]["claim"].quote) >= 2:
                candidate_idx.add((min(i, j), max(i, j)))
    for sides in numeric_buckets.values():
        # Bounded matching, not the full aim x limit cross product: pairs
        # corroborated only by a shared topic are interchangeable for the
        # one-pair-per-claim selection (at most max_pairs are selected),
        # while subject-linked numeric pairs arrive via the stem buckets
        # above regardless of this bound. Highest aims against lowest
        # limits, diagonal plus one shifted diagonal.
        aims = sorted(sides["aim"], reverse=True)[:4 * max_pairs]
        limits = sorted(sides["limit"])[:4 * max_pairs]
        for k, (value, i) in enumerate(aims):
            for limit_value, j in limits[k:k + 2]:
                if limit_value < value:
                    candidate_idx.add((min(i, j), max(i, j)))

    scored = []
    for i, j in candidate_idx:
        fa, fb = facts[i], facts[j]
        a, b = fa["claim"], fb["claim"]
        if a.quote == b.quote or (a.kind, b.kind) not in COMPLEMENT:
            continue
        if "constraint" in (a.kind, b.kind):
            c = a if a.kind == "constraint" else b
            if c.polarity != "negative":
                continue
        scope = None
        scope_strength = 0
        if a.kind == b.kind == "commitment":
            # Scope tension is the bypass for same-polarity commitment
            # pairs, so it must be known before that filter.
            scope = scope_tension(a.quote, b.quote)
        # Dependency + remedy directed at the depended base is the
        # response to the dependency, not a tension with it; letting
        # it pair also consumes the constraint's one pair slot.
        if "constraint" in (a.kind, b.kind) \
                and dependency_remedy_pair(a.quote, b.quote) \
                and not _numeric_tension(a, b):
            continue
        if a.kind == b.kind == "commitment" and not scope and (
                a.polarity == b.polarity
                or not opposite_polarity_link(a.quote, b.quote)):
            # Opposite polarity must negate the same action/subject, not
            # merely contain a "will not" elsewhere in the sentence.
            continue
        shared_specific = sorted(fa["specific"] & fb["specific"])
        shared_weak = sorted(fa["weak"] & fb["weak"])
        shared_any_topic = fa["topics"] & fb["topics"]
        shared_stems = sorted(fa["stems"] & fb["stems"])
        shared_bigrams = sorted(" ".join(x) for x in fa["bigrams"] & fb["bigrams"])
        if scope is None:
            scope = scope_tension(a.quote, b.quote)
        scope_strength = scope_tension_strength(a.quote, b.quote) \
            if scope else 0
        subject_link = bool(shared_bigrams) or len(shared_stems) >= 2 or \
            (len(shared_stems) == 1 and stem_df[shared_stems[0]] <= 2)
        numeric = _numeric_tension(a, b)
        dependency = _dependency_tension(fa["dep"], fa["ind"],
                                         fb["dep"], fb["ind"])
        corroborated = subject_link or shared_specific or shared_any_topic
        if {a.kind, b.kind} == {"target", "instrument"} and not dependency:
            continue
        if {a.kind, b.kind} == {"target", "commitment"} and not (
                dependency or (a.polarity != b.polarity
                               and opposite_polarity_link(a.quote, b.quote))):
            continue
        # Dependency constraint vs an aim on the same production/supply
        # topic with a shared subject stem links even without an
        # independence cue (NDS: premier-arsenal ambition vs depends-on-DIB).
        dep_constraint_link = bool(
            "constraint" in (a.kind, b.kind) and shared_stems
            and shared_any_topic
            and (fa["dep"] or fb["dep"]))
        # Weak scope (prioritise/simultaneous only) does not link on
        # its own; it needs subject/specific-topic corroboration.
        link = subject_link or shared_specific or \
            (scope and scope_strength >= 2) or \
            dep_constraint_link or \
            (numeric and corroborated) or (dependency and corroborated)
        if not link:
            continue
        subject_score = 4 if shared_bigrams else \
            min(2 + max(len(shared_stems) - 2, 0), 4) if len(shared_stems) >= 2 else \
            2 if subject_link else 1 if len(shared_stems) == 1 else 0
        score = len(shared_specific) * 2 + len(shared_weak) + subject_score \
            + (4 if numeric else 0) + (3 if dependency else 0)
        if scope and scope_strength >= 2:
            # Typed complement strength plus explicit marker richness:
            # a coverage claim pairs best with the limiting statement
            # that states limited support, primary responsibility and
            # focus elsewhere, not a bare prioritisation.
            score += 3 * scope_strength + scope_marker_count(a.quote) \
                + scope_marker_count(b.quote)
        if a.polarity != b.polarity:
            score += 1
        if a.doc_id != b.doc_id:
            score += 1
        scored.append({"a": a.claim_id, "b": b.claim_id, "score": score,
                       "shared_topics": shared_specific,
                       "weak_topics": shared_weak,
                       "subject_overlap": shared_stems,
                       "shared_bigrams": shared_bigrams,
                       "subject_link": subject_link,
                       "numeric_tension": numeric,
                       "dependency_tension": dependency,
                       "scope_tension": scope,
                       "scope_strength": scope_strength})
    scored.sort(key=lambda p: (-p["score"], p["a"], p["b"]))
    used, selected = set(), []
    for p in scored:
        if p["a"] in used or p["b"] in used:
            continue
        used.update((p["a"], p["b"]))
        selected.append(p)
        if len(selected) >= max_pairs:
            break
    return selected
