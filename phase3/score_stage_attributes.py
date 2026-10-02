"""Phase 3 pilot scorer: ID-level stage-attribute FN/FP for MSESG/HEALTH/DISASTER.

Case-level precision/recall (evaluate_llm_benchmark.py) collapses a document
into one bit, so a run that flags the right document for the wrong reason and a
run that flags it for the right reason score identically. This scorer works at
the granularity the adjudication actually happened at: one gold FINDING id per
claim, with a stage ATTRIBUTE per span. It reports, per case and overall:

  * FN  - a gold finding id the pipeline never produced;
  * FP  - a predicted finding that matches no gold finding id;
  * ATTR-FN / ATTR-FP - per stage attribute, whether the attribute survived
    into the matched finding's evidence and whether the class agrees.

Matching is deliberately conservative: a prediction only claims a gold id if
its evidence token-overlaps that gold finding's adjudicated span text. Two
different gold findings quoting the same sentence cannot both be claimed.

Read-only with respect to the corpus and the pipeline.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
GOLD = Path(os.environ.get("HORIZONSEED_STAGE_GOLD", REPO / "private_inputs" / "gold_corpus.jsonl"))
PRED = Path(os.environ.get("HORIZONSEED_STAGE_PREDICTIONS", REPO / "private_inputs" / "predictions.jsonl"))
DOCS = Path(os.environ.get("HORIZONSEED_STAGE_DOCS", REPO / "private_inputs" / "documents"))
OUT = Path(os.environ.get("HORIZONSEED_STAGE_OUT", REPO / "reports" / "stage_scores.json"))

# A gold span is only counted as reproduced when this fraction of its tokens
# actually appear in the prediction's evidence. Below this a prediction is
# paraphrasing around the finding, not reproducing it.
MATCH_THRESHOLD = 0.5

EVIDENCE_FIELDS = ("evidence_excerpt", "source_quote_a",
                   "source_quote_b", "description")


def norm(s: str) -> str:
    """Collapse formatting so PDF wrap artifacts don't defeat a match."""
    s = unicodedata.normalize("NFKC", str(s))
    s = s.replace("\u200a", "").replace("\u00a0", " ")
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2013", "-").replace("\u2014", "-")
    s = re.sub(r"[^a-z0-9]+", " ", s.lower())
    return " ".join(s.split())


def evidence_text(pf: dict) -> str:
    return norm(" ".join(str(pf.get(k, "") or "") for k in EVIDENCE_FIELDS))


def load_jsonl(p: Path):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def coverage(anchor_text: str, evidence: str) -> float:
    """Fraction of the gold span's tokens present in the prediction evidence."""
    gold_tokens = set(anchor_text.split())
    if not gold_tokens:
        return 0.0
    return len(gold_tokens & set(evidence.split())) / len(gold_tokens)


def main() -> None:
    if not PRED.exists():
        raise SystemExit(f"No predictions at {PRED}. Run the pilot first.")

    golds = {g["case_id"]: g for g in load_jsonl(GOLD) if g["status"] == "ADJUDICATED"}
    preds = {p["case_id"]: p for p in load_jsonl(PRED)}

    total_fn, total_fp, total_attr_fn, total_attr_fp = [], [], [], []
    per_case = {}

    for case_id, g in golds.items():
        doc = (DOCS / f"{case_id}.pipeline_doc.txt").read_text(encoding="utf-8")
        p = preds.get(case_id)
        pred_findings = (p or {}).get("predicted_findings", []) or []

        # Gold: finding id -> {role: normalized adjudicated text}
        gold_by_id = {}
        for f in g["findings"]:
            gold_by_id[f["finding_id"]] = {
                "label": f["label"],
                "roles": {s["role"]: norm(doc[s["start"]:s["end"]]) for s in f["spans"]},
            }

        # Greedy best-overlap assignment, one prediction per gold id.
        matched, pred_fp = {}, []
        pairs = []
        for pi, pf in enumerate(pred_findings):
            ev = evidence_text(pf)
            for gid, meta in gold_by_id.items():
                for role, txt in meta["roles"].items():
                    pairs.append((coverage(txt, ev), pi, gid, role))
        pairs.sort(reverse=True)
        used_p, used_g = set(), set()
        for ov, pi, gid, role in pairs:
            if ov < MATCH_THRESHOLD or pi in used_p or gid in used_g:
                continue
            used_p.add(pi)
            used_g.add(gid)
            matched[gid] = (pred_findings[pi], ov, role)

        fn_ids = [gid for gid in gold_by_id if gid not in matched]
        pred_fp = [pf for i, pf in enumerate(pred_findings) if i not in used_p]

        attr_fn, attr_fp = [], []
        for gid in fn_ids:
            for role in gold_by_id[gid]["roles"]:
                attr_fn.append([gid, role, "finding_not_produced"])
        for gid, (pf, ov, role) in matched.items():
            ev = evidence_text(pf)
            # Stage attribute: did every adjudicated stage survive into the
            # evidence the pipeline actually kept?
            for r, txt in gold_by_id[gid]["roles"].items():
                if coverage(txt, ev) < MATCH_THRESHOLD:
                    attr_fn.append([gid, r, "stage_absent_from_evidence"])
            got = str(pf.get("finding_class", "")).lower()
            want = gold_by_id[gid]["label"].lower()
            if got != want:
                attr_fp.append([gid, matched[gid][2], "finding_class", got, want])

        per_case[case_id] = {
            "status": (p or {}).get("status", "missing"),
            "api_calls": (p or {}).get("api_calls", 0),
            "elapsed_s": (p or {}).get("elapsed_s"),
            "n_gold_findings": len(gold_by_id),
            "n_pred_findings": len(pred_findings),
            "matched": {g: {"overlap": round(o, 3), "matched_role": r}
                        for g, (_, o, r) in matched.items()},
            "fn_ids": fn_ids,
            "fp": [{"title": f.get("title"), "finding_class": f.get("finding_class"),
                    "evidence": (f.get("evidence_excerpt") or "")[:160]} for f in pred_fp],
            "attr_fn": attr_fn,
            "attr_fp": attr_fp,
        }
        total_fn += [[case_id, x] for x in fn_ids]
        total_fp += [[case_id, f.get("title")] for f in pred_fp]
        total_attr_fn += [[case_id] + x for x in attr_fn]
        total_attr_fp += [[case_id] + x for x in attr_fp]

    # --- report --- #
    print("=" * 78)
    print("ID-LEVEL STAGE-ATTRIBUTE FN/FP  (pilot v4.3, unchanged run)")
    print("=" * 78)
    for cid, r in per_case.items():
        print(f"\n{cid}   status={r['status']}  calls={r['api_calls']}  "
              f"elapsed={r['elapsed_s']}s")
        print(f"  gold findings={r['n_gold_findings']}   "
              f"predicted findings={r['n_pred_findings']}   "
              f"matched={len(r['matched'])}")
        for gid, m in r["matched"].items():
            print(f"    TP        {gid}  (overlap {m['overlap']}, stage={m['matched_role']})")
        for gid in r["fn_ids"]:
            print(f"    ID-FN     {gid}")
        for f in r["fp"]:
            print(f"    ID-FP     {f['finding_class']!r}: {f['title']!r}")
            print(f"              evidence={f['evidence']!r}")
        for gid, role, why in r["attr_fn"]:
            print(f"    ATTR-FN   {gid} / {role}  ({why})")
        for gid, role, kind, got, want in r["attr_fp"]:
            print(f"    ATTR-FP   {gid} / {role}  {kind} predicted={got!r} gold={want!r}")

    n_ids = sum(r["n_gold_findings"] for r in per_case.values())
    tp = n_ids - len(total_fn)
    prec = tp / max(tp + len(total_fp), 1)
    rec = tp / max(n_ids, 1)
    print("\n" + "=" * 78)
    print(f"gold finding ids scored   : {n_ids}")
    print(f"ID TP / FN / FP           : {tp} / {len(total_fn)} / {len(total_fp)}")
    print(f"ID precision / recall / F1: {prec:.4f} / {rec:.4f} / "
          f"{(2 * prec * rec / max(prec + rec, 1e-12)):.4f}")
    print(f"stage-attribute FN        : {len(total_attr_fn)}")
    for x in total_attr_fn:
        print(f"    {x[0]} / {x[1]} / {x[2]}")
    print(f"stage-attribute FP        : {len(total_attr_fp)}")
    for x in total_attr_fp:
        print(f"    {x[0]} / {x[1]} / {x[2]}  predicted={x[4]!r} gold={x[5]!r}")

    out = OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "per_case": per_case,
        "totals": {"gold_ids": n_ids, "id_tp": tp, "id_fn": len(total_fn),
                   "id_fp": len(total_fp), "precision": round(prec, 4),
                   "recall": round(rec, 4),
                   "f1": round(2 * prec * rec / max(prec + rec, 1e-12), 4),
                   "attr_fn": total_attr_fn, "attr_fp": total_attr_fp},
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
