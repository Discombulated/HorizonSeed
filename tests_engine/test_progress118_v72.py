"""Progress 118 / v72: v71 review fixes."""
from horizonseed_engine.discovery import run_discovery, verify_proof_object
from horizonseed_engine.evidence_bridge import run_bridge


def _tiers(text, mechanism):
    r = run_discovery([("d", text)])
    return [x["tier"] for x in r["analyst_queue"]
            if x["mechanism"] == mechanism]


def test_subject_clearance_no_padding_or_second_side():
    for text in (
        "The backup national regional harbour programme depends "
        "on diesel generators. Diesel generators are prohibited "
        "in Scotland.",
        "The harbour programme depends on diesel generators. "
        "The backup diesel generators are prohibited in Scotland.",
        "The harbour programme, a backup scheme, depends on "
        "diesel generators. Diesel generators are prohibited in "
        "Scotland.",
        "The sector9 harbour programme depends on diesel "
        "generators. Diesel generators are prohibited in "
        "Scotland.",
        "Backup: the harbour programme depends on diesel "
        "generators. Diesel generators are prohibited in "
        "Scotland."):
        tiers = _tiers(text, "dependency_prohibition")
        assert tiers and all(t != "P1" for t in tiers), text
    assert "P1" in _tiers(
        "The harbour programme depends on diesel generators. "
        "Diesel generators are prohibited in Scotland.",
        "dependency_prohibition")


def test_positive_defeater_context():
    base = ("The harbour programme must open by 2030. "
            "The harbour programme cannot open before 2035. ")
    for d in ("The harbour deadline was put back to 2040.",
              "The deadline for the harbour programme was "
              "extended.",
              "It was extended to 2040."):
        assert all(t != "P1" for t in _tiers(
            base + d, "timeline_deadline_availability")), d
    assert "P1" in _tiers(
        base + "The Finnish minister announced the deadline was "
        "extended.", "timeline_deadline_availability")


def test_table_unknown_basis_and_cross_subject():
    r = run_discovery([("d", "Region | Demand | Capacity\n"
                             "Harbour | 100 | 50")])
    assert all(x["tier"] != "P1" for x in r["analyst_queue"]
               if x["mechanism"] == "table_numeric")
    r = run_discovery([("d", "Item | 2030 (MW)\n"
                             "Ferry demand | 100\n"
                             "Harbour capacity | 50")])
    assert not [x for x in r["analyst_queue"]
                if x["mechanism"] == "table_numeric"]


def test_bridge_diagnostics_verify():
    text = ("Alpha requires 100 MW of grid capacity in Scotland "
            "in 2030. Scotland grid capacity is capped at 50 MW "
            "in 2030.")
    br = run_bridge("d", text)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    proof = [p for p in br["proof_objects"]
             if p["verdict"] == "proven_violated"][0]
    assert verify_proof_object(
        proof, typed, [c["quote"] for c in br["claims"]],
        diagnostics=br["diagnostics"])["valid"]
