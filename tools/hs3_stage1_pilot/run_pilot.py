"""HS3 Stage 1 pilot runner. Manual dispatch only; nothing here authorises a run.

prepare: verify every pinned hash fail-closed (NDS x2 copies, approved prompt,
  approved chunk list, pinned validator, pinned validator tests), regenerate the
  chunk list from the NDS text and require equality with the approved chunks,
  verify the extracted system prompt, write pilot-plan.json (20 chunks x 3 = 60).
execute: call the NVIDIA endpoint per plan item. Requires NVIDIA_API_KEY.
  Hard cap 200 attempts counting retries. Every attempt (success or error) is
  appended to pilot-records.jsonl and flushed immediately. One retry, transport
  failures only (HTTP 429/5xx, timeout, connection error), with backoff.
score: read pilot-records.jsonl, run the pinned validator per raw occurrence,
  add the runner-layer non_contiguous flag (validator is pinned, unmodified),
  write metrics.json and print the same numbers to console.

G4 = union(ambiguous, over_length, non_contiguous) / raw occurrences.
Unsupported alone is G3, not G4. non_contiguous (provisional, option B): an
unsupported occurrence carrying an explicit omission marker, or coverable by
>=3 disjoint in-chunk fragments (>=3 words each, >=80% of quote words covered).
It is an independent per-occurrence boolean; a multi-failure occurrence counts
once in the G4 union.

Revision 1 (of max 2) after pilot run 50028861944: all 60 calls returned
HTTP 200 with finish_reason=length, reasoning_tokens=4096 exhausting
max_tokens, content null -- reasoning was on by endpoint default and ate the
whole budget before any answer. Fix: reasoning explicitly OFF via
chat_template_kwargs={"enable_thinking": False} in the raw request body
(the OpenAI SDK spelling is extra_body={"chat_template_kwargs": ...}; raw
HTTP merges extra_body fields at body top level). This is the parameter
proven live in this repo for Nemotron-120B (app.py judge path: clean JSON
~110 tokens) and documented for this model (NVIDIA NIM API reference:
chat_template_kwargs optional; reasoning_effort none/low/high, default high,
"prefer reasoning_effort"). reasoning_effort is deliberately NOT sent:
app.py records "reasoning_effort": "none" causing BadRequestError on this
endpoint, so the proven chat_template_kwargs alone is used. max_tokens also
raised 4096 -> 8192 as headroom if any reasoning leaks. Prompt/chunk bytes
unchanged. Cumulative cap: 60 attempts used in run 50028861944, 140 remain
of 200; execute enforces the remaining budget, not a fresh 200.
top_p/seed/response_format remain not set, endpoint default.
"""
import hashlib
import json
import os
import re
import socket
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

CAP = 200
PRIOR_ATTEMPTS = 60  # run 50028861944; cumulative cap across revisions
REVISION = 1  # call-setting revision 1 of max 2
# Revision 2 (prompt revision, max 2): after pilot rev1 (60) + fixtures (60),
# cumulative prior = 180, 20 remain. Plan = 6 chunks x 3 = 18 + 2 retry
# reserve = 20. Chunk stride [0,3,6,9,12,15] was fixed in revision2-plan.json
# before any per-chunk unsupported breakdown was known.
REV2_PRIOR_ATTEMPTS = 180
REV2_CHUNKS = (0, 3, 6, 9, 12, 15)
REV2_PLANNED_CALLS = 18
REV2_RETRY_RESERVE = 2
PROMPT_V2_SHA256 = "d3fa89462593f02289e69133507c9b142c2520f6a087b84be5ba94b70be8d08a"
PROMPT_V2_PATH = "docs/hs3-stage1-pilot/prompt-v2.md"


def _cfg(revision):
    if revision == 1:
        return {"revision": 1, "prior": PRIOR_ATTEMPTS,
                "prompt_path": PATHS["prompt"], "prompt_sha": EXPECTED["prompt"],
                "chunks": None, "planned": 60}
    if revision == 2:
        return {"revision": 2, "prior": REV2_PRIOR_ATTEMPTS,
                "prompt_path": PROMPT_V2_PATH, "prompt_sha": PROMPT_V2_SHA256,
                "chunks": REV2_CHUNKS, "planned": REV2_PLANNED_CALLS}
    fail(f"unknown revision {revision!r}")
L_MAX = 500
MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
ENDPOINT = "https://integrate.api.nvidia.com/v1/chat/completions"
REPEATS = (1, 2, 3)
RETRY_BACKOFF_SECONDS = 5

EXPECTED = {
    "nds": "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb",
    "chunk": "53140b8c3d9420afa8fd81a3236f91c3ca3decbcc68a62395b1c18b226e4f829",
    "prompt": "fb7e26a728f722266e3be071b80dcb709fdca7f83390c8ae7d2de0143f6e3be4",
    "validator": "2ca58840882621c16c007ff96110b020e79c41f89594b8c5366538d778442d1b",
    # Validator tests file only; runner tests (test_run_pilot.py) are not pinned.
    "tests": "a0598323e44c408f6d0bbc509a3ecc36920bcd80aa67aeee201af8a9e38a1948",
}
PATHS = {
    "nds": "data/nds_canonical_text.txt",
    "nds_tests_copy": "tools/hs3_stage1_pilot/data/nds_canonical_text.txt",
    "chunk": "docs/hs3-stage1-pilot/NDS_pilot_chunk_list_corrected.json",
    "prompt": "docs/hs3-stage1-pilot/prompt-v1.md",
    "validator": "tools/hs3_stage1_pilot/validator/hs3_stage1_validator.py",
    "tests": "tools/hs3_stage1_pilot/tests/test_hs3_stage1_validator.py",
}
CALL_SETTINGS = {
    "model": MODEL,
    "endpoint": ENDPOINT,
    "temperature": 0,
    "max_tokens": 8192,
    "timeout_seconds": 180,
    "top_p": "not set, endpoint default",
    "seed": "not set, endpoint default",
    "response_format": "not set, endpoint default",
    "reasoning_mode": "off: chat_template_kwargs.enable_thinking=false",
    "chat_template_kwargs": {"enable_thinking": False},
    "reasoning_effort": "not sent (repo record: 'none' caused BadRequest on this endpoint)",
    "revision": REVISION,
    "prior_attempts": PRIOR_ATTEMPTS,
    "retry": "max 1, transport failures only (HTTP 429/5xx, timeout, connection error), "
             f"{RETRY_BACKOFF_SECONDS}s backoff, counted against the 200 cap",
    "call_cap": CAP,
    "call_cap_remaining_this_run": CAP - PRIOR_ATTEMPTS,
    "l_max": L_MAX,
}
WS = frozenset(chr(c) for c in (
    0x0009, 0x000A, 0x000B, 0x000C, 0x000D, 0x0020, 0x0085, 0x00A0, 0x1680,
    0x2000, 0x2001, 0x2002, 0x2003, 0x2004, 0x2005, 0x2006, 0x2007, 0x2008,
    0x2009, 0x200A, 0x2028, 0x2029, 0x202F, 0x205F, 0x3000))
assert len(WS) == 25


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fail(msg):
    raise SystemExit(f"FAIL: {msg}")


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def extract_system_prompt(raw, revision=1):
    """Extract section-2 system message, preserving internal spaces/newlines
    exactly (only leading/trailing whitespace of the block is stripped)."""
    marker = "## 2. System message"
    if marker not in raw:
        fail("system message marker missing from prompt file")
    section = raw.split(marker, 1)[1]
    start = section.find("You extract claims")
    if start < 0:
        fail("'You extract claims' not found in system message section")
    body = section[start:]
    end = body.find("\n## 3.")
    if end < 0:
        fail("section 3 marker missing after system message")
    prompt = body[:end].strip()
    verify_system_prompt(prompt, revision)
    return prompt


def verify_system_prompt(prompt, revision=1):
    if not re.match(r"You extract claims\s+from\b", prompt):
        fail(f"system prompt does not start 'You extract claims from': {prompt[:60]!r}")
    if "claimsfrom" in prompt:
        fail("system prompt contains 'claimsfrom' (lost space in extraction)")
    if revision == 2:
        if "Page furniture breaks continuity" not in prompt:
            fail("revision-2 page-furniture rule not found in system prompt")
        if not re.search(r"6\.\s+Each quotation must be no longer than\s+500\b", prompt):
            fail("rule 6 (500 character limit) not found in revision-2 prompt")
        if not re.search(r"7\.\s+List every distinct claim\b", prompt):
            fail("rule 7 (every distinct claim) not found in revision-2 prompt")
    else:
        if not re.search(r"4\.\s+Each quotation must be no longer than\s+500\b", prompt):
            fail("rule 4 (500 character limit) not found in system prompt")
        if not re.search(r"5\.\s+List every distinct claim\b", prompt):
            fail("rule 5 (every distinct claim) not found in system prompt")
    return True


def snap(text, p):
    if p >= len(text):
        return len(text)
    q = p
    while q > 0 and text[q - 1] not in WS:
        q -= 1
    return q


def regen_chunks(text):
    chunks, start, end = [], 0, snap(text, 4000)
    while True:
        chunks.append({"id": len(chunks), "start": start, "end": end,
                       "sha256": hashlib.sha256(text[start:end].encode("utf-8")).hexdigest()})
        if end >= len(text):
            return chunks
        start = snap(text, end - 800)
        end = len(text) if start + 4000 >= len(text) else snap(text, start + 4000)


def verify_hashes(root=".", revision=1):
    root = Path(root)
    cfg = _cfg(revision)
    actual = {}
    paths = dict(PATHS)
    paths["prompt"] = cfg["prompt_path"]
    for key, rel in paths.items():
        path = root / rel
        if not path.exists():
            fail(f"missing required file: {rel}")
        actual[key] = sha256_file(path)
        expected = (EXPECTED["nds"] if key == "nds_tests_copy"
                    else cfg["prompt_sha"] if key == "prompt" else EXPECTED[key])
        if actual[key] != expected:
            fail(f"{key} hash mismatch for {rel}: got {actual[key]}, expected {expected}")
    return actual


def load_approved(root="."):
    root = Path(root)
    text = (root / PATHS["nds"]).read_text(encoding="utf-8")
    approved = json.loads((root / PATHS["chunk"]).read_text(encoding="utf-8"))
    return text, approved


def prepare(root=".", plan_path="pilot-plan.json", revision=1):
    root = Path(root)
    cfg = _cfg(revision)
    actual = verify_hashes(root, revision)
    text, approved = load_approved(root)
    if approved.get("source_sha256") != EXPECTED["nds"]:
        fail("chunk list source_sha256 does not match pinned NDS hash")
    regenerated = regen_chunks(text)
    if regenerated != approved["chunks"]:
        fail("chunk regeneration does not equal approved chunks")
    prompt = extract_system_prompt(
        (root / cfg["prompt_path"]).read_text(encoding="utf-8"), revision)
    selected = [c for c in approved["chunks"]
                if cfg["chunks"] is None or c["id"] in cfg["chunks"]]
    if cfg["chunks"] is not None and [c["id"] for c in selected] != list(cfg["chunks"]):
        fail("revision-2 chunk selection does not match approved chunks")
    call_settings = {**CALL_SETTINGS, "revision": revision,
                     "prior_attempts": cfg["prior"],
                     "call_cap_remaining_this_run": CAP - cfg["prior"]}
    plan = {
        "plan_version": 2,
        "revision": revision,
        "prior_attempts": cfg["prior"],
        "cap_remaining": CAP - cfg["prior"],
        "created_utc": now_utc(),
        "model": MODEL,
        "call_settings": call_settings,
        "hashes": {
            "prompt_sha256": actual["prompt"],
            "chunk_list_sha256": actual["chunk"],
            "validator_sha256": actual["validator"],
            "validator_tests_sha256": actual["tests"],
            "nds_sha256": actual["nds"],
        },
        "system_prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "call_count": len(selected) * len(REPEATS),
        "planned_calls": cfg["planned"],
        "retry_reserve": (CAP - cfg["prior"] - cfg["planned"]),
        "selected_chunks": [c["id"] for c in selected],
        "call_cap": CAP,
        "call_cap_remaining_this_run": CAP - cfg["prior"],
        "calls": [
            {"chunk_id": c["id"], "chunk_start": c["start"], "chunk_end": c["end"],
             "chunk_sha256": c["sha256"], "repeat": r,
             "prompt_sha256": actual["prompt"],
             "reasoning_mode": CALL_SETTINGS["reasoning_mode"]}
            for c in selected for r in REPEATS
        ],
    }
    if plan["call_count"] != cfg["planned"]:
        fail(f"plan must contain {cfg['planned']} calls, got {plan['call_count']}")
    if cfg["prior"] + plan["call_count"] > CAP:
        fail("planned calls exceed cumulative cap")
    Path(plan_path).write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(f"prepare OK: hashes verified (prompt={actual['prompt'][:12]}... "
          f"chunk={actual['chunk'][:12]}... validator={actual['validator'][:12]}... "
          f"tests={actual['tests'][:12]}... nds={actual['nds'][:12]}...), "
          f"chunk regeneration equals approved ({len(regenerated)} chunks), "
          f"system prompt verified, plan={plan['call_count']} calls, model={MODEL}, "
          f"reasoning_mode=off (chat_template_kwargs.enable_thinking=false), "
          f"revision={revision}, prior_attempts={cfg['prior']}, "
          f"cap_remaining={CAP - cfg['prior']}")
    return plan


def is_retryable(exc):
    """Transport failures only: HTTP 429/5xx, timeout, connection error."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code == 429 or 500 <= exc.code <= 599
    return isinstance(exc, (urllib.error.URLError, TimeoutError, socket.timeout,
                            ConnectionError))


def _response_meta(raw):
    meta = {"response_model": None, "finish_reason": None, "usage": None,
            "reasoning_tokens": None, "reasoning_content_chars": None,
            "content_is_null": None}
    try:
        data = json.loads(raw)
        meta["response_model"] = data.get("model")
        meta["usage"] = data.get("usage")
        usage = data.get("usage") or {}
        details = usage.get("completion_tokens_details") or {}
        meta["reasoning_tokens"] = details.get(
            "reasoning_tokens", usage.get("reasoning_tokens"))
        choices = data.get("choices") or []
        if choices:
            meta["finish_reason"] = choices[0].get("finish_reason")
            msg = choices[0].get("message") or {}
            rc = msg.get("reasoning_content")
            meta["reasoning_content_chars"] = len(rc) if isinstance(rc, str) else None
            meta["content_is_null"] = msg.get("content") is None
    except Exception:
        pass
    return meta


def execute(root=".", plan_path="pilot-plan.json", records_path="pilot-records.jsonl",
            environ=None, opener=None, sleep=time.sleep, revision=1):
    root = Path(root)
    environ = os.environ if environ is None else environ
    opener = urllib.request.urlopen if opener is None else opener
    key = environ.get("NVIDIA_API_KEY")
    if not key:
        fail("NVIDIA_API_KEY is not set; refusing to execute")
    cfg = _cfg(revision)
    verify_hashes(root, revision)
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    if isinstance(plan, dict) and "revision" in plan:
        if plan.get("revision") != revision or plan.get("prior_attempts") != cfg["prior"]:
            fail(f"plan revision/prior mismatch: plan revision={plan.get('revision')} "
                 f"prior={plan.get('prior_attempts')}, expected {revision}/{cfg['prior']}")
        if plan.get("call_count") != cfg["planned"]:
            fail(f"plan call_count {plan.get('call_count')} != planned {cfg['planned']}")
    calls = plan["calls"] if isinstance(plan, dict) else plan
    if isinstance(plan, dict) and "revision" in plan and len(calls) != cfg["planned"]:
        fail(f"plan has {len(calls)} calls, expected {cfg['planned']}")
    if cfg["chunks"] is not None and {c["chunk_id"] for c in calls} != set(cfg["chunks"]):
        fail("plan chunk ids do not match revision-2 selection")
    text, approved = load_approved(root)
    chunks = {c["id"]: c for c in approved["chunks"]}
    prompt = extract_system_prompt(
        (root / cfg["prompt_path"]).read_text(encoding="utf-8"), revision)
    call_settings = {**CALL_SETTINGS, "revision": revision,
                     "prior_attempts": cfg["prior"],
                     "call_cap_remaining_this_run": CAP - cfg["prior"]}
    if Path(records_path).exists() and Path(records_path).stat().st_size > 0:
        fail(f"{records_path} already exists and is non-empty; refusing to mix runs")
    count = 0
    with open(records_path, "a", encoding="utf-8") as out:
        for item in calls:
            for attempt in (0, 1):
                if cfg["prior"] + count >= CAP:
                    fail(f"cumulative {CAP} call cap reached "
                         f"({cfg['prior']} prior + {count} this run); stopping "
                         f"(records flushed to {records_path})")
                count += 1
                c = chunks[item["chunk_id"]]
                body = json.dumps({
                    "model": MODEL, "temperature": CALL_SETTINGS["temperature"],
                    "max_tokens": CALL_SETTINGS["max_tokens"],
                    "chat_template_kwargs": {"enable_thinking": False},
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content":
                            'Passage:\n"""\n' + text[c["start"]:c["end"]] +
                            '\n"""\n\nReturn the JSON object.'},
                    ]}).encode("utf-8")
                req = urllib.request.Request(
                    ENDPOINT, data=body,
                    headers={"Authorization": f"Bearer {key}",
                             "Content-Type": "application/json"})
                rec = {**item, "attempt": attempt, "model": MODEL,
                       "call_settings": call_settings,
                       "reasoning_mode": CALL_SETTINGS["reasoning_mode"],
                       "revision": revision, "prior_attempts": cfg["prior"],
                       "started_utc": now_utc(), "http_status": None,
                       "response_model": None, "finish_reason": None,
                       "usage": None, "reasoning_tokens": None,
                       "reasoning_content_chars": None, "content_is_null": None,
                       "raw": None, "error": None}
                try:
                    with opener(req, timeout=CALL_SETTINGS["timeout_seconds"]) as resp:
                        rec["http_status"] = getattr(resp, "status", 200)
                        rec["raw"] = resp.read().decode("utf-8", errors="replace")
                    rec.update(_response_meta(rec["raw"]))
                    rec["finished_utc"] = now_utc()
                    out.write(json.dumps(rec) + "\n"); out.flush(); os.fsync(out.fileno())
                    break
                except Exception as exc:  # every error attempt is recorded in jsonl
                    rec["finished_utc"] = now_utc()
                    if isinstance(exc, urllib.error.HTTPError):
                        rec["http_status"] = exc.code
                        try:
                            rec["raw"] = exc.read().decode("utf-8", errors="replace")
                        except Exception:
                            rec["raw"] = None
                        if rec["raw"]:
                            rec.update(_response_meta(rec["raw"]))
                    rec["error"] = {"type": type(exc).__name__, "message": str(exc),
                                    "http_status": rec["http_status"],
                                    "retryable": is_retryable(exc)}
                    out.write(json.dumps(rec) + "\n"); out.flush(); os.fsync(out.fileno())
                    if attempt == 0 and is_retryable(exc):
                        sleep(RETRY_BACKOFF_SECONDS)
                        continue
                    break
    print(f"execute done: attempts={count} this run, cumulative={cfg['prior'] + count}/{CAP}, records={records_path}")
    return count


_EXPLICIT_MARKER = re.compile(r"\.\.\.|…|\[\s*\.\.\.\s*\]|\[\s*omitted\s*\]", re.IGNORECASE)


def _fragment_cover(quote_words, chunk_norm):
    """Greedy cover of quote words by disjoint in-chunk fragments.

    Returns (fragment_count, covered_words). A fragment is a run of >=3
    consecutive quote words appearing verbatim (normalised) in the chunk at a
    source position not overlapping any previously used fragment span.
    """
    used_spans, fragments, covered, i = [], 0, 0, 0
    while i < len(quote_words):
        best = None
        for j in range(len(quote_words), i + 2, -1):  # longest first, >=3 words
            frag = " ".join(quote_words[i:j])
            pos = chunk_norm.find(frag)
            while pos >= 0 and any(pos < e and s < pos + len(frag) for s, e in used_spans):
                pos = chunk_norm.find(frag, pos + 1)
            if pos >= 0:
                best = (j, pos, pos + len(frag))
                break
        if best is None:
            i += 1
        else:
            fragments += 1
            covered += best[0] - i
            used_spans.append((best[1], best[2]))
            i = best[0]
    return fragments, covered


def non_contiguous_flag(quote, chunk_text, validator, supported):
    """Provisional option-B flag, runner layer only. Independent per occurrence.

    True iff no contiguous match (unsupported) AND either an explicit omission
    marker, or >=3 disjoint fragments cover >=80% of normalised words.
    """
    if supported:
        return False
    if _EXPLICIT_MARKER.search(validator.drop_ignorables(quote)):
        return True
    words = validator.normalise(quote).split()
    if len(words) < 9:
        return False
    fragments, covered = _fragment_cover(words, validator.normalise(chunk_text))
    return fragments >= 3 and covered / len(words) >= 0.80


def parse_record_quotes(rec):
    """Strict schema parse, no repair. Returns list[str] or raises ValueError."""
    if rec.get("error"):
        raise ValueError(f"transport/error record: {rec['error'].get('type')}")
    raw = rec.get("raw")
    if not isinstance(raw, str):
        raise ValueError("record has no raw response")
    data = json.loads(raw)
    content = data["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("message content is not a string")
    payload = json.loads(content)
    if not isinstance(payload, dict) or not isinstance(payload.get("quotes"), list):
        raise ValueError("payload is not an object with a quotes list")
    if not all(isinstance(q, str) for q in payload["quotes"]):
        raise ValueError("quotes list contains a non-string")
    return payload["quotes"]


def _rate(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "rate": (numerator / denominator) if denominator else None}


def _union_length(spans):
    """Half-open [start, end) union length; overlaps counted once."""
    total, cur_s, cur_e = 0, None, None
    for s, e in sorted(spans):
        if cur_e is None or s > cur_e:
            if cur_e is not None:
                total += cur_e - cur_s
            cur_s, cur_e = s, e
        else:
            cur_e = max(cur_e, e)
    if cur_e is not None:
        total += cur_e - cur_s
    return total


def decision_band(m0_rate, g5_rate):
    if m0_rate is None:
        return "stop: no raw occurrences scored"
    if m0_rate < 0.80:
        return "stop (M0 < 80%)"
    if m0_rate < 0.90:
        return "permit prompt revision, max 2 (80% <= M0 < 90%)"
    if g5_rate is not None and g5_rate >= 0.95:
        return "proceed to fixture approval (M0 >= 90% and G5 >= 95%)"
    return "hold: M0 >= 90% but G5 < 95%, do not proceed"


def score(root=".", records_path="pilot-records.jsonl", metrics_path="metrics.json",
          revision=1):
    root = Path(root)
    cfg = _cfg(revision)
    verify_hashes(root, revision)
    sys.path.insert(0, str(root / "tools/hs3_stage1_pilot/validator"))
    import hs3_stage1_validator as validator
    text, approved = load_approved(root)
    chunks = {c["id"]: c for c in approved["chunks"]}
    records = []
    for line in Path(records_path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                records.append({"chunk_id": None,
                                "error": {"type": "malformed_jsonl_line"}})

    occurrences = []
    valid_calls = empty_calls = 0
    per_chunk_calls = Counter()
    per_chunk_valid_calls = Counter()
    per_call_spans = {}
    for idx, rec in enumerate(records):
        cid = rec.get("chunk_id")
        per_chunk_calls[cid] += 1
        try:
            quotes = parse_record_quotes(rec)
            if cid not in chunks:
                raise ValueError(f"unknown chunk_id {cid!r}")
        except Exception:
            continue
        valid_calls += 1
        per_chunk_valid_calls[cid] += 1
        if not quotes:
            empty_calls += 1
        c = chunks[cid]
        chunk_text = text[c["start"]:c["end"]]
        for q in quotes:
            r = validator.validate_occurrence(cid, chunk_text, c["start"], q, L_MAX)
            supported = "unsupported" not in r.failures and "ambiguous" not in r.failures
            nc = non_contiguous_flag(q, chunk_text, validator, supported)
            occurrences.append({
                "chunk_id": cid, "record_index": idx, "quote": q,
                "valid": r.valid, "failures": list(r.failures),
                "unsupported": "unsupported" in r.failures,
                "ambiguous": "ambiguous" in r.failures,
                "over_length": "over_length" in r.failures,
                "non_contiguous": nc,
                "probable_splice": bool(r.probable_splice),
                "cls": r.cls, "start": r.start, "end": r.end,
                "norm_len": r.norm_len, "normalized": r.normalized,
            })
            if r.valid and r.start is not None:
                per_call_spans.setdefault((cid, idx), []).append((r.start, r.end))

    total = len(occurrences)
    attempted = len(records)
    n_valid = sum(o["valid"] for o in occurrences)
    n_uns = sum(o["unsupported"] for o in occurrences)
    n_amb = sum(o["ambiguous"] for o in occurrences)
    n_over = sum(o["over_length"] for o in occurrences)
    n_nc = sum(o["non_contiguous"] for o in occurrences)
    n_g4 = sum(1 for o in occurrences
               if o["ambiguous"] or o["over_length"] or o["non_contiguous"])
    n_splice = sum(o["probable_splice"] for o in occurrences)

    overlap_zones = {}
    ordered = [chunks[k] for k in sorted(chunks)]
    for i, c in enumerate(ordered):
        zones = []
        if i > 0:
            zones.append((c["start"], ordered[i - 1]["end"]))
        if i < len(ordered) - 1:
            zones.append((ordered[i + 1]["start"], c["end"]))
        overlap_zones[c["id"]] = [(s, e) for s, e in zones if s < e]
    n_valid_in_overlap = sum(
        1 for o in occurrences if o["valid"] and o["start"] is not None and
        any(o["start"] < e and s < o["end"] for s, e in overlap_zones[o["chunk_id"]]))
    seen_spans, dup_valid = set(), 0
    for o in occurrences:
        if o["valid"] and o["start"] is not None:
            if (o["start"], o["end"]) in seen_spans:
                dup_valid += 1
            seen_spans.add((o["start"], o["end"]))

    per_chunk, g6_flagged = {}, []
    for c in ordered:
        cid = c["id"]
        occ = [o for o in occurrences if o["chunk_id"] == cid]
        spans = [(o["start"], o["end"]) for o in occ
                 if o["valid"] and o["start"] is not None]
        coverage = _union_length(spans) / (c["end"] - c["start"])
        if coverage > 0.15:
            g6_flagged.append(cid)
        per_chunk[str(cid)] = {
            "chunk_start": c["start"], "chunk_end": c["end"],
            "calls_attempted": per_chunk_calls.get(cid, 0),
            "valid_calls": per_chunk_valid_calls.get(cid, 0),
            "raw_occurrences": len(occ),
            "valid_occurrences": sum(o["valid"] for o in occ),
            "M0": _rate(sum(o["valid"] for o in occ), len(occ)),
            "G3_unsupported": _rate(sum(o["unsupported"] for o in occ), len(occ)),
            "G4_union": _rate(sum(1 for o in occ if o["ambiguous"] or o["over_length"]
                                  or o["non_contiguous"]), len(occ)),
            "quotes_per_valid_call": (len(occ) / per_chunk_valid_calls[cid]
                                      if per_chunk_valid_calls.get(cid) else None),
            "G6_coverage": coverage,
            "G6_flag_inspect": coverage > 0.15,
            "G6_max_per_call_coverage": max(
                (_union_length(s) / (c["end"] - c["start"])
                 for (cc, _), s in per_call_spans.items() if cc == cid), default=0.0),
        }

    lengths = sorted(o["norm_len"] for o in occurrences)
    reasoning_tokens = [r["reasoning_tokens"] for r in records
                        if isinstance(r.get("reasoning_tokens"), (int, float))]
    # Fall back to usage details for records written before this field existed.
    if not reasoning_tokens:
        for r in records:
            d = ((r.get("usage") or {}).get("completion_tokens_details") or {})
            if isinstance(d.get("reasoning_tokens"), (int, float)):
                reasoning_tokens.append(d["reasoning_tokens"])
    metrics = {
        "definitions": {
            "M0": "valid raw occurrences / raw occurrences",
            "G3": "unsupported / raw occurrences, threshold <= 0.05",
            "G4": "union(ambiguous, over_length, non_contiguous) / raw occurrences, "
                  "threshold <= 0.10; unsupported alone is not in G4",
            "non_contiguous": "provisional option B, runner layer: unsupported and "
                              "(explicit omission marker or >=3 disjoint fragments "
                              ">=3 words each covering >=80% of quote words)",
            "G5": "valid completed calls / calls attempted (retries are separate "
                  "attempts; original failure is never erased), threshold >= 0.95",
            "G6": "per chunk, half-open union of valid spans / chunk code points, "
                  "overlaps once; >0.15 is an inspect flag only, not a gate",
            "empty_call_rate": "empty valid calls / valid calls",
            "overlap_excluded": "M0 after removing duplicate valid occurrences of an "
                                "already-seen span (overlap/repeat double-count), "
                                "denominator reduced by the same count",
        },
        "hashes": {"prompt_sha256": cfg["prompt_sha"],
                   "chunk_list_sha256": EXPECTED["chunk"],
                   "validator_sha256": EXPECTED["validator"],
                   "nds_sha256": EXPECTED["nds"]},
        "model": MODEL,
        "revision": revision,
        "prior_attempts": cfg["prior"],
        "cumulative_attempts": cfg["prior"] + attempted,
        "cap_remaining_after": CAP - cfg["prior"] - attempted,
        "reasoning": {
            "mode": CALL_SETTINGS["reasoning_mode"],
            "records_with_reasoning_tokens": len(reasoning_tokens),
            "reasoning_tokens_total": sum(reasoning_tokens),
            "reasoning_tokens_max": max(reasoning_tokens) if reasoning_tokens else None,
            "content_null_records": sum(1 for r in records
                                        if r.get("content_is_null") is True),
            "finish_length_records": sum(1 for r in records
                                         if r.get("finish_reason") == "length"),
        },
        "calls_attempted": attempted,
        "valid_calls": valid_calls,
        "empty_calls": empty_calls,
        "raw_occurrences": total,
        "valid_occurrences": n_valid,
        "M0": _rate(n_valid, total),
        "G3_unsupported": _rate(n_uns, total),
        "G4_union": _rate(n_g4, total),
        "G4_components": {"ambiguous": _rate(n_amb, total),
                          "over_length": _rate(n_over, total),
                          "non_contiguous": _rate(n_nc, total)},
        "G5_call_validity": _rate(valid_calls, attempted),
        "empty_call_rate": _rate(empty_calls, valid_calls),
        "empty_call_rate_per_attempted": _rate(empty_calls, attempted),
        "probable_splice_rate": _rate(n_splice, total),
        "non_contiguous_rate": _rate(n_nc, total),
        "quotes_per_chunk": {k: v["raw_occurrences"] for k, v in per_chunk.items()},
        "quotes_per_valid_call": (total / valid_calls) if valid_calls else None,
        "classes": dict(Counter(o["cls"] or "none" for o in occurrences)),
        "valid_classes": dict(Counter(o["cls"] or "none"
                                      for o in occurrences if o["valid"])),
        "unique_normalized_identities": len({o["normalized"] for o in occurrences}),
        "unique_valid_spans": len(seen_spans),
        "valid_in_overlap_zone": n_valid_in_overlap,
        "duplicate_valid_span_occurrences": dup_valid,
        "overlap_excluded_M0": _rate(n_valid - dup_valid, total - dup_valid),
        "norm_length": ({"min": lengths[0], "median": statistics.median(lengths),
                         "mean": sum(lengths) / len(lengths), "max": lengths[-1]}
                        if lengths else None),
        "per_chunk": per_chunk,
        "G6_flagged_chunks_inspect_only": g6_flagged,
        "pass": {
            "G3": (_rate(n_uns, total)["rate"] or 0) <= 0.05,
            "G4": (_rate(n_g4, total)["rate"] or 0) <= 0.10,
            "G5": (_rate(valid_calls, attempted)["rate"] or 0) >= 0.95,
            "G6": "flag only, not a gate",
        },
        "decision": (
            ("revision-2 descriptive check (18 calls cannot confirm G3<=5%): "
             + ("G3 <= 5% here is encouraging, not a gate pass; a larger "
                "preregistered run under a new cap decision is required"
                if (_rate(n_uns, total)["rate"] or 1) <= 0.05 else
                "G3 > 5% here means prompt revision alone did not fix it "
                "within remaining cap; any further run needs a new cap decision"))
            if revision == 2 else
            decision_band(_rate(n_valid, total)["rate"],
                          _rate(valid_calls, attempted)["rate"])),
    }
    Path(metrics_path).write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    summary = {k: metrics[k] for k in (
        "calls_attempted", "valid_calls", "empty_calls", "raw_occurrences",
        "valid_occurrences", "M0", "G3_unsupported", "G4_union", "G4_components",
        "G5_call_validity", "empty_call_rate", "probable_splice_rate",
        "non_contiguous_rate", "overlap_excluded_M0",
        "G6_flagged_chunks_inspect_only", "reasoning",
        "cumulative_attempts", "cap_remaining_after", "pass", "decision")}
    print(json.dumps(summary, indent=2))
    return metrics


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    modes = {"prepare": (prepare, 1), "execute": (execute, 1), "score": (score, 1),
             "prepare-rev2": (prepare, 2), "execute-rev2": (execute, 2),
             "score-rev2": (score, 2)}
    if mode not in modes:
        fail("usage: run_pilot.py {prepare|execute|score|"
             "prepare-rev2|execute-rev2|score-rev2}")
    fn, rev = modes[mode]
    fn(revision=rev)
