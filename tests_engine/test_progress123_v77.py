"""Progress 123 / v77: v76 review fixes."""
import copy

from horizonseed_engine.discovery import (run_discovery,
                                         verify_aggregate_finding,
                                         verify_proof_object)
from horizonseed_engine.evidence_bridge import run_bridge

TL = ("The hospital programme must open by 2030. "
      "The hospital programme cannot open before 2035. ")


def _tiers(text, mechanism):
    r = run_discovery([("d", text)])
    return [x["tier"] for x in r["analyst_queue"]
            if x["mechanism"] == mechanism]


def test_wrapper_element_schema_and_counts():
    text = ("Alpha requires 120 MW of grid capacity in Scotland "
            "in 2030. Scotland grid capacity is capped at 100 MW "
            "in 2030.")
    br = run_bridge("d", text)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    proof = [p for p in br["proof_objects"]
             if p["verdict"] == "proven_violated"][0]
    ctx = [c["quote"] for c in br["claims"]]
    assert verify_proof_object(
        proof, typed, ctx,
        diagnostics=copy.deepcopy(br["diagnostics"]))["valid"]
    for key, val in (
            ("preserved_non_claim_blocks",
             [{"text": "", "hidden": "cap lifted"}]),
            ("preserved_non_claim_blocks", [{}]),
            ("blocks", 999999), ("claims", 999999),
            ("furniture", 999), ("headings", 999),
            ("max_claims", 2), ("oversized_tokens", 5)):
        diag = copy.deepcopy(br["diagnostics"])
        diag[key] = val
        assert not verify_proof_object(
            proof, typed, ctx, diagnostics=diag)["valid"], key


def test_defeater_relevance_and_budget_sector():
    for d in ("The hospital was reprieved.",
              "Ministers let the hospital off.",
              "The finish date was deferred.",
              "Enforcement was paused.",
              "The clock was stopped."):
        assert "P1" not in _tiers(
            TL + d, "timeline_deadline_availability"), d
    assert "P1" in _tiers(TL + "The railway deadline was extended.",
                          "timeline_deadline_availability")
    budget = ("Hospital funding allocated £100 million in 2030. "
              "Hospital funding allocated budget is capped at "
              "£50 million in 2030. ")
    for d in ("The war chest was topped up.",
              "The expenditure ceiling was raised.",
              "Extra money was found."):
        assert "P1" not in _tiers(
            budget + d, "budget_allocation_cap"), d
    assert "P1" in _tiers(budget + "The railway budget was raised.",
                          "budget_allocation_cap")


def test_bucket_stuffing_genuine_pair_survives():
    genuine = ("The hospital programme depends on diesel fuel. "
               "Diesel fuel is prohibited in Scotland. ")
    fill = " ".join(
        f"The hospital programme depends on diesel fuel "
        f"variant{i} is prohibited." for i in range(60))
    r = run_discovery([("d", genuine + fill)])
    items = [x for x in r["analyst_queue"]
             if x["mechanism"] == "dependency_prohibition"]
    assert items and items[0]["tier"] == "P1"
    assert any(e["quote"].startswith("Diesel fuel is prohibited")
               for e in items[0]["evidence"])


def test_table_scale_footnote_total():
    br = run_bridge("d", "Budget (£ million)\n"
                    "Item | Homes | Units | Cost\n"
                    "Alpha | 120 | 30 | 7\n")
    recs = {t["column_label"]: t
            for t in br["diagnostics"]["table_records"]}
    assert recs["Homes"]["currency"] is None
    assert recs["Units"]["value_normalised"] == 30.0
    assert recs["Cost"]["value_normalised"] == 7000000.0
    for cell in ("120† MW", "120 MW (a)", "120 MW [1]"):
        br = run_bridge("d", "Region | Demand 2030 (MW) | "
                        f"Capacity 2030 (MW)\nHarbour | {cell} | 50")
        assert br["diagnostics"]["table_records"][0][
            "footnote_marker"], cell
    br = run_bridge("d", "Region | Demand 2030 (MW) | "
                    "Capacity 2030 (MW)\nHarbour | 100 MW | 50")
    assert not br["diagnostics"]["table_records"][0][
        "footnote_marker"]
    r = run_discovery([("d", "Item | Homes\nAlpha | 60\nBeta | 40\n"
                        "Capacity | 100\nTotal | 100\n")])
    assert not [x for x in r["analyst_queue"]
                if x["mechanism"] == "table_numeric"]


def test_aggregate_exact_types():
    text = ("Alpha requires 60 MW of grid capacity in Scotland "
            "in 2030. Beta requires 60 MW of grid capacity in "
            "Scotland in 2030. Scotland grid capacity is capped "
            "at 100 MW in 2030.")
    r = run_discovery([("d", text)])
    agg = r["aggregate_findings"][0]
    br = run_bridge("d", text)
    typed = {t["proposition_id"]: t
             for t in br["typed_propositions"]}
    ctx = [c["quote"] for c in br["claims"]]
    assert verify_aggregate_finding(
        copy.deepcopy(agg), typed, ctx)["valid"]
    for key, val in (("sum_demand_lo", 120), ("capacity_hi", 100)):
        bad = copy.deepcopy(agg)
        bad[key] = val
        assert not verify_aggregate_finding(
            bad, typed, ctx)["valid"], key
    bad = copy.deepcopy(agg)
    bad["smt"]["feasible"] = 0
    assert not verify_aggregate_finding(bad, typed, ctx)["valid"]
    bad = copy.deepcopy(agg)
    bad["demand_propositions"] = tuple(bad["demand_propositions"])
    assert not verify_aggregate_finding(bad, typed, ctx)["valid"]
