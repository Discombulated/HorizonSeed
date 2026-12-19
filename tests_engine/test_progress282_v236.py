"""v236: unified proof eligibility + performance contract."""
from horizonseed_engine import run_bridge, run_discovery
from horizonseed_engine.analyst_queue import build_analyst_queue

BASE = ("Alpha requires 60 MW of grid power capacity in Scotland in 2027. "
        "Grid power capacity is capped at 50 MW in Scotland in 2027.")
DEFECTIVE = BASE + "*\n* Alpha is exempt from the cap."


def test_clean_doc_proven_everywhere():
    assert [p["verdict"] for p in run_bridge("d", BASE)["proof_objects"]] == ["proven_violated"]
    r = run_discovery([("d1", BASE)])
    assert [p["verdict"] for p in r["proof_objects"]] == ["proven_violated"]
    assert any(q["classification"] == "PROVEN" for q in r["analyst_queue"])
    assert r["proof_eligibility"]["all_documents_gate_pass"] is True


def test_defective_doc_demoted_everywhere():
    b = run_bridge("d", DEFECTIVE)
    assert b["fidelity_gate"]["gate_pass"] is False
    assert "proven_violated" not in [p["verdict"] for p in b["proof_objects"]]
    r = run_discovery([("d1", DEFECTIVE)])
    assert "proven_violated" not in [p["verdict"] for p in r["proof_objects"]]
    assert not any(q["classification"] == "PROVEN" for q in r["analyst_queue"])
    assert r["proof_eligibility"]["proofs"]["demoted_proofs"] or \
        r["proof_objects"][0]["verdict"] == "potential_violation"


def test_defective_second_doc_blocks_context_closure():
    r = run_discovery([("d1", BASE), ("d2", "Notes.*\n* The cap does not apply.")])
    assert "proven_violated" not in [p["verdict"] for p in r["proof_objects"]]
    assert not any(q["classification"] == "PROVEN" for q in r["analyst_queue"])


def test_standalone_queue_without_gates_demotes():
    br = run_bridge("d1", BASE)
    q, audit = build_analyst_queue(br["claims"], br["typed_propositions"],
                                   [], [], br["proof_objects"])
    assert not any(i["classification"] == "PROVEN" for i in q)
    q2, _ = build_analyst_queue(br["claims"], br["typed_propositions"],
                                [], [], br["proof_objects"],
                                fidelity_gates={"d1": br["fidelity_gate"]})
    assert any(i["classification"] == "PROVEN" for i in q2)


def test_verification_budget_audited_not_silent():
    txt = " ".join(
        f"Programme{i} requires {60+i} MW of grid capacity in Scotland in 2030."
        for i in range(30)) + " Grid capacity is capped at 50 MW in Scotland in 2030."
    r = run_discovery([("d", txt)], max_proof_verifications=5)
    assert len(r["proof_objects"]) == 5
    assert r["proof_objects_truncated"] > 0
    assert r["candidate_audit"]["coverage_complete"] is False
    assert r["parameters"]["max_proof_verifications"] == 5
