"""Progress 120 / v74: v73 review fixes."""
from horizonseed_engine.discovery import run_discovery

BASE = ("The hospital programme must open by 2030. "
        "The hospital programme cannot open before 2032. ")


def _tiers(text, mechanism):
    r = run_discovery([("d", text)])
    return [x["tier"] for x in r["analyst_queue"]
            if x["mechanism"] == mechanism]


def test_multi_doc_reconstructed_sweep_valid():
    r = run_discovery([
        ("a", "Alpha requires 300 MW of grid capacity in "
              "Scotland in 2030. Scotland grid capacity is "
              "capped at 200 MW in 2030."),
        ("b", "The hospi-\ntal programme is important.")])
    assert all(v["valid"] for v in r["proof_verification"])


def test_defeater_scope_forms():
    for d in ("The deadline was not extended, it was abolished.",
              "This was extended to 2040.",
              "That deadline was extended to 2040.",
              "The start date was pushed back to 2040."):
        assert all(t != "P1" for t in _tiers(
            BASE + d, "timeline_deadline_availability")), d


def test_post_verb_appositive_and_digit_prefix():
    assert all(t != "P1" for t in _tiers(
        "The hospital programme must open, as a backup scheme, "
        "by 2030. The hospital programme cannot open before "
        "2032.", "timeline_deadline_availability"))
    assert all(t != "P1" for t in _tiers(
        "The 9hospital programme must open by 2030. "
        "The hospital programme cannot open before 2032.",
        "timeline_deadline_availability"))


def test_table_spelled_scale_and_cross_column():
    r = run_discovery([("d",
        "Item | Demand 2030 (£ million) | "
        "Capacity 2030 (£ billion)\nHospital | 300 | 200")])
    assert not [x for x in r["analyst_queue"]
                if x["mechanism"] == "table_numeric"
                and x["tier"] == "P1"]
    r = run_discovery([("d",
        "Region | Scotland demand 2030 (MW) | "
        "Wales capacity 2030 (MW)\nHospital | 300 | 200")])
    assert not [x for x in r["analyst_queue"]
                if x["mechanism"] == "table_numeric"]
