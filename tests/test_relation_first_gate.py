from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from claim_graph import Claim, Scope, TemporalScope
from relation_first_gate import relation_first_gate


def claim(subject, predicate, value, unit, *, level=None, geo=None, pop=None,
          year=None, modality="asserted", quote=""):
    return Claim(
        id=f"{subject}-{predicate}-{value}-{year}",
        subject=subject, predicate=predicate, value=value, unit=unit,
        scope=Scope(level=level, geography=geo, population=pop),
        temporal_scope=TemporalScope(as_of_year=year), modality=modality,
        source_quote=quote,
    )


def test_true_contradiction_is_allowed():
    a = claim("schools programme", "funding", 900, "currency")
    b = claim("schools programme", "funding", 500, "currency")
    result = relation_first_gate(a, b)
    assert result.allowed is True
    assert result.relation == "contradicts"


def test_funding_target_is_not_contradiction():
    a = claim("ccus", "target", 20, "mass")
    b = claim("ccus", "funding", 1, "currency")
    result = relation_first_gate(a, b)
    assert result.allowed is False
    assert result.relation == "funds"


def test_target_requirement_is_dependency():
    a = claim("heat pumps", "target", 600000, "count")
    b = claim("heat pumps", "requirement", 35000, "count")
    result = relation_first_gate(a, b)
    assert result.allowed is False
    assert result.relation == "depends_on"


def test_different_predicates_are_not_conflict():
    a = claim("offshore wind", "capacity", 40, "power", year=2030)
    b = claim("offshore wind", "funding", 4, "currency", year=2030)
    result = relation_first_gate(a, b)
    assert result.allowed is False
    assert result.relation == "funds"


def test_scope_mismatch_is_not_contradiction():
    a = claim("jobs", "count", 8000, "count", geo="national")
    b = claim("jobs", "count", 1000, "count", geo="capital-city")
    result = relation_first_gate(a, b)
    assert result.allowed is False
    assert result.relation != "contradicts"


def test_modal_mismatch_is_not_contradiction():
    a = claim("programme", "target", 80, "percent", year=2030, modality="projected")
    b = claim("programme", "target", 60, "percent", year=2030, modality="committed")
    result = relation_first_gate(a, b)
    assert result.allowed is False
    assert result.relation != "contradicts"


def test_decomposition_support_is_blocked():
    a = claim("fund", "funding", 15.83, "currency", quote="The total budget is $15.83 billion.")
    b = claim("fund", "funding", 9.75, "currency", quote="$9.75 billion, plus a $6.08 billion component, makes up the total.")
    source = "The total budget is $15.83 billion, comprising $9.75 billion and $6.08 billion."
    result = relation_first_gate(a, b, source)
    assert result.allowed is False


def test_non_overlapping_time_is_not_contradiction():
    a = claim("programme", "funding", 900, "currency", year=2026)
    b = claim("programme", "funding", 500, "currency", year=2032)
    result = relation_first_gate(a, b)
    assert result.allowed is False
    assert result.relation != "contradicts"

def test_numbered_line_of_effort_headings_are_not_numeric_contradictions():
    a = claim("line effort", "value", 1, "count",
              quote="Line of Effort 1: Defend the U.S. Homeland")
    b = claim("line effort", "value", 4, "count",
              quote="Line of Effort 4: Supercharge the U.S. Defense Industrial Base")
    result = relation_first_gate(a, b)
    assert result.allowed is False
    assert result.rule == "ordinal_heading_labels"