"""Progress 117 / v71: v70 review fixes."""
from horizonseed_engine.discovery import run_discovery, verify_proof_object
from horizonseed_engine.evidence_bridge import run_bridge

CLEAN = {"extraction_coverage_complete": True,
         "proof_suppressed_count": 0,
         "quoted_assertion_present": False,
         "heading_assertion_present": False,
         "reconstructed_claim_ids": [], "heading_assertion_texts": [], "coverage_note": "", "coverage_notes": []}


def _tiers(text, mechanism):
    r = run_discovery([("d", text)])
    return [x["tier"] for x in r["analyst_queue"]
            if x["mechanism"] == mechanism]


def test_positive_subject_clearance():
    for mod in ("backup", "contingency", "preliminary", "shadow",
                "transitional", "sandbox"):
        tiers = _tiers(
            f"The {mod} harbour programme depends on diesel "
            "generators. Diesel generators are prohibited in "
            "Scotland.", "dependency_prohibition")
        assert tiers and all(t != "P1" for t in tiers), mod
    # Modifier in object does not demote.
    assert "P1" in _tiers(
        "The harbour programme depends on diesel generators for "
        "pilot light power. Diesel generators are prohibited in "
        "Scotland.", "dependency_prohibition")


def test_defeater_paraphrases_and_scope():
    base = ("The harbour programme must open by 2030. "
            "The harbour programme cannot open before 2032. ")
    for d in ("The deadline was moved to 2035.",
              "The deadline was deferred.",
              "There is no deadline."):
        assert all(t != "P1" for t in _tiers(
            base + d, "timeline_deadline_availability")), d
    # v80 superseded: jurisdiction-scoped defeater does not demote unstated item.
    assert "P1" in _tiers(
        base + "The Norwegian deadline was abolished.",
        "timeline_deadline_availability")
    assert "P1" in _tiers(
        base + "Alpha's deadline was abolished.",
        "timeline_deadline_availability")
    # Clause-scoped negation.
    assert all(t != "P1" for t in _tiers(
        base + "The deadline was not abolished; it was extended "
        "to 2040.", "timeline_deadline_availability"))


def test_subjectless_exemption_no_demotion():
    assert "P1" in _tiers(
        "The harbour programme depends on diesel generators. "
        "Diesel generators are prohibited in Scotland. "
        "The programme is optional.", "dependency_prohibition")
    assert all(t != "P1" for t in _tiers(
        "The harbour programme depends on diesel generators. "
        "Diesel generators are prohibited in Scotland. "
        "The harbour programme is a backup scheme.",
        "dependency_prohibition"))


def test_natural_budget_p1_and_matched_flood():
    text = ("The ministry allocated £900 million to harbour "
            "renewal in Scotland in 2030. The harbour renewal "
            "budget is capped at £500 million in Scotland in 2030.")
    assert "P1" in _tiers(text, "budget_allocation_cap")
    fillers = " ".join(
        f"The capped sector{i} renewal programme allocated "
        f"£{2000 + i} million in 2030. Sector{i} renewal is "
        "capped at £500 million in 2030." for i in range(120))
    r = run_discovery([("d", text + " " + fillers)])
    assert r["analyst_queue"][0]["tier"] == "P1"
    dropped = r["analyst_queue_audit"][
        "budget_generation_truncated"]["dropped_allocation_claim_ids"]
    assert "d-C0001" not in dropped


def test_coverage_merged_synonyms_and_guillemets():
    r = run_discovery([("d",
        "Alpha requires 80 MW of grid capacity in Scotland in "
        "2030 and Beta needs 70 MW of grid capacity in Scotland "
        "in 2030.")])
    assert r["documents"]["d"]["diagnostics"][
        "extraction_coverage_complete"] is False
    r = run_discovery([("d",
        "«Alpha is exempt from the cap.» Alpha requires 100 MW "
        "of grid capacity in Scotland in 2030. Scotland grid "
        "capacity is capped at 50 MW in Scotland in 2030.")])
    assert r["documents"]["d"]["diagnostics"][
        "quoted_assertion_present"] is True
    r = run_discovery([("d",
        "Alpha's plan is published. Alpha requires 100 MW of "
        "grid capacity in Scotland in 2030. Scotland grid "
        "capacity is capped at 50 MW in Scotland in 2030.")])
    assert r["documents"]["d"]["diagnostics"][
        "quoted_assertion_present"] is False


def test_diagnostics_closed_schema():
    text = ("Alpha requires 600 MW of grid capacity in Scotland "
            "in 2030. Scotland grid capacity is capped at 500 MW "
            "in 2030.")
    r = run_discovery([("d", text)])
    br = run_bridge("d", text)
    typed = {t["proposition_id"]: t for t in br["typed_propositions"]}
    proof = [p for p in r["proof_objects"]
             if p["verdict"] == "proven_violated"][0]
    ctx = [c["quote"] for c in br["claims"]]
    assert verify_proof_object(proof, typed, ctx,
                               diagnostics=dict(CLEAN))["valid"]
    for bad in (dict(CLEAN, table_rows=5),
                dict(CLEAN, heading_assertion_texts=["Alpha "
                     "requires 80 MW"]),
                dict(CLEAN, reconstructed_claim_ids=["d-C9999"]),
                dict(CLEAN, coverage_note="quoted assertion")):
        assert not verify_proof_object(
            proof, typed, ctx, diagnostics=bad)["valid"], bad
