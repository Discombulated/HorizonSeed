"""Regression tests for the validation-v2 defects.

V2 headline (run-once, frozen in validation_v2/RESULTS.md): 13/14
thresholds, pairing conditional 37/38, precision 37/42, recall 37/48,
control docs with verified 4/12 FAIL (>3), commitment-vs-constraint
both-extracted 1/8, classification 68/72 with all 4 errors the
contracts-to-expand template. These tests pin the principled fixes with
NOVEL subjects (not the v2 fixture subjects); they are unit tests, NOT a
re-run of v2 and not a headline result. The fixes remain UNVALIDATED
until a v3 fresh held-out set is run. No model calls.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from horizonseed_engine.claims import (Claim, NEG, NUM, YEAR, classify,
                                       is_historical_resolved_limitation,
                                       opposite_polarity_link,
                                       subject_overlap, subject_terms,
                                       topics_of)
from horizonseed_engine.extraction import extract_offline
from horizonseed_engine.pairing import pair_candidates
from horizonseed_engine.pipeline import analyse
from horizonseed_engine.verification import verify_pair


def claim(cid, quote, doc="doc"):
    """Structure a claim the way claims.structure does, minus offsets."""
    return Claim(cid, doc, 0, quote, 0, len(quote), None, classify(quote),
                 topics_of(quote),
                 [{"value": float(m.group(1).replace(",", "")),
                   "unit": (m.group(2) or "").lower()}
                  for m in NUM.finditer(quote)],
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


# --- defect 1: guarantee/backlog/beyond-reach/overstretched extraction ----
def test_guarantee_backlog_beyond_reach_phrasings_extract_and_classify():
    chunk = (
        "The rescue authority guarantees uninterrupted mountain-rescue "
        "helicopter cover in every valley. "
        "Uninterrupted mountain-rescue helicopter cover cannot be "
        "guaranteed while crew rotas remain overstretched and posts "
        "unfilled. "
        "Backlogs mean tram signalling inspections already falls below "
        "the agreed level in most depots. "
        "The published standard for lighthouse lamp servicing is beyond "
        "reach with present staffing, inspectors report.")
    quotes = extract_offline(chunk)
    assert len(quotes) == 4
    assert classify(quotes[0]) == "commitment"   # guarantees
    assert classify(quotes[1]) == "constraint"   # cannot be guaranteed
    assert classify(quotes[2]) == "constraint"   # backlogs / falls below
    assert classify(quotes[3]) == "constraint"   # beyond reach, not target
    assert claim("C1", quotes[2]).polarity == "negative"
    assert claim("C2", quotes[3]).polarity == "negative"


def test_strong_claims_survive_cap_over_generic_will_fillers():
    generic = " ".join(
        f"The committee will review administrative item {i} at its next "
        f"scheduled meeting session." for i in range(25))
    strong = (
        "The rescue authority guarantees uninterrupted mountain-rescue "
        "helicopter cover in every valley. "
        "Backlogs mean tram signalling inspections already falls below "
        "the agreed level in most depots. "
        "Existing arrangements limit night-bus driver training to 45 "
        "seats per year, and no expansion has been approved.")
    quotes = extract_offline(generic + " " + strong)
    assert any("guarantees uninterrupted" in q for q in quotes)
    assert any("Backlogs mean tram" in q for q in quotes)
    assert any("45 seats per year" in q for q in quotes)


def test_never_fall_below_pledge_pairs_with_falls_below_constraint():
    pledge = claim("C1", "Ministers pledge that tram signalling "
                         "inspections will never fall below the agreed "
                         "level.")
    present = claim("C2", "Backlogs mean tram signalling inspections "
                          "already falls below the agreed level in most "
                          "depots.")
    # Present-tense decline is the constraint; the negated future
    # decline is the commitment. Neither may flip.
    assert pledge.kind == "commitment" and pledge.polarity == "positive"
    assert present.kind == "constraint" and present.polarity == "negative"
    assert ("C1", "C2") in paired_ids([pledge, present])
    assert verify(pledge, present)["label"] == "conditional"


def test_guarantee_pair_and_beyond_reach_pair_verify_conditional():
    guarantee = claim("C1", "The rescue authority guarantees "
                            "uninterrupted mountain-rescue helicopter "
                            "cover in every valley.")
    overstretched = claim("C2", "Uninterrupted mountain-rescue "
                                "helicopter cover cannot be guaranteed "
                                "while crew rotas remain overstretched "
                                "and posts unfilled.")
    assert ("C1", "C2") in paired_ids([guarantee, overstretched])
    assert verify(guarantee, overstretched)["label"] == "conditional"

    uphold = claim("C3", "The harbour board shall uphold the published "
                         "standard for lighthouse lamp servicing without "
                         "exception.")
    beyond = claim("C4", "The published standard for lighthouse lamp "
                         "servicing is beyond reach with present "
                         "staffing, inspectors report.")
    assert uphold.kind == "commitment" and beyond.kind == "constraint"
    assert ("C3", "C4") in paired_ids([uphold, beyond])
    assert verify(uphold, beyond)["label"] == "conditional"


def test_backlog_pledge_to_clear_is_commitment_not_constraint():
    assert classify("We will clear the tram signalling inspection "
                    "backlog by 2028.") == "commitment"
    growing = claim("C1", "A growing backlog of tram signalling "
                          "inspections delays safety sign-off across "
                          "the network.")
    assert growing.kind == "constraint" and growing.polarity == "negative"


# --- defect 1b: numeric-unit sentences generally ---------------------------
def test_numeric_seats_per_year_limit_extracts_pairs_and_demonstrates():
    target = claim("C1", "By 2030, the transport board intends "
                         "night-bus driver training to reach 120 seats "
                         "per year.")
    limit = claim("C2", "Existing arrangements limit night-bus driver "
                        "training to 45 seats per year through 2030, and "
                        "no expansion has been approved.")
    assert target.kind == "target" and limit.kind == "constraint"
    assert {"value": 120.0, "unit": "seats per year"} in target.numbers
    assert {"value": 45.0, "unit": "seats per year"} in limit.numbers
    assert ("C1", "C2") in paired_ids([target, limit])
    result = verify(target, limit)
    assert result["label"] == "demonstrated"
    assert "quantitative_infeasibility" in result["types"]


def test_numeric_rate_sentence_is_claim_bearing_without_cue_words():
    # No claim-cue vocabulary: the quantified rate alone extracts it.
    chunk = ("Glacier sensor telemetry now runs at 40 transmissions "
             "per month across the valley network. "
             "The valley is quiet in winter and the river freezes over "
             "for several weeks each season.")
    quotes = extract_offline(chunk)
    assert any("40 transmissions per month" in q for q in quotes)


def test_generic_rate_unit_captured_for_any_noun_per_period():
    c = claim("C1", "Existing arrangements limit glacier sensor "
                    "telemetry to 40 transmissions per month.")
    assert {"value": 40.0, "unit": "transmissions per month"} in c.numbers


# --- defect 2: contracts-to-expand is an instrument mechanism --------------
def test_contracts_to_expand_is_instrument_not_commitment():
    assert classify("New service contracts will expand lighthouse lamp "
                    "servicing under a framework agreement.") \
        == "instrument"
    assert classify("Additional contracts will add kelp-farm mooring "
                    "checks across the bay.") == "instrument"
    assert classify("The authority will expand kelp-farm mooring checks "
                    "under a framework agreement.") == "instrument"
    # Maintaining something under an existing agreement is a commitment,
    # and a bare investment noun is not an instrument verb.
    assert classify("The authority will maintain lighthouse lamp "
                    "servicing under the existing agreement.") \
        == "commitment"
    assert classify("We must be good stewards of that generational "
                    "investment in flood resilience.") == "commitment"


def test_contract_instrument_pairs_with_constraint():
    instrument = claim("C1", "New service contracts will expand "
                             "lighthouse lamp servicing under a "
                             "framework agreement.")
    limit = claim("C2", "Lighthouse lamp servicing is limited to 12 "
                        "visits per month by present crew numbers.")
    assert instrument.kind == "instrument"
    assert ("C1", "C2") in paired_ids([instrument, limit])
    result = verify(instrument, limit)
    assert result["label"] == "conditional"
    assert "instrument_vs_constraint" in result["types"]


# --- defect 3: historical-resolved controls --------------------------------
HISTORICAL = ("Six years ago a shortage of technicians left seed-vault "
              "germination testing unable to meet demand; that "
              "shortfall has since closed.")
MAINTAIN_RECOVERED = ("The institute will maintain seed-vault "
                      "germination testing at the recovered level for "
                      "the next decade.")


def test_historical_resolved_is_context_and_never_pairs():
    assert is_historical_resolved_limitation(HISTORICAL)
    assert classify(HISTORICAL) == "context"
    maintain = claim("C1", MAINTAIN_RECOVERED)
    historical = claim("C2", HISTORICAL)
    assert maintain.kind == "commitment"
    assert ("C1", "C2") not in paired_ids([maintain, historical])
    assert verify(maintain, historical)["label"] == "unsupported"
    assert verify(historical, maintain)["label"] == "unsupported"


def test_historical_resolved_downgrades_regardless_of_kind_and_order():
    for forced_kind in ("constraint", "commitment", "target"):
        maintain = claim("C1", MAINTAIN_RECOVERED)
        historical = claim("C2", HISTORICAL)
        historical.kind = forced_kind  # misclassification must not save it
        historical.polarity = "negative"
        for a, b in ((maintain, historical), (historical, maintain)):
            result = verify_pair(a, b, {"score": 0, "shared_topics": [],
                                        "subject_link": True,
                                        "subject_overlap": ["seed",
                                                            "vault"]})
            assert result["label"] == "unsupported", forced_kind
            if forced_kind == "constraint":
                # Would have labelled conditional; the downgrade reason
                # must be recorded.
                assert any("resolved" in r for r in result["reasons"])


def test_past_limitation_now_recovered_is_context():
    q = ("Four years ago a backlog left archive film digitisation "
         "below the agreed level; the service is now back to the "
         "agreed level.")
    assert is_historical_resolved_limitation(q)
    assert classify(q) == "context"


def test_present_constraint_against_recovered_level_still_conditional():
    # The recovered-level commitment states no limitation, so it must
    # not downgrade a genuinely present constraint.
    maintain = claim("C1", MAINTAIN_RECOVERED)
    present = claim("C2", "Seed-vault germination testing shortages "
                          "will persist until 2031.")
    assert present.kind == "constraint"
    assert ("C1", "C2") in paired_ids([maintain, present])
    assert verify(maintain, present)["label"] == "conditional"


# --- defect 4: opposite-polarity different subjects ------------------------
def test_keep_running_full_strength_does_not_link_different_subjects():
    pos = claim("C1", "The regional command will keep glacier sensor "
                      "telemetry running at full strength through 2032.")
    neg = claim("C2", "The regional command will not keep kelp-farm "
                      "mooring checks running beyond this year and "
                      "plans to wind it down.")
    assert pos.kind == neg.kind == "commitment"
    assert pos.polarity != neg.polarity
    overlap = subject_overlap(pos.quote, neg.quote)
    assert not overlap["link"] and not overlap["stems"]
    assert not opposite_polarity_link(pos.quote, neg.quote)
    assert ("C1", "C2") not in paired_ids([pos, neg])
    assert verify(pos, neg)["label"] == "unsupported"
    assert verify(neg, pos)["label"] == "unsupported"


def test_subject_terms_exclude_generic_verbs_actors_and_this():
    stems, _ = subject_terms(
        "The regional command will not keep this maintenance running at "
        "full strength and will maintain it at the agreed level.")
    for generic in ("command", "running", "keep", "full", "strength",
                    "maintain", "level", "standard", "thi", "this",
                    "agreed"):
        assert generic not in stems


def test_same_subject_keep_running_pair_still_conditional():
    pos = claim("C1", "The regional command will keep glacier sensor "
                      "telemetry running at full strength through 2032.")
    neg = claim("C2", "The regional command will not keep glacier sensor "
                      "telemetry running beyond this year and plans to "
                      "wind it down.")
    assert opposite_polarity_link(pos.quote, neg.quote)
    assert ("C1", "C2") in paired_ids([pos, neg])
    result = verify(pos, neg)
    assert result["label"] == "conditional"
    assert "commitment_vs_commitment" in result["types"]


def test_single_noun_subject_with_same_verb_still_links():
    pos = claim("C1", "We will keep the observatory running through "
                      "2032.")
    neg = claim("C2", "We will not keep the observatory running beyond "
                      "this year.")
    assert opposite_polarity_link(pos.quote, neg.quote)
    assert ("C1", "C2") in paired_ids([pos, neg])
    assert verify(pos, neg)["label"] == "conditional"


# --- defect 5: slogan pair (shared beneficiary, different verbs) -----------
def test_slogan_pair_shared_beneficiary_different_verbs_unsupported():
    pos = claim("C1", "Rather, we will unabashedly prioritize "
                      "islanders' concrete interests with an approach "
                      "of flexible realism.")
    neg = claim("C2", "No longer will we squander islanders' resources "
                      "in foolish and grandiose adventures overseas.")
    assert pos.kind == neg.kind == "commitment"
    assert pos.polarity != neg.polarity
    # The shared beneficiary noun alone, with different negated and
    # asserted verbs and no subject phrase, is not opposition.
    assert not opposite_polarity_link(pos.quote, neg.quote)
    assert ("C1", "C2") not in paired_ids([pos, neg])
    assert verify(pos, neg)["label"] == "unsupported"


# --- demo / NDS honesty ------------------------------------------------------
def test_demo_synthetic_top_still_demonstrated():
    base = os.path.join(os.path.dirname(__file__), "..", "demo")
    r = analyse([os.path.join(base, "industrial_strategy.txt"),
                 os.path.join(base, "implementation_reality.txt")])
    assert r["candidate_pairs"]
    assert r["candidate_pairs"][0]["label"] == "demonstrated"


def test_nds_slogan_pair_no_longer_a_candidate():
    base = os.path.join(os.path.dirname(__file__), "..")
    r = analyse([os.path.join(base, "data", "nds_canonical_text.txt")])
    # Count is reported to the parent, not asserted as a rate: NDS
    # candidates are unadjudicated proposals. The v2 slogan FP pair
    # (prioritize/squander ... abroad) must not reappear.
    for f in r["candidate_pairs"]:
        quotes = " ".join(e["quote"] for e in f["evidence"]).lower()
        assert not ("squander" in quotes and "abroad" in quotes)
        if f["label"] == "conditional":
            # named link: subject/topic/scope/dependency (eval_realdoc)
            assert (f["shared_topics"] or f["subject_link"]
                    or f["scope_tension"] or f.get("dependency_tension"))
