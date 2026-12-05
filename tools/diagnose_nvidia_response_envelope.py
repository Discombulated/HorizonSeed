#!/usr/bin/env python3
"""Small, non-document probe for NVIDIA OpenAI-compatible chat response envelopes.

Makes exactly one request for each model/mode pair. No retries and no prompts,
keys, or authorization headers are written to the artifact.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from openai import OpenAI

BASE_URL = "https://integrate.api.nvidia.com/v1"
MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3.5-super-vl-120b-a12b",
]
PROMPT = (
    'Return exactly one JSON object with two keys: "status" set to "ok" '
    'and "probe" set to "response-envelope-v1". Do not add other text.'
)


def safe_header(headers, name):
    try:
        return headers.get(name) or headers.get(name.lower())
    except Exception:
        return None


def inspect_response(response, model: str, json_mode: bool, elapsed: float) -> dict:
    item = {
        "model_requested": model,
        "json_mode": json_mode,
        "http_result": "success",
        "elapsed_seconds": round(elapsed, 3),
        "response_id": getattr(response, "id", None),
        "response_model": getattr(response, "model", None),
        "system_fingerprint": getattr(response, "system_fingerprint", None),
    }
    headers = getattr(getattr(response, "_response", None), "headers", {}) or {}
    item["headers"] = {
        "request_id": safe_header(headers, "x-request-id"),
        "retry_after": safe_header(headers, "retry-after"),
    }
    choices = getattr(response, "choices", None) or []
    item["choice_count"] = len(choices)
    if choices:
        choice = choices[0]
        message = getattr(choice, "message", None)
        content = getattr(message, "content", None) if message is not None else None
        refusal = getattr(message, "refusal", None) if message is not None else None
        tool_calls = getattr(message, "tool_calls", None) if message is not None else None
        item["finish_reason"] = getattr(choice, "finish_reason", None)
        item["message_role"] = getattr(message, "role", None) if message is not None else None
        item["content_type"] = type(content).__name__
        item["content_length"] = len(content) if isinstance(content, str) else None
        item["content_preview"] = (
            content[:600] if isinstance(content, str)
            else repr(content)[:600]
        )
        item["refusal"] = refusal
        item["tool_call_count"] = len(tool_calls or [])
        item["tool_call_names"] = [
            getattr(getattr(call, "function", None), "name", None)
            for call in (tool_calls or [])
        ]
        if isinstance(content, str) and content.strip():
            try:
                json.loads(content)
                item["content_is_valid_json"] = True
            except Exception:
                item["content_is_valid_json"] = False
        else:
            item["content_is_valid_json"] = False
    else:
        item["finish_reason"] = None
        item["content_type"] = None
        item["content_length"] = None
        item["content_preview"] = None
        item["refusal"] = None
        item["tool_call_count"] = 0
        item["tool_call_names"] = []
        item["content_is_valid_json"] = False

    usage = getattr(response, "usage", None)
    if usage is not None:
        try:
            item["usage"] = usage.model_dump()
        except Exception:
            item["usage"] = str(usage)[:500]
    else:
        item["usage"] = None
    return item


def inspect_error(exc, model: str, json_mode: bool, elapsed: float) -> dict:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", {}) or {}
    body_preview = None
    try:
        body_preview = response.text[:600] if response is not None else None
    except Exception:
        pass
    return {
        "model_requested": model,
        "json_mode": json_mode,
        "http_result": "exception",
        "exception_type": type(exc).__name__,
        "status_code": getattr(exc, "status_code", None),
        "request_id": getattr(exc, "request_id", None) or safe_header(headers, "x-request-id"),
        "retry_after": safe_header(headers, "retry-after"),
        "elapsed_seconds": round(elapsed, 3),
        "error_message": str(exc)[:500],
        "error_body_preview": body_preview,
    }


def main():
    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("NVIDIA_API_KEY is not configured")
    client = OpenAI(
        base_url=BASE_URL,
        api_key=api_key,
        timeout=httpx.Timeout(60.0, connect=20.0),
        max_retries=0,
    )
    results = []
    for model in MODELS:
        for json_mode in (True, False):
            started = time.monotonic()
            try:
                kwargs = {
                    "model": model,
                    "messages": [{"role": "user", "content": PROMPT}],
                    "temperature": 0,
                    "max_tokens": 1100,
                }
                if json_mode:
                    kwargs["response_format"] = {"type": "json_object"}
                response = client.chat.completions.create(**kwargs)
                result = inspect_response(
                    response, model, json_mode, time.monotonic() - started
                )
            except Exception as exc:
                result = inspect_error(
                    exc, model, json_mode, time.monotonic() - started
                )
            results.append(result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True), flush=True)

    output = {
        "diagnostic": "nvidia-response-envelope-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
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
            r["http_result"] == "success" and r.get("content_length") == 0
            for r in results
        ),
        "valid_json": sum(r.get("content_is_valid_json") is True for r in results),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
