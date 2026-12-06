#!/usr/bin/env python3
"""Prepare and reconcile the single authorized retry for Run 27 A8 and A9."""
import json
from pathlib import Path

SOURCE_CALLS = Path("run27-six-call-comparison.json")
FIRST_AUDIT = Path("run27-gold-semantic-audit-v1.1.json")
FILTERED = Path("run27-a8-a9-retry-input.json")
RETRY_AUDIT = Path("run27-a8-a9-retry-audit.json")
OUTPUT = Path("run27-a8-a9-retry-reconciliation.json")


def main():
    experiment = json.loads(SOURCE_CALLS.read_text(encoding="utf-8"))
    first = json.loads(FIRST_AUDIT.read_text(encoding="utf-8"))
    selected = []
    for call in experiment.get("calls", []):
        if call.get("arm") != "A_generic_four_class" or call.get("repeat") != 2:
            continue
        parsed = call.get("parsed_json") or {}
        findings = parsed.get("insights") or parsed.get("findings") or parsed.get("candidates") or []
        if not isinstance(findings, list):
            raise SystemExit("Repeat-2 Arm A output has no findings list")
        # A8 and A9 are findings 1 and 2 of Arm A repeat 2 in the frozen order.
        if len(findings) < 2:
            raise SystemExit("Frozen Arm A repeat 2 does not contain A8 and A9")
        list_key = next((key for key in ("findings", "insights", "candidates", "results")
                         if isinstance(parsed.get(key), list)), None)
        if list_key is None:
            raise SystemExit("Could not identify candidate list key in frozen response")
        selected.append({**call, "parsed_json": {**parsed, list_key: findings[:2]}})
    if len(selected) != 1:
        raise SystemExit(f"Expected exactly one frozen call containing A8/A9; got {len(selected)}")
    FILTERED.write_text(json.dumps({"manifest": experiment.get("manifest", {}),
                                    "calls": selected}, ensure_ascii=False, indent=2),
                        encoding="utf-8")

    retry = json.loads(RETRY_AUDIT.read_text(encoding="utf-8"))
    first_logs = [x for x in first.get("calls", [])
                  if isinstance(x, dict) and x.get("arm") == "A_generic_four_class"
                  and x.get("repeat") == 2 and x.get("finding_index") in (1, 2)]
    retry_logs = [x for x in retry.get("calls", [])
                  if isinstance(x, dict) and x.get("arm") == "A_generic_four_class"
                  and x.get("repeat") == 2 and x.get("finding_index") in (1, 2)]
    if len(first_logs) != 2 or len(retry_logs) != 2:
        raise SystemExit(f"Expected two original and two retry attempts; got {len(first_logs)} and {len(retry_logs)}")

    rows = []
    selected_parsed = selected[0].get("parsed_json") or {}
    selected_findings = next(
        (selected_parsed.get(key) for key in ("findings", "insights", "candidates", "results")
         if isinstance(selected_parsed.get(key), list)), []
    )
    for idx, candidate_id in ((1, "A8"), (2, "A9")):
        original = next(x for x in first_logs if x["finding_index"] == idx)
        second = next(x for x in retry_logs if x["finding_index"] == idx)
        rows.append({
            "candidate_id": candidate_id,
            "candidate_title": selected_findings[idx - 1].get("title"),
            "attempt_1": {
                "model": original.get("model"), "error": original.get("error"),
                "raw_response": original.get("raw_response"),
                "parsed_response": original.get("parsed_response"),
                "elapsed_seconds": original.get("elapsed_seconds"),
            },
            "attempt_2": {
                "model": second.get("model"), "error": second.get("error"),
                "raw_response": second.get("raw_response"),
                "parsed_response": second.get("parsed_response"),
                "elapsed_seconds": second.get("elapsed_seconds"),
            },
            "retry_verdict": second.get("parsed_response", {}).get("overall_assessment")
                if isinstance(second.get("parsed_response"), dict) else None,
            "retry_status": "completed" if not second.get("error") else "retry_failed",
        })
    output = {
        "experiment": "run27_single_authorized_retry_a8_a9",
        "first_attempt_source": "horizonseed-run27-adjudication-v1.1",
        "retry_judge": retry.get("judge"),
        "attempts_per_candidate": 2,
        "rows": rows,
        "note": "Attempt 1 is preserved verbatim. Attempt 2 is the sole authorized retry. No further retry is permitted by this protocol.",
    }
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(OUTPUT), "candidates": [r["candidate_id"] for r in rows],
                      "retry_statuses": [r["retry_status"] for r in rows]}))


if __name__ == "__main__":
    main()
