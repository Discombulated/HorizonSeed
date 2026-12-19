"""v60: fixes for the v59 independent adversarial review.

Dimension table, verifier downgrade parity, aggregate full-object
verification (PROVEN class retired), preserved-block coverage,
queue scope/suppression honesty, rate normalisation.
"""
from horizonseed_engine.evidence_bridge import parse_numeric_v2, run_bridge
from horizonseed_engine.discovery import (run_discovery,
                                          verify_aggregate_finding)

BASE = ("Alpha requires 60 MW of grid power capacity in Scotland in 2027. "
        "Grid power capacity is capped at 50 MW in Scotland in 2027.")


def verdicts(text):
    return [p["verdict"] for p in run_bridge("d", text)["proof_objects"]]


def test_dimension_table_and_land_word_boundary():
    assert verdicts(BASE) == ["proven_violated"]
    # Scotland contains "land" as substring; must not satisfy area guard
    assert "proven_violated" not in verdicts(
        "Alpha requires 60 hectares of grid power capacity in Scotland "
        "in 2027. Grid power capacity is capped at 50 hectares in "
        "Scotland in 2027.")
    # mass/energy units with a power-capacity head do not prove
    for unit in ("tonnes", "kg", "MWh", "GWh"):
        assert "proven_violated" not in verdicts(
            f"Alpha requires 60 {unit} of grid power capacity in Scotland "
            f"in 2027. Grid power capacity is capped at 50 {unit} in "
            "Scotland in 2027."), unit
    # genuine land-headed area pair still proves
    assert verdicts(
        "Alpha requires 60 hectares of land resource in Scotland in 2027. "
        "Land resource is capped at 50 hectares in Scotland in 2027."
    ) == ["proven_violated"]


def test_downgraded_proofs_verify():
    r = run_discovery([("d1", BASE + " Alpha requires 40 MW of grid "
                        "power capacity in Scotland in 2027.")])
    assert all(v["valid"] is True for v in r["proof_verification"])
    r = run_discovery([("d1", BASE),
                       ("d2", "Grid power capacity is capped at 70 MW "
                              "in Scotland in 2027.")])
    assert all(v["valid"] is True for v in r["proof_verification"])
    # proof_verification covers every emitted proof, never masked
    assert all(v["valid"] is not None for v in r["proof_verification"])


def test_aggregate_full_object_verification_and_retired_proven():
    text = ("Alpha requires an additional 20 MW of grid capacity in "
            "Scotland in 2030. Beta requires an additional 20 MW of grid "
            "capacity in Scotland in 2030. Grid capacity is capped at "
            "50 MW in Scotland in 2030.")
    r = run_discovery([("d", text)])
    agg = r["aggregate_findings"][0]
    assert agg["classification"] == "COMPATIBLE_UNDER_ASSUMPTIONS"
    br = run_bridge("d", text)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    assert verify_aggregate_finding(agg, typed, [t["quote"] for t in typed.values()])["valid"] is True
    forged = dict(agg, classification="CONDITIONAL_INCOMPATIBILITY",
                  countermodel=None, smt={"feasible": False})
    assert verify_aggregate_finding(forged, typed, [])["valid"] is False
    proven = dict(agg, classification="PROVEN_INFEASIBILITY")
    assert verify_aggregate_finding(proven, typed, ["x"])["valid"] is False
    extra = dict(agg, smuggled=True)
    assert verify_aggregate_finding(extra, typed, [])["valid"] is False


def test_preserved_block_assertion_coverage_incomplete():
    r = run_bridge("d", "- Alpha requires 60 MW of grid power capacity "
                        "in Scotland in 2027\n\nGrid power capacity is "
                        "capped at 50 MW in Scotland in 2027.")
    assert r["diagnostics"]["extraction_coverage_complete"] is False


def test_queue_scope_demotion_and_suppression_records():
    q = run_discovery([("d", "Alpha requires 60 MW of grid capacity for "
                        "schools in Scotland in 2027. Grid capacity is "
                        "capped at 50 MW in Scotland in 2027.")])
    assert q["analyst_queue"]
    assert q["analyst_queue"][0]["tier"] != "P1"
    # suppression carries evidence and marks coverage incomplete
    words = ("grid solar wind hydro nuclear battery transmission "
             "distribution generation energy water housing transport "
             "rail road port steel computing data health hospital").split()
    docs = []
    for i in range(160):
        res = f"{words[i % 20]} {words[(i // 20) % 20]} capacity"
        docs.append(f"Alpha requires 1000 MW of {res} in Scotland in "
                    f"2027. {res.capitalize()} is capped at 10 MW in "
                    "Scotland in 2027.")
    r = run_discovery([("d", " ".join(docs))])
    audit = r["analyst_queue_audit"]
    assert audit["queue_suppressed"] > 0
    assert audit["queue_suppressed_records"]
    assert audit["queue_suppressed_records"][0]["evidence"]
    assert r["candidate_audit"]["coverage_complete"] is False


def test_rate_normalisation_currency_and_periods():
    recs = parse_numeric_v2(
        "Alpha requires £60 million per year of grid power funding in "
        "Scotland in 2027.")
    assert any(x["unit_base"] == "£_per_year" for x in recs)
    recs = parse_numeric_v2(
        "Alpha requires 0.06 GW per year of grid capacity in Scotland "
        "in 2027.")
    assert any(x["unit_base"] == "mw_per_year"
               and x["value_normalised"] == 60.0 for x in recs)
    recs = parse_numeric_v2(
        "Alpha requires 60 MW per month of grid capacity in Scotland "
        "in 2027.")
    assert any(x["unit_base"] == "mw_per_month"
               and x["resource_key"] for x in recs)
    # £/year demand must not pair against $/year cap as same resource
    r = run_discovery([("d",
                        "Alpha requires £60 million per year of grid power "
                        "funding in Scotland in 2027. Grid power funding "
                        "is capped at $50 million per year in Scotland "
                        "in 2027.")])
    assert not [p for p in r["proof_objects"]
                if p["verdict"] in ("proven_violated",
                                    "potential_violation")]
    # rate aggregate is generated (boolean rate comparison)
    r = run_discovery([("d",
                        "Alpha requires an additional 30 MW per year of "
                        "grid capacity in Scotland in 2030. Beta requires "
                        "an additional 30 MW per year of grid capacity in "
                        "Scotland in 2030. Grid capacity is capped at "
                        "50 MW per year in Scotland in 2030.")])
    assert [a["classification"] for a in r["aggregate_findings"]] == [
        "CONDITIONAL_INCOMPATIBILITY"]
