"""Progress 126 / v80: v79 review fixes."""
from horizonseed_engine.discovery import run_discovery
from horizonseed_engine.evidence_bridge import run_bridge

DEP = ("The hospital programme depends on diesel generators. "
       "Diesel generators are prohibited in Scotland. ")
TL = ("The hospital programme must open by 2030. "
      "The hospital programme cannot open before 2035. ")


def _tiers(text, mechanism):
    r = run_discovery([("d", text)])
    return [x["tier"] for x in r["analyst_queue"]
            if x["mechanism"] == mechanism]


def test_but_timeline_pronoun_synonyms():
    assert "P1" not in _tiers(
        "The hospital programme must open by 2027, but the "
        "deadline was extended. The hospital programme cannot "
        "open before 2030.", "timeline_deadline_availability")
    for d in ("It was excused.", "They junked it.",
              "It fell away.", "They got a free pass."):
        assert "P1" not in _tiers(
            DEP + d, "dependency_prohibition"), d


def test_framing_confirming_jurisdiction_controls():
    for d in ("This is not fiction.",
              "A fictional railway programme was described.",
              "The ban remains in force."):
        assert "P1" in _tiers(
            DEP + d, "dependency_prohibition"), d
    for d in ("The deadline remains binding.",
              "In Wales, the deadline was extended."):
        assert "P1" in _tiers(
            TL + d, "timeline_deadline_availability"), d


def test_aggregate_benign_context_and_coverage():
    base = ("Alpha requires 300 MW of grid capacity in Scotland "
            "in 2030. Beta requires 300 MW of grid capacity in "
            "Scotland in 2030. Scotland grid capacity is capped "
            "at 500 MW in 2030. ")
    assert run_discovery(
        [("d", base + "The weather is fine.")]
    )["aggregate_findings"]
    assert run_discovery(
        [("d", base + "The cap was not lifted.")]
    )["aggregate_findings"]
    assert not run_discovery(
        [("d", base + "Alpha is exempt.")]
    )["aggregate_findings"]
    br = run_bridge("d", "Fictional\n\nAlpha requires 120 MW of "
                    "grid capacity in Scotland in 2030. Grid "
                    "capacity is capped at 100 MW in Scotland "
                    "in 2030.")
    assert br["diagnostics"]["extraction_coverage_complete"] \
        is False
    br = run_bridge("d", "Item,MW\nAlpha,600\nCap,500")
    assert br["diagnostics"]["table_rows"] == 3
    assert br["diagnostics"]["extraction_coverage_complete"] \
        is False
