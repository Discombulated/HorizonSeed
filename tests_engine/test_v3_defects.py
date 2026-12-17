"""Regression tests for v3 validation defects (novel subjects)."""
from horizonseed_engine.claims import classify, opposite_polarity_link
from horizonseed_engine.extraction import extract_offline

def test_numeric_cap_constraint():
    assert classify("Current facilities cap glacier telemetry at 50 MW.") == "constraint"

def test_imported_inputs_dependency_constraint():
    assert classify("Essential inputs for night-bus training are imported, and overseas suppliers could stop shipments without notice.") == "constraint"

def test_self_reliance_objective_target():
    assert classify("Self-reliance in seed-vault testing is the objective for 2031.") == "target"

def test_should_meet_standard_target():
    assert classify("By 2031, lighthouse servicing should meet the standard in the review.") == "target"

def test_waiting_list_capped_constraint():
    assert classify("Waiting lists for mountain-rescue cover grow because capacity is capped.") == "constraint"

def test_unavoidable_interruptions_extracted():
    q = "Interruptions to tidal turbine servicing are unavoidable while vacancies remain unfilled across districts."
    assert q in extract_offline(q)

def test_opposite_different_subject_no_link():
    assert not opposite_polarity_link(
        "The Authority will sustain school meal provision at present levels indefinitely.",
        "The Authority will not sustain museum archive digitisation and intends to withdraw that service.")

def test_opposite_same_subject_link():
    assert opposite_polarity_link(
        "The Authority will sustain school meal provision at present levels indefinitely.",
        "The Authority will not sustain school meal provision and intends to withdraw that service.")
