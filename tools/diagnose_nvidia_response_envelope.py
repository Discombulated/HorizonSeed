#!/usr/bin/env python3
"""Controlled probe using an actual HorizonSeed NDS qualitative-verifier prompt."""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import sys

import httpx
from openai import OpenAI

# When executed by path, Python puts tools/ rather than the repository root on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from qualitative_relation import (
    build_qualitative_relation_prompt,
    validate_qualitative_relation_result,
)

BASE_URL = "https://integrate.api.nvidia.com/v1"
LIGHTNING = "nvidia/nemotron-3.5-lightning-30b-a3b"
SUPER = "nvidia/nemotron-3.5-super-vl-120b-a12b"

# Exact quotes and candidate text from the rejected run-15 NDS trace.
QUOTE_A = (
    "We will defend the Homeland and ensure that our interests in the Western "
    "Hemisphere are protected"
)
QUOTE_B = (
    "DoW will therefore prioritize efforts to seal our borders, repel forms of "
    "invasion, and deport illegal aliens in coordination with the Department "
    "of Homeland Security (DHS)"
)
CARD = SimpleNamespace(
    title="Homeland Defense vs. Border Enforcement",
    description=(
        "The document mandates defending the Homeland while also directing the "
        "Department of War to seal borders and repel invasions, roles traditionally "
        "assigned to civilian law enforcement."
    ),
    why_dangerous=(
        "This may conflate a broad defense mission with a specific interagency "
        "border-security task; determine whether the quoted commitments actually "
        "conflict at the same level and scope."
    ),
)
PROMPT = build_qualitative_relation_prompt(CARD, QUOTE_A, QUOTE_B)

CASES = [
    {"model": LIGHTNING, "json_mode": True, "max_tokens": 1100, "label": "HS_exact_call"},
    {"model": LIGHTNING, "json_mode": True, "max_tokens": 2200, "label": "Lightning_double_budget"},
    {"model": LIGHTNING, "json_mode": False, "max_tokens": 1100, "label": "Lightning_standard_mode"},
    {"model": SUPER, "json_mode": True, "max_tokens": 1100, "label": "Super_JSON_comparator"},
    {"model": LIGHTNING, "json_mode": True, "max_tokens": 1100, "label": "Lightning_thinking_disabled", "extra_body": {"chat_template_kwargs": {"enable_thinking": False}}},
    {"model": SUPER, "json_mode": True, "max_tokens": 1100, "label": "Super_thinking_disabled", "extra_body": {"chat_template_kwargs": {"enable_thinking": False}}},
]


def safe_header(headers, name):
    try:
        return headers.get(name) or headers.get(name.lower())
    except Exception:
        return None


def inspect_response(response, case, elapsed):
    item = {
        **case,
        "http_result": "success",
        "elapsed_seconds": round(elapsed, 3),
        "response_id": getattr(response, "id", None),
        "response_model": getattr(response, "model", None),
    }
    headers = getattr(getattr(response, "_response", None), "headers", {}) or {}
    item["headers"] = {
        "request_id": safe_header(headers, "x-request-id"),
        "retry_after": safe_header(headers, "retry-after"),
    }
    choices = getattr(response, "choices", None) or []
    item["choice_count"] = len(choices)
    message = getattr(choices[0], "message", None) if choices else None
    content = getattr(message, "content", None) if message is not None else None
    item["finish_reason"] = getattr(choices[0], "finish_reason", None) if choices else None
    item["message_role"] = getattr(message, "role", None) if message is not None else None
    item["content_type"] = type(content).__name__
    item["content_length"] = len(content) if isinstance(content, str) else None
    item["content_preview"] = content[:1000] if isinstance(content, str) else repr(content)[:1000]
    item["refusal"] = getattr(message, "refusal", None) if message is not None else None
    tool_calls = getattr(message, "tool_calls", None) if message is not None else None
    item["tool_call_count"] = len(tool_calls or [])
    usage = getattr(response, "usage", None)
    try:
        item["usage"] = usage.model_dump() if usage is not None else None
    except Exception:
        item["usage"] = str(usage)[:500] if usage is not None else None

    parsed = None
    if isinstance(content, str) and content.strip():
        try:
            parsed = json.loads(content)
            item["content_is_valid_json"] = isinstance(parsed, dict)
        except Exception:
            item["content_is_valid_json"] = False
    else:
        item["content_is_valid_json"] = False
    if isinstance(parsed, dict):
        accepted, validation = validate_qualitative_relation_result(
            parsed, QUOTE_A, QUOTE_B
        )
        item["semantic_gate_accepted"] = accepted
        item["semantic_gate_reason"] = validation.get("reason")
        item["model_relation"] = parsed.get("relation")
    return item


def inspect_error(exc, case, elapsed):
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", {}) or {}
    try:
        body = response.text[:1000] if response is not None else None
    except Exception:
        body = None
    return {
        **case,
        "http_result": "exception",
        "exception_type": type(exc).__name__,
        "status_code": getattr(exc, "status_code", None),
        "request_id": getattr(exc, "request_id", None) or safe_header(headers, "x-request-id"),
        "retry_after": safe_header(headers, "retry-after"),
        "elapsed_seconds": round(elapsed, 3),
        "error_message": str(exc)[:500],
        "error_body_preview": body,
    }


def main():
    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("NVIDIA_API_KEY is not configured")
    client = OpenAI(
        base_url=BASE_URL,
        api_key=api_key,
        timeout=httpx.Timeout(90.0, connect=20.0),
        max_retries=0,
    )
    results = []
    for case in CASES:
        started = time.monotonic()
        try:
            kwargs = {
                "model": case["model"],
                "messages": [{"role": "user", "content": PROMPT}],
                "temperature": 0,
                "max_tokens": case["max_tokens"],
            }
            if case["json_mode"]:
                kwargs["response_format"] = {"type": "json_object"}
            if case.get("extra_body"):
                kwargs["extra_body"] = case["extra_body"]
            response = client.chat.completions.create(**kwargs)
            result = inspect_response(response, case, time.monotonic() - started)
        except Exception as exc:
            result = inspect_error(exc, case, time.monotonic() - started)
        results.append(result)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True), flush=True)

    output = {
        "diagnostic": "horizonseed-qualitative-prompt-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "prompt_chars": len(PROMPT),
        "quote_a_chars": len(QUOTE_A),
        "quote_b_chars": len(QUOTE_B),
        "request_count": len(results),
        "retry_policy": "none",
        "results": results,
    }
    Path("nvidia-diagnostic-results.json").write_text(
        json.dumps(output, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print("DIAGNOSTIC_SUMMARY=" + json.dumps({
        "request_count": len(results),
        "successes": sum(r["http_result"] == "success" for r in results),
        "exceptions": sum(r["http_result"] == "exception" for r in results),
        "empty_content": sum(
            r["http_result"] == "success" and r.get("content_length") in (None, 0)
            for r in results
        ),
        "valid_json": sum(r.get("content_is_valid_json") is True for r in results),
        "semantic_gate_accepts": sum(r.get("semantic_gate_accepted") is True for r in results),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
