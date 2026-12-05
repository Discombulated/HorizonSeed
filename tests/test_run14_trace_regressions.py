"""Regression fixtures derived from the 2026 NDS live trace (run #14).

The fixture strings isolate observed extraction/proposer failure modes. They
are not additional claims about the NDS and do not relax contradiction gates.
"""
from candidate_proposals import CandidateProposal
from candidate_proposals.numeric import numeric_propose
from candidate_merge import _proposal_shape_rejection
from qualitative_relation import find_normalized_source_span


def test_quote_grounding_ignores_repeated_pdf_classification_furniture():
    source = (
        "The United States will not act everywhere UNCLASSIFIED "
        "UNCLASSIFIED in our nation's interest."
    )
    quote = "The United States will not act everywhere in our nation's interest."
    span = find_normalized_source_span(quote, source)
    assert span is not None
    assert "UNCLASSIFIED UNCLASSIFIED" in source[span[0]:span[1]]


def test_pdf_furniture_cleanup_does_not_turn_fabricated_quote_into_source_text():
    source = (
        "The United States will not act everywhere UNCLASSIFIED "
        "UNCLASSIFIED in our nation's interest."
    )
    fabricated = "The United States will act everywhere in our nation's interest."
    assert find_normalized_source_span(fabricated, source) is None


def test_numeric_proposer_does_not_emit_line_of_effort_numbers_as_quantities():
    document = (
        "Line of Effort 1: Defend the U.S. Homeland. "
        "Line of Effort 4: Supercharge the U.S. Defense Industrial Base."
    )
    proposals = numeric_propose(document, document_id="nds-run14-line-of-effort")
    assert proposals == []


def _proposal(a_span, b_span, a_text, b_text):
    return CandidateProposal(
        proposal_id="fixture",
        source_document_id="nds-run14",
        claim_a_span=a_span,
        claim_b_span=b_span,
        claim_a_text=a_text,
        claim_b_text=b_text,
        proposer="lexical_similarity",
        proposal_score=0.8,
    )


def test_relation_gate_diagnostics_identify_self_overlapping_source_spans():
    prop = _proposal(
        (41364, 41455), (41372, 41451),
        "America's alliances form a defensive perimeter.",
        "America's alliances form a defensive perimeter.",
    )
    rejection = _proposal_shape_rejection(prop)
    assert rejection is not None
    assert rejection[0] == "overlapping_source_spans"


def test_relation_gate_diagnostics_identify_duplicate_heading_variants():
    prop = _proposal(
        (100, 160), (300, 360),
        "Deter China in the Indo-Pacific Through Strength, Not Confrontation",
        "2. Deter China in the Indo-Pacific Through Strength, Not Confrontation",
    )
    rejection = _proposal_shape_rejection(prop)
    assert rejection is not None
    assert rejection[0] == "duplicate_heading"


def test_relation_gate_diagnostics_identify_different_structural_labels():
    prop = _proposal(
        (100, 140), (300, 340),
        "Line of Effort 1: Defend the U.S.",
        "Line of Effort 4: Supercharge the U.S.",
    )
    rejection = _proposal_shape_rejection(prop)
    assert rejection is not None
    assert rejection[0] == "structural_label_pair"


def test_run14_nds_page_furniture_is_removed_for_grounding():
    source = (
        "It is neither America’s duty nor in\\n\\nUNCLASSIFIED\\n\\n"
        "UNCLASSIFIED\\n\\nour nation’s interest to act everywhere on our own."
    )
    quote = (
        "It is neither America’s duty nor in our nation’s interest "
        "to act everywhere on our own."
    )
    assert find_normalized_source_span(quote, source) is not None


def test_run14_specific_ocr_duplication_is_normalized_without_fuzzy_matching():
    source = (
        "But if our partners cannot or will do not do their part, "
        "then we will be prepared to act decisively on our own."
    )
    quote = (
        "But if our partners cannot or will not do their part, "
        "then we will be prepared to act decisively on our own."
    )
    assert find_normalized_source_span(quote, source) is not None
    fabricated = quote.replace("will not do", "will always do")
    assert find_normalized_source_span(fabricated, source) is None
