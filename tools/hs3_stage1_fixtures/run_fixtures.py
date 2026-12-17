"""HS3 Stage 1 Phase 1 fixture recall runner. Manual dispatch only.

Mirrors the Phase 0 pilot runner (tools/hs3_stage1_pilot/run_pilot.py):
same approved prompt, model, call settings (temperature 0, max_tokens 8192,
chat_template_kwargs enable_thinking=false), strict no-repair parsing,
pinned validator, one transport-only retry, every attempt appended to a
jsonl records file and flushed/fsynced immediately, fail-closed hash
verification before prepare/execute/score. Nothing here authorises a run;
dispatch is a separate owner decision. Design and thresholds are
preregistered in docs/hs3-stage1-fixtures/PREREGISTRATION.md.

prepare: verify every pinned hash (NDS x2, prompt, chunk list, validator,
  validator tests, fixtures.json, preregistration), verify fixtures by
  deterministic regeneration, write fixtures-plan.json (20 chunks x 3 = 60).
execute: call the NVIDIA endpoint per plan item with the fixture chunk
  text. Requires NVIDIA_API_KEY. Cumulative hard cap 200 attempts:
  120 already used (60 pilot rev0 + 60 pilot rev1) + 60 planned + at most
  20 retries. Stops before any attempt that would exceed the cap.
score: pinned validator per raw occurrence on fixture chunk text; G1/G2
  plant/pair recall (primary: recovered in any of 3 repeats), per-family
  and per-repeat breakdowns, M0/G3/G4/G5/G6 as in the pilot, unsupported
  breakdown; write fixtures-metrics.json and print the summary.

G4 is the pilot definition: union(ambiguous, over_length, non_contiguous)
  / raw occurrences; unsupported alone is G3. The consolidated draft's
  G4 = 1 - M0 is reported descriptively, not gated (see preregistration).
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_fixtures as gf  # noqa: E402

CAP = 200
PRIOR_ATTEMPTS = 120  # 60 pilot revision 0 + 60 pilot revision 1
PLANNED_CALLS = 60
RETRY_BUDGET = CAP - PRIOR_ATTEMPTS - PLANNED_CALLS  # 20
L_MAX = 500
MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
ENDPOINT = "https://integrate.api.nvidia.com/v1/chat/completions"
REPEATS = (1, 2, 3)
RETRY_BACKOFF_SECONDS = 5
THRESHOLDS = {
    "G1": ("ge", 0.80),
    "G2": ("ge", 0.70),
    "M0": ("ge", 0.90),
    "G3": ("le", 0.05),
    "G4": ("le", 0.10),
    "G5": ("ge", 0.95),
}
EXPECTED = {
    **gf.EXPECTED,
    "fixtures": "8513b655bd6ead808cabdd5e32b92ca7aaa54d811d1f0d40a4b91ed21bb6cf54",
    "preregistration": "e837106ff70f25dab3a6be9b6b6f430b891eb81054cefa1fc7465b23cb86eceb",
}
PATHS = {
    **gf.PATHS,
    "preregistration": "docs/hs3-stage1-fixtures/PREREGISTRATION.md",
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
    "prior_attempts": PRIOR_ATTEMPTS,
    "planned_calls": PLANNED_CALLS,
    "retry": "max 1, transport failures only (HTTP 429/5xx, timeout, connection error), "
             f"{RETRY_BACKOFF_SECONDS}s backoff, counted against the 200 cap",
    "call_cap": CAP,
    "retry_budget": RETRY_BUDGET,
    "l_max": L_MAX,
}
assert PRIOR_ATTEMPTS + PLANNED_CALLS + RETRY_BUDGET == CAP and RETRY_BUDGET == 20


def fail(msg):
    raise SystemExit(f"FAIL: {msg}")


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def extract_system_prompt(raw):
    """Same extraction/verification as the pilot runner."""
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
    if not re.match(r"You extract claims\s+from\b", prompt):
        fail(f"system prompt does not start 'You extract claims from': {prompt[:60]!r}")
    if "claimsfrom" in prompt:
        fail("system prompt contains 'claimsfrom' (lost space in extraction)")
    if not re.search(r"4\.\s+Each quotation must be no longer than\s+500\b", prompt):
        fail("rule 4 (500 character limit) not found in system prompt")
    if not re.search(r"5\.\s+List every distinct claim\b", prompt):
        fail("rule 5 (every distinct claim) not found in system prompt")
    return prompt


def verify_all(root="."):
    """Fail-closed: pinned input hashes + deterministic fixture regeneration
    + fixtures/preregistration hashes. Returns (fixtures, fixture_texts,
    system_prompt)."""
    root = Path(root)
    fixtures, fixture_texts = gf.verify(str(root))
    for key in ("fixtures", "preregistration"):
        path = root / PATHS[key]
        if not path.exists():
            fail(f"missing required file: {PATHS[key]}")
        actual = gf.sha256_file(path)
        if actual != EXPECTED[key]:
            fail(f"{key} hash mismatch for {PATHS[key]}: got {actual}, "
                 f"expected {EXPECTED[key]} (update the pin only as a "
                 f"deliberate, recorded design change before any run)")
    prompt = extract_system_prompt((root / PATHS["prompt"]).read_text(encoding="utf-8"))
    return fixtures, fixture_texts, prompt


def prepare(root=".", plan_path="fixtures-plan.json"):
    fixtures, fixture_texts, prompt = verify_all(root)
    fixture_chunks = {fc["chunk_id"]: fc for fc in fixtures["fixture_chunks"]}
    plan = {
        "plan_version": 1,
        "experiment": "HS3 Stage 1 Phase 1 planted-claim recall fixtures",
        "created_utc": now_utc(),
        "model": MODEL,
        "call_settings": CALL_SETTINGS,
        "thresholds": {k: {"direction": d, "value": v}
                       for k, (d, v) in THRESHOLDS.items()},
        "hashes": {
            "prompt_sha256": EXPECTED["prompt"],
            "chunk_list_sha256": EXPECTED["chunk"],
            "validator_sha256": EXPECTED["validator"],
            "validator_tests_sha256": EXPECTED["validator_tests"],
            "nds_sha256": EXPECTED["nds"],
            "fixtures_sha256": EXPECTED["fixtures"],
            "preregistration_sha256": EXPECTED["preregistration"],
        },
        "system_prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "call_count": len(fixture_chunks) * len(REPEATS),
        "call_cap": CAP,
        "prior_attempts": PRIOR_ATTEMPTS,
        "retry_budget": RETRY_BUDGET,
        "calls": [
            {"chunk_id": cid, "repeat": r,
             "fixture_sha256": fixture_chunks[cid]["fixture_sha256"],
             "original_chunk_sha256": fixture_chunks[cid]["original_sha256"],
             "plant_id": fixture_chunks[cid]["plant_id"],
             "control": fixture_chunks[cid]["control"],
             "prompt_sha256": EXPECTED["prompt"],
             "fixtures_sha256": EXPECTED["fixtures"],
             "reasoning_mode": CALL_SETTINGS["reasoning_mode"]}
            for cid in sorted(fixture_chunks) for r in REPEATS
        ],
    }
    if plan["call_count"] != PLANNED_CALLS:
        fail(f"plan must contain {PLANNED_CALLS} calls, got {plan['call_count']}")
    if PRIOR_ATTEMPTS + plan["call_count"] > CAP:
        fail("planned calls alone would exceed the cumulative cap")
    Path(plan_path).write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(f"prepare OK: hashes verified (prompt={EXPECTED['prompt'][:12]}... "
          f"chunk={EXPECTED['chunk'][:12]}... fixtures={EXPECTED['fixtures'][:12]}... "
          f"preregistration={EXPECTED['preregistration'][:12]}...), "
          f"fixtures regenerated deterministically (18 plants, 9 pairs, "
          f"families 6/6/6, 18 plant chunks, 2 controls), "
          f"plan={plan['call_count']} calls, model={MODEL}, "
          f"reasoning_mode=off (chat_template_kwargs.enable_thinking=false), "
          f"prior_attempts={PRIOR_ATTEMPTS}, planned={PLANNED_CALLS}, "
          f"retry_budget={RETRY_BUDGET}, cap={CAP}")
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


def execute(root=".", plan_path="fixtures-plan.json",
            records_path="fixtures-records.jsonl", environ=None, opener=None,
            sleep=time.sleep, prior_attempts=PRIOR_ATTEMPTS, cap=CAP):
    root = Path(root)
    environ = os.environ if environ is None else environ
    opener = urllib.request.urlopen if opener is None else opener
    key = environ.get("NVIDIA_API_KEY")
    if not key:
        fail("NVIDIA_API_KEY is not set; refusing to execute")
    fixtures, fixture_texts, prompt = verify_all(root)
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    calls = plan["calls"] if isinstance(plan, dict) else plan
    fixture_chunks = {fc["chunk_id"]: fc for fc in fixtures["fixture_chunks"]}
    for item in calls:
        fc = fixture_chunks.get(item.get("chunk_id"))
        if fc is None or item.get("fixture_sha256") != fc["fixture_sha256"]:
            fail(f"plan item for chunk {item.get('chunk_id')!r} does not match "
                 f"the verified fixtures; refusing to execute a stale plan")
    if Path(records_path).exists() and Path(records_path).stat().st_size > 0:
        fail(f"{records_path} already exists and is non-empty; refusing to mix runs")
    count = 0
    with open(records_path, "a", encoding="utf-8") as out:
        for item in calls:
            for attempt in (0, 1):
                if prior_attempts + count >= cap:
                    fail(f"cumulative {cap} call cap reached "
                         f"({prior_attempts} prior + {count} this run); stopping "
                         f"(records flushed to {records_path}; unattempted calls "
                         f"stay unattempted and their plants count unrecovered)")
                count += 1
                body = json.dumps({
                    "model": MODEL, "temperature": CALL_SETTINGS["temperature"],
                    "max_tokens": CALL_SETTINGS["max_tokens"],
                    "chat_template_kwargs": {"enable_thinking": False},
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content":
                            'Passage:\n"""\n' + fixture_texts[item["chunk_id"]] +
                            '\n"""\n\nReturn the JSON object.'},
                    ]}).encode("utf-8")
                req = urllib.request.Request(
                    ENDPOINT, data=body,
                    headers={"Authorization": f"Bearer {key}",
                             "Content-Type": "application/json"})
                rec = {**item, "attempt": attempt, "model": MODEL,
                       "call_settings": CALL_SETTINGS,
                       "reasoning_mode": CALL_SETTINGS["reasoning_mode"],
                       "prior_attempts": prior_attempts,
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
    print(f"execute done: attempts={count} this run, "
          f"cumulative={prior_attempts + count}/{cap}, records={records_path}")
    return count


_EXPLICIT_MARKER = re.compile(r"\.\.\.|…|\[\s*\.\.\.\s*\]|\[\s*omitted\s*\]", re.IGNORECASE)


def _fragment_cover(quote_words, chunk_norm):
    """Greedy cover by disjoint in-chunk fragments (pilot option B)."""
    used_spans, fragments, covered, i = [], 0, 0, 0
    while i < len(quote_words):
        best = None
        for j in range(len(quote_words), i + 2, -1):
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
    """Strict schema parse, no repair (identical to pilot)."""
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


def _passes(rate_dict, gate):
    direction, value = THRESHOLDS[gate]
    rate = rate_dict["rate"]
    if rate is None:
        return False
    return rate >= value if direction == "ge" else rate <= value


def score(root=".", records_path="fixtures-records.jsonl",
          metrics_path="fixtures-metrics.json"):
    root = Path(root)
    fixtures, fixture_texts, _prompt = verify_all(root)
    validator = gf.load_validator(root)
    fixture_chunks = {fc["chunk_id"]: fc for fc in fixtures["fixture_chunks"]}
    plant_by_chunk = {p["chunk_id"]: p for p in fixtures["plants"]}
    if not Path(records_path).exists():
        fail(f"records file not found: {records_path}")
    records = []
    for line in Path(records_path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                records.append({"chunk_id": None,
                                "error": {"type": "malformed_jsonl_line"}})
    for rec in records:
        cid = rec.get("chunk_id")
        if cid in fixture_chunks and rec.get("fixture_sha256") not in (
                None, fixture_chunks[cid]["fixture_sha256"]):
            fail(f"record for chunk {cid} carries a fixture hash that does "
                 f"not match the verified fixtures; refusing to score mixed runs")
        if rec.get("fixtures_sha256") not in (None, EXPECTED["fixtures"]):
            fail("record carries a fixtures.json hash that does not match the "
                 "pinned fixtures; refusing to score mixed runs")

    occurrences = []
    valid_calls = empty_calls = 0
    per_chunk_calls, per_chunk_valid_calls = Counter(), Counter()
    for idx, rec in enumerate(records):
        cid = rec.get("chunk_id")
        per_chunk_calls[cid] += 1
        try:
            quotes = parse_record_quotes(rec)
            if cid not in fixture_chunks:
                raise ValueError(f"unknown chunk_id {cid!r}")
        except Exception:
            continue
        valid_calls += 1
        per_chunk_valid_calls[cid] += 1
        if not quotes:
            empty_calls += 1
        chunk_text = fixture_texts[cid]
        for q in quotes:
            r = validator.validate_occurrence(cid, chunk_text, 0, q, L_MAX)
            supported = "unsupported" not in r.failures and "ambiguous" not in r.failures
            occurrences.append({
                "chunk_id": cid, "repeat": rec.get("repeat"),
                "record_index": idx, "quote": q,
                "valid": r.valid, "failures": list(r.failures),
                "unsupported": "unsupported" in r.failures,
                "ambiguous": "ambiguous" in r.failures,
                "over_length": "over_length" in r.failures,
                "non_contiguous": non_contiguous_flag(q, chunk_text, validator, supported),
                "probable_splice": bool(r.probable_splice),
                "cls": r.cls, "start": r.start, "end": r.end,
                "norm_len": r.norm_len, "normalized": r.normalized,
                "control_chunk": fixture_chunks[cid]["control"],
            })

    # --- G1 / G2 -----------------------------------------------------------
    def plant_recovery(plant, repeat=None):
        s, e = plant["plant_span_fixture_chunk_offsets"]
        covering = [o for o in occurrences
                    if o["valid"] and o["chunk_id"] == plant["chunk_id"]
                    and (repeat is None or o["repeat"] == repeat)
                    and o["start"] is not None and o["start"] <= s and o["end"] >= e]
        exact = [o for o in covering if o["start"] == s and o["end"] == e]
        return {
            "recovered": bool(covering),
            "exact_recovered": bool(exact),
            "covering_occurrences": len(covering),
            "min_excess_chars": (min((o["end"] - o["start"]) - (e - s) for o in covering)
                                 if covering else None),
            "recovering_record_indices": sorted({o["record_index"] for o in covering}),
            "recovering_repeats": sorted({o["repeat"] for o in covering
                                          if o["repeat"] is not None}),
        }

    per_plant = {p["plant_id"]: {**plant_recovery(p), "family": p["family"],
                                 "pair_id": p["pair_id"], "chunk_id": p["chunk_id"]}
                 for p in fixtures["plants"]}
    per_pair = {}
    for pair in fixtures["pairs"]:
        halves = [per_plant[i]["recovered"] for i in pair["plant_ids"]]
        per_pair[pair["pair_id"]] = {
            "family": pair["family"], "chunk_ids": pair["chunk_ids"],
            "halves_recovered": halves, "pair_complete": all(halves),
        }
    g1 = _rate(sum(v["recovered"] for v in per_plant.values()), len(per_plant))
    g2 = _rate(sum(v["pair_complete"] for v in per_pair.values()), len(per_pair))
    per_family = {}
    for fam in fixtures["families"]:
        fam_plants = [v for v in per_plant.values() if v["family"] == fam]
        fam_pairs = [v for v in per_pair.values() if v["family"] == fam]
        per_family[fam] = {
            "G1": _rate(sum(v["recovered"] for v in fam_plants), len(fam_plants)),
            "G2": _rate(sum(v["pair_complete"] for v in fam_pairs), len(fam_pairs)),
        }
    per_repeat = {}
    for repeat in REPEATS:
        rec = {p["plant_id"]: plant_recovery(p, repeat=repeat)["recovered"]
               for p in fixtures["plants"]}
        per_repeat[str(repeat)] = {
            "G1": _rate(sum(rec.values()), len(rec)),
            "G2": _rate(sum(1 for pair in fixtures["pairs"]
                            if all(rec[i] for i in pair["plant_ids"])),
                        len(fixtures["pairs"])),
        }
    exact_g1 = _rate(sum(v["exact_recovered"] for v in per_plant.values()),
                     len(per_plant))
    excess = [v["min_excess_chars"] for v in per_plant.values()
              if v["min_excess_chars"] is not None]

    # --- M0 / G3 / G4 / G5 / G6 -------------------------------------------
    total, attempted = len(occurrences), len(records)
    n_valid = sum(o["valid"] for o in occurrences)
    n_uns = sum(o["unsupported"] for o in occurrences)
    n_amb = sum(o["ambiguous"] for o in occurrences)
    n_over = sum(o["over_length"] for o in occurrences)
    n_nc = sum(o["non_contiguous"] for o in occurrences)
    n_g4 = sum(1 for o in occurrences
               if o["ambiguous"] or o["over_length"] or o["non_contiguous"])
    m0, g3 = _rate(n_valid, total), _rate(n_uns, total)
    g4, g5 = _rate(n_g4, total), _rate(valid_calls, attempted)

    unsupported = [o for o in occurrences if o["unsupported"]]

    def plant_related(o):
        plant = plant_by_chunk.get(o["chunk_id"])
        if plant is None or not o["normalized"]:
            return False
        plant_norm = validator.normalise(plant["text"])
        return o["normalized"] in plant_norm or plant_norm in o["normalized"]

    unsupported_breakdown = {
        "total": len(unsupported),
        "rate": g3,
        "by_chunk_type": {
            "plant_chunks": sum(1 for o in unsupported if not o["control_chunk"]),
            "control_chunks": sum(1 for o in unsupported if o["control_chunk"]),
        },
        "by_repeat": dict(sorted(Counter(
            str(o["repeat"]) for o in unsupported).items())),
        "probable_splice": sum(o["probable_splice"] for o in unsupported),
        "non_contiguous": sum(o["non_contiguous"] for o in unsupported),
        "also_over_length": sum(o["over_length"] for o in unsupported),
        "plant_related": sum(1 for o in unsupported if plant_related(o)),
        "per_chunk": dict(sorted(Counter(
            str(o["chunk_id"]) for o in unsupported).items())),
        "quotes": [{"chunk_id": o["chunk_id"], "repeat": o["repeat"],
                    "quote": o["quote"], "failures": o["failures"],
                    "probable_splice": o["probable_splice"],
                    "non_contiguous": o["non_contiguous"],
                    "plant_related": plant_related(o)}
                   for o in unsupported],
    }

    per_chunk, g6_flagged = {}, []
    for cid in sorted(fixture_chunks):
        occ = [o for o in occurrences if o["chunk_id"] == cid]
        spans = [(o["start"], o["end"]) for o in occ
                 if o["valid"] and o["start"] is not None]
        coverage = _union_length(spans) / fixture_chunks[cid]["fixture_chars"]
        if coverage > 0.15:
            g6_flagged.append(cid)
        plant = plant_by_chunk.get(cid)
        per_chunk[str(cid)] = {
            "control": fixture_chunks[cid]["control"],
            "plant_id": fixture_chunks[cid]["plant_id"],
            "plant_recovered": (per_plant[plant["plant_id"]]["recovered"]
                                if plant else None),
            "calls_attempted": per_chunk_calls.get(cid, 0),
            "valid_calls": per_chunk_valid_calls.get(cid, 0),
            "raw_occurrences": len(occ),
            "valid_occurrences": sum(o["valid"] for o in occ),
            "M0": _rate(sum(o["valid"] for o in occ), len(occ)),
            "G3_unsupported": _rate(sum(o["unsupported"] for o in occ), len(occ)),
            "G4_union": _rate(sum(1 for o in occ if o["ambiguous"]
                                  or o["over_length"] or o["non_contiguous"]),
                              len(occ)),
            "G6_coverage": coverage,
            "G6_flag_inspect": coverage > 0.15,
        }

    lengths = sorted(o["norm_len"] for o in occurrences)
    reasoning_tokens = [r["reasoning_tokens"] for r in records
                        if isinstance(r.get("reasoning_tokens"), (int, float))]
    pass_dict = {"G1": _passes(g1, "G1"), "G2": _passes(g2, "G2"),
                 "M0": _passes(m0, "M0"), "G3": _passes(g3, "G3"),
                 "G4": _passes(g4, "G4"), "G5": _passes(g5, "G5"),
                 "G6": "flag only, not a gate"}
    overall = all(pass_dict[g] is True for g in ("G1", "G2", "M0", "G3", "G4", "G5"))
    metrics = {
        "definitions": {
            "G1": "recovered eligible plants / 18; recovered = a valid occurrence "
                  "for the plant's fixture chunk covering the whole plant span, "
                  "in any of 3 repeats; threshold >= 0.80",
            "G2": "pairs with both halves recovered / 9; threshold >= 0.70",
            "M0": "valid raw occurrences / raw occurrences; threshold >= 0.90",
            "G3": "unsupported / raw occurrences; threshold <= 0.05",
            "G4": "pilot definition: union(ambiguous, over_length, "
                  "non_contiguous) / raw occurrences; threshold <= 0.10; "
                  "unsupported alone is not in G4",
            "G4_consolidated_1_minus_M0": "descriptive only, not the gate",
            "G5": "valid completed calls / attempts (retries separate, original "
                  "failure never erased); threshold >= 0.95",
            "G6": "per fixture chunk, union of valid spans / fixture chunk code "
                  "points; >0.15 inspect flag only",
        },
        "hashes": {"prompt_sha256": EXPECTED["prompt"],
                   "chunk_list_sha256": EXPECTED["chunk"],
                   "validator_sha256": EXPECTED["validator"],
                   "nds_sha256": EXPECTED["nds"],
                   "fixtures_sha256": EXPECTED["fixtures"],
                   "preregistration_sha256": EXPECTED["preregistration"]},
        "model": MODEL,
        "prior_attempts": PRIOR_ATTEMPTS,
        "cumulative_attempts": PRIOR_ATTEMPTS + attempted,
        "cap_remaining_after": CAP - PRIOR_ATTEMPTS - attempted,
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
        "G1_plant_recall": g1,
        "G2_pair_complete_recall": g2,
        "G1_exact_plant_recovery_descriptive": exact_g1,
        "covering_excess_chars_descriptive": (
            {"min": min(excess), "median": statistics.median(excess),
             "max": max(excess)} if excess else None),
        "per_family": per_family,
        "per_repeat": per_repeat,
        "per_plant": per_plant,
        "per_pair": per_pair,
        "M0": m0,
        "G3_unsupported": g3,
        "G4_union": g4,
        "G4_components": {"ambiguous": _rate(n_amb, total),
                          "over_length": _rate(n_over, total),
                          "non_contiguous": _rate(n_nc, total)},
        "G4_consolidated_1_minus_M0": _rate(total - n_valid, total),
        "G5_call_validity": g5,
        "empty_call_rate": _rate(empty_calls, valid_calls),
        "probable_splice_rate": _rate(sum(o["probable_splice"] for o in occurrences),
                                      total),
        "unsupported_breakdown": unsupported_breakdown,
        "quotes_per_chunk": {k: v["raw_occurrences"] for k, v in per_chunk.items()},
        "classes": dict(Counter(o["cls"] or "none" for o in occurrences)),
        "norm_length": ({"min": lengths[0], "median": statistics.median(lengths),
                         "mean": sum(lengths) / len(lengths), "max": lengths[-1]}
                        if lengths else None),
        "per_chunk": per_chunk,
        "G6_flagged_chunks_inspect_only": g6_flagged,
        "thresholds": {k: {"direction": d, "value": v}
                       for k, (d, v) in THRESHOLDS.items()},
        "pass": pass_dict,
        "overall_pass": overall,
        "decision": ("Phase 1 pass: G1, G2, M0, G3, G4, G5 all meet their "
                     "preregistered thresholds" if overall else
                     "Phase 1 fail: at least one preregistered gate missed "
                     "(see pass dict); no retroactive threshold/plant/prompt "
                     "change on these records"),
    }
    Path(metrics_path).write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    summary = {k: metrics[k] for k in (
        "calls_attempted", "valid_calls", "empty_calls", "raw_occurrences",
        "valid_occurrences", "G1_plant_recall", "G2_pair_complete_recall",
        "per_family", "per_repeat", "M0", "G3_unsupported", "G4_union",
        "G4_components", "G4_consolidated_1_minus_M0", "G5_call_validity",
        "G6_flagged_chunks_inspect_only", "cumulative_attempts",
        "cap_remaining_after", "pass", "overall_pass", "decision")}
    summary["unsupported_breakdown"] = {
        k: v for k, v in unsupported_breakdown.items() if k != "quotes"}
    print(json.dumps(summary, indent=2))
    return metrics


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in {"prepare", "execute", "score"}:
        fail("usage: run_fixtures.py {prepare|execute|score}")
    {"prepare": prepare, "execute": execute, "score": score}[mode]()
