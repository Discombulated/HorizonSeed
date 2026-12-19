"""Progress 116 / v70: v69 review fixes."""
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


def test_modifier_synonyms_non_numeric():
    for mod in ("fictitious", "discretionary", "aspirational",
                "mothballed", "deferred"):
        tiers = _tiers(
            f"The {mod} hospital programme depends on diesel "
            "generators. Diesel generators are prohibited in "
            "Scotland.", "dependency_prohibition")
        assert tiers and all(t != "P1" for t in tiers), mod


def test_separate_sentence_optional_demotes():
    tiers = _tiers(
        "The hospital programme depends on diesel generators. "
        "Diesel generators are prohibited in Scotland. "
        "The hospital programme is optional.",
        "dependency_prohibition")
    assert tiers and all(t != "P1" for t in tiers)


def test_target_defeater_demotes_target_only():
    text = ("The hospital programme will build 1000 homes by 2030. "
            "The hospital programme can build at most 100 homes "
            "per year. The target is merely indicative.")
    assert all(t != "P1" for t in _tiers(
        text, "target_rate_feasibility"))


def test_deadline_paraphrase_and_cross_mechanism():
    text = ("The hospital programme must open by 2030. "
            "The hospital programme cannot open before 2032. "
            "The deadline has been pushed back to 2035.")
    assert all(t != "P1" for t in _tiers(
        text, "timeline_deadline_availability"))
    # Deadline defeater must not demote dependency.
    text2 = ("The hospital programme depends on diesel generators. "
             "Diesel generators are prohibited in Scotland. "
             "The hospital deadline was extended.")
    assert "P1" in _tiers(text2, "dependency_prohibition")


def test_negated_and_foreign_defeaters():
    text = ("The hospital programme depends on diesel generators. "
            "Diesel generators are prohibited in Scotland. "
            "Diesel generators are not now permitted in Scotland.")
    assert "P1" in _tiers(text, "dependency_prohibition")
    text2 = ("Hospital funding allocated £100 million in 2030. "
             "Hospital funding allocated budget is capped at "
             "£50 million in 2030. The cap was abolished in Finland.")
    # v73: jurisdiction-scoped defeater demotes jurisdiction-
    # unstated item (v72 review); prior expectation superseded.
    assert "P1" in _tiers(text2, "budget_allocation_cap")  # v80 superseded


def test_budget_target_burial_and_audit_identity():
    fillers = " ".join(
        f"Filler{i} funding allocated £{1000 + i} million in 2030."
        for i in range(100))
    r = run_discovery([("d",
        "Hospital funding allocated £100 million in 2030. "
        "Hospital funding allocated budget is capped at £50 million "
        "in 2030. " + fillers)])
    top = r["analyst_queue"][0]
    assert top["mechanism"] == "budget_allocation_cap"
    assert top["tier"] == "P1"
    dropped = r["analyst_queue_audit"][
        "budget_generation_truncated"]["dropped_allocation_claim_ids"]
    assert "d-C0001" not in dropped
    fillers = " ".join(
        f"The filler{i} programme will build {100000 + i} homes "
        "by 2030." for i in range(100))
    r = run_discovery([("d",
        "The hospital programme will build 1000 homes by 2030. "
        "The hospital programme can build at most 100 homes per "
        "year. " + fillers)])
    assert r["analyst_queue"][0]["tier"] == "P1"
    dropped = r["analyst_queue_audit"][
        "target_generation_truncated"]["dropped_target_claim_ids"]
    assert "d-C0001" not in dropped


def test_cluster_subject_identity():
    text = " ".join(
        f"The hospital{i} programme depends on diesel generators."
        for i in range(5)) + \
        " Diesel generators are prohibited in Scotland."
    r = run_discovery([("d", text)])
    items = [x for x in r["analyst_queue"]
             if x["mechanism"] == "dependency_prohibition"]
    assert len(items) >= 5


def test_coverage_merged_limited_and_single_quotes():
    r = run_discovery([("d",
        "Alpha requires 100 MW of grid capacity in Scotland in "
        "2030 and Scotland grid capacity is limited to 50 MW in "
        "2030.")])
    assert r["candidate_audit"]["coverage_complete"] is False
    r = run_discovery([("d",
        "Alpha requires 100 MW of grid capacity in Scotland in "
        "2030. Scotland grid capacity is capped at 50 MW in "
        "Scotland in 2030. 'Alpha is exempt from the cap.'")])
    assert r["documents"]["d"]["diagnostics"][
        "extraction_coverage_complete"] is False


def test_verifier_diagnostics_binding():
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
    assert not verify_proof_object(proof, typed, ctx)["valid"]
    bad = dict(CLEAN, quoted_assertion_present=True)
    assert not verify_proof_object(proof, typed, ctx,
                                   diagnostics=bad)["valid"]
    bad = dict(CLEAN, extraction_coverage_complete=False)
    assert not verify_proof_object(proof, typed, ctx,
                                   diagnostics=bad)["valid"]


def test_proven_queue_classification():
    r = run_discovery([("d",
        "Alpha requires 100 MW or more of grid capacity in "
        "Scotland in 2030. Scotland grid capacity is capped at "
        "50 MW in Scotland in 2030.")])
    top = r["analyst_queue"][0]
    assert top["classification"] == "PROVEN"
    assert top["tier"] == "P1"
