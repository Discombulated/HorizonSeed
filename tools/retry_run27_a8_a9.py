#!/usr/bin/env python3
"""Retry only Run 27 A8/A9 judge errors once, preserving attempt 1 verbatim.

The first adjudication artifact already contains the mechanical source-quote
verification. This retry reuses only those previously grounded quotes and the
same frozen candidate payload; it does not re-score or alter quote grounding.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

from openai import OpenAI
from score_run27_gold_quotes import judge_prompt

COMPARISON = Path("run27-six-call-comparison.json")
FIRST_AUDIT = Path("run27-gold-semantic-audit-v1.1.json")
GOLD_PATH = Path("tools/nds_gold_set_run27_v1.1.json")
OUTPUT = Path("run27-a8-a9-retry-reconciliation.json")
MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
EXPECTED = {"G1", "G2", "G3", "G4", "N1", "N2"}


def find_list(parsed):
    for key in ("findings", "insights", "candidates", "results"):
        if isinstance(parsed, dict) and isinstance(parsed.get(key), list):
            return parsed[key]
    return []


def main():
    key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not key:
        raise SystemExit("NVIDIA_API_KEY secret missing")
    experiment = json.loads(COMPARISON.read_text(encoding="utf-8"))
    first = json.loads(FIRST_AUDIT.read_text(encoding="utf-8"))
    goldset = json.loads(GOLD_PATH.read_text(encoding="utf-8"))
    gold, controls = goldset.get("gold", []), goldset.get("negative_controls", [])
    client = OpenAI(base_url="https://integrate.api.nvidia.com/v1",
                    api_key=key, timeout=180.0, max_retries=0)

    generation_call = next(
        c for c in experiment.get("calls", [])
        if c.get("arm") == "A_generic_four_class" and c.get("repeat") == 2
    )
    findings = find_list(generation_call.get("parsed_json"))
    if len(findings) < 2:
        raise SystemExit("Frozen Arm A repeat 2 does not contain A8 and A9")
    first_logs = {
        row.get("finding_index"): row
        for row in first.get("calls", [])
        if isinstance(row, dict)
        and row.get("arm") == "A_generic_four_class"
        and row.get("repeat") == 2
        and row.get("finding_index") in (1, 2)
    }
    if set(first_logs) != {1, 2}:
        raise SystemExit("Original adjudication artifact does not contain both A8/A9 first attempts")

    rows = []
    for index, candidate_id in ((1, "A8"), (2, "A9")):
        original = first_logs[index]
        grounded_quotes = original.get("grounded_source_quotes") or []
        if not grounded_quotes:
            raise SystemExit(f"{candidate_id} has no previously grounded source quotes; refusing judge retry")
        candidate = findings[index - 1]
        prompt = judge_prompt(candidate, grounded_quotes, gold, controls)
        prompt_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        original_prompt_hash = original.get("prompt_sha256")
        if original_prompt_hash and prompt_hash != original_prompt_hash:
            raise SystemExit(
                f"{candidate_id} retry prompt hash mismatch: "
                f"original={original_prompt_hash}, retry={prompt_hash}"
            )
        started = time.time()
        raw, parsed, error = "", None, None
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=6144,
                response_format={"type": "json_object"},
                extra_body={"chat_template_kwargs": {"enable_thinking": False}},
            )
            raw = response.choices[0].message.content or ""
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                raise ValueError("Judge response must be a JSON object")
            if parsed.get("overall_assessment") not in {
                "valid_finding", "unsupported_finding", "ambiguous"
            }:
                raise ValueError("Judge overall_assessment missing or invalid")
            decisions = parsed.get("decisions", [])
            got = {d.get("item_id") for d in decisions if isinstance(d, dict)}
            if got != EXPECTED:
                raise ValueError(
                    f"Judge output item IDs incomplete or unexpected: "
                    f"missing={sorted(EXPECTED-got)}, extra={sorted(got-EXPECTED)}"
                )
        except Exception as exc:
            error = {"type": type(exc).__name__, "message": str(exc)}

        second = {
            "model": MODEL,
            "temperature": 0.0,
            "max_tokens": 6144,
            "prompt_sha256": prompt_hash,
            "started_at_unix": started,
            "elapsed_seconds": round(time.time() - started, 3),
            "raw_response": raw,
            "parsed_response": parsed,
            "error": error,
            "status": "completed" if error is None else "retry_failed",
        }
        rows.append({
            "candidate_id": candidate_id,
            "candidate_title": candidate.get("title"),
            "candidate_source_quotes": original.get("candidate_source_quotes", []),
            "grounded_source_quotes_reused_from_attempt_1": grounded_quotes,
            "attempt_1": {
                "model": original.get("model"),
                "temperature": original.get("temperature"),
                "max_tokens": 4096,
                "prompt_sha256": original.get("prompt_sha256"),
                "error": original.get("error"),
                "raw_response": original.get("raw_response"),
                "parsed_response": original.get("parsed_response"),
                "elapsed_seconds": original.get("elapsed_seconds"),
            },
            "attempt_2": second,
            "retry_verdict": parsed.get("overall_assessment") if parsed and not error else None,
            "retry_decisions": parsed.get("decisions") if parsed and not error else None,
        })

    output = {
        "experiment": "run27_single_authorized_retry_a8_a9",
        "judge_model": MODEL,
        "attempts_per_candidate": 2,
        "retry_max_tokens": 6144,
        "source_quote_grounding": "reused unchanged from the original mechanically verified adjudication artifact",
        "rows": rows,
        "note": "Attempt 1 is preserved verbatim. Attempt 2 is the sole authorized retry. No further retry is permitted.",
    }
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "output": str(OUTPUT),
        "results": [{"candidate": r["candidate_id"],
                     "status": r["attempt_2"]["status"],
                     "verdict": r["retry_verdict"]} for r in rows],
    }, indent=2))


if __name__ == "__main__":
    main()
