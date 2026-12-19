"""Progress 125 / v79: v78 review fixes."""
import copy

from horizonseed_engine.discovery import (run_discovery,
                                         verify_proof_object)
from horizonseed_engine.evidence_bridge import run_bridge

PAIR = ("Alpha requires 120 MW of grid capacity in Scotland "
        "in 2030. Grid capacity is capped at 100 MW in Scotland "
        "in 2030.")
DEP = ("The hospital programme depends on diesel generators. "
       "Diesel generators are prohibited in Scotland. ")


def _tiers(docs, mechanism):
    r = run_discovery(docs)
    return [x["tier"] for x in r["analyst_queue"]
            if x["mechanism"] == mechanism]


def test_wrapper_joint_inflation_and_duplicates():
    br = run_bridge("d", PAIR)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    ctx = [c["quote"] for c in br["claims"]]
    proof = br["proof_objects"][0]
    diag = copy.deepcopy(br["diagnostics"])
    diag["blocks"] += 1000
    diag["claims"] += 1000
    assert not verify_proof_object(
        proof, typed, ctx + ["Energy Strategy"] * 1000,
        diagnostics=diag)["valid"]
    diag = copy.deepcopy(br["diagnostics"])
    diag["preserved_non_claim_blocks"] = [{
        "page": 999999, "column": 1, "text": "Energy Strategy",
        "kind": "heading", "flags": ["table_cells"]}] * 5
    diag["headings"] = 5
    diag["blocks"] += 5
    assert not verify_proof_object(
        proof, typed, ctx + ["Energy Strategy"],
        diagnostics=diag)["valid"]
    diag = copy.deepcopy(br["diagnostics"])
    diag["proof_suppressed_count"] = -1
    diag["verification_diagnostics"]["proof_suppressed_count"] = -1
    assert not verify_proof_object(
        proof, typed, ctx, diagnostics=diag)["valid"]


def test_queue_pronoun_excused_poison_controls():
    assert "P1" not in _tiers(
        [("d", DEP + "They lifted it.")],
        "dependency_prohibition")
    assert "P1" not in _tiers(
        [("d1", DEP), ("d2", "It was lifted.")],
        "dependency_prohibition")
    assert "P1" not in _tiers(
        [("d", DEP + "Diesel generators are prohibited in "
          "Scotland, but hospitals may now use them.")],
        "dependency_prohibition")
    assert "P1" in _tiers(
        [("d", DEP + "The ban was not repealed.")],
        "dependency_prohibition")
    assert "P1" in _tiers(
        [("d", DEP + "The ban on coal was repealed.")],
        "dependency_prohibition")
    tl = ("The hospital programme must open by 2030. "
          "The hospital programme cannot open before 2035. ")
    assert "P1" not in _tiers(
        [("d", tl + "The deadline was not extended; the "
          "hospital was excused from it.")],
        "timeline_deadline_availability")


def test_table_annotation_basis_scientific():
    for cell in ("120^1", "120~", "120?"):
        br = run_bridge("d", "Item | Demand 2030 MW | "
                        f"Capacity 2030 MW\nHospital | {cell} | 100")
        assert br["diagnostics"]["table_records"][0][
            "footnote_marker"], cell
    r = run_discovery([("d",
                        "Item | Demand 2030 MW annual | "
                        "Capacity 2030 MW\nHospital | 120 | 100")])
    assert not [x for x in r["analyst_queue"]
                if x["mechanism"] == "table_numeric"
                and x["tier"] == "P1"]
    br = run_bridge("d", "Item | Demand 2030 MW | "
                    "Capacity 2030 MW\nHospital | 120 | 1e999")
    assert all(t["value"] != 1.0
               for t in br["diagnostics"]["table_records"]
               if t["column_label"].startswith("Capacity"))
