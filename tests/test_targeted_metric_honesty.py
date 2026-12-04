from evaluation.metrics import compute_metrics
from evaluation.trace import StageTrace


def test_targeted_proposal_experiment_does_not_claim_semantic_or_evidence_recall():
    trace = StageTrace("FIXTURE-1", "keep")
    trace.set_candidate_recall(True)
    trace.record_final(kept=True)
    result = compute_metrics([trace], {"FIXTURE-1": "keep"})
    assert result["summary"]["discovery_recall"] == 1.0
    assert result["summary"]["semantic_recall"] is None
    assert result["summary"]["evidence_recall"] is None
