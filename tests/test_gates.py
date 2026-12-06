"""
Regression tests for HorizonSeed's scoring/gating logic.

WHY THIS FILE EXISTS: every bug found across the last dozen-plus debug
rounds (the orphan_artifact cap self-exempting via the model's own
narrative, the cap being re-inflated by judge weighting after the fact,
the same-dimension ratio heuristic killing genuine skills-gap findings,
the year-range gap in _pair_up, the reconciliation-check gap for
LLM-generated cards) was catchable with a THREE-SENTENCE synthetic
example — none of them required reading a real policy document or having
domain expertise. This file is the place those checks live going forward,
so a fix gets verified by execution, not by re-reading a diff.

HOW TO RUN:
    pip install pytest --break-system-packages
    pytest test_gates.py -v

WHAT THIS DOES NOT COVER: whether a real policy document's contradictions
are "genuinely interesting" to a reader — that's a judgment call, and
these tests don't try to make it. They only check that each deterministic
gate does what its own docstring/comment says it does.
"""
import sys
import pytest
from contradiction_logic import (
    InsightCard,
    apply_signal_type_confidence_cap,
    _numeric_claims_grounded,
    _pair_up,
)
from gates import should_filter_agent_attribution, _has_dual_contradiction_grounding


def make_card(**overrides):
    defaults = dict(
        title="Test Card",
        description="",
        real_world_anchor="",
        why_dangerous="",
        signal_type="value_tension",
        _confidence_score=50.0,
    )
    defaults.update(overrides)
    card = InsightCard(**defaults)
    return card


# ---------------------------------------------------------------------------
# apply_signal_type_confidence_cap
# ---------------------------------------------------------------------------

class TestOrphanArtifactCap:
    def test_caps_a_plain_funding_gap(self):
        """A vanilla orphan_artifact card with no insufficiency language
        anywhere should be capped at LOW (<50)."""
        card = make_card(
            signal_type="orphan_artifact",
            description="A £10m fund is allocated against a 500,000 unit target.",
            _confidence_score=75.0,
            _evidence_excerpt="The scheme will provide £10 million to support 500,000 units by 2030.",
        )
        apply_signal_type_confidence_cap([card])
        assert card._confidence_score < 50, (
            "orphan_artifact card was not capped — check apply_signal_type_confidence_cap"
        )

    def test_NOT_exempted_by_models_own_description(self):
        """REGRESSION GUARD for the bug found 2026-09: the exemption is only
        supposed to fire when the DOCUMENT itself calls out insufficiency.
        The model's own `description` field will trivially contain words
        like 'insufficient' for any orphan_artifact card (that's what the
        card IS), so checking `description` for those words defeats the
        cap for nearly every card of this type. Only `_evidence_excerpt`
        (the actual document text) may exempt a card from the cap."""
        card = make_card(
            signal_type="orphan_artifact",
            description="Insufficient funding of £10m is allocated against a 500,000 unit target.",
            why_dangerous="This creates delivery risk due to inadequate capital.",
            _confidence_score=75.0,
            _evidence_excerpt="The scheme will provide £10 million to support 500,000 units by 2030.",
        )
        apply_signal_type_confidence_cap([card])
        assert card._confidence_score < 50, (
            "REGRESSION: the model's own description/why_dangerous text is "
            "exempting this card from the cap. Only _evidence_excerpt (the "
            "document's own words) should ever exempt a card."
        )

    def test_exempted_when_document_itself_says_insufficient(self):
        """The one case that SHOULD escape the cap: the document's own text
        (not the model's) explicitly calls the funding insufficient."""
        card = make_card(
            signal_type="orphan_artifact",
            description="A £10m fund is allocated against a 500,000 unit target.",
            _confidence_score=75.0,
            _evidence_excerpt="Analysts have noted this funding is insufficient to meet the 500,000 unit target.",
        )
        apply_signal_type_confidence_cap([card])
        assert card._confidence_score >= 50, (
            "Card was capped even though the DOCUMENT itself states insufficiency — "
            "the exemption should have applied here."
        )

    def test_does_not_touch_value_tension_cards(self):
        """The cap must only ever apply to orphan_artifact — a genuine
        logical conflict (value_tension) must never be capped by this gate."""
        card = make_card(signal_type="value_tension", _confidence_score=85.0)
        apply_signal_type_confidence_cap([card])
        assert card._confidence_score == 85.0


# ---------------------------------------------------------------------------
# _numeric_claims_grounded — both sides of a numeric conflict must verify
# ---------------------------------------------------------------------------

class TestNumericClaimsGrounded:
    def test_requires_both_sides_not_just_one(self):
        claim_text = "The target is £150 million but funding is only £6 billion."
        evidence_one_sided = "The target is £150 million for the scheme."
        assert _numeric_claims_grounded(claim_text, evidence_one_sided) is False, (
            "Only ONE of the two claimed figures is in the evidence — this "
            "should fail the two-sided grounding check."
        )

    def test_passes_when_both_sides_present(self):
        claim_text = "The target is £150 million but funding is only £6 billion."
        evidence_both = "The target is £150 million. Funding is capped at £6 billion."
        assert _numeric_claims_grounded(claim_text, evidence_both) is True


# ---------------------------------------------------------------------------
# _pair_up — same-dimension ratio heuristic and year-range detection
# ---------------------------------------------------------------------------

class TestPairUp:
    def test_ratio_heuristic_does_not_kill_capacity_gaps(self):
        """REGRESSION GUARD for the bug that silently deleted the
        skills-gap and (likely) hydrogen-target cards for several rounds:
        a large ratio gap between a workforce/capacity COUNT and a
        deployment target is the entire substance of a genuine finding,
        not a benign total/subset breakdown. The <20% ratio short-circuit
        must only ever apply to the `currency` dimension."""
        doc_text = "There are currently 3,000 trained installers, but the plan requires 600,000 installations per year by 2030."
        hits = [
            {"entity": "installer capacity", "dimension": "count", "value": 3000,
             "raw": "3,000", "year": None, "start": 25, "end": 30, "entity_confidence": 0.9},
            {"entity": "installer capacity", "dimension": "count", "value": 600000,
             "raw": "600,000", "year": None, "start": 60, "end": 67, "entity_confidence": 0.9},
        ]
        pairs = _pair_up(hits, doc_text=doc_text)
        assert len(pairs) >= 1, (
            "REGRESSION: a genuine count-dimension capacity gap (3,000 vs "
            "600,000, ratio 0.5%) was dropped by the ratio heuristic. That "
            "heuristic must be scoped to dimension == 'currency' only."
        )

    def test_ratio_heuristic_still_catches_currency_breakdowns(self):
        """The heuristic should still do its original job for currency:
        a small per-project award vs. a large total fund is usually benign."""
        doc_text = "The £80 million Green Recovery Challenge Fund will provide grants of up to £1.58 million per project."
        hits = [
            {"entity": "Green Recovery Challenge Fund", "dimension": "currency", "value": 80_000_000,
             "raw": "£80 million", "year": None, "start": 4, "end": 16},
            {"entity": "Green Recovery Challenge Fund", "dimension": "currency", "value": 1_580_000,
             "raw": "£1.58 million", "year": None, "start": 60, "end": 74},
        ]
        pairs = _pair_up(hits, doc_text=doc_text)
        assert len(pairs) == 0, (
            "A £80m total vs £1.58m per-project award should still be "
            "filtered as a benign breakdown, not surfaced as a conflict."
        )

    def test_year_range_phrase_rejects_time_series_pair(self):
        """REGRESSION GUARD: two figures from a decade-long series
        ('Between 2011 and 2021, ... £4.1bn ... £3.3bn ...') must not be
        treated as simultaneous conflicting claims, even when NEITHER
        figure has a year attached locally (extract_number_claims only
        looks ±40 chars, and the year phrase here sits further away)."""
        doc_text = (
            "Between 2011 and 2021, UK private finance mobilised for climate "
            "totalled £4.1 billion in the first half and £3.3 billion in the second half."
        )
        hits = [
            {"entity": "private finance", "dimension": "currency", "value": 4_100_000_000,
             "raw": "£4.1 billion", "year": None, "start": 73, "end": 86},
            {"entity": "private finance", "dimension": "currency", "value": 3_300_000_000,
             "raw": "£3.3 billion", "year": None, "start": 105, "end": 118},
        ]
        pairs = _pair_up(hits, doc_text=doc_text)
        assert len(pairs) == 0, (
            "REGRESSION: a time-series pair with an explicit 'between X and "
            "Y' year range between the two figures was not rejected."
        )


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))


class TestAgentAttributionFilter:
    def test_internal_finding_with_source_attribution_is_preserved(self):
        card = make_card(
            title="Strategy dependency",
            description="According to the strategy, allies must assume primary responsibility.",
            finding_class="contradiction",
            _contradiction_type="internal",
        )
        assert should_filter_agent_attribution(card) is False

    def test_external_critique_with_attribution_is_filtered(self):
        card = make_card(
            title="External assessment",
            description="According to independent research, the policy is underfunded.",
            finding_class="external_critique",
        )
        assert should_filter_agent_attribution(card) is True

    def test_external_critique_without_attribution_is_not_filtered(self):
        card = make_card(
            title="External assessment",
            description="The policy lacks a funded implementation mechanism.",
            finding_class="external_critique",
        )
        assert should_filter_agent_attribution(card) is False


class TestDualQuoteGrounding:
    def test_accepts_two_distinct_verbatim_source_quotes(self):
        source = (
            "We will insist that allies and partners do their part and lend them a "
            "helping hand when they do step up. Nor will we make up for allied "
            "security shortfalls from their leaders' own irresponsible choices."
        )
        card = make_card(
            title="Burden-sharing versus no subsidization",
            description="The two commitments may create an implementation tension.",
            source_quote_a="We will insist that allies and partners do their part and lend them a helping hand when they do step up.",
            source_quote_b="Nor will we make up for allied security shortfalls from their leaders' own irresponsible choices.",
        )
        assert _has_dual_contradiction_grounding(card, source) is True

    def test_rejects_when_either_quote_is_not_in_source(self):
        source = "The policy requires allies to do their part."
        card = make_card(
            source_quote_a="The policy requires allies to do their part.",
            source_quote_b="The United States guarantees unlimited support to every ally.",
        )
        assert _has_dual_contradiction_grounding(card, source) is False

    def test_rejects_duplicate_quote_as_two_sided_evidence(self):
        quote = "The policy requires allies to do their part in collective defence."
        card = make_card(source_quote_a=quote, source_quote_b=quote)
        assert _has_dual_contradiction_grounding(card, quote) is False

class TestNumericToleranceMeasurementBasis:
    def test_does_not_compare_unrelated_percentages(self):
        from contradiction_logic import deterministic_finding_gate
        card = make_card(
            title="5.0% of GDP defence spending versus 5.1% inflation rate",
            description="These figures describe different policy measures.",
            _evidence_excerpt="Defence spending is 5.0% of GDP. Inflation is 5.1%."
        )
        decision, reason = deterministic_finding_gate(card, card._evidence_excerpt)
        assert not (decision == "reject" and "4%" in reason)

    def test_still_applies_tolerance_to_same_measure(self):
        from contradiction_logic import deterministic_finding_gate
        card = make_card(
            title="Defence spending is 5.0% of GDP versus 5.1% of GDP",
            description="The same defence spending measure is reported twice.",
            _evidence_excerpt="Defence spending is 5.0% of GDP. Defence spending is 5.1% of GDP."
        )
        decision, reason = deterministic_finding_gate(card, card._evidence_excerpt)
        assert decision == "reject"
        assert "4%" in reason


class TestPercentageComponentReconciliation:
    def _card(self, title, evidence):
        return make_card(
            title=title,
            description="These figures are described as related percentages.",
            why_dangerous="The two commitments may appear inconsistent.",
            _evidence_excerpt=evidence,
        )

    def test_core_component_inside_total_is_not_a_contradiction(self):
        from contradiction_logic import deterministic_finding_gate
        evidence = (
            "The commitment is 5% of GDP in total, including 3.5% for core defence."
        )
        card = self._card("5% total versus 3.5% core defence", evidence)
        decision, reason = deterministic_finding_gate(card, evidence)
        assert decision == "reject"
        assert "subset" in reason

    def test_hard_capabilities_are_subset_of_total(self):
        from contradiction_logic import deterministic_finding_gate
        evidence = (
            "The 5% total comprises 3.5% for hard military capabilities "
            "and 1.5% for wider security-related spending."
        )
        card = self._card("5% total versus 3.5% hard capabilities", evidence)
        decision, reason = deterministic_finding_gate(card, evidence)
        assert decision == "reject"
        assert "subset" in reason

    def test_unrelated_percentage_measures_are_not_reconciled_as_subset(self):
        from contradiction_logic import deterministic_finding_gate
        evidence = (
            "Core defence spending is 3.5% of GDP. Total inflation is 5%."
        )
        card = self._card("3.5% core defence versus 5% inflation", evidence)
        decision, reason = deterministic_finding_gate(card, evidence)
        assert not (decision == "reject" and "subset" in reason)


class TestStrictDualQuoteGrounding:
    def test_one_verbatim_quote_and_one_numeric_paraphrase_is_not_dual_grounding(self):
        source = (
            "The total commitment is 5% of GDP. Core military capabilities "
            "will receive 3.5% of GDP within that total."
        )
        card = make_card(
            title="5% total versus 3.5% core military capabilities",
            description="The figures are inconsistent.",
            source_quote_a="The total commitment is 5% of GDP.",
            source_quote_b="Military capabilities receive three point five percent.",
        )
        assert _has_dual_contradiction_grounding(card, source) is False


class TestPdfAwareDualQuoteGrounding:
    def test_accepts_quote_across_pdf_line_wrap_and_terminal_punctuation_change(self):
        source = (
            "To that end, as the NSS directs, we will build, posture, and sustain "
            "a strong denial defense along the FIC. At the same time, in the process "
            "of erecting a strong denial defense along the FIC, DoW will ensure that "
            "the Joint Force always has the ability to conduct devastating strikes "
            "and operations against targets anywhere in the world, including directly "
            "from the U.S. Homeland, as America’s servicemembers demonstrated."
        )
        source = source.replace("the Joint Force always", "the Joint Force\\n always")
        card = make_card(
            source_quote_a="as the NSS directs, we will build, posture, and sustain a strong denial defense along the FIC.",
            source_quote_b=(
                "in the process of erecting a strong denial defense along the FIC, "
                "DoW will ensure that the Joint Force always has the ability to conduct "
                "devastating strikes and operations against targets anywhere in the world, "
                "including directly from the U.S. Homeland."
            ),
        )
        assert _has_dual_contradiction_grounding(card, source) is True

    def test_accepts_known_nds_ocr_duplicate_without_fuzzy_matching(self):
        source = (
            "But if our partners cannot or will\\n"
            "do not do their part, then we will be prepared to act decisively on our own."
        )
        card = make_card(
            source_quote_a=(
                "But if our partners cannot or will do not do their part, "
                "then we will be prepared to act decisively on our own."
            ),
            source_quote_b=(
                "We will therefore help to develop partners’ ability to degrade "
                "narco-terrorist organizations across the Americas and support them as they do."
            ),
        )
        source += " " + card.source_quote_b
        assert _has_dual_contradiction_grounding(card, source) is True

    def test_still_rejects_internal_paraphrase(self):
        source = (
            "The Department will prioritize efforts to develop the missile defense system. "
            "The United States should never be left vulnerable to nuclear blackmail."
        )
        card = make_card(
            source_quote_a="The Department will prioritize efforts to develop missile defenses.",
            source_quote_b="The United States should never be left vulnerable to nuclear blackmail.",
        )
        assert _has_dual_contradiction_grounding(card, source) is False
