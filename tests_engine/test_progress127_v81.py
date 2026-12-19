"""Progress 127 / v81: v80 review fixes."""
import copy

from horizonseed_engine.discovery import (run_discovery,
                                         verify_aggregate_finding,
                                         verify_proof_object)
from horizonseed_engine.evidence_bridge import run_bridge

TL = ("The hospital programme must open by 2030. "
      "The hospital cannot open before 2035. ")


def _tiers(text, mechanism):
    r = run_discovery([("d", text)])
    return [x["tier"] for x in r["analyst_queue"]
            if x["mechanism"] == mechanism]


def test_pronoun_clause_general_and_controls():
    for d in ("It is being deferred.", "She extended it.",
              "The date moved to 2040.", "It got axed."):
        assert "P1" not in _tiers(
            TL + d, "timeline_deadline_availability"), d
    assert "P1" not in _tiers(
        "The hospital programme must open by 2030; the "
        "deadline was extended to 2040. The hospital cannot "
        "open before 2035.", "timeline_deadline_availability")
    for d in ("Ministers confirmed the deadline.",
              "The deadline was never extended."):
        assert "P1" in _tiers(
            TL + d, "timeline_deadline_availability"), d
    assert "P1" in _tiers(
        "The hospital programme in Scotland must open by "
        "2030. The hospital in Scotland cannot open before "
        "2035.", "timeline_deadline_availability")


def test_aggregate_generation_verifier_reconciled():
    base = ("Alpha requires 40 MW of grid capacity in Scotland "
            "in 2030. Beta requires 40 MW of grid capacity in "
            "Scotland in 2030. Scotland grid capacity is capped "
            "at 50 MW in 2030. ")
    for extra in ("This is not fiction.", "Alpha is not exempt.",
                  "The cap in Wales was lifted.",
                  "The weather is fine."):
        r = run_discovery([("d", base + extra)])
        assert r["aggregate_findings"], extra
        br = run_bridge("d", base + extra)
        typed = {t["proposition_id"]: t
                 for t in br["typed_propositions"]}
        ctx = [c["quote"] for c in br["claims"]]
        assert verify_aggregate_finding(
            r["aggregate_findings"][0], typed, ctx)["valid"], extra
    assert not run_discovery(
        [("d", base + "Alpha is shared with Beta.")]
    )["aggregate_findings"]


def test_emitted_wrapper_duplicates_and_coverage():
    pair = ("Alpha requires 120 MW of grid capacity in "
            "Scotland in 2030. Grid capacity is capped at "
            "100 MW in Scotland in 2030. ")
    for text in (pair * 6, "Appendix\n\n" * 3 + pair):
        br = run_bridge("d", text)
        typed = {t["proposition_id"]: t
                 for t in br["typed_propositions"]}
        ctx = [c["quote"] for c in br["claims"]] + [
            b["text"] for b in
            br["diagnostics"]["preserved_non_claim_blocks"]]
        assert all(verify_proof_object(
            p, typed, ctx,
            diagnostics=copy.deepcopy(br["diagnostics"]))["valid"]
            for p in br["proof_objects"])
    br = run_bridge("d", "# Alpha cancelled\n\n" + pair)
    assert br["diagnostics"]["extraction_coverage_complete"] \
        is False
    br = run_bridge("d", "Item,Demand,Capacity\nAlpha,600,500")
    assert br["diagnostics"]["table_rows"] == 2
