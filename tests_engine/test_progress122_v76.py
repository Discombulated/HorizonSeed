"""Progress 122 / v76: v75 review fixes."""
from horizonseed_engine.discovery import run_discovery, verify_proof_object
from horizonseed_engine.evidence_bridge import run_bridge

BASE = ("The hospital programme must open by 2030. "
        "The hospital programme cannot open before 2032. ")


def _tiers(text, mechanism):
    r = run_discovery([("d", text)])
    return [x["tier"] for x in r["analyst_queue"]
            if x["mechanism"] == mechanism]


def test_wrapper_closed_schema():
    text = ("Alpha requires 100 MW of grid capacity in Scotland "
            "in 2030. Scotland grid capacity is capped at 50 MW "
            "in 2030.")
    br = run_bridge("d", text)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    proof = [p for p in br["proof_objects"]
             if p["verdict"] == "proven_violated"][0]
    ctx = [c["quote"] for c in br["claims"]]
    for key, val in (("table_rows", 999), ("claims", 0),
                     ("preserved_assertion_blocks", 9)):
        diag = dict(br["diagnostics"]); diag[key] = val
        assert not verify_proof_object(
            proof, typed, ctx, diagnostics=diag)["valid"], key
    diag = dict(br["diagnostics"]); del diag["claims"]
    assert not verify_proof_object(
        proof, typed, ctx, diagnostics=diag)["valid"]


def test_defeater_and_condition_next_ring():
    for d in ("The cut-off was extended.",
              "The ward deadline was extended."):
        assert all(t != "P1" for t in _tiers(
            BASE + d, "timeline_deadline_availability")), d
    assert all(t != "P1" for t in _tiers(
        "The hospital programme must open by 2030 given funding "
        "approval. The hospital programme cannot open before "
        "2032.", "timeline_deadline_availability"))


def test_table_double_footnote():
    r = run_discovery([("d",
        "Region | Demand 2030 (MW) | Capacity 2030 (MW)\n"
        "Harbour | 100** | 50")])
    assert not [x for x in r["analyst_queue"]
                if x["mechanism"] == "table_numeric"]
