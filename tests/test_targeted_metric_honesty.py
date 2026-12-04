from evaluation.metrics import compute_metrics
from evaluation.trace import StageTrace


def test_targeted_proposal_experiment_does_not_claim_semantic_or_evidence_recall():
    trace = StageTrace("FIXTURE-1", "keep")
    trace.set_candidate_recall(True)
    trace.record_guarded_proposal_result(kept=True)
    result = compute_metrics([trace], {"FIXTURE-1": "keep"})
    assert result["summary"]["discovery_recall"] == 1.0
    assert result["summary"]["semantic_recall"] is None
    assert result["summary"]["evidence_recall"] is None
    assert "guarded_proposal_precision" in result["summary"]
    assert "guarded_proposal_recall" in result["summary"]
    assert "guarded_proposal_f1" in result["summary"]
    assert "hard_negative_rejection_rate" in result["summary"]
    assert "final_precision" not in result["summary"]
    assert "final_recall" not in result["summary"]
    assert trace.to_dict()["guarded_proposal_kept"] is True
    assert "final_kept" not in trace.to_dict()



def test_discovery_and_guarded_proposal_recall_are_separate_stages():
    trace = StageTrace("FIXTURE-2", "keep")
    trace.set_candidate_recall(True)
    trace.record_guarded_proposal_result(kept=False, discovery_hit=True)
    result = compute_metrics([trace], {"FIXTURE-2": "keep"})
    assert result["summary"]["discovery_recall"] == 1.0
    assert result["summary"]["guarded_proposal_recall"] == 0.0
