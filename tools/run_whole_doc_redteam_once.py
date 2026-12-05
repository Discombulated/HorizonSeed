#!/usr/bin/env python3
"""One-call whole-document replay of HS's existing Pass 2 red-team prompt."""
import ast
import json
import os
import re
from pathlib import Path
from openai import OpenAI

ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = ROOT / "run26"
TEXT_PATH = ARTIFACT / "live-output" / "source-extracted.txt"
TRACE_PATH = ARTIFACT / "live-output" / "discovery_trace.jsonl"
APP_PATH = ROOT / "app.py"

def assignment(tree, name):
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise RuntimeError(f"Could not read literal {name} from app.py")

def unique_extend(dst, values):
    for value in values or []:
        if value not in dst:
            dst.append(value)

def main():
    key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not key:
        raise SystemExit("NVIDIA_API_KEY secret missing")
    if not TEXT_PATH.exists() or not TRACE_PATH.exists():
        raise SystemExit(f"Run #26 artifact missing under {ARTIFACT}")

    source = APP_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    template = assignment(tree, "ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM")
    max_tokens = assignment(tree, "MAX_TOKENS_ADVERSARIAL")
    extra = assignment(tree, "CONTRADICTION_EXTRA")

    text = TEXT_PATH.read_text(encoding="utf-8")
    parsed_pass1 = []
    red_team_configs = []
    for line in TRACE_PATH.read_text(encoding="utf-8").splitlines():
        event = json.loads(line)
        data = event.get("data", {})
        if event.get("stage") == "pass1_response":
            parsed = data.get("parsed")
            if isinstance(parsed, dict):
                parsed_pass1.append(parsed)
        if event.get("stage") == "pass2_response" and data.get("agent_id") == "red-team":
            red_team_configs.append((data.get("model"), data.get("temperature", 0.0)))

    if not parsed_pass1 or not red_team_configs:
        raise SystemExit("Could not recover Pass 1 context and red-team model config from Run #26 trace")
    models = {x[0] for x in red_team_configs}
    temps = {x[1] for x in red_team_configs}
    if len(models) != 1 or len(temps) != 1:
        raise SystemExit(f"Run #26 red-team config was not singular: {models}, {temps}")
    model, temperature = next(iter(models)), next(iter(temps))

    elements = {
        "actors": [], "policy_instruments": [], "dependencies": [],
        "constraints": [], "preconditions": [], "mandates": [],
        "numbers": [], "timing": [], "geography": [],
    }
    for parsed in parsed_pass1:
        for field in elements:
            unique_extend(elements[field], parsed.get(field, []))

    domain_snippet = (
        "Focus on strategic overreach, capability gaps, escalation triggers, "
        "validation mismatches, and burden-sharing contradictions."
    )
    instruments_list = elements["policy_instruments"]
    truncated = instruments_list[:20] if instruments_list else [
        {"name": "No instruments extracted", "description": ""}
    ]
    actors = json.dumps(elements["actors"][:30], ensure_ascii=False)
    instruments = json.dumps(truncated, indent=2, ensure_ascii=False)
    dependencies = json.dumps(elements["dependencies"][:30], ensure_ascii=False)
    constraints = json.dumps(elements["constraints"][:30], ensure_ascii=False)
    preconditions = json.dumps(elements["preconditions"][:30], ensure_ascii=False)
    mandates = json.dumps(elements["mandates"][:30], ensure_ascii=False)
    trimmed = {
        "numbers": list(dict.fromkeys(str(x) for x in elements["numbers"]))[:25],
        "timing": list(dict.fromkeys(str(x) for x in elements["timing"]))[:20],
        "geography": list(dict.fromkeys(str(x) for x in elements["geography"]))[:15],
    }
    prompt = template.format(
        text=text, actors=actors, instruments=instruments,
        elements=json.dumps(trimmed, ensure_ascii=False),
        domain_snippet=domain_snippet, dependencies=dependencies,
        constraints=constraints, preconditions=preconditions, mandates=mandates,
    )

    client = OpenAI(
        base_url="https://integrate.api.nvidia.com/v1",
        api_key=key, timeout=180.0, max_retries=0,
    )
    kwargs = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    if extra:
        kwargs["extra_body"] = extra
    # Exactly one red-team request. No retry, no other model, no pipeline stages.
    response = client.chat.completions.create(**kwargs)
    choice = response.choices[0]
    content = choice.message.content or ""
    result = {
        "experiment": "whole_document_single_red_team_call",
        "request_count": 1,
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "document_chars": len(text),
        "prompt_chars": len(prompt),
        "prompt_sha256": __import__("hashlib").sha256(prompt.encode()).hexdigest(),
        "finish_reason": choice.finish_reason,
        "usage": response.usage.model_dump() if response.usage else None,
        "raw_content": content,
        "prompt": prompt,
    }
    Path("whole-doc-redteam-output.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in result.items() if k != "prompt"},
                     ensure_ascii=False, indent=2))
    if not content.strip():
        raise SystemExit("Nemotron returned empty content")

if __name__ == "__main__":
    main()
