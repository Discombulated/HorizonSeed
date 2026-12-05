"""Regression tests for policy-structural labels and year-like values."""
from numeric_roles import classify_numeric_role, is_comparable_numeric_role

def role(text, token):
    start = text.index(token)
    return classify_numeric_role(text, start, start + len(token))

def test_structural_labels_are_not_quantities():
    for label in ("Pillar", "Objective", "Goal", "Focus Area", "Initiative", "Mission", "Task", "Workstream"):
        actual = role(f"{label} 3 sets out the policy.", "3")
        assert actual == "categorical"
        assert not is_comparable_numeric_role(actual)

def test_annex_ranges_are_section_references():
    assert role("Annex 3 contains evidence.", "3") == "section_reference"
    assert role("Annexes 2 and 4 contain evidence.", "4") == "section_reference"

def test_quantities_near_structural_labels_remain_quantities():
    for text, token in (
        ("Pillar 2 receives £500 million.", "500"),
        ("Objective 3 requires 12,000 personnel.", "12,000"),
        ("The initiative covers 2.5 million households.", "2.5"),
        ("Workstream 4 delivers 3x capacity.", "3"),
    ):
        assert role(text, token) == "quantity"

def test_year_modified_policy_nouns_are_dates():
    for text in (
        "The strategy sets 2030 targets.",
        "Delivery is assessed against 2030 objectives.",
        "The 2030 pillars guide implementation.",
        "Funding is aligned with 2030 milestones.",
        "The plan runs from 2020 targets to 2030 targets.",
        "The deadline is by 2030 commitments.",
    ):
        assert role(text, "2030") == "date"

def test_temporal_preposition_does_not_turn_a_count_into_a_date():
    for text, token in (
        ("In 1900 households received support.", "1900"),
        ("By 2030, 1900 households will be served.", "1900"),
        ("From 2020, 2500 homes were upgraded.", "2500"),
        ("Until 2030, 1200 staff will be retained.", "1200"),
    ):
        assert role(text, token) == "quantity"

def test_year_like_counts_and_explicit_units_remain_quantities():
    for text, token in (
        ("The programme serves 1900 households.", "1900"),
        ("The project covers 2030 hectares.", "2030"),
        ("The budget is 2020 million rupees.", "2020"),
        ("The scheme supports 1900 people.", "1900"),
    ):
        assert role(text, token) == "quantity"

def test_attached_multiplier_suffix_is_a_quantity():
    assert role("The programme delivers 3x capacity.", "3") == "quantity"
    assert role("The system provides 2.5x throughput.", "2.5") == "quantity"

# Keep this regression file in the selected offline CI suite.
