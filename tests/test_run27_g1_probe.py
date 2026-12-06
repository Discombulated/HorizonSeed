from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "run27_g1_two_passage_probe.py"
spec = spec_from_file_location("run27_g1_probe", SCRIPT)
probe = module_from_spec(spec)
spec.loader.exec_module(probe)


def test_g1_probe_requires_two_distinct_exact_passage_quotes():
    quote_a = "has rebuilt the American military to be the world’s absolute best"
    quote_b = "eroding our military’s readiness and delaying modernization"
    assert probe.grounded_quote_pair(quote_a, quote_b)


def test_g1_probe_rejects_duplicate_stitched_and_fabricated_quotes():
    quote = "has rebuilt the American military to be the world’s absolute best"
    assert not probe.grounded_quote_pair(quote, quote)
    assert not probe.grounded_quote_pair(
        quote,
        "has rebuilt the American military and must return to being the world’s premier arsenal",
    )
    assert not probe.grounded_quote_pair(quote, "fabricated wording absent from both passages")
