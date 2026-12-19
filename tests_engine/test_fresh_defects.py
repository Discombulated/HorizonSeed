"""Regression tests for the fresh-validation defects.

Fresh headline (held-out set, pre-fix): pairing recall@50 conditional
16/40=40% (novel topics 3/21 paired, in-vocabulary 13/19), verification
P 16/26 R 16/48, extraction both-members 40/48, classification 57/72
(real NDS 23/36, instrument precision 7/13). These tests pin the
principled fixes; they are unit tests, NOT a re-run of the fresh set and
not a headline result. The fixes remain unvalidated until a new held-out
fresh set is run. No model calls.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from horizonseed_engine.claims import (Claim, NEG, NUM, YEAR, classify,
                                       subject_overlap, topics_of)
from horizonseed_engine.extraction import extract_offline
from horizonseed_engine.pairing import pair_candidates
from horizonseed_engine.pipeline import analyse
from horizonseed_engine.verification import verify_pair


def claim(cid, quote, doc="doc"):
    """Structure a claim the way claims.structure does, minus offsets."""
    return Claim(cid, doc, 0, quote, 0, len(quote), None, classify(quote),
                 topics_of(quote),
                 [{"value": float(m.group(1).replace(",", "")),
                   "unit": (m.group(2) or "")} for m in NUM.finditer(quote)],
                 [int(y) for y in YEAR.findall(quote)],
                 "negative" if NEG.search(quote) else "positive")


def paired_ids(claims):
    return {(p["a"], p["b"]) for p in pair_candidates(claims)}


def verify(a, b, claims=None):
    pairs = pair_candidates(claims or [a, b])
    pair = next((p for p in pairs
                 if {p["a"], p["b"]} == {a.claim_id, b.claim_id}),
                {"score": 0, "shared_topics": []})
    return verify_pair(a, b, pair)


# --- defect 1: novel topics pair via subject overlap, not fixed topics ----
def test_novel_topic_target_constraint_pairs_on_subject_overlap():
    target = claim("C1", "The goal is to produce desalination membranes "
                         "domestically by 2030.")
    limit = claim("C2", "Desalination membrane output is limited to "
                        "40 units per year by existing plant.")
    assert not (set(target.topics) & {"semiconductors", "energy",
                                      "supply_chain"})
    assert ("C1", "C2") in paired_ids([target, limit])
    result = verify(target, limit)
    assert result["label"] == "conditional"
    assert result["subject_link"]
    assert "desalination" in result["subject_overlap"]


def test_subject_overlap_excludes_topic_and_cue_words():
    overlap = subject_overlap(
        "The workforce target will expand hospital nursing by 2030.",
        "Workforce shortages limit welding output until 2031.")
    assert "workforce" not in overlap["stems"]
    assert not overlap["link"]


def test_df_aware_single_stem_must_be_rare_in_corpus():
    # "harbour" in many claims is corpus-generic: sharing only it must not
    # link. The same pair sharing a second, rare stem does link.
    fillers = [claim(f"F{i}", f"We will inspect harbour facility number "
                              f"{i} and report findings to the board.")
               for i in range(20)]
    target = claim("C1", "The goal is to expand harbour ferry crossings "
                         "by 2030.")
    limit = claim("C2", "Harbour dredging is limited to 40 units per year "
                        "by existing plant.")
    assert ("C1", "C2") not in paired_ids(fillers + [target, limit])
    limit2 = claim("C2", "Harbour ferry sailings are limited to 40 units "
                         "per year by existing plant.")
    assert ("C1", "C2") in paired_ids(fillers + [target, limit2])


# --- defect 2: commitment-vs-commitment on a novel subject ----------------
def test_opposite_commitments_novel_subject_pair_and_verify():
    pos = claim("C1", "We will expand the tidal turbine fleet by 2030.")
    neg = claim("C2", "We will not expand the tidal turbine fleet.")
    assert pos.kind == neg.kind == "commitment"
    assert pos.polarity != neg.polarity
    assert ("C1", "C2") in paired_ids([pos, neg])
    result = verify(pos, neg)
    assert result["label"] == "conditional"
    assert "commitment_vs_commitment" in result["types"]


def test_will_not_elsewhere_is_not_opposition():
    # Negation that does not scope over the asserted action/subject, and
    # "will not only", must not manufacture an opposite-polarity pair.
    pos = claim("C1", "We will expand the tidal turbine fleet by 2030.")
    slogan = claim("C2", "We will not lose sight of the tidal turbine "
                         "programme and its long history.")
    assert ("C1", "C2") not in paired_ids([pos, slogan])
    assert claim("C3", "We will not only expand the tidal turbine fleet "
                       "but also maintain it.").polarity == "positive"


# --- defect 3: dependency constraints --------------------------------------
def test_dependency_phrasings_are_constraints():
    assert classify("Imported membranes halt deliveries of desalination "
                    "units to coastal plants.") == "constraint"
    assert classify("The turbine plant depends on imported components "
                    "for every rotor.") == "constraint"
    assert classify("Production is reliant on a single foreign supplier "
                    "of membranes.") == "constraint"


def test_dependency_constraint_pairs_with_independence_target():
    target = claim("C1", "The goal is complete desalination membrane "
                         "independence by 2030.")
    dep = claim("C2", "Desalination membrane production depends on "
                      "imported polymer feedstock.")
    assert dep.kind == "constraint" and dep.polarity == "negative"
    assert ("C1", "C2") in paired_ids([target, dep])
    assert verify(target, dep)["label"] == "conditional"


# --- defect 4: numeric limit + extraction phrasings and cap ----------------
def test_existing_arrangements_limit_is_constraint_not_commitment():
    q = "Existing arrangements limit desalination output to 50 MW."
    assert classify(q) == "constraint"
    assert claim("C1", q).polarity == "negative"
    # A pledged future limit is a commitment, not a present constraint.
    assert classify("We will limit emissions to 50 percent by 2030.") \
        == "commitment"


def test_extraction_goal_ambition_pledge_grant_phrasings():
    chunk = ("The goal is complete membrane independence for coastal "
             "desalination plants. "
             "Our ambition is a domestic tidal turbine industry by 2032. "
             "The government pledges support for membrane research teams. "
             "New grants will fund tidal turbine prototype testing. "
             "Existing arrangements limit desalination output to 50 MW.")
    quotes = extract_offline(chunk)
    assert len(quotes) == 5
    assert classify(quotes[0]) == "target"
    assert classify(quotes[2]) == "commitment"
    assert classify(quotes[3]) == "instrument"
    assert classify(quotes[4]) == "constraint"


def test_extraction_cap_ranks_strong_claims_over_early_generic_will():
    generic = " ".join(
        f"The committee will review administrative item {i} at its next "
        f"scheduled meeting session." for i in range(25))
    strong = ("The goal is to produce desalination membranes domestically "
              "by 2030. Desalination membrane output is limited to 40 units "
              "per year by existing plant.")
    quotes = extract_offline(generic + " " + strong)
    assert len(quotes) == 20  # raised cap
    assert any("goal is to produce desalination" in q for q in quotes)
    assert any("limited to 40 units" in q for q in quotes)


# --- defect 5: timeline constraints -----------------------------------------
def test_timeline_phrasings_are_constraints_not_commitments():
    assert classify("Output will remain below standard until 2031.") \
        == "constraint"
    assert classify("Specialist shortages will persist until 2031.") \
        == "constraint"
    assert classify("The membrane plant will not be ready until 2032.") \
        == "constraint"


# --- defect 6: weak-topic FPs, resolved and feasible-timeline downgrades ---
def test_shared_workforce_topic_alone_does_not_pair_unrelated_subjects():
    target = claim("C1", "The goal is to expand the hospital nursing "
                         "workforce by 2030.")
    limit = claim("C2", "Welding workforce shortages will persist "
                        "until 2031.")
    assert "workforce" in target.topics and "workforce" in limit.topics
    assert ("C1", "C2") not in paired_ids([target, limit])
    result = verify_pair(target, limit, {"score": 0, "shared_topics": []})
    assert result["label"] == "unsupported"
    assert any("unrelated" in r for r in result["reasons"])


def test_shared_procurement_topic_alone_does_not_pair_unrelated():
    target = claim("C1", "The goal is to procure hospital scanners "
                         "domestically by 2030.")
    limit = claim("C2", "Procurement of welding rods is limited to "
                        "40 units per year by existing contracts.")
    assert ("C1", "C2") not in paired_ids([target, limit])
    assert verify_pair(target, limit,
                       {"score": 0, "shared_topics": []})["label"] \
        == "unsupported"


def test_weak_topic_with_subject_overlap_still_pairs():
    target = claim("C1", "The goal is to expand the hospital nursing "
                         "workforce by 2030.")
    limit = claim("C2", "Hospital nursing workforce shortages will "
                        "persist until 2031.")
    assert ("C1", "C2") in paired_ids([target, limit])
    assert verify(target, limit)["label"] == "conditional"


def test_resolved_constraint_is_context_and_downgraded():
    q = "The desalination membrane shortage has been resolved and supply "
    q += "has been restored to coastal plants."
    assert classify(q) == "context"
    target = claim("C1", "The goal is to produce desalination membranes "
                         "domestically by 2030.")
    resolved = claim("C2", q)
    resolved.kind = "constraint"  # forced: verification must still downgrade
    resolved.polarity = "negative"
    result = verify_pair(target, resolved,
                         {"score": 0, "shared_topics": [],
                          "subject_overlap": ["desalination", "membrane"],
                          "subject_link": True})
    assert result["label"] == "unsupported"
    assert any("resolved" in r for r in result["reasons"])


def test_feasible_timeline_downgrades_and_infeasible_keeps():
    target = claim("C1", "The goal is to produce desalination membranes "
                         "domestically by 2030.")
    lifts_early = claim("C2", "Desalination membrane output is limited "
                              "until 2027 by existing plant capacity.")
    assert verify(target, lifts_early)["label"] == "unsupported"
    lifts_late = claim("C2", "Desalination membrane output is limited "
                             "until 2032 by existing plant capacity.")
    result = verify(target, lifts_late)
    assert result["label"] == "conditional"
    assert "timeline_vs_capability" in result["types"]


def test_numeric_tension_on_unrelated_subjects_not_demonstrated():
    target = claim("C1", "The goal is 100 MW of rooftop solar generation "
                         "by 2030.")
    limit = claim("C2", "Existing arrangements limit tidal turbine "
                        "output to 50 MW.")
    assert ("C1", "C2") not in paired_ids([target, limit])
    assert verify_pair(target, limit,
                       {"score": 0, "shared_topics": []})["label"] \
        == "unsupported"


# --- defect 7: instrument nouns and forecast/context will -------------------
def test_policy_strategy_programme_nouns_are_not_instruments():
    assert classify("The new strategy sets out priorities for coastal "
                    "policy and the programme framework.") == "context"
    assert classify("The programme will deliver new coastal defences "
                    "by 2030.") == "commitment"
    assert classify("We will launch a programme to subsidise membrane "
                    "production.") == "instrument"
    assert classify("The state will invest in domestic membrane "
                    "production capacity.") == "instrument"


def test_forecast_and_third_party_will_are_not_commitments():
    assert classify("Analysts forecast that demand will rise sharply "
                    "over the decade.") == "assumption"
    assert classify("Costs are expected to rise over the decade.") \
        == "assumption"
    # Detailed typing: a third-party forecast is an assumption, not
    # the old undifferentiated context bucket (and never a commitment).
    assert classify("Adversaries will expand their missile forces over "
                    "the decade.") == "assumption"
    assert classify("We will deliver the membrane plant by 2030.") \
        == "commitment"


# --- demo / NDS honesty ------------------------------------------------------
def test_demo_synthetic_top_still_demonstrated():
    base = os.path.join(os.path.dirname(__file__), "..", "demo")
    r = analyse([os.path.join(base, "industrial_strategy.txt"),
                 os.path.join(base, "implementation_reality.txt")])
    assert r["candidate_pairs"]
    assert r["candidate_pairs"][0]["label"] == "demonstrated"


def test_nds_candidates_all_carry_subject_link():
    base = os.path.join(os.path.dirname(__file__), "..")
    r = analyse([os.path.join(base, "data", "nds_canonical_text.txt")])
    # Count is reported to the parent, not asserted: NDS candidates are
    # unadjudicated heuristic proposals, not findings or an FP rate.
    for f in r["candidate_pairs"]:
        if f["label"] == "conditional":
            # named link: subject/topic/scope/dependency (eval_realdoc)
            assert (f["shared_topics"] or f["subject_link"]
                    or f["scope_tension"] or f.get("dependency_tension"))
