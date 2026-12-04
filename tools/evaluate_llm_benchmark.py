"""Evaluate HorizonSeed LLM benchmark predictions against hidden gold.

Joins `predictions.jsonl` (from run_horizonseed_llm_benchmark.py) onto the
gold cases.jsonl on case_id and reports:

  * aggregate keep/reject precision, recall, F1;
  * per-finding-class precision / recall / F1;
  * false-positive-by-class taxonomy (where the pipeline KEPT but gold says
    reject) bucketed by predicted class and gold failure family;
  * evidence-grounding rate (fraction of kept predictions with a non-empty
    evidence quote);
  * API call counts and model usage (cost hooks).

Gold fields live ONLY in cases.jsonl and are never read by the runner.  This
script is the sole consumer that knows the gold labels.
"""
from __future__ import annotations

import argparse
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

BENCH = Path(os.environ.get("HORIZONSEED_BENCHMARK_ROOT", Path(__file__).resolve().parents[1] / "private_inputs"))
VALID_CLASSES = {"contradiction", "delivery_risk", "external_critique", "none"}


def load_jsonl(path: Path):
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def norm_keep(x) -> bool:
    d = str(x.get("decision", "reject")).lower()
    return d in {"keep", "positive", "found", "flag"}


def prf(tp, fp, fn):
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = 2 * prec * rec / max(prec + rec, 1e-12)
    return round(prec, 4), round(rec, 4), round(f1, 4)
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gold", type=Path, default=BENCH / "benchmark" / "cases.jsonl")
    ap.add_argument(
        "--predictions", type=Path,
        default=Path(__file__).resolve().parent / "predictions_llm.jsonl")
    ap.add_argument("--out", type=Path, default=None,
                    help="Optional evaluation.json path (default: prints only).")
    args = ap.parse_args()

    gold = {x["case_id"]: x for x in load_jsonl(args.gold)}
    pred = {x["case_id"]: x for x in load_jsonl(args.predictions)}
    if not gold:
        raise SystemExit(f"No gold cases in {args.gold}")
    if not pred:
        raise SystemExit(f"No predictions in {args.predictions}")

    rows = []
    for cid, g in gold.items():
        p = pred.get(cid)
        if p is None:
            p = {"decision": "reject", "finding_class": "none",
                 "n_findings": 0, "evidence_quotes": [], "api_calls": 0,
                 "model_usage": {}, "status": "missing"}
        gold_pos = g["gold_decision"] == "keep"
        pred_pos = norm_keep(p)
        pred_class = str(p.get("finding_class", "none"))
        if pred_class not in VALID_CLASSES:
            pred_class = "none"
        gold_class = g["expected_finding_class"]
        family = g.get("family", "")
        stype = g.get("source_type", "")
        evidence_ok = bool(p.get("evidence_quotes"))
        status = "dry_run" if p.get("dry_run") else str(p.get("status", "unknown")).strip().lower()
        rows.append({
            "case_id": cid, "status": status, "gold_pos": gold_pos, "pred_pos": pred_pos,
            "pred_class": pred_class, "gold_class": gold_class,
            "family": family, "source_type": stype, "evidence_ok": evidence_ok,
            "tp": int(gold_pos and pred_pos),
            "fp": int((not gold_pos) and pred_pos),
            "fn": int(gold_pos and not pred_pos),
            "tn": int((not gold_pos) and not pred_pos),
        })

    # Failed, timed-out and partial executions are not semantic negatives.
    # Retain them in the report, but calculate quality metrics only on complete runs.
    all_rows = rows
    rows = [r for r in all_rows if r["status"] in {"success", "ok"}]
    status_counts = Counter(r["status"] for r in all_rows)
    unevaluable_cases = [
        {"case_id": r["case_id"], "status": r["status"]}
        for r in all_rows if r["status"] not in {"success", "ok"}
    ]

    tp = sum(r["tp"] for r in rows)
    fp = sum(r["fp"] for r in rows)
    fn = sum(r["fn"] for r in rows)
    tn = sum(r["tn"] for r in rows)
    prec, rec, f1 = prf(tp, fp, fn)

    class_metrics = {}
    for cls in VALID_CLASSES:
        tp_c = sum(r["tp"] and r["pred_class"] == cls and r["gold_class"] == cls
                   for r in rows)
        fp_c = sum(r["fp"] and r["pred_class"] == cls for r in rows)
        # Missed positive: gold is this class but the pipeline either rejected it
        # or kept it under a different class.
        fn_c = sum(
            r["gold_pos"] and r["gold_class"] == cls
            and (not r["pred_pos"] or r["pred_class"] != cls) for r in rows)
        class_metrics[cls] = {
            "tp": tp_c, "fp": fp_c, "fn": fn_c,
            "precision": prf(tp_c, fp_c, fn_c)[0] if rows else None,
            "recall": prf(tp_c, fp_c, fn_c)[1] if rows else None,
            "f1": prf(tp_c, fp_c, fn_c)[2] if rows else None,
        }

    fp_by_class = defaultdict(Counter)
    fp_by_family = defaultdict(Counter)
    for r in rows:
        if r["fp"]:
            fp_by_class[r["pred_class"]][r["family"]] += 1
            fp_by_family[r["family"]][r["pred_class"]] += 1

    by_source = {}
    for stype in ("real_policy", "controlled_synthetic", "source_anchored"):
        sub = [r for r in rows if r["source_type"] == stype]
        if not sub:
            continue
        stp = sum(r["tp"] for r in sub)
        sfp = sum(r["fp"] for r in sub)
        sfn = sum(r["fn"] for r in sub)
        s_prec, s_rec, s_f1 = prf(stp, sfp, sfn)
        by_source[stype] = {
            "n": len(sub), "tp": stp, "fp": sfp, "fn": sfn,
            "precision": s_prec, "recall": s_rec, "f1": s_f1,
            "fpr": round(sfp / max(len(sub), 1), 4),
        }

    kept = [r for r in rows if r["pred_pos"]]
    quote_presence = (
        sum(r["evidence_ok"] for r in kept) / len(kept)
        if kept else None
    )

    meta_by_pred = list(pred.values())
    total_calls = sum(int(p.get("api_calls", 0) or 0) for p in meta_by_pred)
    model_usage = Counter()
    for p in meta_by_pred:
        for m, n in (p.get("model_usage") or {}).items():
            model_usage[m] += int(n)

    report = {
        "evaluation_status": (
            "no_evaluable_cases" if not rows else
            "partial" if unevaluable_cases else "complete"
        ),
        "cases": len(rows),
        "gold_cases": len(all_rows),
        "prediction_records": len(pred),
        "status_counts": dict(sorted(status_counts.items())),
        "unevaluable_cases": unevaluable_cases,
        "kept_predicted": len(kept),
        "gold_positives": sum(r["gold_pos"] for r in rows),
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": prec if rows else None,
        "recall": rec if rows else None,
        "f1": f1 if rows else None,
        "finding_class_accuracy": (
            round(sum(r["pred_class"] == r["gold_class"] for r in rows)
                  / len(rows), 4) if rows else None
        ),
        "by_finding_class": class_metrics,
        "fp_by_predicted_class": {k: dict(v) for k, v in sorted(fp_by_class.items())},
        "fp_by_gold_family": {k: dict(v) for k, v in sorted(fp_by_family.items())},
        "by_source_type": by_source,
        "evidence_quote_presence_rate": (
            round(quote_presence, 4) if quote_presence is not None else None
        ),
        "evidence_grounding_rate": None,
        "evidence_grounding_note": (
            "Not measured: a non-empty quote is not proof that the quote "
            "matches the source document."
        ),
        "missing_predictions": sorted(set(gold) - set(pred)),
        "extra_predictions": sorted(set(pred) - set(gold)),
        "api": {
            "total_calls": total_calls,
            "cases_with_calls": sum(1 for p in meta_by_pred
                                    if int(p.get("api_calls", 0) or 0) > 0),
            "model_usage": dict(model_usage),
            "note": "NVIDIA NIM free-tier; cost requires $/1k-token pricing.",
        },
    }

    out_txt = json.dumps(report, indent=2, ensure_ascii=False)
    print(out_txt)

    if args.out:
        args.out = Path(args.out)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(out_txt + "\n", encoding="utf-8")
        print(f"\nReport written to {args.out}")


if __name__ == "__main__":
    main()
