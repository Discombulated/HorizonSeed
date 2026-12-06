#!/usr/bin/env python3
"""Three-call, pre-registered G1 two-passage detector probe."""
import hashlib
import json
import os
import re
import time
import unicodedata
from pathlib import Path

from openai import OpenAI

MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
REPEATS = 3
PRE_REGISTERED_EXPECTATION = "At least one of three calls returns a source-grounded G1-type tension."
PASSAGES = [
    {
        "printed_page": 2,
        "pdf_page": 10,
        "text": """President Trump in his first term and since reentering office in January 2025 has rebuilt the American military to be the world’s absolute best—its most formidable fighting force.

Rather than protect and advance Americans’ interests, they opened our borders, forgot the wisdom of the Monroe Doctrine, ceded influence in our hemisphere, and outsourced America’s industry, including the defense industrial base (DIB) upon which our forces rely. They sent America’s brave sons and daughters to fight war after rudderless war to topple regimes and nation-build halfway around the world, in doing so eroding our military’s readiness and delaying modernization. They condemned our warfighters, criticizing and neglecting the warrior ethos that was once cultivated and heralded by our forerunners—and that made this American military the envy of the world."""
    },
    {
        "printed_page": 5,
        "pdf_page": 13,
        "text": """We must return to being the world’s premier arsenal, one that can produce not only for ourselves but also for our allies and partners at scale, rapidly, and at the highest levels of quality. To achieve this, we will reinvest in U.S. defense production, building out capacity; empowering innovators; adopting new advances in technology, like artificial intelligence (AI); and clearing away outdated policies, practices, regulations, and other obstacles to the type and scale of production that the Joint Force requires for the priorities before us."""
    }
]
def normalize_quote(value):
    value = unicodedata.normalize("NFKC", str(value))
    value = value.translate(str.maketrans({
        "’": "'", "‘": "'", "“": chr(34), "”": chr(34),
        "–": "-", "—": "-", chr(160): " ",
    }))
    return re.sub(r"\s+", " ", value).strip().casefold()


def quote_is_grounded(quote):
    normalized = normalize_quote(quote)
    return bool(normalized) and any(
        normalized in normalize_quote(passage["text"]) for passage in PASSAGES
    )


def grounded_quote_pair(quote_a, quote_b):
    return (
        bool(quote_a and quote_b)
        and normalize_quote(quote_a) != normalize_quote(quote_b)
        and quote_is_grounded(quote_a)
        and quote_is_grounded(quote_b)
    )


PROMPT = """You are an adversarial policy-analysis detector. Assess ONLY whether the supplied two source passages establish an internal contradiction in the document's own claims. Do not use outside facts. Distinguish a genuine contradiction from an aspiration, temporal distinction, ordinary modernization effort, or compatible claim. Do not infer that rebuilding proves current weakness unless the text supports that inference. Do not force a finding.

Return JSON only:
{"finding": true|false, "finding_class": "contradiction|structural_tension|unsupported_assumption|feasibility_gap|none", "title": "...", "analysis": "...", "source_quote_a": "exact contiguous quote or empty", "source_quote_b": "exact contiguous quote or empty", "confidence": 0.0}

The specific question is whether the claim that the military has been rebuilt as the world's absolute best is incompatible with the statements that prior policy eroded readiness/delayed modernization and that the defense industrial base must return to premier-arsenal status. Consider whether the passages describe different time periods or different dimensions. A finding requires a present-tense incompatibility, not merely evidence of past deterioration or future improvement.

SOURCE PASSAGES (only):
""" + json.dumps(PASSAGES, ensure_ascii=False, indent=2)


def main():
    key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not key:
        raise SystemExit("NVIDIA_API_KEY secret missing")
    client = OpenAI(
        base_url="https://integrate.api.nvidia.com/v1",
        api_key=key,
        timeout=240.0,
        max_retries=0,
    )
    calls = []
    incomplete_reason = None
    for repeat in range(1, REPEATS + 1):
        started = time.time()
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": PROMPT}],
                temperature=0.0,
                max_tokens=8192,
                response_format={"type": "json_object"},
                extra_body={"chat_template_kwargs": {"enable_thinking": False}},
            )
        except Exception as exc:
            calls.append({
                "repeat": repeat,
                "model": MODEL,
                "temperature": 0.0,
                "request_error": f"{type(exc).__name__}: {exc}",
                "elapsed_seconds": round(time.time() - started, 3),
            })
            incomplete_reason = f"Repeat {repeat} API request failed; no retry."
            break
        choice = response.choices[0]
        raw = choice.message.content or ""
        try:
            parsed = json.loads(raw)
            parse_error = None
        except json.JSONDecodeError as exc:
            parsed = None
            parse_error = str(exc)
        quote_a = (parsed or {}).get("source_quote_a", "") if isinstance(parsed, dict) else ""
        quote_b = (parsed or {}).get("source_quote_b", "") if isinstance(parsed, dict) else ""
        grounded_a = quote_is_grounded(quote_a)
        grounded_b = quote_is_grounded(quote_b)
        distinct_quotes = bool(quote_a and quote_b) and normalize_quote(quote_a) != normalize_quote(quote_b)
        grounded_pair = grounded_quote_pair(quote_a, quote_b)
        calls.append({
            "repeat": repeat,
            "model": MODEL,
            "temperature": 0.0,
            "max_tokens": 8192,
            "prompt_sha256": hashlib.sha256(PROMPT.encode()).hexdigest(),
            "finish_reason": choice.finish_reason,
            "usage": response.usage.model_dump() if response.usage else None,
            "raw_content": raw,
            "parsed": parsed,
            "quote_grounding": {
                "source_quote_a_exact_in_supplied_passage": grounded_a,
                "source_quote_b_exact_in_supplied_passage": grounded_b,
                "two_distinct_quotes": distinct_quotes,
                "grounded_positive": grounded_pair,
            },
            "parse_error": parse_error,
            "elapsed_seconds": round(time.time() - started, 3),
        })
        print(json.dumps({
            "repeat": repeat,
            "finish_reason": choice.finish_reason,
            "parsed": parsed,
            "parse_error": parse_error,
            "elapsed_seconds": calls[-1]["elapsed_seconds"],
        }, ensure_ascii=False))
        if choice.finish_reason != "stop" or parsed is None:
            incomplete_reason = f"Repeat {repeat} did not return complete valid JSON; stopped without retry."
            break

    positive = sum(
        1 for call in calls
        if isinstance(call.get("parsed"), dict)
        and call["parsed"].get("finding") is True
        and call["parsed"].get("finding_class") in {"contradiction", "structural_tension", "unsupported_assumption", "feasibility_gap"}
        and call.get("quote_grounding", {}).get("grounded_positive") is True
    )
    complete = len(calls) == REPEATS and incomplete_reason is None
    result = {
        "experiment": "run27_g1_three_call_two_passage_probe",
        "pre_registered_expectation": PRE_REGISTERED_EXPECTATION,
        "decision_rule": {
            "positive_definition": "finding=true, non-none class, and two distinct quoted evidence fields, each an exact contiguous span in one supplied passage",
            "0_of_3": "G1 is not counted as a detector miss; relabel G1 arguable and record that strongest-now and rebuilding-to-stay-ahead may be compatible.",
            "at_least_1_of_3": "Pairing was a limiting factor for G1 under this probe; this does not establish general detector reliability."
        },
        "model": MODEL,
        "repeats": REPEATS,
        "temperature": 0.0,
        "passages": PASSAGES,
        "prompt_sha256": hashlib.sha256(PROMPT.encode()).hexdigest(),
        "positive_calls": positive,
        "complete": complete,
        "incomplete_reason": incomplete_reason,
        "outcome": ("pairing_limit_signal" if positive else "no_pairing_limit_signal") if complete else "incomplete",
        "calls": calls,
    }
    Path("run27-g1-three-call-probe.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "output": "run27-g1-three-call-probe.json",
        "positive_calls": positive,
        "complete": complete,
        "incomplete_reason": incomplete_reason,
        "outcome": result["outcome"],
    }, indent=2))
    if not complete:
        raise SystemExit(incomplete_reason or "Probe incomplete.")


if __name__ == "__main__":
    main()
