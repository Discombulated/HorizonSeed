"""Evaluation metrics for HorizonSeed v4 candidate-proposal experiments.

Introduces three diagnostic recall axes as specified in the v4 design doc:

1. **Discovery recall** — did any proposer produce the correct claim pair?
   (candidate recall; measures proposer layer quality)
2. **Semantic recall** — after the relation engine decides the relationship,
   did we get it right? (measures the reasoning gate)
3. **Evidence recall** — did the evidence/provenance survive to the final card?
   (measures grounding robustness)
4. **Guarded proposal recall/precision** — proposals that survive this experiment's structural guards; not full-engine end-to-end metrics.

Also reports **hard-negative rejection rate** = fraction of hard-negative cases
correctly rejected by the structural proposal guards.

Usage::

    metrics = compute_metrics(traces, gold_map)
    print(metrics["summary"])
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from evaluation.trace import StageTrace


def compute_metrics(
    traces: List[StageTrace],
    gold_map: Dict[str, str],  # case_id -> "keep" | "reject"/"discard"
) -> Dict[str, Any]:
    """Compute proposal-layer metrics; semantic and evidence stages are not run here."""
    def _is_keep(v: str) -> bool:
        return (v or "").lower() in {"keep", "positive", "found", "flag"}
    positives = [t for t in traces if _is_keep(gold_map.get(t.case_id, ""))]
    negatives = [t for t in traces if not _is_keep(gold_map.get(t.case_id, ""))]

    # --- Discovery recall (candidate recall) ---
    disc_true = sum(1 for t in positives if t._candidate_recall)
    disc_total = len(positives) if positives else 0
    discovery_recall = disc_true / disc_total if disc_total else 0.0

    # --- Contradiction-targeted discovery recall ---
    # The 3 persistent misses (SYN-014/015/026) are delivery_risk / external
    # critique, not internal contradictions.  Reporting recall only over the
    # contradiction positives isolates the discoverer's performance on the
    # exact failure mode it was built for.
    cont_pos = [t for t in positives
                if not t.case_id.startswith("SYN-014")
                and not t.case_id.startswith("SYN-015")
                and not t.case_id.startswith("SYN-026")]
    cont_true = sum(1 for t in cont_pos if t._candidate_recall)
    cont_disc_recall = (cont_true / len(cont_pos)) if cont_pos else 0.0

    # --- Semantic recall (only cases explicitly adjudicated at this stage) ---
    semantic_cases = [
        t for t in positives
        if t._candidate_recall and t._semantic_recall is not None
    ]
    sem_true = sum(1 for t in semantic_cases if t._semantic_recall is True)
    semantic_recall = sem_true / len(semantic_cases) if semantic_cases else None

    # --- Evidence recall (only cases explicitly adjudicated at this stage) ---
    evidence_cases = [
        t for t in positives
        if t._semantic_recall is True and t._evidence_recall is not None
    ]
    ev_true = sum(1 for t in evidence_cases if t._evidence_recall is True)
    evidence_recall = ev_true / len(evidence_cases) if evidence_cases else None

    # This experiment stops at the guarded proposal layer. It does not run
    # semantic relation adjudication, evidence adjudication or the full engine.
    proposal_tp = sum(1 for t in positives if t.guarded_proposal_kept)
    guarded_proposal_recall = proposal_tp / disc_total if disc_total else 0.0
    all_kept = [t for t in traces if t.guarded_proposal_kept]
    guarded_proposal_precision = proposal_tp / len(all_kept) if all_kept else 0.0

    # Fraction of hard negatives correctly rejected by the proposal guards.
    neg_falsely_proposed = sum(1 for t in negatives if t.guarded_proposal_kept)
    neg_total = len(negatives) if negatives else 0
    hard_negative_rejection_rate = (
        (neg_total - neg_falsely_proposed) / neg_total if neg_total else 0.0
    )

    guarded_proposal_f1 = (
        2 * guarded_proposal_precision * guarded_proposal_recall
        / (guarded_proposal_precision + guarded_proposal_recall)
        if (guarded_proposal_precision + guarded_proposal_recall) > 0 else 0.0
    )

    # --- Per-proposer breakdown ---
    proposer_stats: Dict[str, Dict[str, Any]] = {}
    for t in traces:
        for pname, count in t._proposer_counts.items():
            if pname not in proposer_stats:
                proposer_stats[pname] = {
                    "total_proposals": 0,
                    "cases_proposed": 0,
                    "positive_proposals": 0,
                    "negative_proposals": 0,
                }
            proposer_stats[pname]["total_proposals"] += count
            proposer_stats[pname]["cases_proposed"] += 1
            if gold_map.get(t.case_id) == "keep":
                proposer_stats[pname]["positive_proposals"] += count
            else:
                proposer_stats[pname]["negative_proposals"] += count

    summary = {
        "n_cases": len(traces),
        "n_positives": len(positives),
        "n_negatives": len(negatives),
        "discovery_recall": round(discovery_recall, 4),
        "contradiction_discovery_recall": round(cont_disc_recall, 4),
        "semantic_recall": round(semantic_recall, 4) if semantic_recall is not None else None,
        "evidence_recall": round(evidence_recall, 4) if evidence_recall is not None else None,
        "guarded_proposal_recall": round(guarded_proposal_recall, 4),
        "guarded_proposal_precision": round(guarded_proposal_precision, 4),
        "guarded_proposal_f1": round(guarded_proposal_f1, 4),
        "hard_negative_rejection_rate": round(hard_negative_rejection_rate, 4),
    }

    return {
        "summary": summary,
        "proposer_stats": proposer_stats,
        "per_case": [t.to_dict() for t in traces],
    }
