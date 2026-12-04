"""The targeted runner must measure discovery before and after guards separately."""
from types import SimpleNamespace

import evaluation.run_targeted as targeted


def test_run_case_records_raw_discovery_and_guarded_survival_separately(monkeypatch):
    proposal = SimpleNamespace(
        claim_a_text="Claim A", claim_b_text="Claim B",
        proposal_id="proposal-1", source_document_id="fixture",
        proposer="fixture", proposal_score=1.0,
        claim_a_span=(0, 1), claim_b_span=(2, 3), features={},
    )
    monkeypatch.setattr(targeted, "numeric_propose", lambda *a, **k: [])
    monkeypatch.setattr(targeted, "lexical_propose", lambda *a, **k: [])
    monkeypatch.setattr(targeted, "entity_propose", lambda *a, **k: [])
    monkeypatch.setattr(targeted, "merge_proposals", lambda proposals: [proposal])
    monkeypatch.setattr(targeted, "_proposal_matches_gold", lambda *a, **k: True)
    import candidate_proposals.guards as guards
    monkeypatch.setattr(guards, "should_reject", lambda proposal: (True, ["fixture_guard"]))

    trace = targeted.run_case({
        "case_id": "FIXTURE-3", "gold_decision": "keep",
        "claim_a": "Claim A", "claim_b": "Claim B",
    })

    assert trace._candidate_recall is True
    assert trace.guarded_proposal_kept is False
