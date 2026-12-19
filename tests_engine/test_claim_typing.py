"""Detailed claim typing (swarm team A redesign).

All examples are synthetic and invented for this file. Nothing here is
drawn from, or tuned on, any held-out/review document set. The point
pinned by these tests is speech-act separation: observations are not
commitments, explanations are not constraints, forecasts are not
pledges, and extraction junk fails closed as ``unknown``.
"""
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from horizonseed_engine.claims import (CLAIM_KINDS, NON_PAIRABLE_KINDS,
                                       Claim, classify, structure,
                                       type_claim)
from horizonseed_engine.extraction import extract_offline
from horizonseed_engine.pairing import pair_candidates


def kind(quote):
    return type_claim(quote).kind


# --- the eight kinds -------------------------------------------------------

def test_each_kind_is_reachable():
    assert kind("We will deliver the harbour ferry terminal by 2030.") \
        == "commitment"
    assert kind("The agency aims to cut waiting times to four weeks "
                "by 2028.") == "target"
    assert kind("Ferry capacity is capped at 30 sailings per week.") \
        == "constraint"
    assert kind("Ridership rose by 12 percent last year.") == "observation"
    assert kind("Costs increased due to higher energy prices.") \
        == "explanation"
    assert kind("We will introduce a tax credit for insulation.") \
        == "instrument"
    assert kind("Analysts expect demand to rise next year.") == "assumption"
    assert kind("Table 4.2 Capacity by region 2024 2025 2026") == "unknown"
    assert set(CLAIM_KINDS) == {
        "commitment", "target", "constraint", "observation",
        "explanation", "instrument", "assumption", "unknown"}


# --- observation is not commitment/target/instrument -----------------------

def test_past_outcomes_are_observations_not_targets_or_commitments():
    # "reached" is a target cue; a past attainment is an observation.
    assert kind("Sales reached 100 units in 2024.") == "observation"
    assert kind("The reservoir level stood at 40 percent in March 2024.") \
        == "observation"
    assert kind("Water quality improved after the filters were replaced.") \
        == "observation"
    assert kind("Capacity was limited to 30 units per year in 2024.") \
        == "observation"
    assert kind("The plant was built in 2020.") == "observation"
    assert kind("The committee published its annual report on Tuesday.") \
        == "observation"


def test_present_stative_measurements_are_observations():
    assert kind("Exports account for a third of output.") == "observation"
    assert kind("The plant employs 400 people.") == "observation"
    assert kind("The target group comprises 40 percent of households.") \
        == "observation"
    assert kind("Glacier sensor telemetry now runs at 40 transmissions "
                "per month across the valley network.") == "observation"


def test_scheduled_and_disposition_statements_are_observations():
    assert kind("The bridge will be closed on Sunday for inspection.") \
        == "observation"
    assert kind("Revenue will be reported in the annual accounts.") \
        == "observation"
    assert kind("The partner also has the will to do so.") == "observation"


def test_target_nouns_and_objectives_still_type_as_targets():
    assert kind("Self-reliance in seed-vault testing is the objective "
                "for 2031.") == "target"
    assert kind("Our ambition is a domestic tidal turbine industry "
                "by 2032.") == "target"
    assert kind("The target is production capacity of 100 units per "
                "year by 2028.") == "target"


# --- explanation is not constraint ------------------------------------------

def test_causal_account_of_past_outcome_is_explanation():
    assert kind("The delay occurred because the supplier changed its "
                "tooling.") == "explanation"
    assert kind("This reflects weak demand in rural areas.") == "explanation"
    assert kind("The increase is explained by a shortage of drivers.") \
        == "explanation"
    # Limitation vocabulary inside the because-clause does not turn an
    # account of a past rise into a present constraint.
    assert kind("Waiting times rose because capacity is limited to "
                "30 units per year.") == "explanation"


def test_present_limitation_with_cause_stays_constraint():
    # Present-tense ongoing state caused by a present limitation: the
    # limitation is the live claim, not a historical explanation.
    assert kind("Waiting lists for mountain-rescue cover grow because "
                "capacity is capped.") == "constraint"
    assert kind("Existing arrangements limit desalination output to "
                "50 MW.") == "constraint"


def test_purpose_clause_pledge_is_not_explanation():
    assert kind("Because demand is rising, we will invest in new "
                "depots.") == "instrument"


# --- forecast is not commitment/instrument ----------------------------------

def test_forecasts_are_assumptions():
    assert kind("Adversaries will expand their missile forces over the "
                "decade.") == "assumption"
    assert kind("Households will benefit from lower bills.") == "assumption"
    assert kind("Costs are expected to rise over the decade.") \
        == "assumption"
    # A forecast governing a mechanism is an assumption about it, not
    # the instrument itself.
    assert kind("The agency expects to invest in new depots.") \
        == "assumption"
    assert kind("Analysts forecast that demand will rise sharply.") \
        == "assumption"


def test_speaker_and_institution_pledges_stay_commitments():
    assert kind("We will stand by our allies.") == "commitment"
    assert kind("We shall not maintain domestic semiconductor "
                "production.") == "commitment"
    assert kind("The harbour board shall uphold the published standard "
                "for lighthouse servicing.") == "commitment"
    assert kind("The programme will deliver new coastal defences "
                "by 2030.") == "commitment"


def test_mechanisms_are_instruments():
    assert kind("A new levy will fund the repairs.") == "instrument"
    assert kind("The scheme provides grants to small workshops.") \
        == "instrument"
    assert kind("The programme is designed to reduce waste.") \
        == "instrument"
    assert kind("Funding will be provided through a competitive grant "
                "scheme.") == "instrument"
    assert kind("The government will invest 2 billion in rail.") \
        == "instrument"


# --- fail-closed unknown ------------------------------------------------------

def test_extraction_junk_is_unknown():
    for junk in [
            "Chapter 3 Implementation",
            "Table 4.2 Capacity by region 2024 2025 2026",
            "2024 1,240 1,310 1,402",
            "and the following measures will apply",
            "See annex B for details.",
            "partners to take primary responsibility for their own "
            "defence with limited support.",
    ]:
        assert kind(junk) == "unknown", junk


def test_unattributed_and_generic_party_statements_fail_closed():
    # Reported speech: the embedded act is not the speaker's.
    assert kind("The minister said the policy will help families.") \
        == "unknown"
    # Obligation on generic regulated parties is a rule, not the
    # speaker's commitment.
    assert kind("Applicants must provide two references.") == "unknown"
    assert kind("Operators must submit returns every quarter.") == "unknown"
    assert kind("Most households must travel more than five kilometres "
                "to reach a clinic.") == "unknown"
    # ...but a numeric cap inside such a rule is a constraint.
    assert kind("Operators must not exceed 50 units per year.") \
        == "constraint"
    # Impersonal principle with no actor.
    assert kind("It must practically correlate ends, ways, and means.") \
        == "unknown"


# --- actor / scope / time -----------------------------------------------------

def test_actor_scope_time_extracted_only_where_stated():
    t = type_claim("We will introduce a tax credit for insulation "
                   "in rural areas by 2028.")
    assert t.actor == "We"
    assert "in rural areas" in t.scope
    assert t.time_scope["deadline_year"] == 2028
    assert t.time_scope["years"] == [2028]
    assert t.time_scope["tense"] == "future"

    t = type_claim("The agency aims to cut waiting times by 2028.")
    assert t.actor == "The agency"

    t = type_claim("Analysts expect demand to rise next year.")
    assert t.actor == "Analysts"
    assert "next year" in t.time_scope["phrases"]

    t = type_claim("Capacity is capped at 30 units per year until 2031.")
    assert t.actor is None          # absence stays absence
    assert t.scope == []
    assert t.time_scope["until_year"] == 2031
    assert t.time_scope["deadline_year"] is None

    t = type_claim("Ridership rose by 12 percent last year.")
    assert t.time_scope["tense"] == "past"
    assert "last year" in t.time_scope["phrases"]


def test_basis_recorded_and_no_invented_confidence():
    t = type_claim("Waiting times rose because capacity is limited.")
    assert t.kind == "explanation"
    assert t.basis == "causal_explanation_of_outcome"
    assert t.cues == ["because"]
    assert not hasattr(t, "confidence")
    assert "confidence" not in t.to_dict()


def test_legacy_classify_maps_non_pairable_to_context():
    assert classify("Ridership rose by 12 percent last year.") == "context"
    assert classify("Costs increased due to higher prices.") == "context"
    assert classify("Chapter 3 Implementation") == "context"
    assert classify("We will stand by our allies.") == "commitment"
    assert set(NON_PAIRABLE_KINDS) == {
        "observation", "explanation", "unknown"}


def test_structure_carries_detailed_kind_and_attributes():
    quote = "We will introduce a tax credit in rural areas by 2028."
    doc = SimpleNamespace(doc_id="doc", page_of=lambda start: None)
    validation = SimpleNamespace(quote=quote, start=0, end=len(quote))
    claim = structure("C0001", doc, {"id": 0}, validation)
    assert claim.kind == "instrument"
    assert claim.actor == "We"
    assert claim.scope == ["in rural areas"]
    assert claim.time_scope["deadline_year"] == 2028
    assert claim.typing_basis
    as_dict = claim.to_dict()
    assert as_dict["kind"] == "instrument"
    assert as_dict["actor"] == "We"


# --- extraction selection -----------------------------------------------------

def test_extraction_rejects_junk_and_ranks_speech_acts_first():
    text = ("Chapter 3 Implementation. Table 4.2 shows capacity by "
            "region. Ridership rose by 12 percent last year because "
            "fares were cut. The agency aims to cut waiting times to "
            "four weeks by 2028. 2024 1,240 1,310 1,402. See annex B "
            "for details. Capacity is capped at 30 units per year.")
    quotes = extract_offline(text)
    assert any("aims to cut waiting times" in q for q in quotes)
    assert any("capped at 30 units" in q for q in quotes)
    assert not any("Table 4.2" in q or "annex B" in q for q in quotes)
    # Under a one-quote cap the constraint wins the slot; the past
    # outcome (observation/explanation) never crowds it out.
    one = extract_offline(text, max_quotes=1)
    assert len(one) == 1 and "capped" in one[0]


def test_extraction_selects_assumptions_at_low_rank():
    quotes = extract_offline(
        "Analysts expect demand to rise next year. "
        "Capacity is capped at 30 units per year.", max_quotes=1)
    assert len(quotes) == 1 and "capped" in quotes[0]
    both = extract_offline(
        "Analysts expect demand to rise next year. "
        "Capacity is capped at 30 units per year.")
    assert len(both) == 2


# --- pairing interface: non-pairable kinds fail closed ------------------------

def _claim(cid, quote, claim_kind, polarity="positive"):
    return Claim(cid, "doc", 0, quote, 0, len(quote), None, claim_kind,
                 ["energy"], [], [], polarity)


def test_observation_explanation_unknown_never_pair():
    target = _claim("C1", "The target is desalination membrane output "
                          "of 100 units per year by 2028.", "target")
    for non_pairable in NON_PAIRABLE_KINDS:
        other = _claim(
            "C2", "Desalination membrane output rose because capacity "
                  "is limited to 30 units per year.", non_pairable,
            polarity="negative")
        assert pair_candidates([target, other]) == [], non_pairable
