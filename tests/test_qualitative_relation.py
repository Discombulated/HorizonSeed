import pytest

from qualitative_relation import (
    build_qualitative_relation_prompt,
    validate_qualitative_relation_result,
)


QUOTE_A = "The government will not provide backfill for allied security shortfalls."
QUOTE_B = "The government will provide backfill for allied security shortfalls."


def _valid_result(**overrides):
    result = {
        "claim_a": "The government will not provide backfill for allied security shortfalls.",
        "claim_b": "The government will provide backfill for allied security shortfalls.",
        "quote_a_entails_claim_a": True,
        "quote_b_entails_claim_b": True,
        "support_span_a": QUOTE_A,
        "support_span_b": QUOTE_B,
        "same_actor": True,
        "same_subject": True,
        "same_scope": True,
        "same_time": True,
        "same_level": True,
        "same_modality": True,
        "relation": "contradiction",
        "incompatibility": "The same government both commits and refuses to provide the same backfill.",
    }
    result.update(overrides)
    return result


def test_accepts_only_source_supported_aligned_qualitative_contradiction():
    accepted, diagnostics = validate_qualitative_relation_result(
        _valid_result(), QUOTE_A, QUOTE_B
    )
    assert accepted is True
    assert diagnostics["reason"] == "qualitative_contradiction_verified"


@pytest.mark.parametrize("relation", [
    "compatible", "scope_difference", "temporal_change",
    "priority_tradeoff", "insufficient_evidence",
])
def test_hard_negative_relations_never_pass(relation):
    accepted, diagnostics = validate_qualitative_relation_result(
        _valid_result(relation=relation, incompatibility=""), QUOTE_A, QUOTE_B
    )
    assert accepted is False
    assert diagnostics["reason"] == "relation_" + relation


def test_quote_presence_does_not_prove_claim_entailment_iran_proxy_mismatch():
    quote_a = "The Iranian nuclear programme was obliterated."
    quote_b = "Iranian proxies may rebuild devastated infrastructure and capabilities."
    result = _valid_result(
        claim_a="Iran's nuclear programme was obliterated.",
        claim_b="Iran's nuclear programme is being rebuilt.",
        support_span_a=quote_a,
        support_span_b="",
        quote_a_entails_claim_a=True,
        quote_b_entails_claim_b=False,
    )
    accepted, diagnostics = validate_qualitative_relation_result(
        result, quote_a, quote_b
    )
    assert accepted is False
    assert diagnostics["reason"] == "quote_to_claim_entailment_failed"


def test_rejects_non_verbatim_support_spans():
    accepted, diagnostics = validate_qualitative_relation_result(
        _valid_result(support_span_a="The government refuses backfill."),
        QUOTE_A, QUOTE_B,
    )
    assert accepted is False
    assert diagnostics["reason"] == "quote_to_claim_entailment_failed"


def test_rejects_contradiction_when_comparison_dimensions_differ():
    accepted, diagnostics = validate_qualitative_relation_result(
        _valid_result(same_time=False), QUOTE_A, QUOTE_B
    )
    assert accepted is False
    assert diagnostics["reason"] == "comparison_dimensions_not_aligned"


def test_rejects_missing_incompatibility_condition():
    accepted, diagnostics = validate_qualitative_relation_result(
        _valid_result(incompatibility="too short"), QUOTE_A, QUOTE_B
    )
    assert accepted is False
    assert diagnostics["reason"] == "missing_incompatibility_condition"


def test_prompt_explicitly_warns_against_proxy_to_nuclear_programme_inference():
    class Card:
        title = "Nuclear programme contradiction"
        description = "A claim about the nuclear programme and one about proxies."
        why_dangerous = "Potential inconsistency."
    prompt = build_qualitative_relation_prompt(Card(), QUOTE_A, QUOTE_B)
    assert "proxies" in prompt
    assert "Do not invent facts" in prompt


# These are adjudication-class regression fixtures from the seven-candidate NDS
# audit. The strings below are synthetic placeholders, not quotations from the
# NDS; they test that the verifier's returned relation cannot bypass the gate.
@pytest.mark.parametrize("candidate,relation,entails_b", [
    ("Homeland defence vs hemisphere intervention", "compatible", True),
    ("Deterrence vs denial defence", "compatible", True),
    ("Peace through strength vs decisive operations", "compatible", True),
    ("Iran nuclear programme vs proxy rebuilding", "insufficient_evidence", False),
    ("Europe latent capacity vs NATO leadership", "insufficient_evidence", False),
    ("No regime change vs nuclear programme operation", "compatible", True),
    ("Peace through strength vs de-escalation", "compatible", True),
])
def test_audited_nds_hard_negative_classes_do_not_pass(candidate, relation, entails_b):
    quote_a = "Synthetic source passage A supports its narrow proposition."
    quote_b = "Synthetic source passage B supports its narrow proposition."
    result = _valid_result(
        claim_a=candidate + ": proposition A",
        claim_b=candidate + ": proposition B",
        quote_a_entails_claim_a=True,
        quote_b_entails_claim_b=entails_b,
        support_span_a=quote_a,
        support_span_b=quote_b if entails_b else "",
        relation=relation,
        incompatibility="",
    )
    accepted, _ = validate_qualitative_relation_result(result, quote_a, quote_b)
    assert accepted is False


def test_source_quote_matching_normalizes_pdf_typography_and_whitespace():
    from qualitative_relation import find_normalized_source_span

    source = "The Department will therefore prioritize\u00a0doing just that, including by defending America’s interests.\n"
    quote = "The Department will therefore prioritize doing just that, including by defending America's interests."
    span = find_normalized_source_span(quote, source)
    assert span == (0, len(source.rstrip("\n")))


def test_source_quote_matching_preserves_offsets_and_requires_full_contiguous_match():
    from qualitative_relation import find_normalized_source_span

    source = "prefix. “We will act—decisively.” suffix."
    quote = '"We will act-decisively."'
    span = find_normalized_source_span(quote, source)
    assert span is not None
    assert source[span[0]:span[1]] == "“We will act—decisively.”"
    assert find_normalized_source_span("We will act tomorrow", source) is None
