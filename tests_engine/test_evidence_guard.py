"""Synthetic tests for the evidence-substance guard (swarm team C).

All fixtures are invented here; nothing is tuned on Decision D
documents or on any labelled baseline. Verbatim validity and evidence
validity are distinct: junk can match the source exactly
(``valid`` True) and still be rejected as evidence
(``evidence_valid`` False).
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from horizonseed_engine.extraction import extract_offline
from horizonseed_engine.feasibility import (
    budget_share, critical_path, cumulative_shortfall,
    documented_production_ceiling, production_ceiling,
    sensitivity_ceiling, stockpile_endurance, timeline_check,
    workforce_pipeline)
from horizonseed_engine.ingestion import document_from_text
from horizonseed_engine.pipeline import analyse_documents
from horizonseed_engine.validator import assess_evidence, validate_occurrence

CLAIM = "The department will deliver 50 units by 2030."


def evidence(chunk, quote):
    v = validate_occurrence(chunk, quote)
    assert v.valid, (quote, v.failures)  # verbatim match by construction
    return v


# --- TOC / heading / page furniture ---------------------------------------

@pytest.mark.parametrize("junk,code", [
    ("3.2 Force Development ........ 42", "table_of_contents"),
    ("Chapter 3 Strategic Priorities 42", "table_of_contents"),
    ("Contents", "table_of_contents"),
    ("List of Figures", "table_of_contents"),
    ("STRATEGIC PRIORITIES", "heading_only"),
    ("Force Development", "heading_only"),
    ("3.2 Force Development", "heading_only"),
    ("Delivery Targets", "heading_only"),
    ("National Defence Strategy 2026 | 42", "page_furniture"),
    ("Page 42 of 120", "page_furniture"),
    ("42", "page_furniture"),
    ("OFFICIAL-SENSITIVE", "page_furniture"),
    ("OFFICIAL | 12", "page_furniture"),
])
def test_junk_lines_are_verbatim_but_not_evidence(junk, code):
    v = evidence(f"{junk}\n{CLAIM}", junk)
    assert not v.evidence_valid
    assert code in v.evidence_failures
    assert v.evidence_reasons[code]


@pytest.mark.parametrize("quote", [
    CLAIM,
    "WE WILL DELIVER 50 UNITS BY 2030",
    "Capacity is limited to 50 units per year.",
    "Target: 50 units by 2030",
    "beta",
])
def test_substantive_or_fragment_quotes_pass_guard(quote):
    v = evidence(quote, quote)
    assert v.evidence_valid, v.evidence_failures


def test_repeated_standalone_line_is_running_furniture():
    chunk = "\n".join(["Synthetic Strategy Review", CLAIM,
                       "Synthetic Strategy Review",
                       "Capacity is limited to 40 units per year.",
                       "Synthetic Strategy Review"])
    v = validate_occurrence(chunk, "Synthetic Strategy Review")
    # Ambiguous verbatim (three matches) and furniture either way.
    assert not v.evidence_valid
    assert "page_furniture" in v.evidence_failures


def test_heading_glued_to_sentence_rejected_whole():
    for glued in (
            f"Force Development\n{CLAIM}",
            "Strategic PrioritiesThe department will deliver 50 "
            "units by 2030.",
            "STRATEGIC PRIORITIES The department will deliver 50 "
            "units by 2030.",
            "3.2 Force Development The department will deliver 50 "
            "units by 2030."):
        v = evidence(glued, glued)
        assert not v.evidence_valid, glued
        assert "glued_heading" in v.evidence_failures, glued


def test_furniture_line_glued_to_sentence_rejected():
    glued = f"National Defence Strategy 2026 | 42\n{CLAIM}"
    v = evidence(glued, glued)
    assert "page_furniture" in v.evidence_failures


# --- Garbled / replacement glyphs ------------------------------------------

@pytest.mark.parametrize("quote", [
    "The department will deliver 50 \ufffdnits by 2030.",
    "The department will deliver 50 \ue000nits by 2030.",
    "The department will deliver 50 units by 2030.\x01",
    "The department\u00e2\u20ac\u2122s plan will deliver 50 units.",
    "The department will deliver xqzwkjpt units by 2030.",
])
def test_garbled_quotes_rejected(quote):
    v = evidence(quote, quote)
    assert not v.evidence_valid
    assert "replacement_or_garbled_glyphs" in v.evidence_failures


def test_registered_ignorables_are_not_garbled():
    v = validate_occurrence("alpha\u0007 beta", "alpha beta")
    assert v.evidence_valid


def test_ingestion_provenance_counts_garbled_glyphs():
    doc = document_from_text("synthetic.txt",
                             "Clean line.\nGarbled \ufffd and \ue001.\n")
    quality = doc.provenance()["extraction_quality"]
    assert quality["replacement_chars"] == 1
    assert quality["private_use_chars"] == 1
    assert quality["garbled_chars"] == 2
    # Text itself is never rewritten: offsets/hashes stay source-true.
    assert "\ufffd" in doc.text


# --- Context qualification preservation ------------------------------------

@pytest.mark.parametrize("chunk,quote", [
    ("Subject to appropriation, the department will deliver 50 "
     "units by 2030.",
     "the department will deliver 50 units by 2030"),
    ("The department will deliver 50 units by 2030, provided that "
     "suppliers meet the schedule.", CLAIM[:-1]),
    ("The department will deliver 50 units by 2030 only if funding "
     "is approved.", CLAIM[:-1]),
    ("Subject to appropriation. " + CLAIM, CLAIM),
    (CLAIM + " This commitment is subject to appropriation.", CLAIM),
    ("The department will not deliver 50 units by 2030.",
     "deliver 50 units by 2030"),
])
def test_omitted_qualification_rejected(chunk, quote):
    v = evidence(chunk, quote)
    assert not v.evidence_valid
    assert "context_qualification_omitted" in v.evidence_failures


@pytest.mark.parametrize("quote", [
    "Subject to appropriation, the department will deliver 50 "
    "units by 2030.",
    "The department will deliver 50 units by 2030, provided that "
    "suppliers meet the schedule.",
    "Subject to appropriation. " + CLAIM,
    CLAIM + " This commitment is subject to appropriation.",
])
def test_preserved_qualification_passes_and_is_recorded(quote):
    v = evidence(quote, quote)
    assert v.evidence_valid, v.evidence_failures
    assert v.qualifications


def test_backward_qualifier_does_not_cascade_to_next_claim():
    chunk = ("We will maintain current capacity. This commitment is "
             "subject to appropriation. " + CLAIM)
    assert evidence(chunk, CLAIM).evidence_valid
    v = evidence(chunk, "We will maintain current capacity.")
    assert "context_qualification_omitted" in v.evidence_failures


def test_mid_word_truncation_rejected():
    v = evidence("The department will deliver units by 2030.",
                 "epartment will deliver units")
    assert "truncated_word" in v.evidence_failures


# --- Extraction: junk dropped, qualification merged -------------------------

def test_extract_offline_drops_junk_and_preserves_qualifiers():
    text = "\n".join([
        "Contents",
        "3.2 Force Development ........ 42",
        "STRATEGIC PRIORITIES",
        "National Defence Strategy 2026 | 42",
        CLAIM,
        "Subject to appropriation. The department will build 20 "
        "homes by 2031.",
        "The department will expand capacity by 2032. This "
        "commitment is subject to funding.",
        "Strategic PrioritiesThe department will procure 10 "
        "vehicles by 2033.",
        "The department will deliver 50 \ufffdnits by 2034.",
        "OFFICIAL-SENSITIVE",
        "Capacity is limited to 40 units per year.",
    ])
    out = extract_offline(text)
    assert CLAIM in out
    assert any(q.startswith("Subject to appropriation.")
               and "build 20 homes" in q for q in out)
    assert any("expand capacity" in q and "subject to funding" in q
               for q in out)
    assert "The department will procure 10 vehicles by 2033." in out
    assert "Capacity is limited to 40 units per year." in out
    for q in out:
        assert not assess_evidence(q)["failures"], q
        assert "\ufffd" not in q
        assert "Force Development" not in q
        assert "STRATEGIC" not in q


def test_pipeline_never_claims_junk_quotes():
    doc = document_from_text(
        "synthetic.txt",
        "STRATEGIC PRIORITIES\n" + CLAIM + "\n"
        "Capacity is limited to 40 units per year.\n")
    result = analyse_documents([doc])
    quotes = [c["quote"] for c in result["claims"]]
    assert CLAIM in quotes
    assert all("STRATEGIC" not in q for q in quotes)
    assert result["extraction"]["verbatim_accepted"] >= \
        result["extraction"]["validator_accepted_by_construction"]


# --- Feasibility: missing is never defaulted --------------------------------

def test_missing_yield_is_unsupported_not_perfect():
    r = production_ceiling({"supply": 40}, target=50)
    assert r["state"] == "unsupported" and "yield_rate" in r["missing"]
    r = sensitivity_ceiling({"supply": (40, 70)}, target=50)
    assert r["state"] == "unsupported" and "yield_rate" in r["missing"]
    # Explicit perfect yield is a stated assumption and is judged.
    assert production_ceiling({"supply": 40}, yield_rate=1.0,
                              target=50)["state"] == "impossible"


def test_missing_resupply_attrition_lag_are_unsupported():
    r = stockpile_endurance(100, 10)
    assert r["state"] == "unsupported"
    assert "resupply_per_period" in r["missing"]
    r = workforce_pipeline(100, 120, 3, intake_per_period=50)
    assert r["state"] == "unsupported"
    assert "attrition_rate" in r["missing"]
    assert "training_lag_periods" in r["missing"]


def test_stockpile_endurance_without_required_duration_unjudged():
    r = stockpile_endurance(100, 10, 0)
    assert r["periods"] == 10 and r["state"] == "unsupported"
    assert r["missing"] == ["required_periods"]
    assert stockpile_endurance(
        100, 10, 0, required_periods=20)["state"] == "impossible"
    assert stockpile_endurance(
        100, 10, 0, required_periods=5)["state"] == \
        "feasible_on_stated_inputs"


def test_missing_values_inside_containers_are_unsupported():
    assert budget_share({"a": None}, 100)["state"] == "unsupported"
    assert cumulative_shortfall([10, None], [10, 10])["state"] == \
        "unsupported"
    assert critical_path({"a": (None, [])})["state"] == "unsupported"
    assert sensitivity_ceiling(
        {"a": (None, 70)}, target=50,
        yield_rate=1.0)["state"] == "unsupported"
    assert production_ceiling(
        {"supply": None}, yield_rate=1.0,
        target=50)["state"] == "unsupported"


def test_same_year_timeline_is_unjudged():
    assert timeline_check(2030, 2030)["state"] == "unsupported"
    assert timeline_check(2031, 2030)["state"] == \
        "feasible_on_stated_inputs"
    assert timeline_check(2029, 2030)["state"] == "impossible"


def _documented(value, unit="units per year", period="per year",
                scope="national"):
    return {"value": value, "unit": unit, "doc_id": "synthetic",
            "start": 0, "end": 10, "quote": "synthetic quote",
            "period": period, "scope": scope}


def test_documented_ceiling_requires_provenance_and_matching_units():
    ok = documented_production_ceiling(
        target=_documented(100),
        capacities={"supply": _documented(40)},
        yield_rate=_documented(90, unit="%", period=None, scope=None))
    assert ok["state"] == "impossible" and ok["ceiling"] == 36.0
    assert ok["documented_inputs"]["target"]["doc_id"] == "synthetic"

    bare = documented_production_ceiling(
        target=_documented(100), capacities={"supply": {"value": 40}},
        yield_rate=_documented(1.0, unit="fraction",
                               period=None, scope=None))
    assert bare["state"] == "unsupported"
    assert any("supply" in m for m in bare["missing"])

    mismatched = documented_production_ceiling(
        target=_documented(100),
        capacities={"supply": _documented(40, unit="units total",
                                          period="total")},
        yield_rate=_documented(1.0, unit="fraction",
                               period=None, scope=None))
    assert mismatched["state"] == "unsupported"
    assert mismatched["mismatches"]

    missing_yield = documented_production_ceiling(
        target=_documented(100),
        capacities={"supply": _documented(40)})
    assert missing_yield["state"] == "unsupported"
    assert "yield_rate" in missing_yield["missing"]
