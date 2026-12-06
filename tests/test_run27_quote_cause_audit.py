from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from audit_run27_quote_causes import SourceIndex, classify_quote


def classify(quote, raw, cleaned):
    return classify_quote(quote, SourceIndex(raw), SourceIndex(cleaned))["cause"]


def test_exact_contiguous_match_uses_case_and_terminal_punctuation_only():
    source = "we will reinforce deterrence by denial so that all nations recognize peace."
    assert classify(
        "We will reinforce deterrence by denial so that all nations recognize peace.",
        source,
        source,
    ) == "NORMALIZATION_RECOVERED"


def test_caption_interleave_is_exact_only_after_cleaning():
    raw = "the readiness sentence starts PHOTO CAPTION interrupts it ends here"
    cleaned = "the readiness sentence starts it ends here"
    assert classify(
        "the readiness sentence starts it ends here.",
        raw,
        cleaned,
    ) == "EXTRACTION_INTERLEAVE"


def test_ellipsis_join_of_two_source_spans_is_model_stitch():
    source = (
        "Deter China through strength. Our goal is simple to prevent domination. "
        "Later, we will erect a strong denial defense."
    )
    quote = (
        "Deter China through strength... Our goal is simple to prevent domination... "
        "we will erect a strong denial defense."
    )
    assert classify(quote, source, source) == "MODEL_STITCH"


def test_non_ellipsis_join_of_separate_numeric_and_policy_spans_is_stitch():
    source = (
        "The new standard is 5% of GDP in total. We will advocate that our "
        "allies and partners meet this standard around the world."
    )
    quote = "Allies and partners must meet the 5% of GDP defense spending standard."
    assert classify(quote, source, source) == "MODEL_STITCH"


def test_single_span_shortening_with_at_least_95_percent_token_coverage_is_altered():
    source = "we must—and will—prioritize defending the U.S. Homeland and deterring China."
    quote = "We will prioritize defending the U.S. Homeland and deterring China."
    assert classify(quote, source, source) == "MODEL_ALTERED"


def test_no_exact_spans_or_95_percent_single_span_coverage_is_fabricated():
    source = "The department will defend the homeland and protect the nation's skies."
    quote = "A program to defend the nation's skies as part of U.S. Homeland defense."
    assert classify(quote, source, source) == "MODEL_FABRICATED"
