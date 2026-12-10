#!/usr/bin/env python3
"""Capture one source-pinned Pass 1 context. No Pass 2 or downstream stages."""
from __future__ import annotations
import argparse, ast, hashlib, importlib.metadata, json, os, re, subprocess, sys, time
from collections import deque, defaultdict
from pathlib import Path
from typing import Any, Dict, Optional

SOURCE_COMMIT = "58431f346eba8d23f6d990a365ccd4e223bdaf82"
EXPECTED_BLOBS = {
    "app.py": "7851f7aaf1b30899ecbed1bca40a9abf50891752",
    "contradiction_logic.py": "45e0bc9ac5e3e0595f359ad326292c8b37622b0d",
    "tools/run_run27_six_call_comparison.py": "898a48ae24b5b2d263587f00195a93a08263c3a1",
    "gates.py": "5068da23713baad1308d789401fbe81b7660671a",
}
TEXT_PATH = "docs/experiments/fixtures/run27-canonical-legacy-poppler.txt"
TEXT_SHA256 = "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
FIELDS = ("policy_instruments", "actors", "numbers", "timing", "geography",
          "dependencies", "constraints", "preconditions", "mandates")
DOMAIN_SNIPPETS = {
    "environment": "Focus on carbon‑accounting gaps, offset integrity, biodiversity trade‑offs, adaptation‑mitigation mismatches, and green‑subsidy paradoxes.",
    "defense": "Focus on strategic overreach, capability gaps, escalation triggers, validation mismatches, and burden‑sharing contradictions.",
    "finance": "Focus on fiscal illusion, hidden liabilities, tax arbitrage loopholes, policy incoherence, and timeline failures.",
    "corporate": "Focus on incentive misalignment, governance loopholes, accounting aggressiveness, merger contradictions, and ESG‑washing.",
    "health": "Focus on capacity‑target mismatches, surveillance gaps, equity contradictions, pharmaceutical incentive failures, and regulatory capture risks.",
    "general": "Look for self‑contradictions, orphan instruments, and unexpected policy interactions.",
}

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()

def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)

def literal(tree: ast.Module, name: str) -> Any:
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise RuntimeError("Missing/non-literal source setting: " + name)

def function(tree: ast.Module, name: str) -> ast.FunctionDef:
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise RuntimeError("Missing source function: " + name)

def defaults(fn: ast.FunctionDef, module_tree: ast.Module) -> dict[str, Any]:
    """Resolve signature defaults from literals or module-level literal names.

    A named default is part of the effective runtime configuration. Never omit
    it merely because ast.literal_eval cannot evaluate the Name node.
    """
    def resolve(node: ast.expr, parameter: str) -> Any:
        if isinstance(node, ast.Name):
            try:
                return literal(module_tree, node.id)
            except Exception as exc:
                raise RuntimeError(
                    f"Cannot resolve default for {parameter}: module name {node.id!r} "
                    "is missing or is not a literal assignment"
                ) from exc
        try:
            return ast.literal_eval(node)
        except (ValueError, TypeError) as exc:
            raise RuntimeError(
                f"Unsupported non-literal default for {parameter}: {ast.unparse(node)}"
            ) from exc

    args = [*fn.args.posonlyargs, *fn.args.args]
    values = [None] * (len(args) - len(fn.args.defaults)) + list(fn.args.defaults)
    out = {}
    for arg, value in zip(args, values):
        if value is not None:
            out[arg.arg] = resolve(value, arg.arg)
    for arg, value in zip(fn.args.kwonlyargs, fn.args.kw_defaults):
        if value is not None:
            out[arg.arg] = resolve(value, arg.arg)
    return out

def load_source(root: Path) -> dict[str, Any]:
    root = root.resolve()
    commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if commit != SOURCE_COMMIT:
        raise RuntimeError(f"Source commit mismatch: expected {SOURCE_COMMIT}, got {commit}")
    contents = {name: (root / name).read_bytes() for name in EXPECTED_BLOBS}
    observed = {name: blob_sha(data) for name, data in contents.items()}
    if observed != EXPECTED_BLOBS:
        raise RuntimeError("Source blob mismatch: " + json.dumps({"expected": EXPECTED_BLOBS, "observed": observed}, sort_keys=True))
    text_bytes = (root / TEXT_PATH).read_bytes()
    if sha256(text_bytes) != TEXT_SHA256:
        raise RuntimeError("Canonical text SHA-256 mismatch")

    app_tree = ast.parse(contents["app.py"].decode("utf-8"))
    logic_tree = ast.parse(contents["contradiction_logic.py"].decode("utf-8"))
    comparison_tree = ast.parse(contents["tools/run_run27_six_call_comparison.py"].decode("utf-8"))
    gates_tree = ast.parse(contents["gates.py"].decode("utf-8"))

    app_string_literals = {
        node.value for node in ast.walk(app_tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    for domain, snippet in DOMAIN_SNIPPETS.items():
        if snippet not in app_string_literals:
            raise RuntimeError(f"Domain snippet for {domain} does not match pinned app.py")
    production_domain_branches = {
        ast.unparse(node.test) for node in ast.walk(app_tree)
        if isinstance(node, ast.If)
    }
    for domain in ("environment", "defense", "finance", "corporate", "health"):
        if f"domain_hints['top_domain'] == '{domain}'" not in production_domain_branches and \
           f'domain_hints["top_domain"] == "{domain}"' not in production_domain_branches:
            raise RuntimeError(f"Production domain-snippet branch for {domain} changed")

    model = literal(app_tree, "DEFAULT_EXTRACTION_MODEL")
    temperature = literal(app_tree, "TEMPERATURE_PASS1")
    chunk_tokens = literal(app_tree, "MAX_TOKENS_STANDARD")
    whole_doc_tokens = literal(app_tree, "PASS1_WHOLE_DOC_MAX_TOKENS")
    whole_doc_model = literal(app_tree, "WHOLE_DOC_EXTRACTION_MODEL")
    prompt = literal(app_tree, "PASS1_PROMPT")
    redteam_template = literal(app_tree, "ADVERSARIAL_PROMPT_TEMPLATE_REDTEAM")
    domain_detector_fn = function(logic_tree, "detect_domain_hints")
    domain_keywords = literal(logic_tree, "DOMAIN_KEYWORDS")
    domain_namespace = {
        "defaultdict": defaultdict, "re": re, "Dict": Dict, "Any": Any,
        "DOMAIN_KEYWORDS": domain_keywords,
    }
    exec(compile(ast.Module(body=[domain_detector_fn], type_ignores=[]),
                 "pinned-domain-detector.py", "exec"), domain_namespace)
    domain_detector = domain_namespace["detect_domain_hints"]
    margin = literal(app_tree, "PROMPT_SAFETY_MARGIN")
    budgets = literal(app_tree, "MODEL_CONTEXT_CHAR_BUDGET")
    overlap = literal(logic_tree, "CHUNK_OVERLAP")
    rpm = literal(app_tree, "NVIDIA_RPM_LIMIT")
    max_calls = literal(app_tree, "MAX_TOTAL_CALLS_PER_RUN")
    api_base_url = literal(app_tree, "NVIDIA_BASE_URL")

    run_fn, api_fn = function(app_tree, "run_pass1"), function(app_tree, "make_api_call")
    run_defaults, api_defaults = defaults(run_fn, app_tree), defaults(api_fn, app_tree)
    if run_defaults.get("retries") != 1 or run_defaults.get("pass1_workers") != 1:
        raise RuntimeError("run_pass1 retry/worker defaults changed")
    if api_defaults.get("max_retries") != 4:
        raise RuntimeError("make_api_call max_retries changed")

    # Verify the actual UI defaults passed into run_pass1, not merely its signature defaults.
    number_inputs = [
        n for n in ast.walk(app_tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and n.func.attr == "number_input" and n.args
        and isinstance(n.args[0], ast.Constant)
        and n.args[0].value == "Chunk Size (Pass 1 extraction)"
    ]
    if len(number_inputs) != 1 or len(number_inputs[0].args) < 4:
        raise RuntimeError("Cannot uniquely verify the Pass 1 chunk-size UI default")
    if ast.unparse(number_inputs[0].args[3]) != "min(25000, max_allowed)":
        raise RuntimeError("Pass 1 chunk-size UI default changed")
    max_allowed = budgets[model] - margin
    max_chars = min(25000, max_allowed)

    worker_sliders = [
        n for n in ast.walk(app_tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and n.func.attr == "slider" and n.args
        and isinstance(n.args[0], ast.Constant)
        and n.args[0].value == "Parallel Pass 1 calls"
    ]
    if len(worker_sliders) != 1 or len(worker_sliders[0].args) < 4:
        raise RuntimeError("Cannot uniquely verify the Pass 1 worker slider")
    if ast.literal_eval(worker_sliders[0].args[3]) != 1:
        raise RuntimeError("Pass 1 worker slider default is no longer one")

    run_calls = [
        n for n in ast.walk(app_tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "run_pass1"
    ]
    if len(run_calls) != 1:
        raise RuntimeError("Cannot uniquely verify the actual run_pass1 call site")
    call = run_calls[0]
    if (len(call.args) < 6 or not isinstance(call.args[2], ast.Name)
            or call.args[2].id != "DEFAULT_EXTRACTION_MODEL"
            or not isinstance(call.args[5], ast.Name) or call.args[5].id != "max_chars"):
        raise RuntimeError("run_pass1 call-site model or chunk-size binding changed")
    call_kw = {x.arg: x.value for x in call.keywords if x.arg}
    if not isinstance(call_kw.get("whole_doc_model"), ast.Name) or call_kw["whole_doc_model"].id != "WHOLE_DOC_EXTRACTION_MODEL":
        raise RuntimeError("run_pass1 whole-document model binding changed")
    worker_expr = call_kw.get("pass1_workers")
    if not (isinstance(worker_expr, ast.Call) and isinstance(worker_expr.func, ast.Attribute)
            and worker_expr.func.attr == "get" and len(worker_expr.args) == 2
            and ast.literal_eval(worker_expr.args[0]) == "_pass1_workers"
            and ast.literal_eval(worker_expr.args[1]) == 1):
        raise RuntimeError("run_pass1 worker binding/default changed")

    client_fn = function(app_tree, "get_client")
    client_calls = [n for n in ast.walk(client_fn)
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "OpenAI"]
    if len(client_calls) != 1:
        raise RuntimeError("Cannot uniquely verify get_client()")
    client_kw = {x.arg: x.value for x in client_calls[0].keywords if x.arg}
    if (ast.unparse(client_kw.get("base_url")) != "NVIDIA_BASE_URL"
            or ast.unparse(client_kw.get("timeout")) != "httpx.Timeout(120.0, connect=30.0)"
            or ast.literal_eval(client_kw.get("max_retries")) != 0):
        raise RuntimeError("get_client() timeout/retry settings changed")

    make_calls = [n for n in ast.walk(run_fn)
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "make_api_call"]
    chunk_calls = [n for n in make_calls if len(n.args) >= 5
                   and isinstance(n.args[1], ast.Name) and n.args[1].id == "model_name"
                   and isinstance(n.args[3], ast.Name) and n.args[3].id == "TEMPERATURE_PASS1"
                   and isinstance(n.args[4], ast.Name) and n.args[4].id == "MAX_TOKENS_STANDARD"]
    whole_calls = [n for n in make_calls if len(n.args) >= 5
                   and isinstance(n.args[1], ast.Name) and n.args[1].id == "whole_doc_model"
                   and isinstance(n.args[4], ast.Name) and n.args[4].id == "PASS1_WHOLE_DOC_MAX_TOKENS"]
    if len(chunk_calls) != 1 or len(whole_calls) != 1:
        raise RuntimeError("Cannot uniquely verify whole-document and chunked Pass 1 API calls")
    for request_call in (chunk_calls[0], whole_calls[0]):
        request_kw = {x.arg: x.value for x in request_call.keywords if x.arg}
        if ast.literal_eval(request_kw.get("use_json_mode")) is not True:
            raise RuntimeError("Pass 1 JSON mode changed")
        if ast.literal_eval(request_kw.get("extra_kwargs")) != {"chat_template_kwargs": {"enable_thinking": False}}:
            raise RuntimeError("Pass 1 extra-body settings changed")

    if model not in budgets or whole_doc_model not in budgets:
        raise RuntimeError("No source-declared context budget for selected Pass 1 model")
    namespace = {"json": json, "re": re, "Optional": Optional, "Any": Any, "CHUNK_OVERLAP": overlap}
    parser_nodes = [function(app_tree, name) for name in
                    ("_repair_json_text", "_salvage_json_array", "_salvage_insights",
                     "extract_json_from_response", "_get_content")]
    chunk_fn = function(logic_tree, "chunk_text")
    comparison_unique = function(comparison_tree, "unique")
    strip_prose = function(gates_tree, "_strip_prose")
    exec(compile(ast.Module(body=parser_nodes + [chunk_fn, comparison_unique, strip_prose], type_ignores=[]),
                 "pinned-source-helpers.py", "exec"), namespace)

    text = text_bytes.decode("utf-8")
    whole_doc_eligible = bool(whole_doc_model) and len(text) <= budgets[whole_doc_model] - margin
    chunk_size = min(max_chars, max(budgets[model] - margin, 0))
    chunks = list(namespace["chunk_text"](text, chunk_size=chunk_size, overlap=overlap))
    if not chunks:
        raise RuntimeError("Source chunker returned no fallback chunks")
    config = {
        "configuration_id": "current-source-app-py-58431f3-pass1-one-worker-v2",
        "classification": "new configuration; not a Run #27 reproduction",
        "source_commit": commit, "source_blobs": observed,
        "canonical_text_sha256": TEXT_SHA256, "model": model, "temperature": temperature,
        "whole_doc_model": whole_doc_model, "whole_doc_eligible": whole_doc_eligible,
        "whole_doc_max_output_tokens": whole_doc_tokens,
        "chunked_max_output_tokens": chunk_tokens,
        "prompt_sha256": sha256(prompt.encode()), "json_mode": True,
        "extra_body": {"chat_template_kwargs": {"enable_thinking": False}},
        "top_p": "omitted; provider default", "seed": "omitted; no seed parameter",
        "max_chars_ui_default": max_chars, "chunk_overlap": overlap,
        "fallback_chunk_size": chunk_size, "fallback_chunk_step": int(chunk_size * (1 - overlap)),
        "fallback_chunk_count": len(chunks), "outer_retries_chunked": run_defaults["retries"],
        "inner_api_retries": api_defaults["max_retries"], "workers": 1,
        "model_context_char_budget": budgets[model], "whole_doc_context_char_budget": budgets[whole_doc_model],
        "prompt_safety_margin": margin, "rpm_limit": rpm, "max_total_api_attempts": max_calls,
        "client_timeout_seconds": 120.0, "client_connect_timeout_seconds": 30.0,
        "openai_sdk_max_retries": 0, "api_base_url": api_base_url,
    }
    if api_base_url != "https://integrate.api.nvidia.com/v1":
        raise RuntimeError("NVIDIA API base URL changed")
    return {
        "text": text, "chunks": chunks, "prompt": prompt, "config": config,
        "parser": namespace["extract_json_from_response"], "unique": namespace["unique"],
        "strip_prose": namespace["_strip_prose"], "get_content": namespace["_get_content"],
        "domain_detector": domain_detector, "redteam_template": redteam_template,
        "rpm": rpm, "max_calls": max_calls,
        "whole_doc_model": whole_doc_model, "whole_doc_tokens": whole_doc_tokens,
        "whole_doc_eligible": whole_doc_eligible,
    }

def normalize(parsed: Any) -> Optional[dict[str, Any]]:
    if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict) and "name" in parsed[0]:
        return {"policy_instruments": parsed, "actors": [], "numbers": [], "timing": [],
                "geography": [], "dependencies": [], "constraints": [], "preconditions": [], "mandates": []}
    if isinstance(parsed, dict):
        out = dict(parsed)
        for key in FIELDS:
            out.setdefault(key, [])
        return out
    return None

def build_context(parsed_chunks: list[dict[str, Any]], unique_fn=None) -> dict[str, Any]:
    # Uses the pinned comparison script's existing unique(dst, vals) helper for ordered de-duplication.
    keys = ("actors", "policy_instruments", "dependencies", "constraints", "preconditions",
            "mandates", "numbers", "timing", "geography")
    merged = {key: [] for key in keys}
    for parsed in parsed_chunks:
        for key in keys:
            if unique_fn is not None:
                unique_fn(merged[key], parsed.get(key, []))
            else:
                for value in parsed.get(key, []) or []:
                    if value not in merged[key]:
                        merged[key].append(value)
    trimmed = {key: list(dict.fromkeys(str(v) for v in merged[key]))[:limit]
               for key, limit in (("numbers", 25), ("timing", 20), ("geography", 15))}
    return {
        "actors": merged["actors"][:30],
        "instruments": merged["policy_instruments"][:20] or [{"name": "No instruments extracted", "description": ""}],
        "domain_detection_elements": {
            "policy_instruments": merged["policy_instruments"],
            "actors": merged["actors"],
            "dependencies": merged["dependencies"],
            "constraints": merged["constraints"],
        },
        "elements": trimmed,
        "dependencies": merged["dependencies"][:30], "constraints": merged["constraints"][:30],
        "preconditions": merged["preconditions"][:30], "mandates": merged["mandates"][:30],
    }

def context_hash(context: dict[str, Any]) -> str:
    return sha256(canonical_bytes(context))

def build_full_template_context(pass1_context: dict[str, Any], text: str,
                                domain_detector, redteam_template: str) -> dict[str, Any]:
    elements = pass1_context["domain_detection_elements"]
    domain_hints = domain_detector(elements)
    domain_key = domain_hints["top_domain"]
    if domain_key not in DOMAIN_SNIPPETS:
        raise RuntimeError(f"Production domain detector returned unsupported key: {domain_key}")
    domain_snippet = DOMAIN_SNIPPETS[domain_key]
    template_inputs = {
        "text": text,
        "actors": json.dumps(pass1_context["actors"][:30]),
        "instruments": json.dumps(
            pass1_context["instruments"][:20] or
            [{"name": "No instruments extracted", "description": ""}], indent=2
        ),
        "elements": json.dumps(pass1_context["elements"]),
        "domain_snippet": domain_snippet,
        "dependencies": json.dumps(pass1_context["dependencies"][:30]),
        "constraints": json.dumps(pass1_context["constraints"][:30]),
        "preconditions": json.dumps(pass1_context["preconditions"][:30]),
        "mandates": json.dumps(pass1_context["mandates"][:30]),
    }
    rendered_prompt = redteam_template.format(**template_inputs)
    payload = {
        "payload_type": "deterministic_full_template_context",
        "pass1_context_sha256": context_hash(pass1_context),
        "domain_key": domain_key,
        "domain_detection": domain_hints,
        "domain_snippet": domain_snippet,
        "template_sha256": sha256(redteam_template.encode("utf-8")),
        "template_inputs": template_inputs,
        "rendered_prompt": rendered_prompt,
        "rendered_prompt_sha256": sha256(rendered_prompt.encode("utf-8")),
    }
    payload["payload_sha256"] = context_hash(payload)
    return payload

def replay(raw_records: list[dict[str, Any]], parser, unique_fn=None,
           mode: str = "chunked_fallback", strip_prose_fn=None,
           expected_chunk_count: Optional[int] = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if mode == "whole_document":
        accepted = [item for item in raw_records
                    if item.get("stage") == "whole_document"
                    and item.get("status") == "response_received"
                    and item.get("accepted_for_context") is True]
        if len(accepted) != 1:
            raise RuntimeError(f"Expected exactly one accepted whole-document response, found {len(accepted)}")
        raw = accepted[0].get("raw_content", "")
        cleaned = strip_prose_fn(raw) if strip_prose_fn else raw
        try:
            parsed = normalize(parser(cleaned))
        except Exception as exc:
            raise RuntimeError(f"Saved whole-document response parser replay failed: {type(exc).__name__}: {exc}") from exc
        if parsed is None or not any(parsed.get(key) for key in FIELDS):
            raise RuntimeError("Saved whole-document response no longer parses as a non-empty extraction")
        ordered = [parsed]
        return ordered, build_context(ordered, unique_fn)

    by_index = {}
    for item in raw_records:
        if item.get("stage") != "chunked_fallback" or item.get("status") != "response_received":
            continue
        try:
            parsed = normalize(parser(item.get("raw_content", "")))
        except Exception:
            continue
        if parsed is not None:
            by_index[int(item["chunk_index"])] = parsed
    indices = sorted(by_index)
    expected = list(range(1, expected_chunk_count + 1)) if expected_chunk_count is not None else list(range(1, len(indices) + 1))
    if not indices or indices != expected:
        raise RuntimeError(f"Saved chunk responses do not cover expected indices: observed={indices}, expected={expected}")
    ordered = [by_index[i] for i in indices]
    return ordered, build_context(ordered, unique_fn)

def redact(message: str, key: str) -> str:
    return message.replace(key, "[REDACTED]") if key else message

def response_finish_reason(response):
    choices = getattr(response, "choices", None) or []
    return getattr(choices[0], "finish_reason", None) if choices else None

def response_usage(response):
    usage = getattr(response, "usage", None)
    return usage.model_dump() if hasattr(usage, "model_dump") else None

class ApiFailure(RuntimeError):
    def __init__(self, message: str, attempts: int, log: list[dict[str, Any]]):
        super().__init__(message)
        self.attempts, self.log = attempts, log

def api_call(client, model, prompt, temperature, max_tokens, max_retries, max_calls,
             counter, rate_times, rpm, key):
    from openai import (BadRequestError, RateLimitError, APITimeoutError, APIConnectionError,
                        AuthenticationError, PermissionDeniedError, NotFoundError)
    import httpx
    json_mode, log = True, []
    for attempt in range(1, max_retries + 1):
        if counter[0] >= max_calls:
            raise ApiFailure(f"Stopped after {max_calls} API attempts", attempt - 1, log)
        now = time.time()
        while rate_times and now - rate_times[0] > 60:
            rate_times.popleft()
        if len(rate_times) >= rpm:
            time.sleep(max(0.05, 60 - (now - rate_times[0]) + 0.05))
        rate_times.append(time.time())
        counter[0] += 1
        kwargs = {"model": model, "messages": [{"role": "user", "content": prompt}],
                  "temperature": temperature, "max_tokens": max_tokens}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
        entry = {"inner_attempt": attempt, "json_mode": json_mode, "status": "request_started"}
        try:
            response = client.chat.completions.create(**kwargs)
            entry.update(status="response_received", response_id=getattr(response, "id", None))
            log.append(entry)
            return response, attempt, log
        except BadRequestError as exc:
            err = redact(str(exc), key)[:1000]
            if json_mode and "response_format" in str(exc).lower():
                entry.update(status="json_mode_rejected_retry_without_json_mode", error_type=type(exc).__name__, error=err)
                log.append(entry); json_mode = False; continue
            entry.update(status="failed", error_type=type(exc).__name__, error=err); log.append(entry)
            raise ApiFailure("Bad request: " + err, attempt, log) from exc
        except RateLimitError as exc:
            err = redact(str(exc), key)[:1000]
            entry.update(status="retrying" if attempt < max_retries else "failed", error_type=type(exc).__name__, error=err); log.append(entry)
            if attempt < max_retries:
                time.sleep(2 ** (attempt - 1) + time.time() % 1); continue
            raise ApiFailure("Rate limit exceeded after retries", attempt, log) from exc
        except AuthenticationError as exc:
            message = "NVIDIA API authentication failed (401)"
            entry.update(status="failed", error_type=type(exc).__name__, error=message); log.append(entry)
            raise ApiFailure(message, attempt, log) from exc
        except PermissionDeniedError as exc:
            message = f"NVIDIA API access denied for {model} (403)"
            entry.update(status="failed", error_type=type(exc).__name__, error=message); log.append(entry)
            raise ApiFailure(message, attempt, log) from exc
        except NotFoundError as exc:
            message = f"NVIDIA model unavailable: {model} (404)"
            entry.update(status="failed", error_type=type(exc).__name__, error=message); log.append(entry)
            raise ApiFailure(message, attempt, log) from exc
        except (APITimeoutError, httpx.ReadTimeout, APIConnectionError) as exc:
            err = redact(str(exc), key)[:1000]
            entry.update(status="retrying" if attempt < max_retries else "failed", error_type=type(exc).__name__, error=err); log.append(entry)
            if attempt < max_retries:
                time.sleep(5 + 2 ** (attempt - 1) + time.time() % 2); continue
            raise ApiFailure("Connection/timeout retries exhausted", attempt, log) from exc
        except Exception as exc:
            err = redact(str(exc), key)
            transient = (any(x in err for x in ("500", "502", "503", "504", "429"))
                         or "Connection error" in err or "ReadTimeout" in err
                         or "NoSessionContext" in err or not err)
            entry.update(status="retrying" if transient and attempt < max_retries else "failed",
                         error_type=type(exc).__name__, error=err[:1000]); log.append(entry)
            if transient and attempt < max_retries:
                time.sleep(5 + 3 ** (attempt - 1) + time.time() % 3); continue
            raise ApiFailure("API error after retries: " + (err[:500] or "empty provider error"), attempt, log) from exc
    raise ApiFailure("All API retries exhausted", max_retries, log)

def save_partial(out, raw, parsed, attempts):
    write_json(out / "raw-responses.json", raw)
    write_json(out / "parsed-responses.json", parsed)
    write_json(out / "attempt-log.json", attempts)

def run(source, out: Path) -> dict[str, Any]:
    from openai import OpenAI
    import httpx

    key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not key:
        raise RuntimeError("NVIDIA_API_KEY secret is missing")
    cfg, raw, parsed_log, attempt_log = source["config"], [], [], []
    client = OpenAI(base_url=cfg["api_base_url"], api_key=key,
                    timeout=httpx.Timeout(120.0, connect=30.0), max_retries=0)
    counter, rate_times = [0], deque()
    mode = "chunked_fallback"
    ordered = None

    # Match app.py's actual call path: try the configured whole-document model first.
    if source["whole_doc_eligible"]:
        prompt = source["prompt"].replace("{text}", source["text"])
        item = {
            "stage": "whole_document", "chunk_index": 0, "chunk_start": 0,
            "chunk_end": len(source["text"]), "outer_attempt": 0,
            "prompt_sha256": sha256(prompt.encode()), "status": "started",
        }
        try:
            response, inner_count, inner_log = api_call(
                client, source["whole_doc_model"], prompt, cfg["temperature"],
                source["whole_doc_tokens"], cfg["inner_api_retries"], source["max_calls"],
                counter, rate_times, source["rpm"], key,
            )
            content = source["get_content"](response)
            item.update(
                status="response_received", inner_api_attempts=inner_count,
                inner_attempt_log=inner_log, raw_content=content,
                finish_reason=response_finish_reason(response),
                response_model=getattr(response, "model", None),
                response_id=getattr(response, "id", None),
                usage=response_usage(response),
            )
            cleaned = source["strip_prose"](content)
            item["parser_input_sha256"] = sha256(cleaned.encode())
            value = normalize(source["parser"](cleaned))
            accepted = bool(value and any(value.get(field) for field in FIELDS))
            item.update(parsed=value, parse_valid=value is not None, accepted_for_context=accepted)
            raw.append(item)
            parsed_log.append({
                "stage": "whole_document", "chunk_index": 0,
                "parsed": value, "parse_valid": value is not None,
                "accepted_for_context": accepted,
            })
            attempt_log.append({k: v for k, v in item.items() if k not in ("raw_content", "parsed")})
            save_partial(out, raw, parsed_log, attempt_log)
            if accepted:
                mode, ordered = "whole_document", [value]
        except Exception as exc:
            if item.get("status") == "response_received":
                item.update(
                    parse_valid=False, accepted_for_context=False,
                    parse_error=redact(str(exc), key)[:2000], error_type=type(exc).__name__,
                )
                parsed_log.append({"stage": "whole_document", "chunk_index": 0,
                                   "parsed": None, "parse_valid": False, "accepted_for_context": False})
            else:
                item.update(
                    status="request_failed", inner_api_attempts=getattr(exc, "attempts", 0),
                    inner_attempt_log=getattr(exc, "log", []), error_type=type(exc).__name__,
                    error=redact(str(exc), key)[:2000], accepted_for_context=False,
                )
            raw.append(item)
            attempt_log.append({k: v for k, v in item.items() if k not in ("raw_content", "parsed")})
            save_partial(out, raw, parsed_log, attempt_log)

    # Empty/invalid whole-document output falls back to the pinned chunked path.
    if ordered is None:
        mode = "chunked_fallback"
        final_by_index = {}
        for index, chunk in enumerate(source["chunks"], 1):
            start = (index - 1) * cfg["fallback_chunk_step"]
            final = None
            for outer in range(cfg["outer_retries_chunked"] + 1):
                prompt = source["prompt"].replace("{text}", chunk)
                if outer == 1:
                    prompt += "\n\nCRITICAL: Return ONLY valid JSON in " + "\x60\x60\x60json block."
                item = {
                    "stage": "chunked_fallback", "chunk_index": index,
                    "chunk_start": start, "chunk_end": start + len(chunk),
                    "outer_attempt": outer, "prompt_sha256": sha256(prompt.encode()),
                    "status": "started",
                }
                try:
                    response, inner_count, inner_log = api_call(
                        client, cfg["model"], prompt, cfg["temperature"],
                        cfg["chunked_max_output_tokens"], cfg["inner_api_retries"],
                        source["max_calls"], counter, rate_times, source["rpm"], key,
                    )
                    content = source["get_content"](response)
                    item.update(
                        status="response_received", inner_api_attempts=inner_count,
                        inner_attempt_log=inner_log, raw_content=content,
                        finish_reason=response_finish_reason(response),
                        response_model=getattr(response, "model", None),
                        response_id=getattr(response, "id", None),
                        usage=response_usage(response),
                    )
                    value = normalize(source["parser"](content))
                    item.update(parsed=value, parse_valid=value is not None,
                                accepted_for_context=value is not None)
                    raw.append(item)
                    parsed_log.append({
                        "stage": "chunked_fallback", "chunk_index": index,
                        "outer_attempt": outer, "parsed": value,
                        "parse_valid": value is not None,
                    })
                    attempt_log.append({k: v for k, v in item.items() if k not in ("raw_content", "parsed")})
                    save_partial(out, raw, parsed_log, attempt_log)
                    if value is not None:
                        final = value
                        break
                except Exception as exc:
                    if item.get("status") == "response_received":
                        item.update(
                            parse_valid=False, accepted_for_context=False,
                            parse_error=redact(str(exc), key)[:2000], error_type=type(exc).__name__,
                        )
                        parsed_log.append({"stage": "chunked_fallback", "chunk_index": index,
                                           "outer_attempt": outer, "parsed": None, "parse_valid": False})
                    else:
                        item.update(
                            status="request_failed", inner_api_attempts=getattr(exc, "attempts", 0),
                            inner_attempt_log=getattr(exc, "log", []), error_type=type(exc).__name__,
                            error=redact(str(exc), key)[:2000], accepted_for_context=False,
                        )
                    raw.append(item)
                    attempt_log.append({k: v for k, v in item.items() if k not in ("raw_content", "parsed")})
                    save_partial(out, raw, parsed_log, attempt_log)
                if outer < cfg["outer_retries_chunked"]:
                    time.sleep(2)
            if final is None:
                raise RuntimeError(
                    f"Pass 1 incomplete: fallback chunk {index}/{len(source['chunks'])} has no valid parsed response"
                )
            final_by_index[index] = final
        if sorted(final_by_index) != list(range(1, len(source["chunks"]) + 1)):
            raise RuntimeError("Chunked Pass 1 did not complete every chunk")
        ordered = [final_by_index[i] for i in range(1, len(source["chunks"]) + 1)]

    pass1_context = build_context(ordered, source["unique"])
    pass1_hash = context_hash(pass1_context)
    replayed, replay_context = replay(
        raw, source["parser"], source["unique"], mode,
        source["strip_prose"], len(source["chunks"]),
    )
    replay_hash = context_hash(replay_context)
    if replayed != ordered or replay_hash != pass1_hash:
        raise RuntimeError(f"Saved-response Pass 1 replay mismatch: live={pass1_hash}; replay={replay_hash}")

    write_json(out / "pass1-context.json", pass1_context)
    if mode == "whole_document":
        final_records = [{"stage": mode, "chunk_index": 0, "parsed": ordered[0]}]
    else:
        final_records = [
            {"stage": mode, "chunk_index": i, "parsed": ordered[i - 1]}
            for i in range(1, len(ordered) + 1)
        ]
    write_json(out / "parsed-responses-final.json", final_records)
    stage = {
        "status": "PASS1_EXTRACTION_COMPLETE_AWAITING_TEMPLATE_CONTEXT",
        "pass1_mode": mode,
        "whole_document_attempted": source["whole_doc_eligible"],
        "chunked_fallback_used": mode == "chunked_fallback",
        "source_commit": cfg["source_commit"],
        "configuration": cfg,
        "chunk_ranges": [] if mode == "whole_document" else [
            {"chunk_index": i, "start": (i - 1) * cfg["fallback_chunk_step"],
             "end": (i - 1) * cfg["fallback_chunk_step"] + len(chunk), "chars": len(chunk)}
            for i, chunk in enumerate(source["chunks"], 1)
        ],
        "api_attempt_count": counter[0],
        "response_record_count": len(raw),
        "pass1_context_sha256": pass1_hash,
        "saved_response_replay_pass1_context_sha256": replay_hash,
        "pass1_replay_verified": True,
    }
    write_json(out / "pass1-stage.json", stage)
    return stage


def build_template_context(source, out: Path) -> dict[str, Any]:
    stage_path = out / "pass1-stage.json"
    raw_path = out / "raw-responses.json"
    pass1_path = out / "pass1-context.json"
    for path in (stage_path, raw_path, pass1_path):
        if not path.is_file():
            raise RuntimeError(f"Required Pass 1 output is missing: {path.name}")
    stage = json.loads(stage_path.read_text(encoding="utf-8"))
    if stage.get("status") != "PASS1_EXTRACTION_COMPLETE_AWAITING_TEMPLATE_CONTEXT":
        raise RuntimeError("Pass 1 stage marker is missing or has an unexpected status")
    mode = stage.get("pass1_mode")
    if mode not in ("whole_document", "chunked_fallback"):
        raise RuntimeError(f"Unexpected Pass 1 mode in stage marker: {mode}")
    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    ordered, replayed_pass1 = replay(
        raw, source["parser"], source["unique"], mode,
        source["strip_prose"], len(source["chunks"]),
    )
    saved_pass1 = json.loads(pass1_path.read_text(encoding="utf-8"))
    pass1_hash = context_hash(replayed_pass1)
    if pass1_hash != stage.get("pass1_context_sha256") or pass1_hash != context_hash(saved_pass1):
        raise RuntimeError("Pass 1 saved-response replay does not match the frozen Pass 1 context hash")

    payload = build_full_template_context(
        replayed_pass1, source["text"], source["domain_detector"], source["redteam_template"]
    )
    if payload["pass1_context_sha256"] != pass1_hash:
        raise RuntimeError("Full-template context does not reference the verified Pass 1 context")
    write_json(out / "context.json", payload)

    cfg = source["config"]
    hashes = {
        name: sha256((out / name).read_bytes())
        for name in ("raw-responses.json", "parsed-responses.json",
                     "parsed-responses-final.json", "attempt-log.json",
                     "declared-settings.json", "pass1-context.json",
                     "pass1-stage.json", "context.json")
    }
    manifest = {
        "status": "PASS1_COMPLETE_CONTEXT_FROZEN",
        "run_type": "new_current_source_configuration",
        "not_a_run27_reproduction": True,
        "first_complete_run_is_frozen": True,
        "pass1_mode": mode,
        "whole_document_attempted": stage["whole_document_attempted"],
        "chunked_fallback_used": stage["chunked_fallback_used"],
        "source_commit": cfg["source_commit"],
        "workflow_run": {
            "run_id": os.environ.get("GITHUB_RUN_ID"),
            "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
            "workflow_sha": os.environ.get("GITHUB_SHA"),
            "workflow_ref": os.environ.get("GITHUB_REF"),
        },
        "runtime": {
            "python": sys.version,
            "openai": importlib.metadata.version("openai"),
            "httpx": importlib.metadata.version("httpx"),
        },
        "configuration": cfg,
        "chunk_ranges": stage["chunk_ranges"],
        "api_attempt_count": stage["api_attempt_count"],
        "response_record_count": stage["response_record_count"],
        "pass1_context_sha256": pass1_hash,
        "pass1_saved_response_replay_verified": True,
        "domain_key": payload["domain_key"],
        "domain_snippet": payload["domain_snippet"],
        "template_sha256": payload["template_sha256"],
        "payload_sha256": payload["payload_sha256"],
        "rendered_prompt_sha256": payload["rendered_prompt_sha256"],
        "context_sha256": payload["payload_sha256"],
        "full_template_context_built_in_separate_step": True,
        "file_sha256": hashes,
    }
    write_json(out / "manifest.json", manifest)
    names = ("raw-responses.json", "parsed-responses.json", "parsed-responses-final.json",
             "pass1-context.json", "pass1-stage.json", "context.json", "manifest.json",
             "attempt-log.json", "declared-settings.json")
    (out / "SHA256SUMS").write_text("".join(
        f"{sha256((out / name).read_bytes())}  {name}\n" for name in names), encoding="utf-8")
    return manifest


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--source-root", required=True, type=Path)
    p.add_argument("--output-dir", required=True, type=Path)
    p.add_argument("--validate-only", action="store_true")
    p.add_argument("--build-template-context", action="store_true")
    args = p.parse_args()
    if args.validate_only and args.build_template_context:
        p.error("--validate-only and --build-template-context are mutually exclusive")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    try:
        source = load_source(args.source_root)
        write_json(args.output_dir / "declared-settings.json", source["config"])
        if args.validate_only:
            print(json.dumps({"validated": True, "settings": source["config"]}, ensure_ascii=False))
            return 0
        if args.build_template_context:
            manifest = build_template_context(source, args.output_dir)
            print(json.dumps({
                "status": manifest["status"],
                "context_sha256": manifest["context_sha256"],
                "payload_sha256": manifest["payload_sha256"],
                "domain_key": manifest["domain_key"],
            }, ensure_ascii=False))
            return 0
        stage = run(source, args.output_dir)
        print(json.dumps({
            "status": stage["status"],
            "pass1_context_sha256": stage["pass1_context_sha256"],
            "pass1_mode": stage["pass1_mode"],
            "api_attempt_count": stage["api_attempt_count"],
        }, ensure_ascii=False))
        return 0
    except Exception as exc:
        key = os.environ.get("NVIDIA_API_KEY", "").strip()
        failure = {"status": "PASS1_FAILED", "error_type": type(exc).__name__,
                   "error": redact(str(exc), key), "source_commit_expected": SOURCE_COMMIT,
                   "recorded_at_unix": time.time()}
        write_json(args.output_dir / "failure.json", failure)
        print(json.dumps(failure, ensure_ascii=False), file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
