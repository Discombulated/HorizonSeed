"""Progress 121 / v75: v74 review fixes."""
from horizonseed_engine.discovery import run_discovery, verify_proof_object
from horizonseed_engine.evidence_bridge import run_bridge

BASE = ("The hospital programme must open by 2030. "
        "The hospital programme cannot open before 2032. ")


def _tiers(text, mechanism):
    r = run_discovery([("d", text)])
    return [x["tier"] for x in r["analyst_queue"]
            if x["mechanism"] == mechanism]


def test_bridge_reconstructed_unrelated_downgrades():
    text = ("Alpha requires 100 MW of electricity supply in "
            "India in 2027. India electricity supply is capped "
            "at 50 MW in 2027. Beta requires 10 MW of elec-\n"
            "tricity supply in India in 2027.")
    br = run_bridge("d1", text)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    for proof in br["proof_objects"]:
        assert verify_proof_object(
            proof, typed, [c["quote"] for c in br["claims"]],
            diagnostics=br["diagnostics"])["valid"]


def test_wrapper_outer_mutations_rejected():
    text = ("Alpha requires 100 MW of electricity supply in "
            "India in 2027. India electricity supply is capped "
            "at 50 MW in 2027.")
    br = run_bridge("d1", text)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    proof = [p for p in br["proof_objects"]
             if p["verdict"] == "proven_violated"][0]
    ctx = [c["quote"] for c in br["claims"]]
    for key, val in (("coverage_notes", ["bad"]),
                     ("truncated_at_max_claims", True),
                     ("blocks", "bad")):
        diag = dict(br["diagnostics"]); diag[key] = val
        assert not verify_proof_object(
            proof, typed, ctx, diagnostics=diag)["valid"], key


def test_defeater_next_ring_and_conditions():
    for d in ("The go-live date was postponed.",
              "The clinical deadline was abolished.",
              "It got pushed back."):
        assert all(t != "P1" for t in _tiers(
            BASE + d, "timeline_deadline_availability")), d
    assert all(t != "P1" for t in _tiers(
        "The hospital programme must open by 2030 if funding "
        "allows. The hospital programme cannot open before "
        "2032.", "timeline_deadline_availability"))


def test_adjacent_tables_distinct():
    text = ("Item | Demand 2030 (MW)\nHospital | 100\n"
            "Item | Capacity 2030 (MW)\nHospital | 50")
    r = run_discovery([("d", text)])
    assert not [x for x in r["analyst_queue"]
                if x["mechanism"] == "table_numeric"]
