"""Progress 119 / v73: v72 review fixes."""
from horizonseed_engine.discovery import run_discovery, verify_proof_object
from horizonseed_engine.evidence_bridge import run_bridge

BASE = ("The hospital programme must open by 2030. "
        "The hospital programme cannot open before 2035. ")


def _tiers(text, mechanism):
    r = run_discovery([("d", text)])
    return [x["tier"] for x in r["analyst_queue"]
            if x["mechanism"] == mechanism]


def test_benign_dated_smuggling_and_scope():
    for d in ("The deadline is 2030 on paper only.",
              "It was pushed back.",
              "The health deadline was abolished."):
        assert all(t != "P1" for t in _tiers(
            BASE + d, "timeline_deadline_availability")), d
    # v80 superseded jurisdiction scope
    assert "P1" in _tiers(BASE + "The deadline in Scotland was abolished.",
                          "timeline_deadline_availability")
    assert "P1" in _tiers(BASE + "The deadline was not extended.",
                          "timeline_deadline_availability")


def test_second_side_clearance_and_bare_institutional():
    assert all(t != "P1" for t in _tiers(
        "The hospital programme must open by 2030. "
        "The counterfactual hospital programme cannot open "
        "before 2035.", "timeline_deadline_availability"))
    assert "P1" in _tiers(
        "Ministers must open the hospital by 2030. "
        "The hospital programme cannot open before 2035.",
        "timeline_deadline_availability")


def test_table_scale_and_labels():
    r = run_discovery([("d",
        "|  | 2030 demand (£m) | 2030 capacity (£bn) |\n"
        "| Hospital | 60 | 50 |")])
    assert not [x for x in r["analyst_queue"]
                if x["mechanism"] == "table_numeric"
                and x["tier"] == "P1"]
    r = run_discovery([("d",
        "|  | 2030 counterfactual demand (MW) | "
        "2030 capacity (MW) |\n| Hospital | 60 | 50 |")])
    assert all(x["tier"] != "P1" for x in r["analyst_queue"]
               if x["mechanism"] == "table_numeric")


def test_diagnostics_exact_and_emitted():
    text = ("Alpha requires 100 MW of grid capacity in Scotland "
            "in 2030. Scotland grid capacity is capped at 50 MW "
            "in 2030.")
    r = run_discovery([("d", text)])
    br = run_bridge("d", text)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    proof = [p for p in r["proof_objects"]
             if p["verdict"] == "proven_violated"][0]
    ctx = [c["quote"] for c in br["claims"]]
    assert verify_proof_object(
        proof, typed, ctx,
        diagnostics=r["verification_diagnostics"])["valid"]
    bad = dict(r["verification_diagnostics"])
    del bad["coverage_note"]
    assert not verify_proof_object(proof, typed, ctx,
                                   diagnostics=bad)["valid"]
