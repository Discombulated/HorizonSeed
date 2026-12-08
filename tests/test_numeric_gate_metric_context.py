"""Semantic-context regression tests for the 4% numeric tolerance gate."""
from contradiction_logic import InsightCard, deterministic_finding_gate

def card(title, evidence):
    return InsightCard(title=title, real_world_anchor="", description="The two reported values are close in magnitude.",
        why_dangerous="A small numeric difference should only be dismissed for the same measure.",
        signal_type="value_tension", _evidence_excerpt=evidence, _confidence_score=70.0)

def test_tolerance_rejects_same_metric_with_different_wording():
    evidence = "Defence spending is 5.0% of GDP. Defence expenditure is 5.1% of GDP."
    result, reason = deterministic_finding_gate(card("Defence spending 5.0% of GDP versus defence expenditure 5.1% of GDP", evidence), evidence)
    assert result == "reject" and "4%" in reason

def test_tolerance_does_not_compare_unrelated_percentages():
    evidence = "Defence spending is 5.0% of GDP. Inflation is 5.1% of CPI."
    result, reason = deterministic_finding_gate(card("Defence spending 5.0% of GDP versus inflation 5.1% of CPI", evidence), evidence)
    assert not (result == "reject" and "4%" in reason)

def test_same_unit_does_not_make_unrelated_metrics_comparable():
    evidence = "Defence spending is 5.0 million units. Hospital beds total 5.1 million units."
    result, reason = deterministic_finding_gate(card("Defence spending 5.0 million units versus hospital beds 5.1 million units", evidence), evidence)
    assert not (result == "reject" and "4%" in reason)

def test_incidental_shared_policy_words_are_not_metric_evidence():
    evidence = "National security policy records defence spending at 5.0%. National security policy records inflation at 5.1%."
    result, reason = deterministic_finding_gate(card("National security policy: defence spending 5.0% versus inflation 5.1%", evidence), evidence)
    assert not (result == "reject" and "4%" in reason)

def test_same_metric_with_different_years_is_not_tolerance_compared():
    evidence = "Defence spending was 5.0% of GDP in 2024. Defence spending was 5.1% of GDP in 2030."
    result, reason = deterministic_finding_gate(card("Defence spending 5.0% in 2024 versus 5.1% in 2030", evidence), evidence)
    assert not (result == "reject" and "4%" in reason)
