"""34-case targeted experiment runner for HorizonSeed v4.

Tests the heterogeneous candidate-proposal layer on a carefully chosen subset:
  - 13 source-anchored positives (ANCHOR-001..025 odd)
  - 8 known true contradictions (SYN-001..008)
  - 3 persistent false negatives (SYN-014, SYN-015, SYN-026)
  - 10 hard negatives (real-policy trajectory pairs)

NO LLM calls - purely deterministic proposers + merge + recall measurement.
"""
from __future__ import annotations

import re
import sys
import time
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from candidate_proposals import (
    CandidateProposal,
    NUMERIC,
    LEXICAL,
    ENTITY,
)
from candidate_proposals.numeric import numeric_propose
from candidate_proposals.lexical import lexical_propose
from candidate_proposals.entity import entity_propose
from candidate_merge import merge_proposals
from evaluation.trace import StageTrace, trace_list_to_jsonl
from evaluation.metrics import compute_metrics

DEFAULT_GOLD = Path(os.environ.get("HORIZONSEED_TARGETED_GOLD", REPO / "private_inputs" / "gold" / "cases_gold.jsonl"))

ANCHOR_IDS = [f"ANCHOR-{n:03d}" for n in (1,3,5,7,9,11,13,15,17,19,21,23,25)]
SYN_CONTRADICTION_IDS = [f"SYN-{n:03d}" for n in range(1, 9)]
PERSISTENT_MISS_IDS = ["SYN-014", "SYN-015", "SYN-026"]
HARD_NEGATIVE_IDS = [
    "REAL-BR-001", "REAL-EU-CL-001",
    "SYN-012", "SYN-017", "SYN-019", "SYN-020",
    "SYN-021", "SYN-022",
    "ANCHOR-008", "ANCHOR-016",
]
def build_document(row: dict) -> str:
    claim_a = str(row.get("claim_a", "")).strip()
    claim_b = str(row.get("claim_b", "")).strip()
    return f"{claim_a}\n{claim_b}"


def _token_set(text: str) -> Set[str]:
    return set(re.findall(r"\b[a-z0-9]{3,}\b", (text or "").lower()))


def _jaccard_sim(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _proposal_matches_gold(
    prop: CandidateProposal,
    gold_claim_a: str,
    gold_claim_b: str,
    jaccard_threshold: float = 0.30,
) -> bool:
    gold_a = _token_set(gold_claim_a)
    gold_b = _token_set(gold_claim_b)
    if not gold_a or not gold_b:
        return False
    prop_a = _token_set(prop.claim_a_text)
    prop_b = _token_set(prop.claim_b_text)
    fwd = (_jaccard_sim(prop_a, gold_a) >= jaccard_threshold
           and _jaccard_sim(prop_b, gold_b) >= jaccard_threshold)
    rev = (_jaccard_sim(prop_a, gold_b) >= jaccard_threshold
           and _jaccard_sim(prop_b, gold_a) >= jaccard_threshold)
    return fwd or rev


def run_case(row: dict, proposers: Optional[List[str]] = None) -> StageTrace:
    case_id = row["case_id"]
    gold_decision = row.get("gold_decision", "discard")
    gold_claim_a = str(row.get("claim_a", ""))
    gold_claim_b = str(row.get("claim_b", ""))
    trace = StageTrace(case_id, gold_decision)
    document = build_document(row)
    if proposers is None:
        proposers = [NUMERIC, LEXICAL, ENTITY]
    all_proposals: List[CandidateProposal] = []
    proposer_fns = {
        NUMERIC: numeric_propose,
        LEXICAL: lexical_propose,
        ENTITY: entity_propose,
    }
    for pname in proposers:
        fn = proposer_fns[pname]
        try:
            props = fn(document, document_id=case_id)
            trace.record_proposer(pname, n_proposals=len(props))
            all_proposals.extend(props)
        except Exception as exc:
            trace.record_proposer(pname, n_proposals=0, error=str(exc))
    merged = merge_proposals(all_proposals)
    trace.record_stage("candidate_merge", n_candidates=len(merged),
                       total_raw=len(all_proposals))

    # Apply structural guards (trajectory / dimension / scope). These reject
    # clearly-wrong candidates WITHOUT deciding a genuine contradiction.
    from candidate_proposals.guards import should_reject
    guarded: List[CandidateProposal] = []
    rejected = 0
    for p in merged:
        reject, flags = should_reject(p)
        if reject:
            rejected += 1
        else:
            guarded.append(p)
    trace.record_stage("structural_guards", n_kept=len(guarded),
                       n_rejected=rejected)
    merged = guarded

    if gold_decision == "keep":
        hit = any(_proposal_matches_gold(p, gold_claim_a, gold_claim_b)
                  for p in merged)
        # This experiment measures proposal discovery only. Semantic and
        # evidence recall remain explicitly unmeasured; copying the same
        # proposal-match boolean into all three metrics was false precision.
        trace.set_candidate_recall(hit)
        trace.record_final(kept=hit)
    else:
        trace.record_final(kept=len(merged) > 0)
    return trace
def run_experiment(gold_path: Path,
                   case_ids: Optional[List[str]] = None) -> Dict[str, Any]:
    all_rows = {}
    with gold_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                row = json.loads(line)
                all_rows[row["case_id"]] = row
    if case_ids is None:
        case_ids = (ANCHOR_IDS + SYN_CONTRADICTION_IDS
                    + PERSISTENT_MISS_IDS + HARD_NEGATIVE_IDS)
    valid_ids = [cid for cid in case_ids if cid in all_rows]
    missing = [cid for cid in case_ids if cid not in all_rows]
    if missing:
        print(f"  WARNING: {len(missing)} case(s) not in gold: {missing}")
    print(f"  Running {len(valid_ids)} cases (+{len(missing)} missing) ...")
    traces: List[StageTrace] = []
    gold_map: Dict[str, str] = {}
    t0 = time.time()
    for i, cid in enumerate(valid_ids):
        row = all_rows[cid]
        gold_map[cid] = row.get("gold_decision", "discard")
        trace = run_case(row)
        traces.append(trace)
        if (i + 1) % 10 == 0 or i == len(valid_ids) - 1:
            print(f"    [{i+1}/{len(valid_ids)}] {cid} ({time.time()-t0:.1f}s)")
    metrics = compute_metrics(traces, gold_map)
    metrics["missing_cases"] = missing
    metrics["elapsed_seconds"] = round(time.time() - t0, 2)
    metrics["trace_list"] = traces
    return metrics


def print_scorecard(metrics: Dict[str, Any]) -> None:
    s = metrics["summary"]
    def pct(value):
        return "N/A (not measured)" if value is None else f"{value:.1%}"
    print()
    print("=" * 60)
    print("  HORIZONSEED v4 - 34-CASE TARGETED EXPERIMENT RESULTS")
    print("=" * 60)
    print(f"  Cases evaluated:  {s['n_cases']}")
    print(f"    Positives:      {s['n_positives']}")
    print(f"    Negatives:      {s['n_negatives']}")
    print()
    print("  -- DISCOVERY (proposer layer) --")
    print(f"  Discovery recall: {s['discovery_recall']:.1%}  "
          f"{'OK' if s['discovery_recall'] >= 0.90 else 'MISS'} (all targets >=90%)")
    print(f"  Contradiction rec:{s['contradiction_discovery_recall']:.1%}  "
          f"(excl. delivery/external)"
          f"  {'OK' if s['contradiction_discovery_recall'] >= 0.90 else 'MISS'} (target >=90%)")
    print(f"  Candidate prec:   {s['candidate_precision']:.1%}  "
          f"{'OK' if s['candidate_precision'] >= 0.60 else 'MISS'} (no-false-proposal rate on hard negatives >=60%)")
    print()
    print("  -- FINAL (end-to-end) --")
    print(f"  Final precision:  {s['final_precision']:.1%}  "
          f"{'OK' if s['final_precision'] >= 0.90 else 'MISS'} (target >=90%)")
    print(f"  Final recall:     {s['final_recall']:.1%}  "
          f"{'OK' if s['final_recall'] >= 0.75 else 'MISS'} (target >=75%)")
    print(f"  F1:               {s['f1']:.1%}")
    print("=" * 60)
    ps = metrics.get("proposer_stats", {})
    if ps:
        print()
        print("  -- PER-PROPOSER BREAKDOWN --")
        for pname, st in sorted(ps.items()):
            print(f"  {pname:25s}  proposals={st['total_proposals']:3d}  "
                  f"cases={st['cases_proposed']:3d}  "
                  f"(pos={st['positive_proposals']}, neg={st['negative_proposals']})")
    print()
    print("  -- FALSE NEGATIVE DETAIL --")
    for t in metrics.get("trace_list", []):
        if t.gold_decision == "keep" and not t.final_kept:
            props = {p: t._proposer_counts.get(p, 0)
                     for p in [NUMERIC, LEXICAL, ENTITY]}
            print(f"  FN {t.case_id:15s}  props={props}")
    print()


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--cases", nargs="*", default=None)
    args = ap.parse_args()
    metrics = run_experiment(args.gold, case_ids=args.cases)
    print_scorecard(metrics)
    if args.out:
        traces = metrics.pop("trace_list", [])
        trace_list_to_jsonl(traces, str(args.out))
        summary = {k: v for k, v in metrics.items() if k != "trace_list"}
        with open(str(args.out) + ".summary.json", "w") as f:
            json.dump(summary, f, indent=2, default=str)
        print(f"  Traces:  {args.out}")
        print(f"  Summary: {args.out}.summary.json")


if __name__ == "__main__":
    main()
