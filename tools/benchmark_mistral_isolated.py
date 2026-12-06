#!/usr/bin/env python3
"""Isolated, sequential Mistral Large 4 workload benchmark for HorizonSeed.

Uses the exact red-team prompt template from app.py (loaded via AST, without
importing the Streamlit application) and real text from the committed NDS PDF.
No HS pipeline stages, state stores, caches, or retries are invoked.
"""
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from openai import OpenAI

ROOT = Path(__file__).resolve().parents[1]
PDF = Path(os.environ.get("BENCHMARK_PDF", ROOT / "data/2026-national-defense-strategyHorizon.pdf"))
MODEL = "mistralai/mistral-large-4-1t-a52b"
OUT = Path("mistral-isolated-benchmark")
OUT.mkdir(parents=True, exist_ok=True)


def load_exact_template():
    tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == "ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM" for t in node.targets):
                return ast.literal_eval(node.value)
    raise RuntimeError("Could not locate the production red-team prompt template in app.py")


def extract_pdf():
    if not PDF.is_file():
        raise FileNotFoundError(f"NDS PDF not found: {PDF}")
    proc = subprocess.run(["pdftotext", "-layout", str(PDF), "-"], check=True, capture_output=True, text=True)
    text = proc.stdout.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 20000:
        raise RuntimeError(f"Extracted PDF text unexpectedly short: {len(text)} chars")
    return text


def representative_chunk(text, size):
    # Select a substantive middle segment, avoiding title/contents pages.
    start = max(0, (len(text) - size) // 2)
    chunk = text[start:start + size]
    # Avoid beginning or ending in the middle of a line where possible.
    first_nl = chunk.find("\n")
    last_nl = chunk.rfind("\n")
    if first_nl >= 0 and first_nl < 500:
        chunk = chunk[first_nl + 1:]
    if last_nl > len(chunk) - 500:
        chunk = chunk[:last_nl]
    return chunk.strip()


def main():
    key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not key:
        raise SystemExit("NVIDIA_API_KEY secret is missing")
    template = load_exact_template()
    document = extract_pdf()
    client = OpenAI(
        base_url="https://integrate.api.nvidia.com/v1",
        api_key=key,
        timeout=190.0,
        max_retries=0,
    )

    # Same excerpt is reused across all settings at each size. Calls are strictly
    # sequential, with one attempt each, so retries/concurrency cannot mask latency.
    sizes = [6000, 10000, 16000]
    settings = [
        ("omitted", None),
        ("medium", "medium"),
        ("high", "high"),
        ("none", "none"),
    ]
    results_path = OUT / "results.jsonl"
    summary = {
        "model": MODEL,
        "pdf": PDF.name,
        "document_chars": len(document),
        "prompt_template_sha256": hashlib.sha256(template.encode()).hexdigest(),
        "protocol": {
            "sequential": True,
            "retries": 0,
            "timeout_seconds": 190,
            "max_tokens": 4096,
            "temperature": 0.0,
            "response_format": "json_object",
            "chunk_sizes_chars": sizes,
            "reasoning_settings": [name for name, _ in settings],
        },
        "calls": 0,
        "successes": 0,
        "failures": 0,
    }
    print(f"[benchmark] model={MODEL} pdf_chars={len(document)}")
    print(f"[benchmark] exact_template_sha256={summary['prompt_template_sha256']}")
    print("[benchmark] sequential calls; one attempt; 190s timeout; 4096 max tokens")

    with results_path.open("w", encoding="utf-8") as sink:
        for size in sizes:
            excerpt = representative_chunk(document, size)
            prompt = template.format(
                text=excerpt,
                domain_snippet="Focus on strategic overreach, capability gaps, escalation triggers, validation mismatches, and burden-sharing contradictions.",
                instruments="(Pass 1 context omitted for this isolated detector benchmark.)",
                actors="(Pass 1 context omitted.)",
                dependencies="(Pass 1 context omitted.)",
                constraints="(Pass 1 context omitted.)",
                preconditions="(Pass 1 context omitted.)",
                mandates="(Pass 1 context omitted.)",
                elements="(Pass 1 context omitted.)",
            )
            for setting_name, effort in settings:
                row = {
                    "chunk_chars_requested": size,
                    "chunk_chars_actual": len(excerpt),
                    "reasoning_setting": setting_name,
                    "prompt_chars": len(prompt),
                    "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                    "model": MODEL,
                    "status": "error",
                }
                kwargs = {}
                if effort is not None:
                    kwargs["reasoning_effort"] = effort
                started = time.monotonic()
                wall_start = time.time()
                print(f"[call] size={size} effort={setting_name}", flush=True)
                try:
                    response = client.chat.completions.create(
                        model=MODEL,
                        messages=[{"role": "user", "content": prompt}],
                        max_tokens=4096,
                        temperature=0.0,
                        response_format={"type": "json_object"},
                        **kwargs,
                    )
                    elapsed = time.monotonic() - started
                    choice = response.choices[0]
                    content = choice.message.content or ""
                    parsed = None
                    parse_error = None
                    try:
                        parsed = json.loads(content)
                    except Exception as exc:
                        parse_error = f"{type(exc).__name__}: {str(exc)[:300]}"
                    row.update({
                        "status": "success",
                        "elapsed_seconds": round(elapsed, 3),
                        "http_result": "200",
                        "finish_reason": choice.finish_reason,
                        "prompt_tokens": getattr(response.usage, "prompt_tokens", None),
                        "completion_tokens": getattr(response.usage, "completion_tokens", None),
                        "total_tokens": getattr(response.usage, "total_tokens", None),
                        "response_chars": len(content),
                        "json_valid": isinstance(parsed, dict) and isinstance(parsed.get("insights"), list),
                        "json_parse_error": parse_error,
                        "response": content,
                        "started_unix": wall_start,
                    })
                    summary["successes"] += 1
                    print(
                        f"[result] size={size} effort={setting_name} "
                        f"elapsed={elapsed:.1f}s finish={choice.finish_reason} "
                        f"completion_tokens={row['completion_tokens']} "
                        f"json_valid={row['json_valid']}",
                        flush=True,
                    )
                except Exception as exc:
                    row.update({
                        "elapsed_seconds": round(time.monotonic() - started, 3),
                        "error_type": type(exc).__name__,
                        "error": str(exc)[:1600],
                        "started_unix": wall_start,
                    })
                    summary["failures"] += 1
                    print(
                        f"[error] size={size} effort={setting_name} "
                        f"elapsed={row['elapsed_seconds']}s "
                        f"{type(exc).__name__}: {str(exc)[:500]}",
                        flush=True,
                    )
                summary["calls"] += 1
                sink.write(json.dumps(row, ensure_ascii=False) + "\n")
                sink.flush()

    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("[summary] " + json.dumps(summary, sort_keys=True), flush=True)
    # A benchmark with per-case failures is still a completed diagnostic.
    if summary["successes"] == 0:
        raise SystemExit("All isolated Mistral workload calls failed; inspect results.jsonl")


if __name__ == "__main__":
    main()
