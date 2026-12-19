"""Progress 124 / v78: v77 review fixes."""
import copy
import json

from horizonseed_engine.discovery import (run_discovery,
                                         verify_proof_object)
from horizonseed_engine.evidence_bridge import run_bridge

PAIR = ("Alpha requires 120 MW of grid capacity in Scotland "
        "in 2030. Grid capacity is capped at 100 MW in Scotland "
        "in 2030.")
TL = ("The hospital programme must open by 2030. "
      "The hospital programme cannot open before 2035. ")


def _tiers(text, mechanism):
    r = run_discovery([("d", text)])
    return [x["tier"] for x in r["analyst_queue"]
            if x["mechanism"] == mechanism]


def test_wrapper_emitted_heading_and_hidden_content():
    for text in ("Appendix\n\n" + PAIR,
                 PAIR + "\n© Crown copyright"):
        br = run_bridge("d", text)
        typed = {t["proposition_id"]: t
                 for t in br["typed_propositions"]}
        ctx = [c["quote"] for c in br["claims"]] + [
            b["text"] for b in
            br["diagnostics"]["preserved_non_claim_blocks"]]
        assert all(verify_proof_object(
            p, typed, ctx,
            diagnostics=copy.deepcopy(br["diagnostics"]))["valid"]
            for p in br["proof_objects"]), text
    br = run_bridge("d", PAIR)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    ctx = [c["quote"] for c in br["claims"]]
    proof = br["proof_objects"][0]
    for mutate in (
            lambda d: d.update(preserved_non_claim_blocks=[{
                "page": 1, "column": 0, "text": "",
                "kind": "furniture",
                "flags": ["Alpha is exempt"]}]),
            lambda d: d.update(headings=999999, blocks=999999),
            lambda d: d.pop("coverage_note")):
        diag = copy.deepcopy(br["diagnostics"])
        mutate(diag)
        assert not verify_proof_object(
            proof, typed, ctx, diagnostics=diag)["valid"]


def test_queue_predicates_and_controls():
    for d in ("The infirmary scheme was given five extra years.",
              "It will finish five years late.",
              "The hospital programme is confirmed postponed "
              "until 2040.",
              "The hospital deadline was not extended; "
              "it was torn up.",
              "The railway deadline extension also covers "
              "the hospital programme."):
        assert "P1" not in _tiers(
            TL + d, "timeline_deadline_availability"), d
    for d in ("The hospital programme published its annual "
              "report.",
              "The railway deadline was extended."):
        assert "P1" in _tiers(
            TL + d, "timeline_deadline_availability"), d
    budget = ("Hospital funding allocated £100 million in 2030. "
              "Hospital funding allocated budget is capped at "
              "£50 million in 2030. ")
    assert "P1" in _tiers(
        budget + "The railway budget cap was raised.",
        "budget_allocation_cap")
    assert "P1" not in _tiers(
        budget + "The infirmary scheme received a cash "
        "injection covering the shortfall.",
        "budget_allocation_cap")
    opp = ("The government will expand the hospital programme "
           "in Scotland. The government will cut the hospital "
           "programme in Scotland. ")
    assert "P1" not in _tiers(
        opp + "The hospital programme expansion was shelved.",
        "commitment_opposition")


def test_bucket_template_flood():
    fill = " ".join(
        f"Hospital diesel generators are prohibited in "
        f"region{i}." for i in range(60))
    r = run_discovery([("d", fill + " The hospital programme "
                        "depends on diesel generators. Diesel "
                        "generators are prohibited.")])
    items = [x for x in r["analyst_queue"]
             if x["mechanism"] == "dependency_prohibition"]
    assert items[0]["tier"] == "P1"
    assert items[0]["evidence"][1]["quote"] == \
        "Diesel generators are prohibited."


def test_table_whitelist_footnote_nonfinite():
    br = run_bridge("d", "Budget (£ million)\n"
                    "Item | Patients 2030 | Cost\n"
                    "Alpha | 120 | 7\n")
    recs = {t["column_label"]: t
            for t in br["diagnostics"]["table_records"]}
    assert recs["Patients 2030"]["currency"] is None
    assert recs["Patients 2030"]["value_normalised"] == 120.0
    for cell in ("120 [1,2]", "120 MW [see note]", "120MW¹",
                 "120 homes†", "120 MW - see below"):
        br = run_bridge("d", "Item | Demand 2030 MW | "
                        f"Capacity 2030 MW\nHospital | {cell} | 100")
        assert br["diagnostics"]["table_records"][0][
            "footnote_marker"], cell
    r = run_discovery([("d", "Item | Demand 2030 MW | "
                        "Capacity 2030 MW\nHospital | "
                        + "9" * 400 + " | 100")])
    json.dumps(r, allow_nan=False)
    assert not [x for x in r["analyst_queue"]
                if x["mechanism"] == "table_numeric"
                and x["tier"] == "P1"]
