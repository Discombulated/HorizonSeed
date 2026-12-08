"""Regression tests for mechanism-verification diagnostics and qualitative cards."""
from contradiction_logic import InsightCard, compute_verification_confidence


def _qualitative_card():
    return InsightCard(
        title="Peace Through Strength vs. Decisive Operations Anywhere",
        description=(
            "The strategy seeks lasting peace through strength while preserving "
            "the option to launch decisive operations anywhere."
        ),
        real_world_anchor="",
        why_dangerous="These statements may be in tension, but the quoted language alone does not establish incompatibility.",
        source_quote_a="This is how we will set conditions for lasting peace through strength around the world.",
        source_quote_b=(
            "this Strategy will enable the Joint Force to provide the President "
            "with the operational flexibility and agility required for other "
            "objectives, especially the ability to launch decisive operations "
            "against targets anywhere"
        ),
    )


def test_qualitative_quote_pair_does_not_masquerade_as_numeric_verification():
    card = _qualitative_card()
    source = (
        "This is how we will set conditions for lasting peace through strength "
        "around the world. The Strategy will enable the Joint Force to provide "
        "the President with operational flexibility and agility required for "
        "other objectives, especially the ability to launch decisive operations "
        "against targets anywhere."
    )

    confidence, strength, evidence = compute_verification_confidence(
        card, elements={}, full_document=source
    )

    assert confidence == 0.0
    assert strength == "unverified"
    diagnostics = evidence["diagnostics"]
    assert diagnostics["claim_numeric_count"] == 0
    assert diagnostics["dedicated_quote_fields_present"] is True
    assert diagnostics["semantic"]["reason"] == "fewer_than_two_numeric_claims"
    assert diagnostics["strict_numeric"]["reason"] == "fewer_than_two_numeric_claims"
    assert diagnostics["target_funding"]["reason"] == "target_funding_pattern_not_found"


def test_verification_diagnostics_distinguish_missing_source_from_missing_numeric_pair():
    card = _qualitative_card()

    confidence, strength, evidence = compute_verification_confidence(
        card, elements={}, full_document=""
    )

    diagnostics = evidence["diagnostics"]
    assert confidence == 0.0
    assert strength == "unverified"
    assert diagnostics["dedicated_quote_fields_present"] is True
    assert diagnostics["semantic"]["reason"] == "fewer_than_two_numeric_claims"
    assert diagnostics["strict_numeric"]["reason"] == "not_run_no_source"
    assert diagnostics["target_funding"]["reason"] == "target_funding_pattern_not_found"
